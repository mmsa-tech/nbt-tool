// SPDX-License-Identifier: GPL-3.0-only
// fault descriptions resolved for one unit and diagnostic index
#ifndef FAULTS_TEXTS_HPP
#define FAULTS_TEXTS_HPP

#include "apps/fault-codes/reader/timing.hpp"
#include <map>
#include <string>

namespace faults {

typedef std::map<unsigned, std::string> Texts;
Texts lookup(const std::string& path, unsigned unit, const Reply& reply, Millis deadline_ms);

}

#endif
