// SPDX-License-Identifier: GPL-3.0-only
// the Acceleration Timer plugin: the Sport page with the Acceleration screen and its files
#include "apps/acceleration-timer/page/runs.hpp"
#include "apps/acceleration-timer/ram_files.h"
#include "apps/acceleration-timer/home.h"

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(TIMER_HOME, "libAccelerationTimer.so", RAM3_TIMER_WANT,
    RAM3_TIMER_DID, RAM3_TIMER_LOADED, RAM3_TIMER_PAGE_LOG, RAM3_TIMER_READER_LOG, "acceleration-timer");

extern "C" {
__attribute__((visibility("default"))) sport_page::Descriptor pluginAppInfo =
    {1, 1, "AccelerationTimer", "NBT-Project", sport_page::create<sport_page::Runs>, sport_page::destroy};
}
