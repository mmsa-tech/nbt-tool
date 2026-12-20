// SPDX-License-Identifier: GPL-3.0-only
// fixed read-only channels in the order used by the xDrive page
#include "apps/xdrive/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_XDRIVE_LOCK, RAM3_XDRIVE_WANT, RAM3_XDRIVE_DID, RAM3_XDRIVE_DID ".new",
                                   NULL};

const sport::Channel sport::channels[] = {
    {0x29, 0xF150, 0}, {0x19, 0xF150, 0}, {0x18, 0xF150, 0},
    {0x29, 0xDBE1, 1}, {0x19, 0x4002, 4}, {0x19, 0x4003, 3}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
