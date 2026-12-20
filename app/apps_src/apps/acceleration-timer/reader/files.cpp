// SPDX-License-Identifier: GPL-3.0-only
// the RAM files the Acceleration reader shares with its page; the lock is the one every reader takes
#include "apps/acceleration-timer/home.h"
#include "apps/acceleration-timer/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_TIMER_LOCK, RAM3_TIMER_WANT, RAM3_TIMER_DID, RAM3_TIMER_DID ".new",
                                   TIMER_CHANNELS};

const sport::Channel sport::channels[] = {
    {0x12, 0x4807, 2}, {0x12, 0x4AB1, 2}, {0x12, 0x4300, 1}, {0x12, 0x4402, 2}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
