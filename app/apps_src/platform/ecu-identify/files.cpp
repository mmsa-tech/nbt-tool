// SPDX-License-Identifier: GPL-3.0-only
// the identification reader: F150 of each control unit a DID profile can depend on, read once per run
#include "platform/ecu-identify/ram_files.h"
#include "platform/sport-reader/sport-reader.h"

const sport::Files sport::files = {RAM3_IDENTIFY_LOCK, RAM3_IDENTIFY_WANT, RAM3_IDENTIFY_DID, RAM3_IDENTIFY_DID ".new",
                                   NULL};

// engine, gearbox, transfer case, DSC and the dynamics manager; the reply width depends on the unit
const sport::Channel sport::channels[] = {
    {0x12, 0xF150, 0}, {0x18, 0xF150, 0}, {0x19, 0xF150, 0}, {0x29, 0xF150, 0}, {0x1C, 0xF150, 0}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];
