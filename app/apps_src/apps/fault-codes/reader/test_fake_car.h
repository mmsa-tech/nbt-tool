/* SPDX-License-Identifier: GPL-3.0-only */
/* The PC test's stand-in for the car (nbt_faults built with -DFAULTS_HOST, see test_reader_host.py).
 * FAKE_CAR lists the units that answer: "12:2,29:0,18:R,63:1" = unit 12 with 2 faults, 29 with none,
 * 18 refuses 19 02 (NRC 11), 63 with 1. FAKE_LOCK=busy: the reader lock is held. FAKE_CLEAR=refuse: 14 is refused.
 * Every request is written to fake-requests.txt. Time is simulated: waits cost nothing. */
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

#define RAM3_FAULTS_RESULT "fault-codes.result"
#define RAM3_FAULTS_PROGRESS "fault-codes.progress"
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

/* faults of a unit: -1 absent, -2 refuses the fault read, else the count */
static int fake_unit(unsigned unit)
{
    const char *car = getenv("FAKE_CAR");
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
    FILE *log = fopen("fake-requests.txt", "a");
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
        answer[0] = 0x62; answer[1] = 0xF1; answer[2] = 0x50; answer[3] = 0x0A; answer[4] = (unsigned char)unit;
        answer[5] = 0x01;
        return 6;
    }
    if (req[0] == 0x19) {
        if (faults == -2) { answer[0] = 0x7F; answer[1] = 0x19; answer[2] = 0x11; return 3; }
        answer[0] = 0x59; answer[1] = 0x02; answer[2] = 0xFF;
        for (i = 0; i < faults && 3 + 4 * i + 4 <= 4096; i++) {
            answer[3 + 4 * i] = 0x2A; answer[4 + 4 * i] = 0x28; answer[5 + 4 * i] = (unsigned char)i;
            answer[6 + 4 * i] = 0x2F;
        }
        return 3 + 4 * i;
    }
    if (req[0] == 0x14) {
        const char *clear = getenv("FAKE_CLEAR");
        if (clear && !strcmp(clear, "refuse")) { answer[0] = 0x7F; answer[1] = 0x14; answer[2] = 0x22; return 3; }
        answer[0] = 0x54;
        return 1;
    }
    return -1;
}
#endif
