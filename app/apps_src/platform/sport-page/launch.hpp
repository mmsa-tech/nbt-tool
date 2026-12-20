// SPDX-License-Identifier: GPL-3.0-only
// the diagnostic reader and an app's own program
#ifndef PLATFORM_SPORT_PAGE_LAUNCH_HPP
#define PLATFORM_SPORT_PAGE_LAUNCH_HPP
#include "platform/sport-page/session.hpp"
#include "platform/idrive/program.hpp"

namespace sport_page {
// nbt_log takes the lines out of the reader's log and keeps it small
inline pid_t launch(const char* program) {
    const char* const args[] = {program, 0};
    const int fd = open(files.reader_log, O_WRONLY | O_CREAT | O_APPEND, 0600);
    if (fd < 0) return -1;
    const pid_t pid = page_runtime::run_program(args, fd);
    close(fd);
    return pid;
}
inline bool alive(pid_t pid) {
    return pid > 1 && kill(pid, 0) == 0;
}
}
#endif
