/* SPDX-License-Identifier: GPL-3.0-only */
/* NbtXdMode 1.0 (MMSA TECH) - iDrive plugin "xDrive mode" on a plain BMW NBT (F-series xDrive car).
 * A row "xDrive mode" in Settings opens a page: mode line, status line, car line and the buttons
 * "xDrive OFF (RWD)", "xDrive ON (AWD)", "Refresh".
 * The plugin itself talks to no control unit: every operation runs the helper nbt_xdrive (same folder) on a
 * background thread, which reaches the DSC / LMV / EGS through the NBT's MOST diagnosis tunnel - no ENET cable,
 * no OBD plug - and enforces every safety check itself (verified car, 0 km/h, P, engine running, read-back).
 * The helper prints "UI_MODE / UI_STATUS / UI_CAR <text>"; the plugin shows those three lines.
 *
 * Build with -DNBT_XD_EMULATOR for the emulator (log to /dev/ser1); the car build logs to /fs/ram3/nbt-xdmode.log.
 * ABI: bmw::PluginApp from the car's libAppFramework.A.so, as used by valinet/nbt-aacp (personal use).
 * v1.0 replaces NbtDrift v3.2 (HSFZ over the ZGW's Ethernet, which needed the OBD activation plug).
 */
#include <stdint.h>

namespace bmw {
class IDispatcher; class Bundle; class IPluginApp;
template<class T> class BasicString {
public:
    BasicString(const T*);
    BasicString(const BasicString&);
    ~BasicString();
private:
    T* data_;
};
class Parcel { public: Parcel(bool); private: uint32_t storage_[5]; };
template<class R,class A1,class A2,class A3,class A4> struct Delegate {
    void* object;
    R (*stub)(void*,A1);
};
typedef Delegate<bool,const Parcel&,void,void,void> ActionDelegate;
class TextID { public: explicit TextID(unsigned id); private: uint32_t storage_[4]; };
class Runnable {
public:
    virtual ~Runnable() {}
    virtual void run() = 0;
};
class PluginApp {
public:
    PluginApp(IDispatcher&,BasicString<char>,const Bundle&,const Bundle&);
    ~PluginApp();
    void post(Runnable*,unsigned);
    void updateModel(unsigned,const TextID&);
    void updateModel(unsigned,const char*);
    void addHandler(unsigned,const ActionDelegate&);
    void addHandler(unsigned,unsigned,const ActionDelegate&);
    bool start();
    void stop();
private:
    uint32_t opaque_[1024];
};
}

/* ---- QNX libc ---- */
extern "C" {
int open(const char*, int, ...);
int write(int, const void*, unsigned);
int close(int);
int read(int, void*, unsigned);
long time(long*);
int usleep(unsigned);
int pthread_create(int*, const void*, void* (*)(void*), void*);
int pthread_detach(int);
#ifdef NBT_XD_HOSTTEST
int system(const char*);
#else
/* QNX <spawn.h>, <sys/wait.h>, <errno.h>: spawn is a message to procnto, no fork, no shell */
int spawn(const char*, int, const int*, const void*, char* const*, char* const*);
int waitpid(int, int*, int);
int* __get_errno_ptr(void);
#endif
}

namespace {
#ifndef NBT_XD_HOSTTEST
const int kO_RDONLY = 0, kO_WRONLY = 0x0001, kO_APPEND = 0x0008, kO_CREAT = 0x0100;
#else
const int kO_RDONLY = 0, kO_WRONLY = 0x0001, kO_APPEND = 0x0400, kO_CREAT = 0x0040;
#endif

#if defined(NBT_XD_HOSTTEST)
const char* const kLog = "/dev/stdout";
const char* const kOut = "/tmp/nbt-xdmode.out";
const char* const kHelper = NBT_XD_HELPER;            /* -DNBT_XD_HELPER="\"path\"" */
#elif defined(NBT_XD_EMULATOR)
const char* const kLog = "/dev/ser1";
const char* const kOut = "/fs/ram3/nbt-xdmode.out";
const char* const kHelper = "/var/opt/hmi/data/rw/Plugins/NbtXdMode/nbt_xdrive";
#else
const char* const kLog = "/fs/ram3/nbt-xdmode.log";
const char* const kOut = "/fs/ram3/nbt-xdmode.out";
const char* const kHelper = "/var/opt/hmi/data/rw/Plugins/NbtXdMode/nbt_xdrive";
#endif

/* ids from NbtXdMode.xml */
const unsigned kPage = 10, kFocus = 1;
const unsigned kActRwd = 20, kActAwd = 24, kActRefresh = 25;
const unsigned kModeModel = 21, kStatusModel = 26, kCarModel = 27;

/* ---------------- small string helper (no libc formatting) ---------------- */
struct Str {
    char b[400]; unsigned n;
    Str() : n(0) { b[0] = 0; }
    Str& s(const char* t) { while (*t && n < sizeof(b) - 1) b[n++] = *t++; b[n] = 0; return *this; }
    Str& d(long v) {
        char t[12]; int k = 0; unsigned long u = v < 0 ? (unsigned long)(-v) : (unsigned long)v;
        if (v < 0) s("-");
        do { t[k++] = (char)('0' + u % 10); u /= 10; } while (u && k < 11);
        while (k && n < sizeof(b) - 1) b[n++] = t[--k];
        b[n] = 0; return *this;
    }
};

void plog(const char* line) {
    int fd = open(kLog, kO_WRONLY | kO_APPEND | kO_CREAT, 0644);
    if (fd < 0) return;
    Str s; s.s("NBT_XDMODE ").s(line).s("\r\n");
    write(fd, s.b, s.n);
    close(fd);
}

enum Op { kOpRead = 0, kOpRwd = 1, kOpAwd = 2 };

struct Line { char b[120]; Line() { b[0] = 0; } };
struct Result { Line mode, status, car; };

bool startsWith(const char* line, const char* key) {
    while (*key) if (*line++ != *key++) return false;
    return true;
}
void copyLine(Line& to, const char* from) {
    unsigned i = 0;
    while (from[i] && from[i] != '\n' && from[i] != '\r' && i < sizeof(to.b) - 1) { to.b[i] = from[i]; ++i; }
    to.b[i] = 0;
}

/* run the helper and wait for it (it stops itself after at most 25 s) */
#ifdef NBT_XD_HOSTTEST
int runHelper(int op) {
    const char* verb = op == kOpRwd ? "rwd" : op == kOpAwd ? "awd" : "check";
    Str cmd;
    cmd.s("LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib ").s(kHelper).s(" ").s(verb).s(" >").s(kOut)
       .s(" 2>&1 </dev/null; rc=$?; echo \"XD RC $rc\" >>").s(kOut).s("; cat ").s(kOut).s(" >>").s(kLog);
    return system(cmd.b);
}
#else
/* struct inheritance of QNX 6.5 <spawn.h>: flags, pgroup, sigmask, sigdefault, then fields left at 0 */
struct Inherit { unsigned long flags; int pgroup; long sigmask[2]; long sigdefault[2]; unsigned char rest[256]; };
const unsigned long kSpawnSetGroup = 0x1, kSpawnSetSigMask = 0x2, kSpawnSetSigDef = 0x4;
const int kO_TRUNC = 0x0200, kEINTR = 4;

const char* errName(int e) {
    return e == 1 ? "EPERM" : e == 2 ? "ENOENT (file missing)" : e == 8 ? "ENOEXEC (not a program)" :
           e == 11 ? "EAGAIN" : e == 12 ? "ENOMEM" : e == 13 ? "EACCES (not executable)" : "";
}

/* copies the helper's answer into the log, as the car build did through the shell */
void logAnswer() {
    int in = open(kOut, kO_RDONLY);
    if (in < 0) return;
    int fd = open(kLog, kO_WRONLY | kO_APPEND | kO_CREAT, 0644);
    char buf[512];
    int r;
    while (fd >= 0 && (r = read(in, buf, sizeof buf)) > 0) write(fd, buf, (unsigned)r);
    if (fd >= 0) close(fd);
    close(in);
}

/* the helper is started directly: no /bin/sh, only stdin, stdout and stderr given to it, signals reset */
int runHelper(int op) {
    const char* verb = op == kOpRwd ? "rwd" : op == kOpAwd ? "awd" : "check";
    int out = open(kOut, kO_WRONLY | kO_CREAT | kO_TRUNC, 0644);
    if (out < 0) { Str s; plog(s.s("cannot open ").s(kOut).s(", errno ").d(*__get_errno_ptr()).b); return -1; }
    int nul = open("/dev/null", kO_RDONLY);
    const int fds[3] = { nul, out, out };
    Inherit inh;
    unsigned char* raw = (unsigned char*)&inh;
    for (unsigned i = 0; i < sizeof inh; ++i) raw[i] = 0;
    inh.flags = kSpawnSetGroup | kSpawnSetSigMask | kSpawnSetSigDef;
    inh.pgroup = 0;                               /* SPAWN_NEWPGROUP */
    inh.sigdefault[0] = inh.sigdefault[1] = -1;   /* every signal back to its default; mask empty */
    const char* argv[] = { kHelper, verb, 0 };
    const char* envp[] = { "LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib", "PATH=/bin:/usr/bin:/proc/boot", 0 };
    int pid = spawn(kHelper, 3, fds, &inh, (char* const*)argv, (char* const*)envp);
    int err = *__get_errno_ptr();
    close(out);
    if (nul >= 0) close(nul);
    if (pid == -1) {
        Str s; plog(s.s("helper could not start: errno ").d(err).s(" ").s(errName(err)).s(", ").s(kHelper).b);
        return -1;
    }
    int status = 0, w;
    do w = waitpid(pid, &status, 0); while (w == -1 && *__get_errno_ptr() == kEINTR);
    int rc = w == pid ? (status >> 8) & 0xff : -2;
    int fd = open(kOut, kO_WRONLY | kO_APPEND, 0644);
    if (fd >= 0) { Str s; s.s("XD RC ").d(rc).s("\n"); write(fd, s.b, s.n); close(fd); }
    logAnswer();
    return rc;
}
#endif

void runOp(int op, Result& res) {
    {   /* a stale answer must never be shown as this one */
        int fd = open(kOut, kO_WRONLY | kO_CREAT | 0x0200 /* O_TRUNC, same value on QNX and Linux */, 0644);
        if (fd >= 0) close(fd);
    }
    int spawned = runHelper(op);
    static char text[4096];
    unsigned n = 0;
    int fd = open(kOut, kO_RDONLY);
    if (fd >= 0) {
        int r;
        while (n < sizeof(text) - 1 && (r = read(fd, text + n, sizeof(text) - 1 - n)) > 0) n += (unsigned)r;
        close(fd);
    }
    text[n] = 0;
    bool any = false;
    for (char* line = text; *line; ) {
        if (startsWith(line, "UI_MODE ")) { copyLine(res.mode, line + 8); any = true; }
        else if (startsWith(line, "UI_STATUS ")) { copyLine(res.status, line + 10); any = true; }
        else if (startsWith(line, "UI_CAR ")) { copyLine(res.car, line + 7); any = true; }
        while (*line && *line != '\n') ++line;
        if (*line) ++line;
    }
    if (!any) {
        Str s; s.s("helper gave no answer (spawn ").d(spawned).s(", ").d(n).s(" bytes)");
        plog(s.b);
        copyLine(res.mode, "xDrive: unknown");
        copyLine(res.status, spawned == -1 ? "Helper could not start" : "Helper gave no answer, see log");
    }
}

#ifdef NBT_XD_HOSTTEST
}
extern "C" int printf(const char*, ...);
int main(int argc, char** argv) {
    int op = argc > 1 ? argv[1][0] - '0' : 0;
    Result r; runOp(op, r);
    printf("MODE   %s\nSTATUS %s\nCAR    %s\n", r.mode.b, r.status.b, r.car.b);
    return 0;
}
namespace {
#else
/* ---------------- plugin glue ---------------- */
bmw::PluginApp* g_app = 0;
volatile int g_busy = 0;
volatile int g_stopping = 0;
long g_lastPress = 0;
long g_lastRead = 0;
bool g_created = false;

struct Show : bmw::Runnable {
    Result res;
    void run() {
        if (g_app && !g_stopping) {
            g_app->updateModel(kModeModel, res.mode.b);
            g_app->updateModel(kStatusModel, res.status.b);
            g_app->updateModel(kCarModel, res.car.b);
        }
        g_busy = 0;
    }
};
Show* g_show = 0;   /* made in create(): no static constructors in this library */

struct Job { int op; };
Job g_job;

void* worker(void*) {
    Result res;
    runOp(g_job.op, res);
    Str s; plog(s.s(res.mode.b).s(" | ").s(res.status.b).s(" | ").s(res.car.b).b);
    if (g_stopping || !g_app || !g_show) { g_busy = 0; return 0; }
    g_show->res = res;
    g_app->post(g_show, 0);
    return 0;
}

void startOp(int op) {
    if (g_busy) { plog("busy, press ignored"); return; }
    g_busy = 1;
    g_job.op = op;
    if (op == kOpRead) g_lastRead = time(0);
    if (g_app) g_app->updateModel(kStatusModel, op == kOpRead ? "Reading..." :
                                                op == kOpRwd ? "Switching xDrive OFF..." : "Switching xDrive ON...");
    int tid = 0;
    if (pthread_create(&tid, 0, worker, 0) != 0) { g_busy = 0; plog("thread start failed"); return; }
    pthread_detach(tid);
}

bool debounced() {
    long now = time(0);
    if (now == g_lastPress) return false;
    g_lastPress = now;
    return true;
}
bool onRwd(void*, const bmw::Parcel&) { if (debounced()) { plog("button xDrive OFF"); startOp(kOpRwd); } return true; }
bool onAwd(void*, const bmw::Parcel&) { if (debounced()) { plog("button xDrive ON"); startOp(kOpAwd); } return true; }
bool onRefresh(void*, const bmw::Parcel&) { if (debounced()) { plog("button Refresh"); startOp(kOpRead); } return true; }
/* opening the page reads the car, but not more often than every 10 s (each run is a new MOST client) */
bool onPageFocus(void*, const bmw::Parcel&) {
    long now = time(0);
    if (g_lastRead && now - g_lastRead < 10) { plog("page opened, last read is fresh"); return true; }
    plog("page opened");
    startOp(kOpRead);
    return true;
}

int g_handlerObject = 1;

bmw::IPluginApp* create(bmw::IDispatcher& d, const char* name, const bmw::Bundle& p, const bmw::Bundle& c) {
    if (g_created) return 0;
    plog("create() 1.0");
    g_stopping = 0;
    bmw::PluginApp* app = new bmw::PluginApp(d, bmw::BasicString<char>(name), p, c);
    g_app = app;
    if (!g_show) g_show = new Show;
    /* a non-null object for every delegate: iDrive skips a delegate whose object is null (emulator 2026-12-12) */
    bmw::ActionDelegate rwd = { &g_handlerObject, &onRwd }, awd = { &g_handlerObject, &onAwd },
                        refresh = { &g_handlerObject, &onRefresh }, focus = { &g_handlerObject, &onPageFocus };
    app->addHandler(kActRwd, rwd);
    app->addHandler(kActAwd, awd);
    app->addHandler(kActRefresh, refresh);
    app->addHandler(kPage, kFocus, focus);
    g_created = true;
    plog(app->start() ? "start() ok" : "start() FAILED");
    return reinterpret_cast<bmw::IPluginApp*>(app);
}

void destroy(bmw::IPluginApp* p) {
    if (!g_created) return;
    plog("destroy()");
    g_stopping = 1;
    for (int i = 0; i < 300 && g_busy; ++i) usleep(100000);   /* the helper stops itself within 25 s */
    bmw::PluginApp* app = reinterpret_cast<bmw::PluginApp*>(p);
    g_app = 0;
    app->stop();
    delete app;
    g_created = false;
}
#endif
}

#ifndef NBT_XD_HOSTTEST
struct PluginAppInfo {
    uint16_t major, minor;
    const char* name;
    const char* vendor;
    bmw::IPluginApp* (*create)(bmw::IDispatcher&, const char*, const bmw::Bundle&, const bmw::Bundle&);
    void (*destroy)(bmw::IPluginApp*);
};
typedef char InfoSize[(sizeof(PluginAppInfo) == 20) ? 1 : -1];

extern "C" __attribute__((visibility("default")))
PluginAppInfo pluginAppInfo = { 1, 0, "NbtXdMode", "MMSA TECH", create, destroy };
#endif
