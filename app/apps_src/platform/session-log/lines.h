/* SPDX-License-Identifier: GPL-3.0-only
 * the log in memory: the page's, the reader's and nbt_log's own lines in the order in which they came */
#ifndef PLATFORM_SESSION_LOG_LINES_H
#define PLATFORM_SESSION_LOG_LINES_H
#include "platform/session-log/ring.h"
#include <stddef.h>

struct lines {
    const char *page_log, *reader_log;
    long saved;                            /* how much of the page log is on the disk */
    long old_saved;                        /* the same for the full one before it, -1 when nothing is missing */
    long read;                             /* how much of the reader's log was taken */
    unsigned long long first_ms, last_ms;  /* the oldest line that is not on the disk, and the last line of all */
};

unsigned long long now_ms(void);
/* the car's clock, and which installation this is: home is the app's folder */
void lines_start(struct lines*, const char* home);
void lines_page(struct lines*, struct nbt_log_ring*);
void lines_reader(struct lines*);
void lines_say(struct lines*, const char* message);
/* whether the disk lacks something; while starting, the page writes to its log itself */
int lines_unsaved(struct lines*);
/* gives what the disk lacks to append, which returns 0 when it could not be written */
int lines_save(struct lines*, const char* folder, int (*append)(const char* folder, const char* text, size_t size));
#endif
