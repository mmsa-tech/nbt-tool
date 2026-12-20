// SPDX-License-Identifier: GPL-3.0-only
// monotonic operation limits and the nonrenewable pending deadline
#ifndef FAULTS_TIMING_HPP
#define FAULTS_TIMING_HPP

#include "apps/fault-codes/reader/protocol.hpp"
#include <algorithm>
#include <errno.h>
#include <time.h>

namespace faults {

typedef long long Millis;
enum { kReplyMs = 2000, kPendingMs = 5000, kSpacingMs = 250, kReadMs = 60000,
       kClearSendMs = 2000, kClearMs = 30000, kWatchdogMs = 90000 };

inline Millis nowMs() {
    struct timespec time;
    if (clock_gettime(CLOCK_MONOTONIC, &time)) return -1;
    return Millis(time.tv_sec) * 1000 + time.tv_nsec / 1000000;
}

inline bool clearLate(Millis started_ms, Millis at_ms) {
    return started_ms < 0 || at_ms < started_ms || at_ms - started_ms > kClearSendMs;
}

inline void sleepUntil(Millis end_ms) {
    for (Millis now_ms = nowMs(); now_ms >= 0 && now_ms < end_ms; now_ms = nowMs()) {
        const Millis left_ms = end_ms - now_ms;
        const struct timespec delay = {long(left_ms / 1000), long(left_ms % 1000) * 1000000L};
        if (nanosleep(&delay, NULL) != 0 && errno != EINTR) return;
    }
}

class ReplyWindow {
public:
    ReplyWindow(Millis start_ms, Millis stop_ms)
        : stop_ms_(stop_ms), due_ms_(std::min(start_ms + kReplyMs, stop_ms)), pending_(false) {}
    Millis due() const { return due_ms_; }
    bool advance(const Reply& reply, Millis at_ms) {
        if (reply.state != kPending || at_ms >= due_ms_) return false;
        if (!pending_) due_ms_ = std::min(at_ms + kPendingMs, stop_ms_);
        pending_ = true;
        return true;
    }

private:
    Millis stop_ms_, due_ms_;
    bool pending_;
};

}

#endif
