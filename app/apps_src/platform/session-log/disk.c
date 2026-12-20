/* SPDX-License-Identifier: GPL-3.0-only
 * session-N.log is a session's beginning and stays; its latest lines alternate between -mid and -end */
#include "platform/session-log/disk.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>

#ifndef DISK_FREE_BYTES
#define DISK_FREE_BYTES (64ull << 20)
#endif
enum { sessions = 5, begin_bytes = 128 * 1024, part_bytes = 64 * 1024 };

static const char* const parts[] = {"", "-mid", "-end"};

static void name(char* path, size_t size, const char* folder, int session, const char* part) {
    snprintf(path, size, "%s/session-%d%s.log", folder, session, part);
}

static int folder_made(const char* path) {
    struct stat s;
    if (mkdir(path, 0755) && errno != EEXIST) return 0;
    return !lstat(path, &s) && S_ISDIR(s.st_mode);
}

int disk_ready(const char* folder) {
    char disk[160], *slash;
    struct stat mounted, root;
    struct statvfs space;
    snprintf(disk, sizeof disk, "%s", folder);
    slash = strrchr(disk, '/');
    if (!slash || slash == disk) return 0;
    *slash = 0;
    /* without the disk the path can still exist on a smaller file system */
    if (stat(disk, &mounted) || stat("/", &root) || mounted.st_dev == root.st_dev) return 0;
    if (statvfs(disk, &space) || (space.f_flag & ST_RDONLY)) return 0;
    if ((unsigned long long)space.f_bavail * space.f_frsize < DISK_FREE_BYTES) return 0;
    return folder_made(folder);
}

void disk_new_session(const char* folder) {
    char from[200], to[200];
    int session;
    size_t part;
    for (session = sessions; session > 0; --session) {
        for (part = 0; part < sizeof parts / sizeof parts[0]; ++part) {
            name(from, sizeof from, folder, session, parts[part]);
            name(to, sizeof to, folder, session + 1, parts[part]);
            if (session == sessions) unlink(from);
            else rename(from, to);
        }
    }
}

static long size_of(const char* path) {
    struct stat s;
    return lstat(path, &s) ? 0 : S_ISREG(s.st_mode) ? (long)s.st_size : -1;
}

int disk_append(const char* folder, const char* text, size_t size) {
    char path[200], mid[200], end[200];
    long there;
    int fd, ok;
    name(path, sizeof path, folder, 1, parts[0]);
    there = size_of(path);
    if (there < 0) return 0;
    name(end, sizeof end, folder, 1, parts[2]);
    if (there + (long)size > begin_bytes || size_of(end)) {
        memcpy(path, end, sizeof path);
        there = size_of(path);
        if (there < 0) return 0;
        if (there && there + (long)size > part_bytes) {
            name(mid, sizeof mid, folder, 1, parts[1]);
            if (rename(path, mid)) return 0;
        }
    }
    fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd < 0) return 0;
    /* no fsync: it makes QNX hold up everyone else who uses this disk */
    ok = write(fd, text, size) == (ssize_t)size;
    return close(fd) == 0 && ok;
}
