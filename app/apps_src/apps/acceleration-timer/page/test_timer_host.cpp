// SPDX-License-Identifier: GPL-3.0-only
// verify interval priority, trace resampling, time scales and installed digits
#include "apps/acceleration-timer/page/timer.hpp"
#include <assert.h>

using namespace sport_page;

static void drive() {
    Timer t;
    SportData d = SportData();
    AccelerationState state = AccelerationState();
    t.select(state, d);
    assert(t.at(202) == 55605 && t.at(207) == 55027 && t.at(240) == 55832 && t.at(241) == 55843);
    for (unsigned ms = 0; ms <= 1000; ms += 200) acceleration_sample(&state, ms, 0, true);
    t.select(state, d);
    assert(t.at(202) == 55606 && t.at(205) == 55611 && t.at(213) == 55672);
    for (unsigned n = 1; n <= 25; ++n) acceleration_sample(&state, 1000+200*n, 4*n, true);
    t.select(state, d);
    assert(t.at(202) == 55609 && t.at(201) == 55602 && t.at(240) == 55716);
    for (unsigned n = 1; n <= 34; ++n) {
        acceleration_sample(&state, 6000+200*n, 100+2*n, true);
        if (n == 5 || n == 10) {
            t.select(state, d);
            assert(t.at(201) == 55604 && t.at(239) == 55710);
        }
    }
    d.kmh = 168;
    d.valid = SPORT_KMH;
    t.select(state, d);
    assert(t.at(201) == 55603 && t.at(202) == 55607 && t.at(238) == 55708);
    assert(t.at(203) == 55007 && t.at(205) == 55619 && t.at(207) == 55025);
    assert(t.at(210) == 55649 && t.at(211) == 55664 && t.at(212) == 55667);
    assert(t.at(213) == 55674 && t.at(228) == 55700 && t.at(229) == 55672);
    for (unsigned n = 35; n <= 50; ++n) acceleration_sample(&state, 6000+200*n, 100+2*n, true);
    t.select(state, d);
    assert(t.at(202) == 55609 && t.at(236) == 55688 && t.at(244) == 55721 && t.at(246) == 55854);
    acceleration_sample(&state, 16200, 70, true);
    acceleration_sample(&state, 16400, 93, true);
    acceleration_expire(&state, 17051);
    t.select(state, d);
    assert(t.at(202) == 55610 && t.at(203) == 55012 && t.at(205) == 55621 && t.at(248) == 55714);
}

int main() {
    drive();
    for (int valid = 0; valid <= 1; ++valid) {
        AccelerationState state = AccelerationState();
        AccelerationRun *run = &state.runs[ACC_80_120];
        acceleration_sample(&state, 100, 79, 1);
        acceleration_sample(&state, 300, 115, 1);
        acceleration_sample(&state, 299, 351, valid);
        assert(run->phase == ACC_RUNNING);
        acceleration_sample(&state, 300, 351, valid);
        acceleration_sample(&state, 500, 120, 1);
        assert(run->reason == (valid ? ACC_RANGE : ACC_MISSING) && !run->best_ms);
    }
    SportData data = SportData();
    data.valid = SPORT_KMH;
    Timer speed;
    for (int kmh = 350; kmh <= 351; ++kmh) {
        data.kmh = kmh;
        speed.select(AccelerationState(), data);
        assert(speed.at(207) == (kmh == 350 ? 55017u : 55027u));
        assert(speed.at(210) == (kmh == 350 ? 55662u : 55622u));
    }
    // 100 km/h is 62 mph: the mph backdrops, captions and axis, and a full 0-60 track
    AccelerationState miles = AccelerationState();
    acceleration_units(&miles, 1);
    data.kmh = 100;
    speed.select(miles, data);
    assert(speed.at(200) == 55980 && speed.at(258) == 55981 && speed.at(201) == 55982 && speed.at(211) == 55985);
    assert(speed.at(207) == 55019 && speed.at(208) == 55023 && speed.at(210) == 55662 && speed.at(237) == 55989);
    Timer t;
    AccelerationRun run = AccelerationRun();
    const unsigned limits[] = {5000, 10000, 20000, 30000, 60000, 120000};
    for (unsigned i = 0; i < 6; ++i) {
        run.elapsed_ms = limits[i];
        t.chart(run, 0, 100, false);
        assert(t.at(212) == 55666+i);
    }
    t.elapsed(203, 99949, false);
    assert(t.at(203) == 55010 && t.at(204) == 55010 && t.at(205) == 55621 && t.at(206) == 55620);
    t.elapsed(203, 119950, false);
    assert(t.at(203) == 55010 && t.at(204) == 55010 && t.at(206) == 55620);
    t.result(240, 55711, 120000);
    assert(t.at(240) == 55831 && t.at(241) == 55833);
}
