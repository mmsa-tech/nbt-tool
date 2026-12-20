/* SPDX-License-Identifier: GPL-3.0-only */
/* nbt_faults (MMSA TECH): fault memory reader for the Fault memory page and for NBT Tool.
 *
 * Page (exchange.md):  nbt_faults <dir> read <op>
 *                      nbt_faults <dir> clear <unit> <until_ms> <op>          units 12 and 63 only
 * NBT Tool:            nbt_faults <dir> scan                                  every unit of dtc-texts.txt
 *                      nbt_faults <dir> scan <unit>[,<unit>...]
 *                      nbt_faults <dir> clear-now <unit>                      engine off and car still, checked here
 * Records as exchange.md describes them; the page's go to the RAM result file, NBT Tool's to standard output.
 * Services: 22 F1 50, 19 02 0C, 14 FF FF FF, and for NBT Tool's clear the DME's 01 0C / 01 0D. Nothing else.
 * Unit 63 (the NBT) answers on its local HSFZ port 127.0.0.1:6801, every other unit through the MOST tunnel.
 */
#include "apps/fault-codes/ram_files.h"
#include "platform/most-link/most-link.h"
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

enum { MAX_FAULTS = 64, MAX_UNITS = 128, TEXT_BYTES = 120, GAP_MS = 250, REPLY_MS = 2000, SCAN_ID_MS = 1200 };
enum { HEAD_UNIT = 0x63, ENGINE = 0x12, TESTER = 0xF4 };

static long long now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return -1;
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
static void sleep_ms(long long ms) { if (ms > 0) usleep((useconds_t)(ms * 1000)); }

/* ---- output: the page's result file, or standard output for NBT Tool ---- */
static int page_mode;
static char result[32768];
static unsigned result_n;
static unsigned long long op_id;

static void put(const char *format, ...)
{
    va_list ap;
    int n;
    va_start(ap, format);
    n = vsnprintf(result + result_n, sizeof result - result_n, format, ap);
    va_end(ap);
    if (n > 0 && result_n + (unsigned)n < sizeof result) result_n += (unsigned)n;
    if (!page_mode && n > 0) { fwrite(result + result_n - n, 1, (size_t)n, stdout); fflush(stdout); }
}

static void replace_file(const char *path, const char *data, unsigned n)
{
    char temp[96];
    int fd;
    snprintf(temp, sizeof temp, "%s.new", path);
    fd = open(temp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return;
    if (write(fd, data, n) == (int)n && close(fd) == 0) rename(temp, path);
    else { close(fd); unlink(temp); }
}

static void progress(unsigned unit, const char *step)
{
    char line[96];
    int n = unit ? snprintf(line, sizeof line, "op %llu %02X %s\n", op_id, unit, step)
                 : snprintf(line, sizeof line, "op %llu - %s\n", op_id, step);
    if (page_mode) replace_file(RAM3_FAULTS_PROGRESS, line, (unsigned)n);
    else fprintf(stderr, "progress %s", line);
}

static void finish(const char *end)
{
    put("end %s\n", end);
    if (page_mode) replace_file(RAM3_FAULTS_RESULT, result, result_n);
    fflush(stdout);
    /* DSI keeps its callbacks until the process ends */
    _exit(strcmp(end, "done") ? 1 : 0);
}

/* ---- the shared MOST lock of every reader on the NBT ---- */
static int lock_fd = -1;
static int take_lock(long long until)
{
    struct flock lock;
    if (lock_fd >= 0) return 1;
    for (;;) {
        int fd = open(RAM3_FAULTS_LOCK, O_WRONLY | O_CREAT, 0644);
        if (fd >= 0) {
            memset(&lock, 0, sizeof lock);
            lock.l_type = F_WRLCK;
            if (fcntl(fd, F_SETLK, &lock) != -1) { lock_fd = fd; return 1; }
            close(fd);
        }
        if (now_ms() + 500 > until) return 0;
        sleep_ms(500);
    }
}

/* ---- fault texts: "A <unit>|<name>" and "C <unit>[,<unit>] <code>|<text>" ---- */
static char texts[96 * 1024];
static unsigned unit_list[MAX_UNITS], unit_count;

static void load_texts(const char *dir)
{
    char path[256];
    int fd, n;
    snprintf(path, sizeof path, "%s/dtc-texts.txt", dir);
    fd = open(path, O_RDONLY);
    if (fd < 0) return;
    n = read(fd, texts, sizeof texts - 1);
    close(fd);
    texts[n > 0 ? n : 0] = 0;
    {
        const char *p = texts;
        while (*p && unit_count < MAX_UNITS) {
            if (p[0] == 'A' && p[1] == ' ') {
                char *end;
                unsigned long unit = strtoul(p + 2, &end, 16);
                if (end != p + 2 && *end == '|' && unit > 0 && unit < 0xF0) unit_list[unit_count++] = (unsigned)unit;
            }
            p = strchr(p, '\n');
            if (!p) break;
            p++;
        }
    }
}

static int has_unit(const char *list, unsigned unit)
{
    char want[3];
    snprintf(want, sizeof want, "%02X", unit);
    while (*list && *list != ' ') {
        if (!strncmp(list, want, 2) && (list[2] == ',' || list[2] == ' ')) return 1;
        list = strchr(list, ',');
        if (!list) return 0;
        list++;
    }
    return 0;
}

static void lookup(unsigned unit, unsigned code, char *out)
{
    char want[8];
    const char *p = texts;
    unsigned k = 0;
    out[0] = 0;
    snprintf(want, sizeof want, "%06X|", code);
    while (p && *p) {
        if (p[0] == 'C' && p[1] == ' ' && has_unit(p + 2, unit)) {
            const char *space = strchr(p + 2, ' ');
            if (space && !strncmp(space + 1, want, 7)) {
                const char *t = space + 8;
                while (*t && *t != '\n' && *t != '\r' && k < TEXT_BYTES) {
                    out[k++] = *t >= 0x20 && *t < 0x7F ? *t : ' ';
                    t++;
                }
                out[k] = 0;
                return;
            }
        }
        p = strchr(p, '\n');
        if (p) p++;
    }
}

/* ---- HSFZ to the NBT's own diagnostic server ---- */
static int hsfz = -1;
static long long last_exchange_ms;

static int hsfz_open(void)
{
    struct sockaddr_in a;
    struct pollfd w;
    int flags, error = 0;
    socklen_t length = sizeof error;
    hsfz = socket(AF_INET, SOCK_STREAM, 0);
    if (hsfz < 0) return -1;
    memset(&a, 0, sizeof a);
    a.sin_family = AF_INET;
    a.sin_port = htons(6801);
    a.sin_addr.s_addr = inet_addr("127.0.0.1");
    flags = fcntl(hsfz, F_GETFL, 0);
    fcntl(hsfz, F_SETFL, flags | O_NONBLOCK);
    if (connect(hsfz, (struct sockaddr *)&a, sizeof a) != 0 && errno != EINPROGRESS) goto fail;
    w.fd = hsfz; w.events = POLLOUT; w.revents = 0;
    if (poll(&w, 1, 1000) != 1 || getsockopt(hsfz, SOL_SOCKET, SO_ERROR, &error, &length) || error) goto fail;
    fcntl(hsfz, F_SETFL, flags);
    return 0;
fail:
    close(hsfz);
    hsfz = -1;
    return -1;
}

static int read_exact(unsigned char *p, unsigned n, long long until)
{
    unsigned got = 0;
    while (got < n) {
        struct pollfd r;
        int k;
        long long left = until - now_ms();
        if (left <= 0) return -1;
        r.fd = hsfz; r.events = POLLIN; r.revents = 0;
        if (poll(&r, 1, (int)left) != 1) return -1;
        k = (int)recv(hsfz, p + got, n - got, 0);
        if (k <= 0) return -1;
        got += (unsigned)k;
    }
    return 0;
}

static int hsfz_uds(const unsigned char *req, unsigned n, unsigned char *answer, unsigned cap)
{
    unsigned char frame[64], head[6], body[4096];
    long long until;
    int pending = 0;
    if (hsfz < 0 && hsfz_open() != 0) return -1;
    if (n > sizeof frame - 8) return -1;
    frame[0] = 0; frame[1] = 0; frame[2] = (unsigned char)((n + 2) >> 8); frame[3] = (unsigned char)(n + 2);
    frame[4] = 0; frame[5] = 1; frame[6] = TESTER; frame[7] = HEAD_UNIT;
    memcpy(frame + 8, req, n);
    if (send(hsfz, frame, n + 8, 0) != (int)(n + 8)) return -1;
    until = now_ms() + REPLY_MS;
    for (;;) {
        unsigned length, type;
        if (read_exact(head, 6, until) != 0) return -1;
        length = (unsigned)head[0] << 24 | head[1] << 16 | head[2] << 8 | head[3];
        type = (unsigned)head[4] << 8 | head[5];
        if (length < 2 || length > sizeof body || read_exact(body, length, until + 1000) != 0) return -1;
        if (type != 1 || body[0] != HEAD_UNIT || body[1] != TESTER) continue;      /* acks and others' replies */
        if (length >= 5 && body[2] == 0x7F && body[3] == req[0] && body[4] == 0x78) {
            if (!pending) { pending = 1; until = now_ms() + 5000; }
            continue;
        }
        if (body[2] != (unsigned char)(req[0] + 0x40) && body[2] != 0x7F) continue;
        length -= 2;
        if (length > cap) length = cap;
        memcpy(answer, body + 2, length);
        return (int)length;
    }
}

static void hsfz_close(void) { if (hsfz >= 0) { close(hsfz); hsfz = -1; } }

/* ---- one request to a unit, at least GAP_MS after the last exchange ---- */
static int most_ready = -1;
static int request(unsigned unit, const unsigned char *req, unsigned n, unsigned char *answer, unsigned cap,
                   int timeout_ms)
{
    int r;
    sleep_ms(last_exchange_ms + GAP_MS - now_ms());
    if (unit == HEAD_UNIT) r = hsfz_uds(req, n, answer, cap);
    else {
        if (most_ready < 0) {
            const unsigned short key = MOST_TUNNEL_KEY;
            most_ready = most_link_open("MMSA_FAULTS", &key, 1, NULL, NULL, 5000) == 0;
            if (most_ready) {
                int ms;
                for (ms = 0; ms < 5000 && !most_link_lookup(MOST_TUNNEL_KEY); ms += 50) sleep_ms(50);
                most_ready = most_link_lookup(MOST_TUNNEL_KEY) != 0;
            }
        }
        r = most_ready ? most_uds(unit, req, n, answer, cap, timeout_ms) : -1;
    }
    last_exchange_ms = now_ms();
    return r;
}

/* ---- reading one unit ---- */
static unsigned scan_id_ms = REPLY_MS;

static void read_unit(unsigned unit)
{
    static const unsigned char identify[] = { 0x22, 0xF1, 0x50 }, faults[] = { 0x19, 0x02, 0x0C };
    unsigned char a[4096];
    char variant[8] = "-", state[16] = "ok", text[TEXT_BYTES + 1];
    unsigned codes[MAX_FAULTS], status[MAX_FAULTS], count = 0, more = 0, i;
    int n;
    progress(unit, "identifying");
    n = request(unit, identify, 3, a, sizeof a, (int)scan_id_ms);
    if (n < 0) { put("unit %02X no-reply 0 -\n", unit); return; }
    if (n >= 6 && a[0] == 0x62 && a[1] == 0xF1 && a[2] == 0x50) snprintf(variant, sizeof variant, "%02X%02X%02X", a[3], a[4], a[5]);
    else if (!(n >= 3 && a[0] == 0x7F)) snprintf(state, sizeof state, "incomplete");
    progress(unit, "reading");
    n = request(unit, faults, 3, a, sizeof a, REPLY_MS);
    if (n == -2) snprintf(state, sizeof state, "incomplete");
    else if (n < 0) snprintf(state, sizeof state, "no-reply");
    else if (n >= 3 && a[0] == 0x7F) snprintf(state, sizeof state, "refused-%02X", a[2]);
    else if (n < 3 || a[0] != 0x59 || a[1] != 0x02) snprintf(state, sizeof state, "incomplete");
    else {
        for (i = 3; i + 4 <= (unsigned)n; i += 4) {
            if (count < MAX_FAULTS) {
                codes[count] = (unsigned)a[i] << 16 | a[i + 1] << 8 | a[i + 2];
                status[count++] = a[i + 3];
            } else more++;
        }
        if (((unsigned)n - 3) % 4) snprintf(state, sizeof state, "incomplete");
    }
    put("unit %02X %s %u %s\n", unit, state, count, variant);
    for (i = 0; i < count; i++) {
        lookup(unit, codes[i], text);
        put("fault %02X %06X %02X %s\n", unit, codes[i], status[i], text);
    }
    if (more) put("more %02X %u\n", unit, more);
}

static const char *clear_unit(unsigned unit)
{
    static const unsigned char clear[] = { 0x14, 0xFF, 0xFF, 0xFF };
    static char outcome[24];
    unsigned char a[64];
    int n = request(unit, clear, 4, a, sizeof a, REPLY_MS);
    if (n >= 1 && a[0] == 0x54) return "cleared";
    if (n >= 3 && a[0] == 0x7F) { snprintf(outcome, sizeof outcome, "refused-%02X", a[2]); return outcome; }
    return "unknown";
}

/* NBT Tool's clear: the DME must say 0 rpm and 0 km/h now */
static const char *car_still(void)
{
    static const unsigned char rpm[] = { 0x01, 0x0C }, speed[] = { 0x01, 0x0D };
    unsigned char a[32];
    int n = request(ENGINE, rpm, 2, a, sizeof a, REPLY_MS);
    if (n < 4 || a[0] != 0x41 || a[1] != 0x0C) return "blocked-unknown";
    if (a[2] || a[3]) return "blocked-engine";
    n = request(ENGINE, speed, 2, a, sizeof a, REPLY_MS);
    if (n < 3 || a[0] != 0x41 || a[1] != 0x0D) return "blocked-unknown";
    return a[2] ? "blocked-moving" : 0;
}

static unsigned parse_unit(const char *s)
{
    char *end;
    unsigned long u = strtoul(s, &end, 16);
    return end == s + 2 && !*end && u > 0 && u < 0xF0 ? (unsigned)u : 0;
}

static unsigned long long parse_number(const char *s)
{
    char *end;
    unsigned long long v = strtoull(s, &end, 10);
    return end != s && !*end ? v : 0;
}

static void page_read(void)
{
    put("op %llu read all\n", op_id);
    read_unit(HEAD_UNIT);
    hsfz_close();
    progress(ENGINE, "waiting-lock");
    if (!take_lock(now_ms() + 25000)) put("unit 12 busy 0 -\n");
    else read_unit(ENGINE);
    finish("done");
}

static void page_clear(unsigned unit, unsigned long long until)
{
    const long long started = now_ms();
    put("op %llu clear %02X\n", op_id, unit);
    progress(unit, "clearing");
    if (!take_lock(started)) put("clear %02X blocked-busy\n", unit);
    else if (now_ms() >= (long long)until || now_ms() - started > 2000) put("clear %02X blocked-late\n", unit);
    else put("clear %02X %s\n", unit, clear_unit(unit));
    progress(unit, "rereading");
    if (lock_fd >= 0) read_unit(unit);
    else put("unit %02X busy 0 -\n", unit);
    finish("done");
}

static void tool_scan(const char *only)
{
    unsigned i, list[MAX_UNITS], n = 0;
    if (only) {
        const char *p = only;
        while (*p && n < MAX_UNITS) {
            char two[3] = { p[0], p[0] ? p[1] : 0, 0 };
            unsigned u = parse_unit(two);
            if (!u) finish("failed unit");
            list[n++] = u;
            p += 2;
            if (*p == ',') p++;
            else if (*p) finish("failed unit");
        }
    } else {
        for (i = 0; i < unit_count; i++) list[n++] = unit_list[i];
        scan_id_ms = SCAN_ID_MS;
    }
    put("op %llu read %s\n", op_id, only ? only : "all");
    if (!take_lock(now_ms() + 25000)) finish("busy");
    for (i = 0; i < n; i++) read_unit(list[i]);
    finish("done");
}

static void tool_clear(unsigned unit)
{
    const char *blocked;
    put("op %llu clear %02X\n", op_id, unit);
    if (!take_lock(now_ms() + 25000)) finish("busy");
    blocked = car_still();
    if (blocked) put("clear %02X %s\n", unit, blocked);
    else put("clear %02X %s\n", unit, clear_unit(unit));
    read_unit(unit);
    finish("done");
}

static void on_alarm(int unused)
{
    (void)unused;
    finish("failed timeout");
}

int main(int argc, char **argv)
{
    signal(SIGPIPE, SIG_IGN);
    signal(SIGALRM, on_alarm);
    put("fault-codes 1\n");
    if (argc < 3) finish("failed usage");
    load_texts(argv[1]);
    if (!strcmp(argv[2], "read") && argc == 4) {
        page_mode = 1;
        op_id = parse_number(argv[3]);
        alarm(90);
        page_read();
    }
    if (!strcmp(argv[2], "clear") && argc == 6) {
        unsigned unit = parse_unit(argv[3]);
        page_mode = 1;
        op_id = parse_number(argv[5]);
        alarm(45);
        if (unit != ENGINE && unit != HEAD_UNIT) finish("failed unit");
        page_clear(unit, parse_number(argv[4]));
    }
    if (!strcmp(argv[2], "scan") && (argc == 3 || argc == 4)) {
        alarm(600);
        tool_scan(argc == 4 ? argv[3] : 0);
    }
    if (!strcmp(argv[2], "clear-now") && argc == 4) {
        unsigned unit = parse_unit(argv[3]);
        alarm(60);
        if (!unit) finish("failed unit");
        tool_clear(unit);
    }
    finish("failed usage");
    return 1;
}
