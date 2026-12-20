// SPDX-License-Identifier: GPL-3.0-only
// independent elapsed time and dispatcher wall time for page tests
#ifndef APPS_FAULT_CODES_PAGE_TEST_PAGE_CLOCK_HPP
#define APPS_FAULT_CODES_PAGE_TEST_PAGE_CLOCK_HPP

#include "platform/idrive/idrive_framework.hpp"
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <vector>

namespace fixture {
static uint64_t now = 1000;
static uint64_t elapsed() { return __atomic_load_n(&now, __ATOMIC_RELAXED); }
static void advanceTo(uint64_t ms) { __atomic_store_n(&now, ms, __ATOMIC_RELAXED); }
struct Post { bmw::Runnable* task; int64_t due_ms; };
static pthread_mutex_t posts_lock = PTHREAD_MUTEX_INITIALIZER;
static std::vector<Post> posts;
static int64_t wall_ms = 100000;
static unsigned proofs;
static __thread unsigned lock_delay_ms;

inline void wall(int64_t ms) {
    pthread_mutex_lock(&posts_lock);
    wall_ms = ms;
    pthread_mutex_unlock(&posts_lock);
}

static size_t queued() {
    pthread_mutex_lock(&posts_lock);
    const size_t count = posts.size();
    pthread_mutex_unlock(&posts_lock);
    return count;
}

static void waitForPost(size_t count = 1) {
    for (unsigned i = 0; queued() < count && i < 1000; ++i) usleep(1000);
    assert(queued() >= count);
}

static bool dispatch() {
    bmw::Runnable* ready = 0;
    pthread_mutex_lock(&posts_lock);
    for (size_t i = 0; i < posts.size(); ++i) {
        if (posts[i].due_ms > wall_ms) continue;
        ready = posts[i].task;
        posts.erase(posts.begin() + i);
        break;
    }
    pthread_mutex_unlock(&posts_lock);
    if (ready) ready->run();
    return ready != 0;
}

static void tick() {
    if (dispatch()) return;
    advanceTo(elapsed() + 500);
    waitForPost();
    assert(dispatch());
}
}

extern "C" int __wrap_clock_gettime(clockid_t clock, timespec* time) {
    assert(clock == CLOCK_MONOTONIC);
    const uint64_t ms = fixture::elapsed();
    time->tv_sec = ms / 1000;
    time->tv_nsec = (ms % 1000) * 1000000;
    return 0;
}

extern "C" int __real_clock_gettime(clockid_t clock, timespec* time);
extern "C" int __real_pthread_cond_timedwait(pthread_cond_t*, pthread_mutex_t*, const timespec*);
extern "C" int __wrap_pthread_cond_timedwait(pthread_cond_t* cond, pthread_mutex_t* mutex, const timespec* due) {
    const uint64_t due_ms = uint64_t(due->tv_sec) * 1000 + due->tv_nsec / 1000000;
    if (fixture::elapsed() >= due_ms) return ETIMEDOUT;
    timespec next;
    assert(!__real_clock_gettime(CLOCK_MONOTONIC, &next));
    next.tv_nsec += 1000000;
    next.tv_sec += next.tv_nsec / 1000000000;
    next.tv_nsec %= 1000000000;
    const int result = __real_pthread_cond_timedwait(cond, mutex, &next);
    return result == ETIMEDOUT ? 0 : result;
}

extern "C" int __real_pthread_mutex_lock(pthread_mutex_t* mutex);
extern "C" int __wrap_pthread_mutex_lock(pthread_mutex_t* mutex) {
    if (fixture::lock_delay_ms) {
        fixture::advanceTo(fixture::elapsed() + fixture::lock_delay_ms);
        fixture::lock_delay_ms = 0;
    }
    return __real_pthread_mutex_lock(mutex);
}

// the proof's attempt is counted; the proven marker's temporary goes to the real call
extern "C" int __real_unlink(const char* path);
extern "C" int __wrap_unlink(const char* path) {
    if (!strstr(path, "/FaultCodes/attempt")) {
        assert(strstr(path, "/FaultCodes/proven"));
        return __real_unlink(path);
    }
    ++fixture::proofs;
    return 0;
}
#endif
