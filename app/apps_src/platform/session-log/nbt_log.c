/* SPDX-License-Identifier: GPL-3.0-only
 * writes a page's log for it: nbt_log <shared memory> <app's folder> <page log> <reader log> <folder on the disk> */
#include "platform/session-log/lines.h"
#include "platform/session-log/disk.h"
#include "platform/session-log/ring.h"
#include <fcntl.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#ifndef TICK_MS
#define TICK_MS 1000
#define FIRST_SAVE_MS 10000
#define SAVE_MS 60000
#define QUIET_SAVE_MS 30000
#define DISK_RETRY_MS 300000
#endif
/* below the threads that handle iDrive's events, with those that draw; any lower it starves while iDrive draws */
enum { PRIORITY = 10 };
enum { quiet_ms = 5 * TICK_MS, idle_ms = 60 * TICK_MS, idle_tick_ms = 5 * TICK_MS };

static volatile sig_atomic_t stopping;
static void stop(int number) { (void)number; stopping = 1; }

static struct nbt_log_ring* map_ring(const char* name) {
    void* memory;
    const int fd = shm_open(name, O_RDWR, 0);
    if (fd < 0) return NULL;
    memory = mmap(0, sizeof(struct nbt_log_ring), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    return memory == MAP_FAILED ? NULL : (struct nbt_log_ring*)memory;
}

/* one process per app; the file in memory also says whether this start of the head unit has its session already */
static int claim(const char* page_log) {
    char path[160];
    struct flock lock;
    int fd;
    snprintf(path, sizeof path, "%s.saved", page_log);
    fd = open(path, O_RDWR | O_CREAT, 0644);
    memset(&lock, 0, sizeof lock);
    lock.l_type = F_WRLCK;
    return fd >= 0 && fcntl(fd, F_SETLK, &lock) != -1 ? fd : -1;
}

/* the state file holds how much of the page log the disk has; it is empty before the first save after a start */
static int save(struct lines* lines, int state, const char* program, const char* folder) {
    char known[12];
    /* an uninstalled app takes its program away, and its folder on the disk must not come back */
    if (access(program, F_OK) || !disk_ready(folder)) return 0;
    if (pread(state, known, 1, 0) != 1) {
        /* noted first, so that a disk which then fails does not cost one old session after the other */
        if (pwrite(state, "0000000000", 10, 0) != 10) return 0;
        disk_new_session(folder);
    }
    if (!lines_save(lines, folder, disk_append)) return 0;
    snprintf(known, sizeof known, "%010ld", lines->saved);
    return pwrite(state, known, 10, 0) == 10;
}

/* the clock can be read later than now */
static unsigned long long since(unsigned long long then, unsigned long long now) {
    return now > then ? now - then : 0;
}

static int due(struct lines* lines, unsigned long long now, unsigned long long saved, unsigned long long failed) {
    if (!lines_unsaved(lines) || (failed && since(failed, now) < DISK_RETRY_MS)) return 0;
    if (!saved) return since(lines->first_ms, now) >= FIRST_SAVE_MS;
    if (since(lines->last_ms, now) >= quiet_ms && since(saved, now) >= QUIET_SAVE_MS) return 1;
    return since(saved, now) >= SAVE_MS;
}

static void collect(struct lines* lines, struct nbt_log_ring* ring, unsigned* dropped) {
    char text[80];
    const unsigned all = ring->dropped;
    lines_page(lines, ring);
    lines_reader(lines);
    if (all == *dropped) return;
    /* the page counts a line it could not keep: busy writer, its minute's budget spent or a full ring */
    snprintf(text, sizeof text, "log loss source=page dropped=%u total=%u", all - *dropped, all);
    *dropped = all;
    lines_say(lines, text);
}

static void run(struct lines* lines, struct nbt_log_ring* ring, int state, const char* program, const char* folder) {
    unsigned long long now = now_ms(), saved = 0, failed = 0, looked = now;
    unsigned dropped = ring->dropped;
    while (!stopping) {
        now = now_ms();
        collect(lines, ring, &dropped);
        if (due(lines, now, saved, failed)) {
            if (save(lines, state, program, folder)) {
                saved = now;
                failed = 0;
            } else {
                if (!failed) lines_say(lines, "log: the disk cannot be used now, only memory");
                failed = now;
            }
        }
        if (now - looked >= SAVE_MS) {
            if (access(program, F_OK)) return;
            looked = now;
        }
        usleep((since(lines->last_ms, now) >= idle_ms ? idle_tick_ms : TICK_MS) * 1000);
    }
    collect(lines, ring, &dropped);
    if (lines_unsaved(lines)) save(lines, state, program, folder);
}

int main(int argc, char** argv) {
    static struct lines lines;
    struct nbt_log_ring* ring;
    char known[11] = "";
    int state;
    if (argc != 6) return 2;
    setprio(0, PRIORITY);
    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    signal(SIGPIPE, SIG_IGN);
    ring = map_ring(argv[1]);
    if (!ring) return 3;
    state = claim(argv[3]);
    if (state < 0) return 0;
    lines.page_log = argv[3];
    lines.reader_log = argv[4];
    lines.old_saved = -1;
    if (pread(state, known, 10, 0) == 10) lines.saved = atol(known);
    lines_start(&lines, argv[2]);
    run(&lines, ring, state, argv[0], argv[5]);
    return 0;
}
