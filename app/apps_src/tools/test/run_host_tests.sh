#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Build and run every app's host tests with the system g++ (Linux, or the qnx-open-host container).
# usage: tools/test/run_host_tests.sh   (from anywhere in the repository)
set -eu
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"
mkdir -p out
F="-Wall -Wextra -Werror -I$ROOT"
P="$ROOT/apps/boost-and-torque"

run() { echo "== $1"; "./$1"; }

for t in test_dial_values_host test_shown_dials_host test_startup_guard_host test_torque_host test_units_host; do
    g++ -std=c++03 $F -pthread "$P/page/$t.cpp" -o "$t"
    run "$t"
done
for t in test_pending_request_host test_read_schedule_host test_engine_profile_host; do
    g++ -std=c++11 $F "$P/reader/$t.cpp" -o "$t"
    run "$t"
done
g++ -std=c++11 $F -I"$ROOT/platform/most-dsi" -pthread -Wl,--wrap=clock_gettime "$P/reader/test_most_transport_host.cpp" \
    "$P/reader/most_transport.cpp" "$P/reader/most_transport_events.cpp" -o test_most_transport_host
run test_most_transport_host
gcc -std=gnu99 $F "$ROOT/platform/session-log/test_log_host.c" "$ROOT/platform/session-log/lines.c" -o test_log_host
run test_log_host
g++ -std=c++03 $F -pthread "$ROOT/platform/idrive/test_page_watch_host.cpp" -o test_page_watch_host -lrt
run test_page_watch_host
g++ -std=c++03 $F -pthread "$ROOT/platform/idrive/test_notice_host.cpp" -o test_notice_host
run test_notice_host
SPORT="$ROOT/apps/boost-sport"
for t in test_reader_host test_masks_host; do
    g++ -std=c++11 $F -I"$ROOT/platform/most-dsi" "$ROOT/platform/sport-reader/$t.cpp" "$SPORT/reader/files.cpp" -o "$t"
    run "$t"
done
g++ -std=c++11 $F -I"$ROOT/platform/most-dsi" "$ROOT/platform/sport-reader/test_channels_host.cpp" -o test_channels_host
run test_channels_host
for t in test_dids_host test_values_host test_poll_host test_value_host test_feeds_host test_mixed_host \
         test_units_host; do
    channels=4
    case "$t" in
        test_dids_host) channels=16 ;;
        test_mixed_host) channels=5 ;;
    esac
    g++ -std=c++11 $F -pthread -DSPORT_PAGE_CHANNELS=$channels "$ROOT/platform/sport-page/$t.cpp" -o "$t"
    run "$t"
done
for t in page/test_scales_host page/test_lifecycle_host page/test_faults_host \
         page/test_session_host page/test_display_host; do
    g++ -std=c++11 $F -pthread -I"$ROOT/platform/most-dsi" "$SPORT/$t.cpp" -o sport_test
    echo "$t"
    run sport_test
done
TIMER="$ROOT/apps/acceleration-timer"
gcc -std=c99 $F -c "$TIMER/acceleration/acceleration.c" "$TIMER/acceleration/view.c" "$TIMER/acceleration/finish.c"
gcc -std=c99 $F "$TIMER/acceleration/test_logic.c" acceleration.o view.o finish.o -o test_acceleration
run test_acceleration </dev/null
gcc -std=c99 $F "$TIMER/acceleration/test_imperial.c" acceleration.o view.o finish.o -o test_imperial
run test_imperial
for t in page/test_timer_host page/test_page_host; do
    g++ -std=c++11 $F -pthread "$TIMER/$t.cpp" acceleration.o view.o finish.o -o timer_test
    echo "$t"
    run timer_test
done
g++ -std=c++11 $F -pthread "$ROOT/apps/trip-and-fuel/page/test_trip_host.cpp" -o trip_test
run trip_test
g++ -std=c++11 $F -pthread "$ROOT/apps/trip-and-fuel/page/test_units_host.cpp" -o trip_units_test
run trip_units_test
g++ -std=c++11 $F "$ROOT/apps/trip-and-fuel/page/test_distance_host.cpp" -o distance_test
run distance_test
g++ -std=c++11 $F -pthread "$ROOT/apps/trip-and-fuel/page/test_window_host.cpp" -o window_test
run window_test
g++ -std=c++11 $F -pthread "$ROOT/apps/g-force/page/test_force_host.cpp" -o test_force_host
run test_force_host
HEALTH="$ROOT/apps/tuning-health"
gcc -std=c99 $F -c "$HEALTH/health/health.c" "$HEALTH/health/reading.c"
gcc -std=c99 $F "$HEALTH/health/test_logic.c" health.o reading.o -o test_health
run test_health
DIDS=-DSPORT_PAGE_CHANNELS=sport::channelCount
g++ -std=c++11 $F -pthread $DIDS "$HEALTH/page/test_health_host.cpp" "$HEALTH/reader/files.cpp" \
    health.o reading.o -o health_test
run health_test
g++ -std=c++11 $F -pthread $DIDS "$HEALTH/page/test_units_host.cpp" "$HEALTH/reader/files.cpp" \
    health.o reading.o -o health_units
run health_units
g++ -std=c++11 $F -pthread $DIDS "$HEALTH/page/test_channels_host.cpp" "$HEALTH/reader/files.cpp" \
    health.o reading.o -o health_channels
run health_channels
TEMPS="$ROOT/apps/engine-temperatures"
g++ -std=c++11 $F -pthread $DIDS "$TEMPS/page/test_temperatures_host.cpp" "$TEMPS/reader/files.cpp" -o test_temperatures
run test_temperatures
g++ -std=c++11 $F -pthread $DIDS "$TEMPS/page/test_fahrenheit_host.cpp" "$TEMPS/reader/files.cpp" -o test_fahrenheit
run test_fahrenheit
g++ -std=c++11 $F -pthread $DIDS "$TEMPS/page/test_channels_host.cpp" "$TEMPS/reader/files.cpp" -o temps_channels
run temps_channels
g++ -std=c++11 $F -pthread "$TEMPS/page/test_replies_host.cpp" -o test_replies
run test_replies
FAULTS="$ROOT/apps/fault-codes/page"
g++ -std=c++03 $F "$FAULTS/test_records_host.cpp" "$FAULTS/records.cpp" -o test_fault_records_host
run test_fault_records_host
g++ -std=c++03 $F "$FAULTS/test_permission_host.cpp" -o test_fault_permission_host
run test_fault_permission_host
for test in test_page_host test_page_review_host; do
    g++ -std=c++03 $F -pthread -Wl,--wrap=clock_gettime,--wrap=unlink \
        -Wl,--wrap=pthread_cond_timedwait,--wrap=pthread_mutex_lock \
        "$FAULTS/$test.cpp" "$FAULTS/records.cpp" "$FAULTS/page.cpp" "$FAULTS/subscriptions.cpp" \
        "$FAULTS/draw.cpp" "$FAULTS/screen_calls.cpp" "$FAULTS/operations.cpp" "$FAULTS/timers.cpp" -o "$test"
    run "$test"
done
g++ -std=c++03 $F "$ROOT/apps/engine-n20/page/test_engine_host.cpp" -o test_engine_host
run test_engine_host
sh "$ROOT/apps/fault-codes/reader/test_host.sh"
XDRIVE="$ROOT/apps/xdrive"
g++ -std=c++11 $F -pthread $DIDS -DSPORT_PAGE_RAW_LIMIT=0xFFFFFFFFu "$XDRIVE/page/test_status_host.cpp" \
    "$XDRIVE/reader/files.cpp" -o test_xdrive
run test_xdrive
g++ -std=c++11 $F -pthread $DIDS -DSPORT_PAGE_RAW_LIMIT=0xFFFFFFFFu "$XDRIVE/page/test_pound_feet_host.cpp" \
    "$XDRIVE/reader/files.cpp" -o test_pound_feet
run test_pound_feet
echo "all host tests passed"
