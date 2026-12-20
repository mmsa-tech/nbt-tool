// SPDX-License-Identifier: GPL-3.0-only
// the cluster's trip distance: the reply, the record of one visit and the kilometres driven since
#include "apps/trip-and-fuel/page/distance.hpp"
#include <assert.h>

using namespace trip;

static void record(uint64_t ms, int km) {
    char line[40];
    const int size = format(line, sizeof line, ms, km);
    const int fd = open("trip-record", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    assert(size > 0 && fd >= 0 && write(fd, line, size) == size && !close(fd));
}

static void messages() {
    const uint8_t reply[] = {0, 0, 0, 93, 11, 0x10, 0x26, 0, 0};
    assert(trip::distance(reply, sizeof reply) == 4134 && trip::distance(reply, 6) == -1);
    const uint8_t none[] = {0, 0, 0, 0, 0, 0xFF, 0xFF, 0, 0};
    assert(trip::distance(none, sizeof none) == -1 && trip::distance(0, 9) == -1);
    assert(parse("T1 500 4134\n", 500) == 4134 && parse("T1 499 4134\n", 500) == -1);
    assert(parse("T1 500 4134", 500) == -1 && parse("T1 500 65534\n", 500) == -1 && parse("", 0) == -1);
}

static void visits() {
    Distance d;
    unlink("trip-record");
    d.poll(1000, "trip-record");
    d.odometer(41811);
    record(999, 4000);
    d.poll(1150, "trip-record");
    assert(!d.known());
    d.odometer(41812);
    record(1200, 4134);
    d.poll(1300, "trip-record");
    assert(d.known() && d.km() == 4134);
    d.odometer(41815);
    assert(d.km() == 4137);
    record(1400, 9);
    d.poll(1450, "trip-record");
    assert(d.km() == 4137);

    Distance late;
    unlink("trip-record");
    late.poll(1000, "trip-record");
    record(1400, 9);
    late.poll(21001, "trip-record");
    assert(!late.known());
    Distance first;
    first.poll(1400, "trip-record");
    assert(first.km() == 9);
    first.odometer(41815);
    first.odometer(41816);
    assert(first.km() == 10);
    unlink("trip-record");
}

int main() {
    messages();
    visits();
    puts("Trip distance passed");
}
