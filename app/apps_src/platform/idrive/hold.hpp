// SPDX-License-Identifier: GPL-3.0-only
// holds a lock until the end of the block
#ifndef PLATFORM_IDRIVE_HOLD_HPP
#define PLATFORM_IDRIVE_HOLD_HPP
#include <pthread.h>

namespace page_runtime {
struct Hold {
    explicit Hold(pthread_mutex_t& lock) : lock_(lock) { pthread_mutex_lock(&lock_); }
    ~Hold() { pthread_mutex_unlock(&lock_); }
    pthread_mutex_t& lock_;
};
}
#endif
