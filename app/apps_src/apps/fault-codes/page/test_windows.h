/* SPDX-License-Identifier: GPL-3.0-only */
/* included first in the page's PC tests on Windows (test_page_pc.py): the calls Windows does not have, and a clock
 * the test sets */
#ifndef APPS_FAULT_CODES_PAGE_TEST_WINDOWS_H
#define APPS_FAULT_CODES_PAGE_TEST_WINDOWS_H
#include <pthread.h>
#include <stdint.h>
#include <time.h>
#include <unistd.h>
extern uint64_t test_clock_ms;
static inline int test_clock_gettime(int, struct timespec* now) {
    now->tv_sec = test_clock_ms / 1000;
    now->tv_nsec = long(test_clock_ms % 1000) * 1000000;
    return 0;
}
#define clock_gettime test_clock_gettime
static inline int fsync(int) { return 0; }
#endif
