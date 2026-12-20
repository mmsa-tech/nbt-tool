// SPDX-License-Identifier: GPL-3.0-only
// one-shot reads: a fixed mask instead of the page's want file, one record on the saved standard output
#include "platform/sport-reader/once.hpp"
#include "platform/sport-reader/files.hpp"

namespace sport {
namespace {

enum { kOnceMs = 15000, kDrainMs = 2000 };

void hold(long long ms) { usleep(useconds_t(ms * 1000)); }

bool emit(int out, const Samples& samples) {
    char line[recordBytes];
    const int n = samples.format(line, sizeof line);
    return n > 0 && write(out, line, size_t(n)) == n;
}

// a reply that never came may still arrive: keep the lock so it cannot reach the next reader
Status failed(Status status, const Event& event) {
    if (event.error && !strcmp(event.error, "timeout")) {
        hold(kDrainMs);
        return kSilent;
    }
    if (event.error && !strcmp(event.error, "hu-nrc")) {
        hold(kGapMs + 1);
        return kHeadUnitRefused;
    }
    return status;
}

}

Status readOnce(Transport& tunnel, unsigned mask, int out, const volatile sig_atomic_t* stop) {
    const long long start_ms = nowMs();
    if (start_ms < 0) return kLocal;
    if (!tunnel.start(stop, mask)) return kLink;
    Samples samples;
    Diagnostics diagnostics;
    while (!*stop) {
        Event event;
        bool updated;
        const Status status = tunnel.poll(mask, samples, updated, event);
        if (status != kOk || updated) diagnostics.log(stderr, event, status);
        if (status != kOk) return failed(status, event);
        if (complete(samples, mask)) {
            // the next reader starts no sooner than the minimum gap after this exchange
            hold(kGapMs + 1);
            // a duplicate reply or a lost link during the wait makes the record doubtful
            Event late;
            const Status after = tunnel.settled(late);
            if (after != kOk) {
                diagnostics.log(stderr, late, after);
                return after;
            }
            return emit(out, samples) ? kOk : kLocal;
        }
        const long long now_ms = nowMs();
        if (now_ms < 0 || now_ms - start_ms >= kOnceMs) {
            hold(kDrainMs);
            return kSilent;
        }
        usleep(10000);
    }
    return kLocal;
}

}
