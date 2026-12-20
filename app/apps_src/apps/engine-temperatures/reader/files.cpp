// SPDX-License-Identifier: GPL-3.0-only
// the RAM files the Temperatures reader shares with its page; the lock is the one every reader takes
#include "apps/engine-temperatures/home.h"
#include "apps/engine-temperatures/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_TEMP_LOCK, RAM3_TEMP_WANT, RAM3_TEMP_DID, RAM3_TEMP_DID ".new",
                                   TEMP_CHANNELS};

const sport::Channel sport::channels[] = {
    {0x12, 0x580F, 1}, {0x18, 0xDA12, 2}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
