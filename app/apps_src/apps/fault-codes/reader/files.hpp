// SPDX-License-Identifier: GPL-3.0-only
// reader RAM records and the shared diagnostic lock
#ifndef FAULTS_FILES_HPP
#define FAULTS_FILES_HPP

#include "apps/fault-codes/reader/timing.hpp"
#include <string>

namespace faults {

enum { kLockWaitMs = 25000, kLockRetryMs = 500, kLogBytes = 64 * 1024 };

struct Operation {
    std::string id, action, target;
    unsigned unit;
    // a clear: the page's monotonic deadline for sending it, from the press and the stationary readings
    Millis until_ms;
    Operation() : unit(0), until_ms(-1) {}
    bool clear() const { return action == "clear"; }
    std::string header() const;
};

bool publish(const char* path, const std::string& record);
bool progress(const char* path, const Operation& op, unsigned unit, const char* step);
int lockReader(const char* path, Millis deadline_ms, bool& busy,
               const Operation* op = NULL, const char* progress_path = NULL);
std::string outcome(const Reply& reply, bool clearing);
std::string clearRecord(unsigned unit, const Reply& reply);
std::string unitRecord(unsigned unit, const Reply& reply, const std::string& folder, Millis deadline_ms);
void logReply(const char* path, const Operation& op, unsigned unit, unsigned service,
              Millis start_ms, const Reply& reply);

}

#endif
