// SPDX-License-Identifier: GPL-3.0-only
// the Trip and Fuel plugin: the Sport page with the Trip and Fuel screen and its files
#include "apps/trip-and-fuel/page/trip.hpp"
#include "apps/trip-and-fuel/home.h"
#include "apps/trip-and-fuel/ram_files.h"

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(TRIP_HOME, "libTripAndFuel.so", RAM3_TRIP_WANT,
    RAM3_TRIP_DID, RAM3_TRIP_LOADED, RAM3_TRIP_PAGE_LOG, RAM3_TRIP_READER_LOG, "trip-and-fuel");

extern "C" {
__attribute__((visibility("default"))) sport_page::Descriptor pluginAppInfo =
    {1, 1, "TripAndFuel", "NBT-Project", sport_page::create<sport_page::Trip>, sport_page::destroy};
}
