<!-- SPDX-License-Identifier: GPL-3.0-only -->
# Session log

What a page did and what went wrong, kept across restarts of the head unit. A page must never wait for it.

| Part | What it does |
|---|---|
| `session-log.hpp` | The page's side. `say` copies a line into a 32 KB ring in shared memory. When the ring is full, or the page said more than 8 KB in this minute, the line is left out and counted |
| `ring.h` | The ring between the page and the program |
| `nbt_log.c` | A small program that every app brings along. The page starts it two seconds after it is opened for the first time, from a thread nobody waits for. It runs below the threads that handle iDrive's events and needs a few milliseconds of CPU per minute. It is the only one that writes files |
| `lines.c` | The log in memory, `/fs/ram3/<app>-page.log`, up to 64 KB and as much again in `.old`. The reader's messages are in it too |
| `disk.c` | The last five sessions on the hard disk, in `/mnt/share/nbt-logs-<app>` |

A session is one start of the head unit. `session-1.log` is the latest. Its first 128 KB stay, the newest lines alternate
between two further files of about 64 KB, so five sessions of one app take at most about 1.3 MB. The disk is written ten
seconds after the first line and then at most once a minute, or 30 seconds after the last time once a page is quiet.
With nothing new it is not touched. Nothing is written when less than 64 MB are free or the disk is not there. The program
never asks QNX to flush the disk, because that would hold up everyone else who uses it. A power cut can therefore cost
about the last minute.

## What a page writes

`platform/idrive/page_watch.hpp` follows each refresh and looks at it from a second thread every half second.

| Line | Meaning |
|---|---|
| `on time for 30 s: 198 refreshes, longest gap 161 ms ...` | The page refreshes as it should. Every 30 seconds, with the events per property and the age of the last one |
| `... MISSING torque 0/8123` | The page refreshes, but this property does not come |
| `TROUBLE in 5 s: ...` | The same counts, after five seconds, when something was late, refused or missing |
| `STUCK in model 203 for 1002 ms, last data 140 ms ago` | iDrive does not return from this call |
| `STUCK without a refresh for 5000 ms: iDrive does not run it, ...` | The page asked for its next refresh, and iDrive does not run it |
| `page loop stood still for 2310 ms: timer late 3, iDrive queue 2290, ...` | It goes on again, and where the time went |

The lines carry the seconds since the head unit started. The first line of the program gives the car's clock once.
A line never holds a position, an odometer reading or anything else that identifies the car.
