// SPDX-License-Identifier: GPL-3.0-only
// the Performance plugin: the Sport page with the Boost screen and its files
#include "apps/boost-sport/page/boost.hpp"
#include "apps/boost-sport/ram_files.h"

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(SPORT_HOME, "libBoostSport.so", RAM3_SPORT_WANT,
    RAM3_SPORT_DID, RAM3_SPORT_LOADED, RAM3_SPORT_PAGE_LOG, RAM3_SPORT_READER_LOG, "boost-sport");

extern "C" {
__attribute__((visibility("default"))) sport_page::Descriptor pluginAppInfo =
    {1, 1, "BoostSport", "NBT-Project", sport_page::create<sport_page::Boost>, sport_page::destroy};
}
