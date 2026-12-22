// SPDX-License-Identifier: GPL-3.0-only
// one installed reader process and its matching RAM records
#ifndef APPS_FAULT_CODES_PAGE_READER_HPP
#define APPS_FAULT_CODES_PAGE_READER_HPP

#include "apps/fault-codes/page/records.hpp"
#include <sys/types.h>

namespace faults {
enum ReaderEvent { unchanged, timed_out, invalid_result, result_ready };

class Reader {
public:
    explicit Reader(uint64_t seed);
    bool start(Kind kind, Unit unit, unsigned address, uint64_t now, uint64_t until = 0);
    // a clear still waiting to be sent stops at once when the car moves or the page closes
    void revoke(uint64_t now);
    ReaderEvent poll(uint64_t now);
    bool progress(Progress& out) const;
    uint64_t started() const { return started_; }
    bool running() const { return child_ > 0; }

    Operation operation;
    Result result;

private:
    pid_t child_;
    uint64_t started_;
    bool expired_;
};
}
#endif
