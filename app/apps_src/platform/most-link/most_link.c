/* SPDX-License-Identifier: GPL-3.0-only */
/* MOST client: the DSI connection, registration and tunnel exchange of nbt_xdrive, as a library */
#include "platform/most-link/most-link.h"
#include <pthread.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

/* libsys_dsi_base.so.2 (/opt/sys/lib), as nbt_xdrive declares it */
void DSIInit(void);
int DSIClientInit(void *app, const char *ifname, const char *role, int major, int minor);
int DSIClientRun(void *app);
int DSIClientStop(void *app, int unused);
int DSIClientSendRegister(void *app, const unsigned *ids, int n, unsigned session);
int DSIClientSetNotification(void *app, unsigned attr);
int DSIClientSendRequest(void *app, unsigned id, unsigned session, void *stream);
unsigned DSICreateId(void);
void DSIOpen(void *stream);
void DSIClose(void *stream);
int DSIWrite(void *stream, const void *p, int size, int align);
int DSIRead(void *stream, void *p, int size, int align);
int DSIWriteString2(void *stream, const char **s);

enum { ON_CONNECTED = 0xCC, ON_DISCONNECTED = 0xD0, ON_RESPONSE = 0xD4, ON_EXIT_LOOP = 0xDC, STREAM_ERROR = 0x14 };
enum { MAX_KEYS = 32, RX_BYTES = 4096, SEGMENT_BYTES = 2048 };

static unsigned app[1024] __attribute__((aligned(16)));
static volatile int connected, client_state, down, done;
static unsigned client;
static unsigned short device;
static const char *client_name = "MMSA_DIAG";
static most_rx_fn user_rx;
static void *user_arg;
static pthread_mutex_t send_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t table_lock = PTHREAD_MUTEX_INITIALIZER;
static unsigned short reg_key[MAX_KEYS], reg_dev[MAX_KEYS];
static int reg_count;
static volatile unsigned reg_changes;

static unsigned le32(const unsigned char *p) { return p[0] | p[1] << 8 | p[2] << 16 | (unsigned)p[3] << 24; }
static unsigned le16(const unsigned char *p) { return p[0] | p[1] << 8; }
static int stream_failed(const void *s) { int e; memcpy(&e, (const char *)s + STREAM_ERROR, 4); return e != 0; }
static void w32(void *s, unsigned v) { DSIWrite(s, &v, 4, 4); }
static void w16(void *s, unsigned short v) { DSIWrite(s, &v, 2, 2); }
static void w8(void *s, unsigned char v) { DSIWrite(s, &v, 1, 1); }

static void sleep_ms(int ms) { usleep((useconds_t)ms * 1000); }

static int finish(void *stream, unsigned id, unsigned session)
{
    int rc = stream_failed(stream) || DSIClientSendRequest(app, id, session, stream) == -1 ? -1 : 0;
    DSIClose(stream);
    return rc;
}

/* ---- the tunnel exchange most_uds waits for ---- */
static volatile int uds_waiting, uds_answered, uds_pending, uds_refused;
static unsigned uds_ecu, uds_want_n, uds_answer_n;
static unsigned char uds_want[3], uds_answer[RX_BYTES];

static void tunnel_payload(const unsigned char *p, unsigned n)
{
    unsigned len;
    if (!uds_waiting || uds_answered || n < 5) return;
    if (p[2] == 0x7F && p[3] == 0x31 && p[4] != 0x78) {
        uds_refused = 1;
        __sync_synchronize();
        uds_answered = 1;
        return;
    }
    if (n < 11 || p[2] != 0x71 || p[3] != 0x01 || p[4] != 0x0F || p[5] != 0x0B || p[6] != uds_ecu) return;
    len = (unsigned)p[7] << 8 | p[8];
    if (len < 1 || len > n - 9 || len > sizeof uds_answer) return;
    if (len >= uds_want_n && !memcmp(p + 9, uds_want, uds_want_n)) {
    } else if (len >= 3 && p[9] == 0x7F && p[10] == uds_want[0] - 0x40) {
        if (p[11] == 0x78) { if (!uds_pending) uds_pending = 1; return; }
    } else return;
    memcpy(uds_answer, p + 9, len);
    uds_answer_n = len;
    __sync_synchronize();
    uds_answered = 1;
}

static unsigned char segment[SEGMENT_BYTES];
static unsigned segment_n;
static int segment_on;

static void deliver(const struct most_msg *m)
{
    if (m->fblock == MOST_TUNNEL_BLOCK && m->inst == MOST_TUNNEL_INST && m->fkt == MOST_TUNNEL_FKT)
        tunnel_payload(m->data, m->len);
    if (user_rx) user_rx(m, user_arg);
}

static void on_message(const unsigned char *p, unsigned n)
{
    struct most_msg m;
    if (n < 32) return;
    m.tx = le32(p); m.var_tag = le32(p + 4); m.var_val = le32(p + 8);
    m.dst = le16(p + 12); m.src = le16(p + 14); m.fblock = p[16]; m.inst = p[17]; m.fkt = le16(p + 18);
    m.op = p[20]; m.len = le32(p + 28); m.data = p + 32;
    if (m.len > n - 32) return;
    if (m.var_tag == 2 && m.var_val >= 4 && m.var_val <= 9) return;      /* transmit status of our own message */
    if (m.var_tag == 2 && m.tx == 1 && m.var_val >= 19 && m.var_val <= 21) {
        if (m.var_val == 19) { segment_n = 0; segment_on = 1; }
        if (!segment_on) return;
        if (segment_n + m.len > sizeof segment) { segment_on = 0; return; }
        memcpy(segment + segment_n, m.data, m.len);
        segment_n += m.len;
        if (m.var_val != 21) return;
        segment_on = 0;
        m.data = segment;
        m.len = segment_n;
    }
    deliver(&m);
}

static void on_registry(const unsigned char *p, unsigned n)
{
    unsigned count, i;
    int k;
    if (n < 4) return;
    count = le32(p);
    pthread_mutex_lock(&table_lock);
    for (i = 0; i < count && 8 + 4 * i <= n; i++) {
        const unsigned short dev = (unsigned short)le16(p + 4 + 4 * i), key = (unsigned short)le16(p + 6 + 4 * i);
        for (k = 0; k < reg_count && reg_key[k] != key; k++) {}
        if (k == reg_count) {
            if (reg_count == MAX_KEYS) continue;
            reg_key[reg_count++] = key;
            reg_dev[k] = 0;
        }
        if (reg_dev[k] != dev) {
            if (reg_dev[k]) reg_changes++;
            reg_dev[k] = dev;
        }
    }
    pthread_mutex_unlock(&table_lock);
}

static void most_connected(void *unused)
{
    /* the request and notification ids of hud_cam 0.3 (car-tested) */
    static const unsigned ids[12] = { 0x80000000u, 0x80000001u, 0x80000002u, 0x80000003u, 0x80000004u,
        0x80000005u, 0x80000006u, 0x80000007u, 0xC0000000u, 0xC0000001u, 0xC0000002u, 0xC0000004u };
    static const unsigned attrs[4] = { 0xC0000002u, 0xC0000004u, 0xC0000001u, 0xC0000000u };
    unsigned stream[64] __attribute__((aligned(16)));
    unsigned session = DSICreateId();
    int i;
    (void)unused;
    connected = 1;
    pthread_mutex_lock(&send_lock);
    DSIClientSendRegister(app, ids, 12, session);
    DSIOpen(stream);
    DSIWriteString2(stream, &client_name);
    finish(stream, 0x0F, session);
    for (i = 0; i < 4; i++) DSIClientSetNotification(app, attrs[i]);
    pthread_mutex_unlock(&send_lock);
}

static void most_disconnected(void *unused) { (void)unused; down = 1; }
static void most_exit_loop(void *unused) { (void)unused; }

static unsigned char rx[RX_BYTES];
static void most_response(void *unused, void *stream, const void *event)
{
    unsigned type, id, n = 0;
    (void)unused;
    memcpy(&type, (const char *)event + 4, 4);
    memcpy(&id, (const char *)event + 8, 4);
    if (type == 0x201 || type == 0x204 || type == 0x205) return;
    if (id == 0x80000000u) {
        unsigned c;
        unsigned short d;
        DSIRead(stream, &c, 4, 4);
        DSIRead(stream, &d, 2, 2);
        if (stream_failed(stream)) return;
        client = c;
        device = d;
        __sync_synchronize();
        client_state = c != 0xFFFFFFFFu ? 1 : -1;
        return;
    }
    if (id != 0x80000001u && id != 0xC0000001u) return;
    while (n < sizeof rx) {
        DSIRead(stream, rx + n, 1, 1);
        if (stream_failed(stream)) break;
        n++;
    }
    if (id == 0xC0000001u) on_registry(rx, n);
    else on_message(rx, n);
}

static void *dsi_thread(void *unused)
{
    void *fn;
    (void)unused;
    if (DSIClientInit(app, "DSYSMOSTServer", "MOSTSubSystemIntel", 4, 4) != 0) { done = 1; return 0; }
    fn = (void *)most_connected;    memcpy((char *)app + ON_CONNECTED, &fn, 4);
    fn = (void *)most_disconnected; memcpy((char *)app + ON_DISCONNECTED, &fn, 4);
    fn = (void *)most_response;     memcpy((char *)app + ON_RESPONSE, &fn, 4);
    fn = (void *)most_exit_loop;    memcpy((char *)app + ON_EXIT_LOOP, &fn, 4);
    DSIClientRun(app);
    done = 1;
    return 0;
}

/* registerDevCtrls (request 0x01): client, count, keys; messages for those blocks then come to us */
static int register_keys(const unsigned short *keys, int count)
{
    unsigned stream[64] __attribute__((aligned(16)));
    int i, rc;
    pthread_mutex_lock(&send_lock);
    DSIOpen(stream);
    w32(stream, client);
    w32(stream, (unsigned)count);
    for (i = 0; i < count; i++) w16(stream, keys[i]);
    if (count & 1) w16(stream, 0);
    rc = finish(stream, 0x01, DSICreateId());
    pthread_mutex_unlock(&send_lock);
    return rc;
}

int most_link_open(const char *name, const unsigned short *keys, int key_count, most_rx_fn fn, void *user,
                   int timeout_ms)
{
    pthread_t thread;
    int ms;
    if (name) client_name = name;
    user_rx = fn;
    user_arg = user;
    if (pthread_create(&thread, 0, dsi_thread, 0) != 0) return -1;
    for (ms = 0; ms < timeout_ms && !client_state && !done && !down; ms += 20) sleep_ms(20);
    if (client_state != 1) return -1;
    return key_count > 0 ? register_keys(keys, key_count) : 0;
}

int most_link_up(void) { return client_state == 1 && !down && !done; }
unsigned most_link_device(void) { return device; }
unsigned most_link_registry_changes(void) { return reg_changes; }

unsigned most_link_lookup(unsigned key)
{
    unsigned found = 0;
    int k;
    pthread_mutex_lock(&table_lock);
    for (k = 0; k < reg_count; k++) if (reg_key[k] == key) found = reg_dev[k];
    pthread_mutex_unlock(&table_lock);
    return found == 0xFFFF ? 0 : found;
}

int most_link_send(unsigned dst, unsigned fblock, unsigned inst, unsigned fkt, unsigned op,
                   const unsigned char *data, unsigned len)
{
    unsigned stream[256] __attribute__((aligned(16)));
    int rc;
    if (!most_link_up() || len > 512) return -1;
    pthread_mutex_lock(&send_lock);
    DSIOpen(stream);
    w32(stream, client);
    w32(stream, 0);                 /* transmission type */
    w32(stream, 1);                 /* variant: TXControl */
    w32(stream, 0);
    w16(stream, (unsigned short)dst);
    w16(stream, device);
    w8(stream, (unsigned char)fblock);
    w8(stream, (unsigned char)inst);
    w16(stream, (unsigned short)fkt);
    w8(stream, (unsigned char)op);
    w32(stream, client);
    w32(stream, len);
    DSIWrite(stream, data, (int)len, 1);
    rc = finish(stream, 0x02, DSICreateId());
    pthread_mutex_unlock(&send_lock);
    return rc;
}

void most_link_close(void)
{
    int i;
    if (connected) DSIClientStop(app, 0);
    for (i = 0; i < 60 && connected && !done; i++) sleep_ms(30);
}

int most_uds(unsigned ecu, const unsigned char *req, unsigned req_len, unsigned char *answer, unsigned cap,
             int timeout_ms)
{
    unsigned char b[64];
    unsigned k = 0, i, tunnel = most_link_lookup(MOST_TUNNEL_KEY);
    int ms, limit;
    if (!tunnel || req_len < 1 || req_len > sizeof b - 9 || !most_link_up()) return -1;
    b[k++] = 0x63; b[k++] = 0xF0; b[k++] = 0x31; b[k++] = 0x01; b[k++] = 0x0F; b[k++] = 0x0B;
    b[k++] = (unsigned char)ecu; b[k++] = 0; b[k++] = (unsigned char)req_len;
    for (i = 0; i < req_len; i++) b[k++] = req[i];
    uds_ecu = ecu;
    uds_want[0] = (unsigned char)(req[0] + 0x40);
    uds_want[1] = req_len > 1 ? req[1] : 0;
    uds_want[2] = req_len > 2 ? req[2] : 0;
    /* the positive answer echoes the service and, for these services, the identifier or sub-function */
    if ((req[0] == 0x22 || req[0] == 0x2E) && req_len >= 3) uds_want_n = 3;
    else if ((req[0] == 0x19 || req[0] == 0x01 || req[0] == 0x31) && req_len >= 2) uds_want_n = 2;
    else uds_want_n = 1;
    uds_answered = uds_pending = uds_refused = 0;
    uds_answer_n = 0;
    __sync_synchronize();
    uds_waiting = 1;
    if (most_link_send(tunnel, MOST_TUNNEL_BLOCK, MOST_TUNNEL_INST, MOST_TUNNEL_FKT, 0, b, k) != 0) {
        uds_waiting = 0;
        return -1;
    }
    /* the first "response pending" grants 5 s more, once */
    for (ms = 0, limit = timeout_ms; ms < limit && !uds_answered && most_link_up(); ms += 20) {
        if (uds_pending == 1) { uds_pending = 2; limit = ms + 5000; }
        sleep_ms(20);
    }
    uds_waiting = 0;
    __sync_synchronize();
    if (!uds_answered) return -1;
    if (uds_refused) return -2;
    if (uds_answer_n > cap) uds_answer_n = cap;
    memcpy(answer, uds_answer, uds_answer_n);
    return (int)uds_answer_n;
}
