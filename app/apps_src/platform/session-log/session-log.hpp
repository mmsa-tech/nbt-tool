// SPDX-License-Identifier: GPL-3.0-only
// the page's side of the log: a line goes to shared memory, and only the program nbt_log writes files
#ifndef PLATFORM_SESSION_LOG_SESSION_LOG_HPP
#define PLATFORM_SESSION_LOG_SESSION_LOG_HPP
#include "platform/idrive/page_runtime.hpp"
#include "platform/idrive/program.hpp"
#include "platform/session-log/ring.h"
#include <pthread.h>
#include <sys/mman.h>
#include <unistd.h>

#define SESSION_LOG_FOLDER "/mnt/share/nbt-logs-"

namespace session_log {
struct Paths {
    const char *program, *shared, *home, *page_log, *reader_log, *folder;
};

struct State {
    nbt_log_ring* ring;
    bool started;  // the page runs, so no line may reach a file from here
    pthread_mutex_t lock;
    uint64_t minute;
    unsigned spent;
    volatile int kept;
};

inline State& state() {
    static State one = {0, false, PTHREAD_MUTEX_INITIALIZER, 0, 0, 0};
    return one;
}

// straight into the page's log file, for a fault that keeps nbt_log from writing it
inline void tell(const Paths& paths, const char* stage, int error) {
    char line[80];
    snprintf(line, sizeof line, "log unavailable stage=%s error=%d", stage, error);
    page_runtime::log(paths.page_log, line);
}

// the memory outlives this process, so the last lines before a crash are still saved
inline void open(const Paths& paths) {
#ifdef __QNX__  // a test on the PC reads the file
    State& log = state();
    const int fd = shm_open(paths.shared, O_RDWR | O_CREAT, 0600);
    if (fd >= 0) {
        void* memory = ftruncate(fd, sizeof(nbt_log_ring)) ? MAP_FAILED :
            mmap(0, sizeof(nbt_log_ring), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        if (memory != MAP_FAILED) log.ring = static_cast<nbt_log_ring*>(memory);
        close(fd);
    }
    if (!log.ring) tell(paths, "shared_memory", errno);
    log.started = true;
#else
    (void)paths;
#endif
}

// never waits: when another thread is writing a line or too much was said in this minute, the line is only counted
inline void say(const char* page_log, const char* message) {
    State& log = state();
    if (!log.started) return page_runtime::log(page_log, message);
    if (!log.ring) return;
    const unsigned minute_bytes = 8192;
    const int kept = errno;
    char line[nbt_log_line];
    const uint64_t now = page_runtime::now_ms();
    const int size = page_runtime::format(line, sizeof line, now, message);
    if (pthread_mutex_trylock(&log.lock)) {
        __sync_fetch_and_add(&log.ring->dropped, 1);
    } else {
        if (log.minute != now / 60000) {
            log.minute = now / 60000;
            log.spent = 0;
        }
        log.spent += size;
        if (log.spent <= minute_bytes) nbt_log_put(log.ring, line, size);
        else __sync_fetch_and_add(&log.ring->dropped, 1);
        pthread_mutex_unlock(&log.lock);
    }
    errno = kept;
}

inline void* start(void* context) {
    const Paths& paths = *static_cast<const Paths*>(context);
    const char* const args[] = {paths.program, paths.shared, paths.home, paths.page_log, paths.reader_log,
                                paths.folder, 0};
    for (unsigned tries = 0; tries < 3; ++tries) {
        sleep(tries ? 30 : 2);
        const int nothing = ::open("/dev/null", O_RDWR);
        if (nothing < 0) continue;
        const pid_t pid = page_runtime::run_program(args, nothing);
        if (pid < 0) tell(paths, "spawn", errno);
        close(nothing);
        if (pid > 0) return 0;
    }
    return 0;
}

// once per start of iDrive, as soon as there is something to keep; nobody waits for the thread
inline void keep(const Paths& paths) {
    State& log = state();
    if (!log.ring || __sync_lock_test_and_set(&log.kept, 1)) return;
    pthread_attr_t attr;
    pthread_t thread;
    pthread_attr_init(&attr);
    pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);
    const int failed = pthread_create(&thread, &attr, start, const_cast<Paths*>(&paths));
    if (failed) tell(paths, "thread", failed);
    pthread_attr_destroy(&attr);
}
}
#endif
