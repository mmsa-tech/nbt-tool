// SPDX-License-Identifier: GPL-3.0-only
// the RAM files the Health reader shares with its page; the lock is the one every reader takes
#include "apps/tuning-health/home.h"
#include "apps/tuning-health/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_HEALTH_LOCK, RAM3_HEALTH_WANT, RAM3_HEALTH_DID, RAM3_HEALTH_DID ".new",
                                   HEALTH_CHANNELS};

const sport::Channel sport::channels[] = {
    {0x12, 0x4205, 2}, {0x12, 0x4AB0, 2}, {0x12, 0x58EF, 2}, {0x12, 0x4AC4, 2},
    {0x12, 0x582C, 2}, {0x12, 0x5816, 2}, {0x12, 0x580F, 1}, {0x12, 0x4201, 2}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
