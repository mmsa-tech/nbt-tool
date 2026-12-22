/* SPDX-License-Identifier: GPL-3.0-only */
/* Link-time stand-in for QNX libc.so.3: only gives the linker the names; the car's libc provides them. */
void _init_libc(void) {} void vsnprintf(void) {} void write(void) {} void usleep(void) {} void open(void) {} void fcntl(void) {}
void read(void) {} void close(void) {} void exit(void) {} void _exit(void) {} void pthread_create(void) {}
void unlink(void) {} void getpid(void) {} void kill(void) {} void time(void) {} void memcpy(void) {} void memset(void) {}
