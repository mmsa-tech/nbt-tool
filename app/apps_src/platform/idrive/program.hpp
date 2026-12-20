// SPDX-License-Identifier: GPL-3.0-only
// programs run in independent process groups without inherited HMI graphics hooks
#ifndef PLATFORM_IDRIVE_PROGRAM_HPP
#define PLATFORM_IDRIVE_PROGRAM_HPP
#include <sys/types.h>
#ifdef __QNX__
#include <signal.h>
#include <spawn.h>
#include <string.h>
#endif

namespace page_runtime {
#ifdef __QNX__
// args starts with the program's path; a program that wants a lower priority takes it itself, because spawn
// waits until the program is loaded and would wait for the CPU with it
inline pid_t run_program(const char* const* args, int output) {
    char libs[] = "LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib:/boot/lib";
    char paths[] = "PATH=/bin:/usr/bin:/boot/bin";
    char* env[] = {libs, paths, 0};
    struct inheritance inh;
    memset(&inh, 0, sizeof inh);
    inh.flags = SPAWN_SETGROUP | SPAWN_SETSIGDEF | SPAWN_SETSIGMASK | SPAWN_NOZOMBIE;
    inh.pgroup = SPAWN_NEWPGROUP;
    sigfillset(&inh.sigdefault);
    sigemptyset(&inh.sigmask);
    const int fds[] = {SPAWN_FDCLOSED, output, output};
    return spawn(args[0], 3, fds, &inh, const_cast<char* const*>(args), env);
}
#else
inline pid_t run_program(const char* const*, int) { return -1; }
#endif
}
#endif
