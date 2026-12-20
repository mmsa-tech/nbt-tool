/* SPDX-License-Identifier: GPL-3.0-only
 * writes the lines to the log in memory and hands what is new there to the disk */
#include "platform/session-log/lines.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

enum { memory_bytes = 64 * 1024, chunk = 4096 };

unsigned long long now_ms(void) {
    struct timespec now = {0, 0};
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (unsigned long long)now.tv_sec * 1000 + (unsigned)(now.tv_nsec / 1000000);
}

static long size_of(const char* path) {
    struct stat own;
    return stat(path, &own) ? 0 : (long)own.st_size;
}

static void old_name(char* path, size_t size, const struct lines* lines) {
    snprintf(path, size, "%s.old", lines->page_log);
}

/* a full log becomes the .old one */
static void add(struct lines* lines, const char* text, size_t size) {
    char old[160];
    int fd;
    const long there = size_of(lines->page_log);
    lines->last_ms = now_ms();
    old_name(old, sizeof old, lines);
    if (there > memory_bytes) {
        /* a log that cannot be moved aside takes no more lines */
        if (rename(lines->page_log, old)) return;
        lines->old_saved = lines->saved < there ? lines->saved : -1;
        lines->saved = 0;
    }
    fd = open(lines->page_log, O_WRONLY | O_CREAT | O_APPEND, 0644);
    if (fd < 0) return;
    if (write(fd, text, size) < 0) { /* the memory disk is full, so these lines are lost */ }
    close(fd);
}

void lines_say(struct lines* lines, const char* message) {
    char text[300];
    const unsigned long long now = now_ms();
    const int size = snprintf(text, sizeof text, "%u.%03u %s\n", (unsigned)(now / 1000), (unsigned)(now % 1000),
                              message);
    if (size > 0 && size < (int)sizeof text) add(lines, text, (size_t)size);
}

void lines_start(struct lines* lines, const char* home) {
    static const char* const marks[] = {"armed", "attempt", "disabled", "proven", "active", "drawing", "displayed"};
    char text[200], path[200];
    size_t used, i;
    const time_t now = time(NULL);
    struct tm parts;
    struct stat own;
    memset(&parts, 0, sizeof parts);
    gmtime_r(&now, &parts);
    used = strftime(text, sizeof text, "log: the car's clock says %Y-%m-%d %H:%M:%S, installed files:", &parts);
    for (i = 0; i < sizeof marks / sizeof marks[0]; ++i) {
        snprintf(path, sizeof path, "%s/%s", home, marks[i]);
        if (!lstat(path, &own)) used += (size_t)snprintf(text + used, sizeof text - used, " %s", marks[i]);
    }
    lines_say(lines, text);
}

void lines_page(struct lines* lines, struct nbt_log_ring* ring) {
    char text[chunk];
    uint32_t size;
    while ((size = nbt_log_take(ring, text, sizeof text)) > 0) add(lines, text, size);
}

/* a reader appends to its own log, so cutting it to nothing once it was taken keeps it small */
void lines_reader(struct lines* lines) {
    char text[chunk + 1], line[300], *start, *end;
    const long there = size_of(lines->reader_log);
    ssize_t size;
    int fd;
    if (there == lines->read) return;
    if (there < lines->read) lines->read = 0;
    fd = open(lines->reader_log, O_RDONLY);
    if (fd < 0) return;
    size = pread(fd, text, chunk, lines->read);
    close(fd);
    if (size <= 0) return;
    text[size] = 0;
    for (start = text; (end = strchr(start, '\n')) != NULL; start = end + 1) {
        *end = 0;
        snprintf(line, sizeof line, "reader: %.240s", start);
        lines_say(lines, line);
    }
    if (start == text && size == chunk) start = text + size;
    lines->read += start - text;
    if (lines->read > memory_bytes && lines->read == there && !truncate(lines->reader_log, 0)) lines->read = 0;
}

int lines_unsaved(struct lines* lines) {
    const long there = size_of(lines->page_log);
    if (lines->old_saved < 0 && there == lines->saved) return 0;
    if (!lines->first_ms) lines->first_ms = now_ms();
    return 1;
}

static int save_from(const char* path, long* from, const char* folder,
                     int (*append)(const char*, const char*, size_t)) {
    static char text[2 * memory_bytes];
    ssize_t size;
    const int fd = open(path, O_RDONLY);
    if (fd < 0) return 0;
    if (size_of(path) < *from) *from = 0;
    size = pread(fd, text, sizeof text, *from);
    close(fd);
    if (size < 0 || (size > 0 && !append(folder, text, (size_t)size))) return 0;
    *from += size;
    return 1;
}

int lines_save(struct lines* lines, const char* folder, int (*append)(const char*, const char*, size_t)) {
    char old[160];
    old_name(old, sizeof old, lines);
    if (lines->old_saved >= 0 && !save_from(old, &lines->old_saved, folder, append)) return 0;
    lines->old_saved = -1;
    if (!save_from(lines->page_log, &lines->saved, folder, append)) return 0;
    lines->first_ms = 0;
    return 1;
}
