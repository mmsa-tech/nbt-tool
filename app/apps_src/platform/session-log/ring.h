/* SPDX-License-Identifier: GPL-3.0-only
 * log lines in shared memory: a page puts them, nbt_log takes them, and neither ever waits for the other */
#ifndef PLATFORM_SESSION_LOG_RING_H
#define PLATFORM_SESSION_LOG_RING_H
#include <stdint.h>

enum { nbt_log_space = 32768, nbt_log_line = 400 };

struct nbt_log_ring {
    volatile uint32_t written, taken, dropped;  /* running byte and line counts that may wrap */
    char text[nbt_log_space];
};

/* one caller at a time; a full ring drops the new line and counts it */
static inline int nbt_log_put(struct nbt_log_ring* ring, const char* line, uint32_t size) {
    const uint32_t at = ring->written, used = at - ring->taken;
    uint32_t i;
    if (used > nbt_log_space || size > nbt_log_space - used) {
        __sync_fetch_and_add(&ring->dropped, 1);
        return 0;
    }
    for (i = 0; i < size; ++i) ring->text[(at + i) % nbt_log_space] = line[i];
    __sync_synchronize();
    ring->written = at + size;
    return 1;
}

static inline uint32_t nbt_log_take(struct nbt_log_ring* ring, char* out, uint32_t size) {
    const uint32_t at = ring->taken;
    uint32_t i, ready = ring->written - at;
    __sync_synchronize();
    if (ready > nbt_log_space) {
        ring->taken = ring->written;
        return 0;
    }
    if (ready > size) ready = size;
    for (i = 0; i < ready; ++i) out[i] = ring->text[(at + i) % nbt_log_space];
    __sync_synchronize();
    ring->taken = at + ready;
    return ready;
}
#endif
