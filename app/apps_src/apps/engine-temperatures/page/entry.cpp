// SPDX-License-Identifier: GPL-3.0-only
// the Temperatures plugin: the Sport page with the Temperatures screen and its files
#include "apps/engine-temperatures/page/temperatures.hpp"
#include "apps/engine-temperatures/ram_files.h"
#include "apps/engine-temperatures/home.h"

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(TEMP_HOME, "libTemperatures.so", RAM3_TEMP_WANT,
    RAM3_TEMP_DID, RAM3_TEMP_LOADED, RAM3_TEMP_PAGE_LOG, RAM3_TEMP_READER_LOG, "temperatures");

extern "C" {
__attribute__((visibility("default"))) sport_page::Descriptor pluginAppInfo =
    {1, 1, "Temperatures", "NBT-Project", sport_page::create<sport_page::Temperatures>, sport_page::destroy};
}
