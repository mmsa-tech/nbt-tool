// SPDX-License-Identifier: GPL-3.0-only
// the shared page harness with the Boost screen, reading scales.cfg from the test folder
#ifndef APPS_BOOST_SPORT_PAGE_TEST_BOOST_HOST_HPP
#define APPS_BOOST_SPORT_PAGE_TEST_BOOST_HOST_HPP
#include "platform/sport-page/test_hmi_host.hpp"
#define SPORT_HOME "."
#include "apps/boost-sport/page/boost.hpp"

TEST_SPORT_FILES("libBoostSport.so", "test-sport");
#endif
