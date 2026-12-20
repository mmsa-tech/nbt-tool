// SPDX-License-Identifier: GPL-3.0-only
// the RAM files the Performance reader shares with its page
#include "apps/boost-sport/home.h"
#include "apps/boost-sport/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_SPORT_LOCK, RAM3_SPORT_WANT, RAM3_SPORT_DID, RAM3_SPORT_DID ".new",
                                   SPORT_CHANNELS};

const sport::Channel sport::channels[] = {
    {0x12, 0x4807, 2}, {0x12, 0x4AB1, 2}, {0x12, 0x4300, 1}, {0x12, 0x4402, 2}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
