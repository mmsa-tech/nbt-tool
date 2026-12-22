/* SPDX-License-Identifier: GPL-3.0-only */
/* nbt_faults (MMSA TECH): fault memory reader for the Fault memory page, every control unit of the car.
 *
 *   nbt_faults <dir> search <op>                          every address of dtc-texts.txt; keeps <dir>/units
 *   nbt_faults <dir> read <op>                            the units <dir>/units lists (a search when there is none)
 *   nbt_faults <dir> clear <unit> <until_ms> <op>         one unit
 * Records as exchange.md describes them, written to the RAM result file. The page itself allows a clear only with
 * the engine off and the car still, and passes <until>.
 * Services: 22 F1 50, 19 02 0C, 14 FF FF FF. Nothing else.
 * Unit 63 (the NBT) answers on its local HSFZ port 127.0.0.1:6801, every other unit through the MOST tunnel.
 */
#ifdef FAULTS_HOST
/* the PC test: a fake car instead of HSFZ and MOST, files in the current folder (test_reader_host.py) */
#include "apps/fault-codes/reader/test_fake_car.h"
#else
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
#endif

enum { MAX_FAULTS = 40, MAX_UNITS = 40, TEXT_BYTES = 160, NAME_BYTES = 47, GAP_MS = 250, REPLY_MS = 2000 };
/* a search waits this long for a unit that may not be in the car */
enum { SEARCH_ID_MS = 900 };
enum { HEAD_UNIT = 0x63, ENGINE = 0x12, TESTER = 0xF4 };

#ifndef FAULTS_HOST
static long long now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return -1;
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
static void sleep_ms(long long ms) { if (ms > 0) usleep((useconds_t)(ms * 1000)); }
#endif

/* ---- output: the page's result file ---- */
static char result[262144];
static unsigned result_n;
static unsigned long long op_id;
static const char *op_kind = "read";

static void put(const char *format, ...)
{
    va_list ap;
    int n;
    va_start(ap, format);
    n = vsnprintf(result + result_n, sizeof result - result_n, format, ap);
    va_end(ap);
    if (n > 0 && result_n + (unsigned)n < sizeof result) result_n += (unsigned)n;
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

/* unit -1: no unit */
static void progress(int unit, const char *step)
{
    char line[96];
    int n = unit >= 0 ? snprintf(line, sizeof line, "op %llu %02X %s\n", op_id, unit, step)
                 : snprintf(line, sizeof line, "op %llu - %s\n", op_id, step);
    replace_file(RAM3_FAULTS_PROGRESS, line, (unsigned)n);
}

static void finish(const char *end)
{
    put("end %s\n", end);
    replace_file(RAM3_FAULTS_RESULT, result, result_n);
    /* DSI keeps its callbacks until the process ends */
    _exit(strcmp(end, "done") ? 1 : 0);
}

#ifndef FAULTS_HOST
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

#endif

/* ---- fault texts: "A <unit>|<name>" and "C <unit>[,<unit>] <code>|<text>" ---- */
static char texts[96 * 1024];

static unsigned text_units[160], text_unit_count;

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
        while (p && *p && text_unit_count < sizeof text_units / sizeof *text_units) {
            if (p[0] == 'A' && p[1] == ' ') {
                char *end;
                unsigned long u = strtoul(p + 2, &end, 16);
                if (end == p + 4 && *end == '|' && u < 0xF0) text_units[text_unit_count++] = (unsigned)u;
            }
            p = strchr(p, '\n');
            if (p) p++;
        }
    }
}

/* the name of a unit's "A" line, printable, or "Unit XX" */
static void unit_name(unsigned unit, char *out)
{
    char want[6];
    const char *p = texts;
    unsigned k = 0;
    snprintf(want, sizeof want, "A %02X|", unit);
    while (p && *p) {
        if (!strncmp(p, want, 5)) {
            const char *t = p + 5;
            while (*t && *t != '\n' && *t != '\r' && k < NAME_BYTES) {
                out[k++] = *t >= 0x20 && *t < 0x7F ? *t : ' ';
                t++;
            }
            while (k && out[k - 1] == ' ') k--;
            out[k] = 0;
            if (k) return;
            break;
        }
        p = strchr(p, '\n');
        if (p) p++;
    }
    snprintf(out, NAME_BYTES + 1, "Unit %02X", unit);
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

/* 1 when dtc-texts.txt has our own text for the code */
static int own_text(unsigned unit, unsigned code, char *out)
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
                return 1;
            }
        }
        p = strchr(p, '\n');
        if (p) p++;
    }
    return 0;
}

/* ---- faults.db (texts/make_db.py, README.md there): texts by variant and code, read in place ---- */
enum { DB_HEAD = 32, DB_KEY = 12, DB_ROW = 8, DB_ANY = 0xFFFFFF };
static int db = -1;
static unsigned db_keys, db_lists, db_texts, db_text_bytes;

static int db_read(unsigned offset, void *data, unsigned n)
{
    return lseek(db, (off_t)offset, SEEK_SET) == (off_t)offset && read(db, data, n) == (int)n;
}

static void open_db(const char *dir)
{
    char path[256];
    unsigned char magic[8];
    unsigned head[6];
    off_t size;
    snprintf(path, sizeof path, "%s/faults.db", dir);
    db = open(path, O_RDONLY);
    if (db < 0) return;
    size = lseek(db, 0, SEEK_END);
    if (db_read(0, magic, 8) && !memcmp(magic, "NBTFDB1\n", 8) && db_read(8, head, sizeof head) &&
        head[0] < 65536 && head[1] < 65536 && head[2] <= 0x4000000 && head[3] <= 0x4000000 &&
        size == (off_t)(head[2] + head[3])) {
        db_keys = head[0]; db_lists = head[1]; db_texts = head[2]; db_text_bytes = head[3];
        return;
    }
    close(db);
    db = -1;
}

/* the row of a sorted table whose first word is key; the top bit is no part of a code */
static int db_find(unsigned table, unsigned n, unsigned width, unsigned key, unsigned mask, unsigned *row)
{
    unsigned low = 0, high = n;
    while (low < high) {
        const unsigned middle = (low + high) / 2;
        if (!db_read(table + middle * width, row, width)) return 0;
        if ((row[0] & mask) == key) return 1;
        if ((row[0] & mask) < key) low = middle + 1;
        else high = middle;
    }
    return 0;
}

static void db_text(unsigned offset, char *out, unsigned cap)
{
    unsigned n, k;
    out[0] = 0;
    if (!offset || offset >= db_text_bytes) return;
    n = db_text_bytes - offset < cap - 1 ? db_text_bytes - offset : cap - 1;
    if (!db_read(db_texts + offset, out, n)) { out[0] = 0; return; }
    out[n] = 0;
    for (k = 0; out[k]; k++) if (out[k] < 0x20 || out[k] > 0x7E) out[k] = ' ';
}

/* the list of a unit's variant, DB_ANY for the address alone; its name goes to type */
static int db_list(unsigned unit, unsigned variant, unsigned *list, char *type, unsigned cap)
{
    unsigned key[3];
    if (db < 0 || !db_find(DB_HEAD, db_keys, DB_KEY, unit << 24 | variant, 0xFFFFFFFF, key) || key[1] >= db_lists)
        return 0;
    if (type) db_text(key[2], type, cap);
    return db_read(DB_HEAD + db_keys * DB_KEY + key[1] * DB_ROW, list, 2 * sizeof *list);
}

/* the text and how sure it is: "exact" for this variant, "near" when it may belong to another one, "none" */
static const char *lookup(unsigned unit, int variant, unsigned code, char *out)
{
    unsigned list[2], row[2];
    if (variant >= 0 && db_list(unit, (unsigned)variant, list, NULL, 0) &&
        db_find(list[0], list[1], DB_ROW, code, 0x7FFFFFFF, row)) {
        db_text(row[1], out, TEXT_BYTES + 1);
        if (out[0]) return row[0] >> 31 ? "near" : "exact";
    }
    if (own_text(unit, code, out)) return "near";
    if (db_list(unit, DB_ANY, list, NULL, 0) && db_find(list[0], list[1], DB_ROW, code, 0x7FFFFFFF, row)) {
        db_text(row[1], out, TEXT_BYTES + 1);
        if (out[0]) return "near";
    }
    out[0] = 0;
    return "none";
}

#ifndef FAULTS_HOST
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

#endif

/* ---- reading one unit ----
 * quiet: a unit that does not answer the identification writes nothing (a search). 1 when the unit answered. */
static int read_unit(unsigned unit, int id_ms, int quiet)
{
    static const unsigned char identify[] = { 0x22, 0xF1, 0x50 }, faults[] = { 0x19, 0x02, 0x0C };
    unsigned char a[4096];
    char variant[8] = "-", state[16] = "ok", text[TEXT_BYTES + 1], name[NAME_BYTES + 1], type[24] = "";
    const char *sure;
    int index = -1;
    unsigned codes[MAX_FAULTS], status[MAX_FAULTS], count = 0, more = 0, i;
    int n;
    unit_name(unit, name);
    progress(unit, "identifying");
    n = request(unit, identify, 3, a, sizeof a, id_ms);
    if (n < 0) {
        if (!quiet) put("unit %02X no-reply 0 - - %s\n", unit, name);
        return 0;
    }
    if (n >= 6 && a[0] == 0x62 && a[1] == 0xF1 && a[2] == 0x50) {
        unsigned list[2];
        char *space;
        index = a[3] << 16 | a[4] << 8 | a[5];
        snprintf(variant, sizeof variant, "%06X", (unsigned)index);
        db_list(unit, (unsigned)index, list, type, sizeof type);
        /* one word in the record */
        while ((space = strchr(type, ' '))) *space = '_';
    }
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
    /* a unit that did not answer has no faults to list */
    if (strcmp(state, "ok") && strcmp(state, "incomplete")) count = more = 0;
    put("unit %02X %s %u %s %s %s\n", unit, state, count, variant, type[0] ? type : "-", name);
    for (i = 0; i < count; i++) {
        sure = lookup(unit, index, codes[i], text);
        put("fault %02X %06X %02X %s %s\n", unit, codes[i], status[i], sure, text);
    }
    /* the page lists a "more" only after a full list */
    if (more && count == MAX_FAULTS) put("more %02X %u\n", unit, more);
    return 1;
}

/* ---- the units of this car: <dir>/units, written by a search ---- */
static char units_path[256];

static unsigned load_units(unsigned *list)
{
    char data[512], *p, *end;
    unsigned n = 0;
    int fd = open(units_path, O_RDONLY), k;
    if (fd < 0) return 0;
    k = read(fd, data, sizeof data - 1);
    close(fd);
    data[k > 0 ? k : 0] = 0;
    for (p = data; *p && n < MAX_UNITS; p = end) {
        unsigned long u = strtoul(p, &end, 16);
        if (end == p) break;
        if (u < 0xF0) list[n++] = (unsigned)u;
    }
    return n;
}

static void save_units(const unsigned *list, unsigned n)
{
    char data[512];
    unsigned k = 0, i;
    for (i = 0; i < n && k + 4 < sizeof data; i++) k += (unsigned)snprintf(data + k, sizeof data - k, "%02X\n", list[i]);
    replace_file(units_path, data, k);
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

/* two hex digits 00..EF, else -1 */
static int parse_unit(const char *s)
{
    char *end;
    unsigned long u = strtoul(s, &end, 16);
    return end == s + 2 && !*end && u < 0xF0 ? (int)u : -1;
}

static unsigned long long parse_number(const char *s)
{
    char *end;
    unsigned long long v = strtoull(s, &end, 10);
    return end != s && !*end ? v : 0;
}

static void page_read(int search)
{
    unsigned list[160], n, i, found[MAX_UNITS], found_n = 0;
    const unsigned *ask;
    n = search ? 0 : load_units(list);
    if (!n) { search = 1; ask = text_units; n = text_unit_count; }
    else ask = list;
    /* a read without a list searches, but answers as the read the page asked for */
    put("op %llu %s all\n", op_id, op_kind);
    /* the NBT itself answers on HSFZ and needs no MOST lock */
    for (i = 0; i < n; i++) {
        if (ask[i] != HEAD_UNIT) continue;
        if (read_unit(HEAD_UNIT, REPLY_MS, search)) found[found_n++] = HEAD_UNIT;
    }
    hsfz_close();
    progress(-1, "waiting-lock");
    if (!take_lock(now_ms() + 25000)) {
        if (search) finish("busy");
        for (i = 0; i < n; i++) {
            char name[NAME_BYTES + 1];
            if (ask[i] == HEAD_UNIT) continue;
            unit_name(ask[i], name);
            put("unit %02X busy 0 - - %s\n", ask[i], name);
        }
        finish("done");
    }
    for (i = 0; i < n && found_n < MAX_UNITS; i++) {
        if (ask[i] == HEAD_UNIT) continue;
        if (read_unit(ask[i], search ? SEARCH_ID_MS : REPLY_MS, search)) found[found_n++] = ask[i];
    }
    if (search && found_n) save_units(found, found_n);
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
    if (lock_fd >= 0 || unit == HEAD_UNIT) read_unit(unit, REPLY_MS, 0);
    else {
        char name[NAME_BYTES + 1];
        unit_name(unit, name);
        put("unit %02X busy 0 - - %s\n", unit, name);
    }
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
    put("fault-codes 3\n");
    if (argc < 3) finish("failed usage");
    load_texts(argv[1]);
    open_db(argv[1]);
    snprintf(units_path, sizeof units_path, "%s/units", argv[1]);
    if ((!strcmp(argv[2], "read") || !strcmp(argv[2], "search")) && argc == 4) {
        op_id = parse_number(argv[3]);
        op_kind = argv[2];
        /* the page waits 300 s: a search of every address fits in it */
        alarm(280);
        page_read(!strcmp(argv[2], "search"));
    }
    if (!strcmp(argv[2], "clear") && argc == 6) {
        const int unit = parse_unit(argv[3]);
        op_id = parse_number(argv[5]);
        alarm(45);
        if (unit < 0) finish("failed unit");
        page_clear((unsigned)unit, parse_number(argv[4]));
    }
    finish("failed usage");
    return 1;
}
