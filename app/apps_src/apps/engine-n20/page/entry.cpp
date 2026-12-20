// SPDX-License-Identifier: GPL-3.0-only
// the Engine N20 plugin: the Sport page with the engine screen and its files
#include "apps/engine-n20/page/screen.hpp"
#include "apps/engine-n20/ram_files.h"
#include "apps/engine-n20/home.h"

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(ENGINE_HOME, "libEngineN20.so", RAM3_ENGINE_WANT,
    RAM3_ENGINE_DID, RAM3_ENGINE_LOADED, RAM3_ENGINE_PAGE_LOG, RAM3_ENGINE_READER_LOG, "engine-n20");

extern "C" {
__attribute__((visibility("default"))) sport_page::Descriptor pluginAppInfo =
    {1, 1, "EngineN20", "NBT-Project", sport_page::create<sport_page::Engine>, sport_page::destroy};
}
