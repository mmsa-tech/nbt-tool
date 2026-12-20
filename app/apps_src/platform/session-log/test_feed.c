/* SPDX-License-Identifier: GPL-3.0-only
 * plays a page for the test on QNX: test_feed <shared memory> <lines> <text>, and tells how long the page waited */
#include "platform/session-log/ring.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

static unsigned now_us(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (unsigned)now.tv_sec * 1000000u + (unsigned)(now.tv_nsec / 1000);
}

int main(int argc, char** argv) {
    struct nbt_log_ring* ring;
    unsigned i, longest = 0, before;
    int fd;
    if (argc != 4) return 2;
    fd = shm_open(argv[1], O_RDWR | O_CREAT, 0600);
    if (fd < 0 || ftruncate(fd, sizeof *ring)) return 3;
    ring = (struct nbt_log_ring*)mmap(0, sizeof *ring, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (ring == MAP_FAILED) return 4;
    before = ring->dropped;
    for (i = 1; i <= (unsigned)atoi(argv[2]); ++i) {
        char line[nbt_log_line];
        const int size = snprintf(line, sizeof line, "%s %u\n", argv[3], i);
        const unsigned start = now_us();
        unsigned took;
        nbt_log_put(ring, line, (uint32_t)size);
        took = now_us() - start;
        if (took > longest) longest = took;
        if (i % 50 == 0) usleep(20000);
    }
    printf("longest %u us, %u dropped\n", longest, (unsigned)(ring->dropped - before));
    return 0;
}
