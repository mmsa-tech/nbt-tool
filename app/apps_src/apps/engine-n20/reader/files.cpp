// SPDX-License-Identifier: GPL-3.0-only
// the Engine N20 reader table: MEVD17.2.4 DIDs in the order of page/engine.hpp, unless an install wrote
// a channels file for another DME
#include "apps/engine-n20/home.h"
#include "apps/engine-n20/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_ENGINE_LOCK, RAM3_ENGINE_WANT, RAM3_ENGINE_DID, RAM3_ENGINE_DID ".new",
                                   ENGINE_CHANNELS};

const sport::Channel sport::channels[] = {
    {0x12, 0x4B23, 2}, {0x12, 0x4B32, 2}, {0x12, 0x4B31, 2}, {0x12, 0x4B25, 2},
    {0x12, 0x4A49, 2}, {0x12, 0x4A4D, 2}, {0x12, 0x4A4A, 2}, {0x12, 0x4A4C, 2},
    {0x12, 0x59F3, 2}, {0x12, 0x59F7, 2}, {0x12, 0x59F1, 2}, {0x12, 0x59F5, 2},
    {0x12, 0x4602, 2}, {0x12, 0x4603, 2}, {0x12, 0x5807, 2}, {0x12, 0x5806, 2}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
