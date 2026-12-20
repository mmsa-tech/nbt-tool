// SPDX-License-Identifier: GPL-3.0-only
// per-metric output and bounded diagnostics
#ifndef PLATFORM_SPORT_READER_RECORDS_HPP
#define PLATFORM_SPORT_READER_RECORDS_HPP

#include "platform/sport-reader/demand.hpp"
#include "platform/sport-reader/sport-reader.h"
#include "platform/sport-reader/nrc.hpp"
#include <time.h>

namespace sport {

// kSilent and kHeadUnitRefused end a one-shot read whose control unit gave no answer
enum Status { kOk = 0, kUsage = 2, kLink = 3, kRegistry = 4, kExchange = 5, kLocal = 6, kLocked = 7, kSilent = 8,
              kHeadUnitRefused = 9 };
enum { kGapMs = 250, kReplyMs = 2000, kPendingMs = 5000 };

struct Event {
    unsigned index, id, raw, bytes, nrc;
    long long elapsed_ms;
    const char* error;
    Event() : index(0), id(0), raw(0), bytes(0), nrc(0), elapsed_ms(0), error(NULL) {}
};

struct Samples {
    long long time_ms[maxChannels];
    unsigned raw[maxChannels], refused;

    Samples() : time_ms(), raw(), refused(0) {}

    bool retain(unsigned mask) {
        bool changed = false;
        for (unsigned i = 0; i < channelCount; ++i) {
            if (!(mask & bit(i)) && time_ms[i]) {
                time_ms[i] = 0;
                raw[i] = 0;
                changed = true;
            }
        }
        return changed;
    }

    int format(char* data, size_t capacity) const {
        int used = snprintf(data, capacity, SPORT_DID_VERSION "%u", refused);
        if (used < 0 || size_t(used) >= capacity) return -1;
        for (unsigned i = 0; i < channelCount; ++i) {
            const int n = snprintf(data + used, capacity - used, " %lld %u", time_ms[i], raw[i]);
            if (n < 0 || size_t(n) >= capacity - used) return -1;
            used += n;
        }
        if (size_t(used + 2) > capacity) return -1;
        data[used++] = '\n';
        data[used] = 0;
        return used;
    }
};

class Diagnostics {
public:
    Diagnostics() : reported_(0) {}

    void log(FILE* stream, const Event& event, Status status) {
        const unsigned ecu = channel(event.index).ecu;
        if (status == kOk && event.error && event.nrc) {
            // the control unit refused one value: only that channel stops for this reader
            stamp(stream);
            fprintf(stream, "diag refused ecu=%02X did=%04X nrc=%02X name=%s elapsed_ms=%lld "
                    "action=disable_channel\n", ecu, event.id, event.nrc, nrcName(event.nrc), event.elapsed_ms);
            return;
        }
        if (status != kOk || event.error) {
            stamp(stream);
            fprintf(stream, "diag failed status=%s ecu=%02X did=%04X reason=%s nrc=%02X name=%s "
                    "elapsed_ms=%lld\n", statusName(status), ecu, event.id, event.error ? event.error : "unknown",
                    event.nrc, event.nrc ? nrcName(event.nrc) : "na", event.elapsed_ms);
            return;
        }
        const unsigned flag = bit(event.index);
        if (!event.bytes || (reported_ & flag)) return;
        stamp(stream);
        fprintf(stream, "diag reply ecu=%02X did=%04X bytes=%u raw=%u elapsed_ms=%lld first=yes\n",
                ecu, event.id, event.bytes, event.raw, event.elapsed_ms);
        reported_ |= flag;
    }

private:
    // the collector stamps a reader line when it takes it in, up to five seconds late, so each line carries the
    // moment it happened on the page's clock
    static void stamp(FILE* stream) {
        struct timespec now;
        if (clock_gettime(CLOCK_MONOTONIC, &now)) now.tv_sec = now.tv_nsec = 0;
        fprintf(stream, "nbt_sport at=%ld.%03ld ", long(now.tv_sec), long(now.tv_nsec / 1000000));
    }

    unsigned reported_;
};

}

#endif
