/* SPDX-License-Identifier: GPL-3.0-only */
/* Host test double for nbt_xdrive: libsys_dsi_base.so.2 with a DSYSMOSTServer that has a diagnosis tunnel (06.F0)
 * and a simulated car behind it. Streams honour alignment like the real library. The car comes from env variables:
 *   FAKE_DSC/FAKE_LMV/FAKE_EGS  software ids (hex, default the F25: 0F1620 0F1480 0F14B0)
 *   FAKE_MODE AWD|RWD|ODD   FAKE_RPM 750   FAKE_SPEED 0   FAKE_PARK 1|0
 *   FAKE_SILENT <ecu hex>   that ECU never answers         FAKE_NOTUNNEL 1   registry without 06F0
 *   FAKE_SEG 1   answers in 3 segments                     FAKE_PENDING 1    7F xx 78 before every answer
 *   FAKE_STUCK 1 the DSC acks the write but keeps its mode FAKE_NRC <hex>    the DSC refuses the write
 *   FAKE_NOISE 1 an unrelated 06.F0 message from another device before every answer
 *   FAKE_REFUSE 1 the tunnel answers 7F 31 22 (routine refused)
 *   FAKE_LOG <file>  one line per UDS request ("ecu: hex")
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <pthread.h>
typedef struct { uint8_t *buf; uint32_t wpos, rpos, size, pad; int error; } stream_t;
typedef void (*cb_app)(void *);
typedef void (*cb_resp)(void *, void *, const void *);
static void *g_most;
static volatile int g_stop;
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
struct item { uint32_t id; uint8_t data[512]; uint32_t len; };
static struct item q[256];
static int qh, qt;
static FILE *g_log;
static int dbe1 = 1, qual = 0x20;
static unsigned envhex(const char *n, unsigned d) { const char *v = getenv(n); return v ? (unsigned)strtoul(v, 0, 16) : d; }
static int envint(const char *n, int d) { const char *v = getenv(n); return v ? atoi(v) : d; }

static void push(uint32_t id, const uint8_t *p, uint32_t n)
{
    pthread_mutex_lock(&mu);
    q[qt].id = id; q[qt].len = n; memcpy(q[qt].data, p, n); qt = (qt + 1) % 256;
    pthread_mutex_unlock(&mu);
}
void DSIInit(void) {}
int DSIClientInit(void *app, const char *ifname, const char *role, int major, int minor)
{
    if (g_log) fprintf(g_log, "init %s %s %d.%d\n", ifname, role, major, minor);
    g_most = app;
    return 0;
}
int DSIClientStop(void *app, int u) { (void)app; (void)u; g_stop = 1; return 0; }
int DSIClientSendRegister(void *a, const uint32_t *i, int n, uint32_t s) { (void)a; (void)i; (void)n; (void)s; return 0; }
int DSIClientSetNotification(void *a, uint32_t x)
{
    (void)a;
    if (x == 0xC0000001u) {
        uint8_t b[20]; uint32_t n = 3; uint16_t rows[6] = { 0x0101, 0x8200, 0x0160, getenv("FAKE_NOTUNNEL") ? 0x0700 : 0x06F0,
                                                            0x0184, 0x2200 };
        memcpy(b, &n, 4); memcpy(b + 4, rows, 12);
        push(0xC0000001u, b, 16);
    }
    return 0;
}
uint32_t DSICreateId(void) { static uint32_t n = 100; return __sync_add_and_fetch(&n, 1); }
void DSIOpen(void *s) { memset(s, 0, 64); ((stream_t *)s)->buf = calloc(1, 4096); ((stream_t *)s)->size = 4096; }
void DSIClose(void *s) { free(((stream_t *)s)->buf); ((stream_t *)s)->buf = 0; }
int DSIWrite(void *sv, const void *p, int size, int align)
{
    stream_t *s = sv;
    if (align > 1) while (s->wpos % align) s->buf[s->wpos++] = 0;
    if (s->wpos + size > s->size) { s->error = 1; return -1; }
    memcpy(s->buf + s->wpos, p, size); s->wpos += size; return size;
}
int DSIRead(void *sv, void *p, int size, int align)
{
    stream_t *s = sv;
    if (align > 1) while (s->rpos % align) s->rpos++;
    if (s->rpos + size > s->wpos) { s->error = 1; return -1; }
    memcpy(p, s->buf + s->rpos, size); s->rpos += size; return size;
}
int DSIWriteString2(void *s, const char **str) { return DSIWrite(s, *str, (int)strlen(*str) + 1, 1); }

/* one MOST message from src to us */
static void message(uint16_t src, uint32_t tx, uint32_t vv, const uint8_t *p, uint32_t n)
{
    uint8_t b[512]; memset(b, 0, 32);
    uint32_t vt = 2; uint16_t dst = 0x2064, fkt = 0x050;
    memcpy(b, &tx, 4); memcpy(b + 4, &vt, 4); memcpy(b + 8, &vv, 4); memcpy(b + 12, &dst, 2); memcpy(b + 14, &src, 2);
    b[16] = 0x06; b[17] = 0xF0; memcpy(b + 18, &fkt, 2); b[20] = 0x0C; memcpy(b + 28, &n, 4); memcpy(b + 32, p, n);
    push(0x80000001u, b, 32 + n);
}
static void answer(uint8_t ecu, const uint8_t *a, uint32_t n)
{
    uint8_t b[300]; uint32_t k = 0;
    b[k++] = 0xF0; b[k++] = 0x63; b[k++] = 0x71; b[k++] = 0x01; b[k++] = 0x0F; b[k++] = 0x0B;
    b[k++] = ecu; b[k++] = (uint8_t)(n >> 8); b[k++] = (uint8_t)n;
    memcpy(b + k, a, n); k += n;
    if (getenv("FAKE_NOISE")) message(0x0184, 0, 0, b, k);                 /* same function, another device */
    if (getenv("FAKE_SEG") && k > 6) {
        uint32_t a1 = k / 3, a2 = 2 * k / 3;
        message(0x0160, 1, 19, b, a1); message(0x0160, 1, 20, b + a1, a2 - a1); message(0x0160, 1, 21, b + a2, k - a2);
    } else message(0x0160, 0, 0, b, k);
}
static void car(uint8_t ecu, const uint8_t *r, uint32_t n)
{
    uint8_t a[32]; uint32_t k = 0;
    if (g_log) { fprintf(g_log, "%02X:", ecu); for (uint32_t i = 0; i < n; i++) fprintf(g_log, " %02X", r[i]); fprintf(g_log, "\n"); }
    if (getenv("FAKE_REFUSE")) { uint8_t b[5] = { 0xF0, 0x63, 0x7F, 0x31, 0x22 }; message(0x0160, 0, 0, b, 5); return; }
    if (getenv("FAKE_SILENT") && envhex("FAKE_SILENT", 0) == ecu) return;
    if (getenv("FAKE_PENDING")) { uint8_t p[3] = { 0x7F, r[0], 0x78 }; answer(ecu, p, 3); }
    if (r[0] == 0x22 && n == 3) {
        unsigned id = (r[1] << 8) | r[2];
        a[k++] = 0x62; a[k++] = r[1]; a[k++] = r[2];
        if (id == 0xF150) {
            unsigned v = ecu == 0x29 ? envhex("FAKE_DSC", 0x0F1620) : ecu == 0x19 ? envhex("FAKE_LMV", 0x0F1480) :
                         ecu == 0x18 ? envhex("FAKE_EGS", 0x0F14B0) : 0x0F0001;
            a[k++] = 0; a[k++] = (uint8_t)(v >> 16); a[k++] = (uint8_t)(v >> 8); a[k++] = (uint8_t)v;
        } else if (id == 0xDBE1 && ecu == 0x29) a[k++] = (uint8_t)dbe1;
        else if (id == 0x4002 && ecu == 0x19) { a[k++] = 0x12; a[k++] = 0x34; a[k++] = (uint8_t)qual; a[k++] = 0; }
        else if (id == 0xDA27 && ecu == 0x18) {
            uint8_t p[6] = { 0, 1, 0, 0, 0, 0 }, d[6] = { 0, 4, 0, 0, 0, 0 };
            memcpy(a + k, envint("FAKE_PARK", 1) ? p : d, 6); k += 6;
        } else { a[0] = 0x7F; a[1] = 0x22; a[2] = 0x31; k = 3; }
    } else if (r[0] == 0x01 && n == 2 && ecu == 0x12) {
        a[k++] = 0x41; a[k++] = r[1];
        if (r[1] == 0x0D) a[k++] = (uint8_t)envint("FAKE_SPEED", 0);
        else { unsigned v = (unsigned)envint("FAKE_RPM", 750) * 4; a[k++] = (uint8_t)(v >> 8); a[k++] = (uint8_t)v; }
    } else if (r[0] == 0x2E && n == 4 && ecu == 0x29 && r[1] == 0xDB && r[2] == 0xE1) {
        if (getenv("FAKE_NRC")) { a[k++] = 0x7F; a[k++] = 0x2E; a[k++] = (uint8_t)envhex("FAKE_NRC", 0x22); }
        else {
            a[k++] = 0x6E; a[k++] = 0xDB; a[k++] = 0xE1;
            if (!getenv("FAKE_STUCK")) { dbe1 = r[3]; qual = r[3] ? 0x20 : 0x28; }
        }
    } else { a[k++] = 0x7F; a[k++] = r[0]; a[k++] = 0x11; }
    answer(ecu, a, k);
}
int DSIClientSendRequest(void *app, uint32_t id, uint32_t session, void *sv)
{
    stream_t *s = sv; const uint8_t *d = s->buf; (void)session;
    if (app != g_most) return 1;
    if (id == 0x01 && g_log) fprintf(g_log, "devctrl %02X%02X\n", d[9], d[8]);
    if (id != 0x02) return 1;
    uint16_t dst; uint32_t n;
    memcpy(&dst, d + 16, 2); memcpy(&n, d + 32, 4);
    if (d[20] != 0x06 || d[21] != 0xF0 || d[22] != 0x50 || d[23] != 0 || dst != 0x0160 || 36 + n > s->wpos) {
        if (g_log) fprintf(g_log, "BAD MESSAGE\n");
        return 1;
    }
    const uint8_t *p = d + 36;
    if (n < 9 || p[0] != 0x63 || p[1] != 0xF0 || p[2] != 0x31 || p[3] != 1 || p[4] != 0x0F || p[5] != 0x0B ||
        (uint32_t)((p[7] << 8) | p[8]) != n - 9) {
        if (g_log) fprintf(g_log, "BAD TUNNEL\n");
        return 1;
    }
    car(p[6], p + 9, n - 9);
    return 1;
}
static void deliver(void *app, uint32_t id, const void *payload, uint32_t len)
{
    uint32_t s[16]; uint32_t ev[4] = { 0, 0x202, id, 0 };
    DSIOpen(s); memcpy(((stream_t *)s)->buf, payload, len); ((stream_t *)s)->wpos = len;
    cb_resp f; memcpy(&f, (char *)app + 0xD4, 4); f(app, s, ev); DSIClose(s);
}
int DSIClientRun(void *app)
{
    cb_app con; memcpy(&con, (char *)app + 0xCC, 4); con(app);
    uint8_t b[8]; uint32_t c = 101; uint16_t dev = 0x2064; memcpy(b, &c, 4); memcpy(b + 4, &dev, 2);
    deliver(app, 0x80000000u, b, 6);
    while (!g_stop) {
        pthread_mutex_lock(&mu);
        int have = qh != qt; struct item it; if (have) { it = q[qh]; qh = (qh + 1) % 256; }
        pthread_mutex_unlock(&mu);
        if (have) deliver(app, it.id, it.data, it.len); else usleep(2000);
    }
    return 0;
}
__attribute__((constructor)) static void init(void)
{
    const char *path = getenv("FAKE_LOG");
    g_log = path ? fopen(path, "w") : 0;
    if (g_log) setvbuf(g_log, NULL, _IONBF, 0);
    if (getenv("FAKE_MODE") && !strcmp(getenv("FAKE_MODE"), "RWD")) { dbe1 = 0; qual = 0x28; }
    if (getenv("FAKE_MODE") && !strcmp(getenv("FAKE_MODE"), "ODD")) { dbe1 = 1; qual = 0x60; }
}
