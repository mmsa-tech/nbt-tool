// SPDX-License-Identifier: GPL-3.0-only
#ifndef PLATFORM_IDRIVE_PAGE_RUNTIME_HPP
#define PLATFORM_IDRIVE_PAGE_RUNTIME_HPP
#include "platform/idrive/startup_guard.hpp"
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>

namespace page_runtime {
const off_t log_limit = 256 * 1024;

inline uint64_t now_ms() {
    timespec now = {0, 0};
    clock_gettime(CLOCK_MONOTONIC, &now);
    return uint64_t(now.tv_sec) * 1000 + unsigned(now.tv_nsec) / 1000000;
}

// each line starts with the seconds since the head unit started, and one that is too long is cut
inline int format(char* line, unsigned size, uint64_t now, const char* message) {
    const int length = snprintf(line, size, "%u.%03u %s\n", unsigned(now / 1000), unsigned(now % 1000), message);
    if (length < int(size)) return length > 0 ? length : 0;
    line[size - 2] = '\n';
    return size - 1;
}

// only until the page runs: a file can keep its caller waiting
inline void log(const char* log_path, const char* message) {
    char line[400];
    const int length = format(line, sizeof line, now_ms(), message);
    const int fd = open(log_path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd >= 0) {
        if (lseek(fd, 0, SEEK_END) > log_limit) ftruncate(fd, 0);
        write(fd, line, length);
        close(fd);
    }
}
}
#endif
