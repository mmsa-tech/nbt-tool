/* SPDX-License-Identifier: GPL-3.0-only */
/* nbt_xdrive 1.0 (MMSA TECH) - xDrive mode for an F-series car with a plain BMW NBT (QNX 6.5 x86).
 *
 * Talks to the DSC, LMV and EGS from the NBT itself, over MOST: no ENET cable, no OBD plug.
 * The way (facts only, code written anew): SFGtoha/NBTxDrive (adapted from iDriveDeck) sends UDS requests to the
 * car through the MOST diagnosis tunnel - FBlock 0x06 instance 0xF0, function 0x050, on the device the MOST
 * registry lists for key 0x06F0. The request is the tunnel routine 31 01 0F 0B with the ECU address and the UDS bytes:
 *     63 F0 31 01 0F 0B <ecu> <len hi> <len lo> <uds...>
 * and the answer comes back as   .. .. 71 01 0F 0B <ecu> <len hi> <len lo> <uds answer...>
 * (.. .. 7F 31 <nrc> when the tunnel itself refuses).
 * The DSI connection (DSYSMOSTServer, MOSTSubSystemIntel 4.4) is the one of hud_cam 0.3, car-tested on the F25.
 *
 *   nbt_xdrive check     read only: software ids, mode, speed, engine, selector
 *   nbt_xdrive rwd       front axle off (xDrive OFF)       DSC 0x29  2E DB E1 00
 *   nbt_xdrive awd       front axle on  (xDrive ON, stock) DSC 0x29  2E DB E1 01
 *   -v                   print every tunnel message
 *
 * A switch is written only when all of this holds, read within 3 s before the write:
 *   DSC / LMV / EGS software ids (22 F1 50) form a combination from the verified list below;
 *   speed 0 km/h (DME 01 0D); engine running (DME 01 0C, not 0, not FFFF);
 *   selector in P: EGS 22 DA 27 answers exactly 62 DA 27 00 01 00 00 00 00 (the stationary P record);
 *   mode known: DSC 22 DB E1 and LMV 22 40 02 answer; for "rwd" the car must be in AWD now (DBE1 01, LMV 20).
 * After the write the mode is read back (DBE1 00 + LMV 28/70/E8 = RWD, DBE1 01 + LMV 20 = AWD).
 *
 * Output: lines "XD <KEY> <value>" for programs, "UI_MODE / UI_STATUS / UI_CAR <text>" for the iDrive page.
 * Exit: 0 done, 2 blocked or not supported, 3 switch failed, 4 no MOST / no tunnel, 5 busy, 6 timeout.
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef int s32;
typedef unsigned int size_t;
typedef __builtin_va_list va_list;

int vsnprintf(char *, size_t, const char *, va_list);
int write(int, const void *, size_t);
int open(const char *, int, ...);
int read(int, void *, size_t);
int close(int);
int unlink(const char *);
int getpid(void);
int kill(int, int);
int usleep(u32);
void exit(int);
void _exit(int);
int pthread_create(void *, const void *, void *(*)(void *), void *);
long time(long *);

void DSIInit(void);
int DSIClientInit(void *app, const char *ifname, const char *role, int major, int minor);
int DSIClientRun(void *app);
int DSIClientStop(void *app, int unused);
int DSIClientSendRegister(void *app, const u32 *ids, int n, u32 session);
int DSIClientSetNotification(void *app, u32 attr);
int DSIClientSendRequest(void *app, u32 id, u32 session, void *stream);
u32 DSICreateId(void);
void DSIOpen(void *stream);
void DSIClose(void *stream);
int DSIWrite(void *stream, const void *p, int size, int align);
int DSIRead(void *stream, void *p, int size, int align);
int DSIWriteString2(void *stream, const char **s);

#define APP_ON_CONNECTED    0xCC
#define APP_ON_DISCONNECTED 0xD0
#define APP_ON_RESPONSE     0xD4
#define APP_ON_EXIT_LOOP    0xDC
#define STREAM_ERROR 0x14

#ifdef MOST_HOST
#define O_WR_CREAT_EXCL (1 | 0x40 | 0x80)
#define LOCK_PATH "/tmp/nbt_xdrive.lock"
#else
#define O_WR_CREAT_EXCL (1 | 0x100 | 0x400)          /* QNX: O_WRONLY | O_CREAT | O_EXCL */
#define LOCK_PATH "/fs/ram3/nbt_xdrive.lock"
#endif

#define VERSION "1.0"
#define DSC 0x29
#define LMV 0x19
#define EGS 0x18
#define DME 0x12
#define TUNNEL_KEY 0x06F0
#define TOTAL_SECONDS 25

static void *memcpy_(void *d, const void *s, size_t n) { u8 *a = d; const u8 *b = s; while (n--) *a++ = *b++; return d; }
static void memset_(void *d, int c, size_t n) { u8 *a = d; while (n--) *a++ = (u8)c; }
static int memeq(const u8 *a, const u8 *b, u32 n) { while (n--) if (*a++ != *b++) return 0; return 1; }
static int streq(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }

static int g_verbose;
static void out(const char *fmt, ...)
{
    char buf[512];
    va_list ap;
    int n;
    __builtin_va_start(ap, fmt);
    n = vsnprintf(buf, sizeof buf, fmt, ap);
    __builtin_va_end(ap);
    if (n > (int)sizeof buf - 1) n = sizeof buf - 1;
    if (n > 0) write(1, buf, (size_t)n);
}

static char g_fmt[128];
static const char *fmt(const char *f, ...)
{
    va_list ap;
    __builtin_va_start(ap, f);
    vsnprintf(g_fmt, sizeof g_fmt, f, ap);
    __builtin_va_end(ap);
    return g_fmt;
}

/* ---- one instance at a time (the iDrive page and NBT_Tool may both start us) ---- */
static int g_locked;
static void unlock_file(void) { if (g_locked) { unlink(LOCK_PATH); g_locked = 0; } }
static int lock_file(void)
{
    char b[16];
    int fd, i, n, pid;
    for (i = 0; i < 2; i++) {
        fd = open(LOCK_PATH, O_WR_CREAT_EXCL, 0644);
        if (fd >= 0) {
            n = 0; pid = getpid();
            { char t[12]; int k = 0; do { t[k++] = (char)('0' + pid % 10); pid /= 10; } while (pid && k < 11);
              while (k) b[n++] = t[--k]; }
            write(fd, b, (size_t)n);
            close(fd);
            g_locked = 1;
            return 0;
        }
        /* a lock is there: stale if its process is gone */
        fd = open(LOCK_PATH, 0);
        pid = 0;
        if (fd >= 0) {
            n = read(fd, b, sizeof b - 1);
            close(fd);
            for (n = n > 0 ? n : 0, b[n] = 0, n = 0; b[n] >= '0' && b[n] <= '9'; n++) pid = pid * 10 + (b[n] - '0');
        }
        if (pid > 0 && kill(pid, 0) == 0) return -1;      /* alive: busy */
        unlink(LOCK_PATH);
    }
    return -1;
}

/* ---- the reader lock the iDrive apps share (myNBT pages, Fault memory): never two MOST users at once.
 * fcntl F_SETLK on one file, released by the kernel when this process ends. QNX: F_SETLK 6, F_WRLCK 2,
 * struct flock { s16 type, whence; s32 zero1; s32 start, start_hi, len, len_hi; s32 pid; u32 sysid; } */
#ifdef MOST_HOST
#define READER_LOCK "/tmp/boost-and-torque-reader.lock"
#define O_WR_CREAT (1 | 0x40)
#define SETLK 6
#else
#define READER_LOCK "/fs/ram3/boost-and-torque-reader.lock"
#define O_WR_CREAT (1 | 0x100)
#define SETLK 6
#endif
int fcntl(int fd, int cmd, ...);
static int reader_lock(void)
{
    struct { short type, whence; int zero1, start, start_hi, len, len_hi, pid; unsigned sysid; } fl;
    int fd = open(READER_LOCK, O_WR_CREAT, 0644);
    if (fd < 0) return 0;                       /* no RAM disk file: nobody else can hold it either */
    memset_(&fl, 0, sizeof fl);
    fl.type = 2;
    if (fcntl(fd, SETLK, &fl) == -1) { close(fd); return -1; }
    return 0;                                   /* fd stays open until exit */
}

/* ---- DSI / MOST ---- */
static u32 g_app[1024] __attribute__((aligned(16)));
static volatile int g_conn, g_client_ok, g_down, g_done;
static u32 g_client;
static u16 g_device;
static volatile u16 g_tunnel;
static volatile int g_send_lock;

static void lock(void) { while (__sync_lock_test_and_set(&g_send_lock, 1)) usleep(1000); }
static void unlock(void) { __sync_lock_release(&g_send_lock); }
static int stream_failed(const void *s) { int e; memcpy_(&e, (const char *)s + STREAM_ERROR, 4); return e != 0; }
static void w32(void *s, u32 v) { DSIWrite(s, &v, 4, 4); }
static void w16(void *s, u16 v) { DSIWrite(s, &v, 2, 2); }
static void w8(void *s, u8 v) { DSIWrite(s, &v, 1, 1); }
static u32 le32(const u8 *p) { return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24); }
static u16 le16(const u8 *p) { return (u16)(p[0] | (p[1] << 8)); }

static int finish(void *stream, u32 id, u32 session)
{
    int rc = -1;
    if (stream_failed(stream)) out("XD DEBUG request 0x%02x: stream write failed\n", id);
    else if (DSIClientSendRequest(g_app, id, session, stream) == -1) out("XD DEBUG request 0x%02x: send failed\n", id);
    else rc = 0;
    DSIClose(stream);
    return rc;
}

static void hexline(const char *label, const u8 *p, u32 n)
{
    char h[400]; u32 i, k = 0; const char *d = "0123456789ABCDEF";
    for (i = 0; i < n && k < 390; i++) { h[k++] = d[p[i] >> 4]; h[k++] = d[p[i] & 15]; h[k++] = ' '; }
    h[k] = 0;
    out("XD %s %s\n", label, h);
}

/* the answer the waiting request wants */
static volatile int g_waiting, g_answered, g_pending;
static u8 g_want_ecu;
static u8 g_want[3];
static u32 g_want_n;
static u8 g_answer[256];
static volatile u32 g_answer_n;

static void tunnel_payload(const u8 *p, u32 n)
{
    u32 len;
    if (g_verbose) hexline("RX", p, n);
    if (!g_waiting || g_answered || n < 5) return;
    if (p[2] == 0x7F && p[3] == 0x31 && p[4] != 0x78) {        /* the tunnel refused the routine */
        g_answer_n = 0;
        __sync_synchronize();
        g_answered = 1;
        return;
    }
    if (n < 11 || p[2] != 0x71 || p[3] != 0x01 || p[4] != 0x0F || p[5] != 0x0B || p[6] != g_want_ecu) return;
    len = ((u32)p[7] << 8) | p[8];
    if (len < 1 || len > n - 9 || len > sizeof g_answer) return;
    if (len >= g_want_n && memeq(p + 9, g_want, g_want_n)) {
        /* positive answer */
    } else if (len >= 3 && p[9] == 0x7F && p[10] == g_want[0] - 0x40) {
        if (p[11] == 0x78) { g_pending = 1; return; }           /* response pending: keep waiting */
    } else return;
    memcpy_(g_answer, p + 9, len);
    g_answer_n = len;
    __sync_synchronize();
    g_answered = 1;
}

/* segmented messages from the tunnel: first / middle / last joined by source */
static u8 g_seg[1024];
static u32 g_seg_n;
static int g_seg_on;

static void on_message(const u8 *p, u32 n)
{
    u32 tx, vt, vv, len;
    u16 src;
    u8 fb, inst;
    if (n < 32) return;
    tx = le32(p); vt = le32(p + 4); vv = le32(p + 8);
    src = le16(p + 14); fb = p[16]; inst = p[17];
    len = le32(p + 28);
    if (len > n - 32) return;
    if (fb != 0x06 || inst != 0xF0 || le16(p + 18) != 0x050) return;
    if (g_tunnel && src != g_tunnel) return;
    if (vt == 2 && vv >= 4 && vv <= 9) return;                  /* transmit status of our own message */
    if (vt == 2 && tx == 1 && vv >= 19 && vv <= 21) {
        if (vv == 19) { g_seg_n = 0; g_seg_on = 1; }
        if (!g_seg_on) return;
        if (g_seg_n + len > sizeof g_seg) { g_seg_on = 0; return; }
        memcpy_(g_seg + g_seg_n, p + 32, len);
        g_seg_n += len;
        if (vv == 21) { g_seg_on = 0; tunnel_payload(g_seg, g_seg_n); }
        return;
    }
    tunnel_payload(p + 32, len);
}

static void on_registry(const u8 *p, u32 n)
{
    u32 count, i;
    if (n < 4) return;
    count = le32(p);
    for (i = 0; i < count && 4 + 4 * i + 4 <= n; i++) {
        const u8 *row = p + 4 + 4 * i;
        if (le16(row + 2) == TUNNEL_KEY) {
            if (!g_tunnel) out("XD TUNNEL %04X\n", le16(row));
            g_tunnel = le16(row);
            return;
        }
    }
}

static void most_connected(void *app)
{
    static const u32 ids[12] = { 0x80000000u, 0x80000001u, 0x80000002u, 0x80000003u, 0x80000004u,
        0x80000005u, 0x80000006u, 0x80000007u, 0xC0000000u, 0xC0000001u, 0xC0000002u, 0xC0000004u };   /* as hud_cam 0.3 (car-tested) */
    static const u32 attrs[4] = { 0xC0000002u, 0xC0000004u, 0xC0000001u, 0xC0000000u };
    static const char *name = "MMSA_XDRIVE";
    u32 stream[64] __attribute__((aligned(16)));
    u32 session = DSICreateId();
    int i;
    (void)app;
    g_conn = 1;
    lock();
    if (DSIClientSendRegister(g_app, ids, 12, session) < 0) out("XD DEBUG SendRegister failed\n");
    DSIOpen(stream);
    DSIWriteString2(stream, &name);
    finish(stream, 0x0F, session);
    for (i = 0; i < 4; i++) DSIClientSetNotification(g_app, attrs[i]);
    unlock();
}
static void most_disconnected(void *app) { (void)app; g_down = 1; }
static void most_exit_loop(void *app) { (void)app; }
static u8 g_rx[4096];
static void most_response(void *app, void *stream, const void *event)
{
    u32 type, id, n = 0;
    (void)app;
    memcpy_(&type, (const char *)event + 4, 4);
    memcpy_(&id, (const char *)event + 8, 4);
    if (type == 0x201 || type == 0x204 || type == 0x205) return;
    if (id == 0x80000000u) {
        u32 client; u16 dev;
        DSIRead(stream, &client, 4, 4);
        DSIRead(stream, &dev, 2, 2);
        if (stream_failed(stream)) return;
        g_client = client; g_device = dev;
        __sync_synchronize();
        g_client_ok = client != 0xFFFFFFFFu ? 1 : -1;
        return;
    }
    if (id != 0x80000001u && id != 0xC0000001u) return;
    while (n < sizeof g_rx) {
        DSIRead(stream, g_rx + n, 1, 1);
        if (stream_failed(stream)) break;
        n++;
    }
    if (id == 0xC0000001u) on_registry(g_rx, n);
    else on_message(g_rx, n);
}

static void *dsi_thread(void *arg)
{
    void *fn;
    int rc;
    (void)arg;
    rc = DSIClientInit(g_app, "DSYSMOSTServer", "MOSTSubSystemIntel", 4, 4);
    if (rc != 0) { out("XD DEBUG DSIClientInit failed: %d\n", rc); g_done = 1; return 0; }
    fn = (void *)most_connected;    memcpy_((char *)g_app + APP_ON_CONNECTED, &fn, 4);
    fn = (void *)most_disconnected; memcpy_((char *)g_app + APP_ON_DISCONNECTED, &fn, 4);
    fn = (void *)most_response;     memcpy_((char *)g_app + APP_ON_RESPONSE, &fn, 4);
    fn = (void *)most_exit_loop;    memcpy_((char *)g_app + APP_ON_EXIT_LOOP, &fn, 4);
    DSIClientRun(g_app);
    g_done = 1;
    return 0;
}

/* registerDevCtrls (request 0x01): u32 client, u32 count, u16 keys - messages for 06.F0 then come to us */
static void register_tunnel_key(void)
{
    u32 stream[64] __attribute__((aligned(16)));
    lock();
    DSIOpen(stream);
    w32(stream, g_client);
    w32(stream, 1);
    w16(stream, TUNNEL_KEY);
    w16(stream, 0);
    finish(stream, 0x01, DSICreateId());
    unlock();
}

static int start_most(void)
{
    u32 thread[16];
    int ms;
    memset_(thread, 0, sizeof thread);
    if (pthread_create(thread, 0, dsi_thread, 0) != 0) { out("XD ERROR pthread_create failed\n"); return -1; }
    for (ms = 0; ms < 8000 && !g_client_ok && !g_done && !g_down; ms += 20) usleep(20000);
    if (g_client_ok != 1) { out("XD ERROR MOST not connected\n"); return -1; }
    out("XD MOST connected (client %u, device %04X)\n", g_client, g_device);
    register_tunnel_key();
    for (ms = 0; ms < 8000 && !g_tunnel && !g_down; ms += 50) usleep(50000);
    if (!g_tunnel) { out("XD ERROR no MOST diagnosis tunnel (key 06F0 not in the registry)\n"); return -1; }
    return 0;
}

static void stop_most(void)
{
    int i;
    if (g_conn) DSIClientStop(g_app, 0);
    for (i = 0; i < 60 && g_conn && !g_done; i++) usleep(30000);
}

/* one UDS request through the tunnel; returns the answer length (answer[0] 0x7F = refused), -1 = no answer */
static int uds(u8 ecu, const u8 *q, u32 qn, u8 *ans, u32 cap)
{
    u32 stream[128] __attribute__((aligned(16)));
    u8 b[32];
    u32 k = 0, i;
    int ms, rc;
    if (qn > sizeof b - 9 || g_down) return -1;
    b[k++] = 0x63; b[k++] = 0xF0; b[k++] = 0x31; b[k++] = 0x01; b[k++] = 0x0F; b[k++] = 0x0B;
    b[k++] = ecu; b[k++] = 0; b[k++] = (u8)qn;
    for (i = 0; i < qn; i++) b[k++] = q[i];
    g_want_ecu = ecu;
    g_want[0] = (u8)(q[0] + 0x40);
    g_want[1] = qn > 1 ? q[1] : 0;
    g_want[2] = qn > 2 ? q[2] : 0;
    g_want_n = q[0] == 0x22 ? 3 : q[0] == 0x2E ? 3 : 2;
    g_answered = 0;
    g_pending = 0;
    g_answer_n = 0;
    __sync_synchronize();
    g_waiting = 1;
    if (g_verbose) hexline("TX", b, k);
    lock();
    DSIOpen(stream);
    w32(stream, g_client);
    w32(stream, 0);                 /* transmission type */
    w32(stream, 1);                 /* variant: TXControl */
    w32(stream, 0);
    w16(stream, g_tunnel);
    w16(stream, g_device);
    w8(stream, 0x06);
    w8(stream, 0xF0);
    w16(stream, 0x050);
    w8(stream, 0);
    w32(stream, g_client);
    w32(stream, k);
    DSIWrite(stream, b, (int)k, 1);
    rc = finish(stream, 0x02, DSICreateId());
    unlock();
    if (rc != 0) { g_waiting = 0; return -1; }
    for (ms = 0; ms < (g_pending ? 6000 : 3000) && !g_answered && !g_down; ms += 20) usleep(20000);
    g_waiting = 0;
    __sync_synchronize();
    if (!g_answered) return -1;
    if (g_answer_n > cap) g_answer_n = cap;
    memcpy_(ans, g_answer, g_answer_n);
    return (int)g_answer_n;
}

/* 22 DID -> data after 62 hi lo (n >= 0), or -1 */
static int did(u8 ecu, u16 id, u8 *data, u32 cap)
{
    u8 q[3], a[128];
    int n, i;
    q[0] = 0x22; q[1] = (u8)(id >> 8); q[2] = (u8)id;
    n = uds(ecu, q, 3, a, sizeof a);
    if (n < 3 || a[0] != 0x62 || a[1] != q[1] || a[2] != q[2]) return -1;
    n -= 3;
    if ((u32)n > cap) n = (int)cap;
    for (i = 0; i < n; i++) data[i] = a[3 + i];
    return n;
}
/* the raw answer of 22 DID (for exact comparisons), or -1 */
static int did_raw(u8 ecu, u16 id, u8 *a, u32 cap)
{
    u8 q[3];
    int n;
    q[0] = 0x22; q[1] = (u8)(id >> 8); q[2] = (u8)id;
    n = uds(ecu, q, 3, a, cap);
    if (n < 3 || a[0] != 0x62 || a[1] != q[1] || a[2] != q[2]) return -1;
    return n;
}
/* 01 PID -> data after 41 pid, or -1 */
static int obd(u8 ecu, u8 pid, u8 *data, u32 cap)
{
    u8 q[2], a[64];
    int n, i;
    q[0] = 0x01; q[1] = pid;
    n = uds(ecu, q, 2, a, sizeof a);
    if (n < 2 || a[0] != 0x41 || a[1] != pid) return -1;
    n -= 2;
    if ((u32)n > cap) n = (int)cap;
    for (i = 0; i < n; i++) data[i] = a[2 + i];
    return n;
}

/* software id of 22 F1 50: the last 3 bytes, everything before them zero */
static u32 software_id(u8 ecu)
{
    u8 d[16];
    int n = did(ecu, 0xF150, d, sizeof d), i;
    u32 id;
    if (n < 3 || n > 7) return 0;
    for (i = 0; i < n - 3; i++) if (d[i]) return 0;
    id = ((u32)d[n - 3] << 16) | ((u32)d[n - 2] << 8) | d[n - 1];
    return id == 0xFFFFFF ? 0 : id;
}

/* complete combinations switched or read on cars (NBTxDrive compatibility list, conventional drivetrains only) */
struct combo { u32 dsc, lmv, egs; const char *name; };
static const struct combo VERIFIED[] = {
    { 0x0F1620, 0x0F1480, 0x0F14B0, "X3 F25" },
    { 0x0F1BD0, 0x0F1480, 0x0F14B0, "X5 F15 / 5er F10" },
    { 0x0F1BD0, 0x0F1480, 0x0F14B8, "X5 F15 2016" },
    { 0x0F1860, 0x0F1480, 0x0F14B0, "4er F32 / 3er GT F34" },
};
static const u8 PARK[9] = { 0x62, 0xDA, 0x27, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00 };

struct car {
    u32 dsc, lmv, egs;
    const struct combo *combo;
    int dbe1, q;            /* -1 unknown */
    int speed, rpm;         /* -1 unknown */
    int park;               /* 1 P, 0 not P, -1 unknown */
};

static void identify(struct car *c)
{
    u32 i;
    c->dsc = software_id(DSC);
    c->lmv = software_id(LMV);
    c->egs = software_id(EGS);
    c->combo = 0;
    for (i = 0; i < sizeof VERIFIED / sizeof VERIFIED[0]; i++)
        if (VERIFIED[i].dsc == c->dsc && VERIFIED[i].lmv == c->lmv && VERIFIED[i].egs == c->egs) c->combo = &VERIFIED[i];
    out("XD DSC %06X\nXD LMV %06X\nXD EGS %06X\n", c->dsc, c->lmv, c->egs);
    if (!c->dsc || !c->lmv || !c->egs) out("XD STATUS Identification failed\n");
    else if (c->combo) out("XD STATUS Verified\nXD PROFILE %s\n", c->combo->name);
    else out("XD STATUS Diagnostic only\n");
}

static void read_mode(struct car *c)
{
    u8 d[16];
    int n = did(DSC, 0xDBE1, d, sizeof d);
    c->dbe1 = n == 1 ? d[0] : -1;
    n = did(LMV, 0x4002, d, sizeof d);
    c->q = n >= 3 ? d[2] : -1;
}
static int is_awd(const struct car *c) { return c->dbe1 == 1 && c->q == 0x20; }
static int is_rwd(const struct car *c) { return c->dbe1 == 0 && (c->q == 0x28 || c->q == 0x70 || c->q == 0xE8); }
static const char *mode_name(const struct car *c) { return is_awd(c) ? "AWD" : is_rwd(c) ? "RWD" : "unknown"; }

static void read_state(struct car *c)
{
    u8 d[16], a[32];
    int n;
    n = obd(DME, 0x0D, d, sizeof d);
    c->speed = n == 1 ? d[0] : -1;
    n = obd(DME, 0x0C, d, sizeof d);
    c->rpm = (n == 2 && !(d[0] == 0xFF && d[1] == 0xFF)) ? (((int)d[0] << 8) | d[1]) / 4 : -1;
    n = did_raw(EGS, 0xDA27, a, sizeof a);
    c->park = n < 0 ? -1 : (n == 9 && memeq(a, PARK, 9)) ? 1 : 0;
    if (g_verbose && n > 0) hexline("DA27", a, (u32)n);
}

static void print_mode(const struct car *c)
{
    out("XD MODE %s\nXD DBE1 %s%02X\nXD QUALIFIER %s%02X\n", mode_name(c),
        c->dbe1 < 0 ? "?" : "", c->dbe1 < 0 ? 0 : c->dbe1, c->q < 0 ? "?" : "", c->q < 0 ? 0 : c->q);
}
static void print_state(const struct car *c)
{
    if (c->speed < 0) out("XD SPEED ?\n"); else out("XD SPEED %d\n", c->speed);
    if (c->rpm < 0) out("XD RPM ?\n"); else out("XD RPM %d\n", c->rpm);
    out("XD PARK %s\n", c->park < 0 ? "?" : c->park ? "1" : "0");
}

/* the three lines of the iDrive page */
static void ui(const struct car *c, const char *status)
{
    out("UI_MODE xDrive: %s", is_awd(c) ? "ON (AWD)" : is_rwd(c) ? "OFF (RWD)" : "unknown");
    out("  (DSC ");
    if (c->dbe1 < 0) out("--"); else out("%02X", c->dbe1);
    out(", LMV ");
    if (c->q < 0) out("--"); else out("%02X", c->q);
    out(")\n");
    out("UI_STATUS %s\n", status);
    out("UI_CAR ");
    if (c->speed < 0) out("Speed ? | "); else out("Speed %d km/h | ", c->speed);
    out("%s | ", c->park == 1 ? "P" : c->park == 0 ? "not P" : "P ?");
    if (c->rpm < 0) out("Engine ? | "); else if (c->rpm == 0) out("Engine off | "); else out("Engine %d rpm | ", c->rpm);
    out("%s\n", c->combo ? c->combo->name : "car not verified");
}

static long g_started;
static long now(void) { return time(0); }

static const char *blocked_reason(const struct car *c, int to_rwd)
{
    if (!c->dsc || !c->lmv || !c->egs) return "a control unit did not answer";
    if (!c->combo) return "this car is not on the verified list";
    if (c->speed < 0) return "speed unknown";
    if (c->speed != 0) return "car is moving";
    if (c->park < 0) return "selector unknown";
    if (!c->park) return "select P";
    if (c->rpm < 0) return "engine state unknown";
    if (c->rpm == 0) return "start the engine";
    if (c->dbe1 < 0 || c->q < 0) return "mode unknown";
    if (to_rwd && !is_awd(c)) return "car is not in AWD now";
    return 0;
}

static int check(void)
{
    struct car c;
    identify(&c);
    read_mode(&c);
    read_state(&c);
    print_mode(&c);
    print_state(&c);
    ui(&c, !c.dsc || !c.lmv || !c.egs ? "Control unit did not answer" :
           c.combo ? "Ready" : "Read only: car not verified");
    return 0;
}

static int switch_mode(int to_rwd)
{
    struct car c;
    const char *why;
    u8 w[4], a[16];
    int n, i, ok = 0;
    long t0;
    identify(&c);
    t0 = now();
    read_mode(&c);
    read_state(&c);
    print_mode(&c);
    print_state(&c);
    why = blocked_reason(&c, 0);
    if (!why && now() - t0 > 3) why = "readings too slow, try again";
    if (!why && (to_rwd ? is_rwd(&c) : is_awd(&c))) {
        out("XD ACTION already\n");
        ui(&c, to_rwd ? "Already RWD" : "Already AWD");
        return 0;
    }
    if (!why) why = blocked_reason(&c, to_rwd);
    if (why) {
        out("XD ACTION blocked %s\n", why);
        ui(&c, fmt("Blocked: %s", why));
        return 2;
    }
    w[0] = 0x2E; w[1] = 0xDB; w[2] = 0xE1; w[3] = to_rwd ? 0x00 : 0x01;
    n = uds(DSC, w, 4, a, sizeof a);
    if (n > 0) hexline(to_rwd ? "WRITE 2EDBE100 ->" : "WRITE 2EDBE101 ->", a, (u32)n);
    else out("XD WRITE no answer\n");
    for (i = 0; i < 4; i++) {
        usleep(i ? 300000 : 200000);
        read_mode(&c);
        if (to_rwd ? is_rwd(&c) : is_awd(&c)) { ok = 1; break; }
    }
    print_mode(&c);
    if (n >= 3 && a[0] == 0x6E && a[1] == 0xDB && a[2] == 0xE1) {
        out("XD ACTION %s\n", ok ? "accepted" : "unconfirmed");
        ui(&c, ok ? (to_rwd ? "xDrive OFF: RWD engaged" : "xDrive ON: AWD restored") : "Written, read-back differs");
        return ok ? 0 : 3;
    }
    if (n >= 3 && a[0] == 0x7F) {
        out("XD ACTION refused NRC %02X\n", a[2]);
        ui(&c, fmt("DSC refused: NRC %02X", a[2]));
        return 3;
    }
    out("XD ACTION no-ack\n");
    ui(&c, ok ? "No answer from DSC, but mode changed" : "No answer from DSC");
    return ok ? 0 : 3;
}

static void *watchdog(void *arg)
{
    int i;
    (void)arg;
    for (i = 0; i < TOTAL_SECONDS * 10; i++) usleep(100000);
    out("XD ERROR timeout after %d s\nUI_STATUS Timeout, try again\n", TOTAL_SECONDS);
    unlock_file();
    _exit(6);
    return 0;
}

int main(int argc, char **argv)
{
    const char *cmd = 0;
    u32 thread[16];
    int i, rc;
    for (i = 1; i < argc; i++) {
        if (streq(argv[i], "-v")) g_verbose = 1;
        else if (!cmd) cmd = argv[i];
    }
    out("XD VERSION %s\n", VERSION);
    if (!cmd || !(streq(cmd, "check") || streq(cmd, "rwd") || streq(cmd, "awd"))) {
        out("usage: nbt_xdrive check | rwd | awd   [-v]\n");
        exit(2);
    }
    if (lock_file() != 0) {
        out("XD ERROR busy\nUI_STATUS Busy, another check is running\n");
        exit(5);
    }
    if (reader_lock() != 0) {
        out("XD ERROR busy\nUI_STATUS Busy, an iDrive app is reading the car\n");
        unlock_file();
        exit(5);
    }
    memset_(thread, 0, sizeof thread);
    pthread_create(thread, 0, watchdog, 0);
    g_started = now();
    memset_(g_app, 0, sizeof g_app);
    DSIInit();
    if (start_most() != 0) {
        out("UI_STATUS No connection to the car (MOST)\n");
        stop_most();
        unlock_file();
        exit(4);
    }
    if (streq(cmd, "check")) rc = check();
    else rc = switch_mode(streq(cmd, "rwd"));
    out("XD EXIT %d\n", rc);
    stop_most();
    unlock_file();
    exit(rc);
    return rc;
}

#ifndef MOST_HOST
int _init_libc(int, char **, char **, void *, void *);
__asm__(
    ".globl _start\n"
    "_start:\n"
    "  movl %edx, %ebx\n"
    "  movl (%esp), %esi\n"
    "  leal 4(%esp), %ecx\n"
    "  leal (%ecx,%esi,4), %eax\n"
    "  leal 4(%eax), %edi\n"
    "  leal 8(%eax), %edx\n"
    "  cmpl $0, 4(%eax)\n"
    "  je 2f\n"
    "1: movl (%edx), %eax\n"
    "  addl $4, %edx\n"
    "  testl %eax, %eax\n"
    "  jne 1b\n"
    "2: pushl %ebx\n"
    "  pushl %edx\n"
    "  pushl %edi\n"
    "  pushl %ecx\n"
    "  pushl %esi\n"
    "  call _init_libc\n"
    "  pushl 8(%esp)\n"
    "  pushl 8(%esp)\n"
    "  pushl 8(%esp)\n"
    "  call main\n"
    "  pushl %eax\n"
    "  call exit\n"
    "  hlt\n");
#endif
