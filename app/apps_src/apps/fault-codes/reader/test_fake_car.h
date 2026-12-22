/* SPDX-License-Identifier: GPL-3.0-only */
/* The PC test's stand-in for the car (nbt_faults built with -DFAULTS_HOST, see test_reader_host.py).
 * FAKE_CAR lists the units that answer: "12:2,29:0,18:R,63:1" = unit 12 with 2 faults, 29 with none,
 * 18 refuses 19 02 (NRC 11), 63 with 1. FAKE_LOCK=busy: the reader lock is held. FAKE_CLEAR=refuse: 14 is refused.
 * Every request is written to fake-requests.txt. Time is simulated: waits cost nothing.
 * FAULTS_DEMO (the emulator image, tools/emulator): built for the NBT, a fixed demo car with real fault codes,
 * no request log. It never talks to a control unit. */
#ifndef APPS_FAULT_CODES_READER_TEST_FAKE_CAR_H
#define APPS_FAULT_CODES_READER_TEST_FAKE_CAR_H
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#ifdef FAULTS_DEMO
#define RAM3_FAULTS_RESULT "/fs/ram3/fault-codes.result"
#define RAM3_FAULTS_PROGRESS "/fs/ram3/fault-codes.progress"
#else
#define RAM3_FAULTS_RESULT "fault-codes.result"
#define RAM3_FAULTS_PROGRESS "fault-codes.progress"
#endif
#ifndef SIGALRM
#define SIGALRM SIGINT
#endif
#ifndef SIGPIPE
#define SIGPIPE SIGINT
#endif
#define alarm(seconds) ((void)(seconds))
#ifdef _WIN32
/* files as on the NBT: no CR LF translation */
#include <stdlib.h>
__attribute__((constructor)) static void binary_files(void) { _fmode = _O_BINARY; }
#endif
/* Windows' rename does not replace */
#define rename(from, to) (remove(to), rename(from, to))

static long long fake_clock = 1000;
static long long now_ms(void) { return fake_clock; }
static void sleep_ms(long long ms) { if (ms > 0) fake_clock += ms; }

/* the diagnostic index (22 F1 50): real variants of faults.db for a few units, an unknown one for the others */
static unsigned fake_index(unsigned unit)
{
    return unit == 0x12 ? 0x0F1810 : unit == 0x18 ? 0x0F14B0 : unit == 0x19 ? 0x0F1480 : unit == 0x29 ? 0x0F1060 :
           unit == 0x63 ? 0x0F1A30 : 0x0A0001 | unit << 8;
}

static int lock_fd = -1;
static int take_lock(long long until)
{
    const char *lock = getenv("FAKE_LOCK");
    if (lock && !strcmp(lock, "busy")) { if (until > fake_clock) fake_clock = until; return 0; }
    lock_fd = 1;
    return 1;
}

static long long last_exchange_ms;
static void hsfz_close(void) {}

#ifdef FAULTS_DEMO
/* the demo car: real codes of dtc-texts.txt, so the page shows their descriptions */
static const struct { unsigned unit, code, status; } demo_faults[] = {
    { 0x12, 0x119301, 0x2F }, { 0x12, 0x108F01, 0x2F }, { 0x12, 0x114402, 0x28 }, { 0x12, 0x103008, 0x08 },
    { 0x12, 0x117125, 0x08 },
    { 0x18, 0x420014, 0x08 }, { 0x18, 0x420715, 0x28 },
    { 0x19, 0x440117, 0x2F },
    { 0x29, 0x480683, 0x08 }, { 0x29, 0x480A3D, 0xAF },
    { 0x63, 0xB7F811, 0x08 },
    { 0x40, 0x804415, 0x08 },
};
static unsigned fake_cleared[256];
#endif

/* faults of a unit: -1 absent, -2 refuses the fault read, else the count */
static int fake_unit(unsigned unit)
{
#ifdef FAULTS_DEMO
    const char *car = "63:1,00:0,01:0,12:5,18:2,19:1,29:2,40:1,60:0,30:0,56:0,72:R,78:0,1C:0";
    if (fake_cleared[unit & 0xFF]) return 0;
#else
    const char *car = getenv("FAKE_CAR");
#endif
    char want[4];
    if (!car) return -1;
    snprintf(want, sizeof want, "%02X:", unit);
    while (*car) {
        if (!strncmp(car, want, 3)) return car[3] == 'R' ? -2 : atoi(car + 3);
        car = strchr(car, ',');
        if (!car) break;
        car++;
    }
    return -1;
}

static int request(unsigned unit, const unsigned char *req, unsigned n, unsigned char *answer, unsigned cap,
                   int timeout_ms)
{
    int faults = fake_unit(unit), i;
#ifdef FAULTS_DEMO
    FILE *log = 0;
#else
    FILE *log = fopen("fake-requests.txt", "a");
#endif
    sleep_ms(last_exchange_ms + 250 - now_ms());
    if (log) {
        fprintf(log, "%02X", unit);
        for (i = 0; i < (int)n; i++) fprintf(log, " %02X", req[i]);
        fprintf(log, "\n");
        fclose(log);
    }
    (void)cap;
    last_exchange_ms = now_ms();
    if (faults == -1) { fake_clock += timeout_ms; return -1; }
    if (req[0] == 0x22) {
        answer[0] = 0x62; answer[1] = 0xF1; answer[2] = 0x50; answer[3] = (unsigned char)(fake_index(unit) >> 16);
        answer[4] = (unsigned char)(fake_index(unit) >> 8); answer[5] = (unsigned char)fake_index(unit);
        return 6;
    }
    if (req[0] == 0x19) {
        if (faults == -2) { answer[0] = 0x7F; answer[1] = 0x19; answer[2] = 0x11; return 3; }
        answer[0] = 0x59; answer[1] = 0x02; answer[2] = 0xFF;
#ifdef FAULTS_DEMO
        {
            unsigned k, m = 0;
            for (k = 0; k < sizeof demo_faults / sizeof *demo_faults && faults > 0; k++) {
                if (demo_faults[k].unit != unit) continue;
                answer[3 + 4 * m] = (unsigned char)(demo_faults[k].code >> 16);
                answer[4 + 4 * m] = (unsigned char)(demo_faults[k].code >> 8);
                answer[5 + 4 * m] = (unsigned char)demo_faults[k].code;
                answer[6 + 4 * m] = (unsigned char)demo_faults[k].status;
                m++;
            }
            return 3 + 4 * (int)m;
        }
#endif
        for (i = 0; i < faults && 3 + 4 * i + 4 <= 4096; i++) {
            /* FAKE_CODES: the codes every unit reports, else 2A2800 on */
            const char *codes = getenv("FAKE_CODES");
            const unsigned code = codes && (int)strlen(codes) >= 7 * i + 6 ? (unsigned)strtoul(codes + 7 * i, NULL, 16)
                                                                          : 0x2A2800u + (unsigned)i;
            answer[3 + 4 * i] = (unsigned char)(code >> 16); answer[4 + 4 * i] = (unsigned char)(code >> 8);
            answer[5 + 4 * i] = (unsigned char)code;
            answer[6 + 4 * i] = 0x2F;
        }
        return 3 + 4 * i;
    }
    if (req[0] == 0x14) {
        const char *clear = getenv("FAKE_CLEAR");
        if (clear && !strcmp(clear, "refuse")) { answer[0] = 0x7F; answer[1] = 0x14; answer[2] = 0x22; return 3; }
#ifdef FAULTS_DEMO
        fake_cleared[unit & 0xFF] = 1;
#endif
        answer[0] = 0x54;
        return 1;
    }
    return -1;
}
#endif
