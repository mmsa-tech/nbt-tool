/* SPDX-License-Identifier: GPL-3.0-only
 * the ring when it is full and when its counts wrap, the order and the limits of the files on the disk */
#define DISK_FREE_BYTES 1
#include "platform/session-log/disk.c"
#include "platform/session-log/lines.h"
#include <assert.h>
#include <stdlib.h>

static struct nbt_log_ring ring;
static char big[64 * 1024];

static void test_ring(void) {
    char out[nbt_log_space];
    unsigned lines = 0;
    assert(!nbt_log_take(&ring, out, sizeof out));
    while (nbt_log_put(&ring, big, 400)) ++lines;
    assert(lines == nbt_log_space / 400 && ring.dropped == 1);
    assert(nbt_log_take(&ring, out, 1000) == 1000 && nbt_log_put(&ring, "line\n", 5));
    ring.written = ring.taken = 0xfffffffeu;
    assert(nbt_log_put(&ring, "abcdef", 6) && ring.written == 4 && nbt_log_take(&ring, out, 100) == 6);
    assert(!memcmp(out, "abcdef", 6));
    ring.taken = 100;
    assert(!nbt_log_take(&ring, out, 100) && ring.taken == ring.written);
}

static long length(const char* folder, const char* file) {
    char path[300];
    struct stat s;
    snprintf(path, sizeof path, "%s/%s", folder, file);
    return stat(path, &s) ? -1 : (long)s.st_size;
}

static void test_disk(const char* folder) {
    int i;
    for (i = 0; i < 7; ++i) {
        disk_new_session(folder);
        assert(disk_append(folder, big, (size_t)i + 1));
    }
    assert(length(folder, "session-1.log") == 7 && length(folder, "session-5.log") == 3);
    assert(length(folder, "session-6.log") == -1);
    /* the beginning stays, and nothing is added to it once later lines are in another file */
    assert(disk_append(folder, big, 60000) && disk_append(folder, big, 60000) && disk_append(folder, big, 30000));
    assert(length(folder, "session-1.log") == 120007 && length(folder, "session-1-end.log") == 30000);
    assert(disk_append(folder, "x", 1) && length(folder, "session-1-end.log") == 30001);
    assert(disk_append(folder, big, 40000) && length(folder, "session-1-mid.log") == 30001);
    assert(disk_append(folder, big, 40000) && length(folder, "session-1-mid.log") == 40000);
    assert(length(folder, "session-1.log") == 120007);
    disk_new_session(folder);
    assert(length(folder, "session-2-mid.log") == 40000 && length(folder, "session-1-mid.log") == -1);
}

static char disk[300 * 1024];
static size_t on_disk;
static int keep(const char* folder, const char* text, size_t size) {
    (void)folder;
    memcpy(disk + on_disk, text, size);
    on_disk += size;
    disk[on_disk] = 0;
    return 1;
}

static void test_lines(const char* folder) {
    static struct lines lines;
    char log[300], reader[300];
    FILE* file;
    int i, count;
    snprintf(log, sizeof log, "%s/page.log", folder);
    snprintf(reader, sizeof reader, "%s/reader.log", folder);
    lines.page_log = log;
    lines.reader_log = reader;
    lines.old_saved = -1;
    file = fopen(log, "w");
    fputs("the page wrote this while it started\n", file);
    fclose(file);
    file = fopen(reader, "w");
    fputs("one\ntwo\nhal", file);
    fclose(file);
    lines_start(&lines, folder);
    lines_reader(&lines);
    assert(lines_unsaved(&lines) && lines_save(&lines, folder, keep) && !lines_unsaved(&lines));
    assert(strstr(disk, "while it started\n") && strstr(disk, "car's clock") && !strstr(disk, " armed"));
    assert(strstr(disk, "reader: one\n") && strstr(disk, "reader: two\n") && !strstr(disk, "hal"));
    file = fopen(reader, "a");
    fputs("f\n", file);
    fclose(file);
    on_disk = 0;
    lines_reader(&lines);
    assert(lines_save(&lines, folder, keep) && strstr(disk, "reader: half\n") && !strstr(disk, "one"));
    /* what went into the full log before the save is not lost */
    on_disk = 0;
    for (i = 0; i < 2500; ++i) lines_say(&lines, "a line that repeats");
    assert(length(folder, "page.log") <= 66 * 1024 && length(folder, "page.log.old") <= 66 * 1024);
    assert(lines_save(&lines, folder, keep) && !lines_unsaved(&lines));
    for (i = 0, count = 0; disk[i]; ++i) count += disk[i] == '\n';
    assert(count == 2500);
}

int main(void) {
    char folder[] = "/tmp/session-log-XXXXXX";
    char command[100];
    memset(big, 'a', sizeof big);
    assert(mkdtemp(folder));
    assert(!disk_ready("/proc/none/all/app"));
    test_ring();
    test_disk(folder);
    test_lines(folder);
    snprintf(command, sizeof command, "rm -r '%s'", folder);
    assert(!system(command));
    puts("Session log ring, files and lines passed");
    return 0;
}
