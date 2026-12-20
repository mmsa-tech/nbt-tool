// SPDX-License-Identifier: GPL-3.0-only
// the Tuning Health plugin: the Sport page with the Health screen and its files
#include "apps/tuning-health/page/screen.hpp"
#include "apps/tuning-health/ram_files.h"
#include "apps/tuning-health/home.h"

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(HEALTH_HOME, "libTuningHealth.so", RAM3_HEALTH_WANT,
    RAM3_HEALTH_DID, RAM3_HEALTH_LOADED, RAM3_HEALTH_PAGE_LOG, RAM3_HEALTH_READER_LOG, "tuning-health");

extern "C" {
__attribute__((visibility("default"))) sport_page::Descriptor pluginAppInfo =
    {1, 1, "TuningHealth", "NBT-Project", sport_page::create<sport_page::Health>, sport_page::destroy};
}
