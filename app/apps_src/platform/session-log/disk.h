/* SPDX-License-Identifier: GPL-3.0-only
 * the last five sessions of one app on the head unit's hard disk, at most 256 KB each */
#ifndef PLATFORM_SESSION_LOG_DISK_H
#define PLATFORM_SESSION_LOG_DISK_H
#include <stddef.h>

/* folder is right on the disk; 0 when the disk is not there, is read-only or is nearly full */
int disk_ready(const char* folder);
/* moves the older sessions up by one and drops the fifth, so that session 1 is free */
void disk_new_session(const char* folder);
int disk_append(const char* folder, const char* text, size_t size);
#endif
