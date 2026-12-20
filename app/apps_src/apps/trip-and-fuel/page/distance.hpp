// SPDX-License-Identifier: GPL-3.0-only
// the trip distance: one answer from the cluster per visit, then the kilometres the odometer adds
#ifndef APPS_TRIP_AND_FUEL_PAGE_DISTANCE_HPP
#define APPS_TRIP_AND_FUEL_PAGE_DISTANCE_HPP
#include "apps/trip-and-fuel/distance_record.hpp"
#include "apps/trip-and-fuel/ram_files.h"
#include "platform/idrive/page_runtime.hpp"

namespace trip {
class Distance {
public:
    Distance() : since_(0), trip_(-1), start_(-1), last_(-1) {}

    // the program starts after the first call, so an older record belongs to an earlier visit
    void poll(uint64_t ms, const char* path = RAM3_TRIP_DISTANCE) {
        const unsigned patience_ms = 20000;
        if (!since_) since_ = ms;
        if (trip_ >= 0 || ms - since_ > patience_ms) return;
        char line[40];
        const int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) return;
        const ssize_t size = read(fd, line, sizeof line - 1);
        close(fd);
        if (size <= 0) return;
        line[size] = 0;
        trip_ = parse(line, since_);
        start_ = last_;
    }

    void odometer(int km) {
        last_ = km;
        if (start_ < 0) start_ = km;
    }

    bool known() const { return trip_ >= 0; }
    int km() const { return trip_ + (last_ > start_ ? last_ - start_ : 0); }

private:
    uint64_t since_;
    int trip_, start_, last_;
};
}
#endif
