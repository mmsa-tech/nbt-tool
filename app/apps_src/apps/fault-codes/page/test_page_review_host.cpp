// SPDX-License-Identifier: GPL-3.0-only
// clock steps, unit read credit, motion and shared detail routes
#include "apps/fault-codes/page/test_page_framework.hpp"
#include "apps/fault-codes/page/runtime_paths.hpp"

using namespace faults;

static std::string text(unsigned state, unsigned row) {
    return bmw::models[model(state, row)];
}

static void waitWithTime(size_t queued) {
    for (unsigned i = 0; i < 100 && fixture::queued() < queued; ++i) {
        fixture::advanceTo(fixture::elapsed() + 100);
        usleep(2000);
    }
    assert(fixture::queued() >= queued);
}

static void startupAndPoll(Page& page) {
    page.schedule();
    fixture::wall(9000000);
    assert(!fixture::dispatch() && !fixture::proofs && !bmw::cds[0].object);
    fixture::advanceTo(4000);
    fixture::waitForPost();
    fixture::wall(20000);
    waitWithTime(2);
    assert(fixture::dispatch() && bmw::cds[0].object && bmw::cds[1].object);
    fixture::wall(9000000);
    assert(fixture::dispatch());

    fixture::advanceTo(120999);
    assert(!fixture::dispatch() && !fixture::proofs);
    fixture::advanceTo(121000);
    fixture::waitForPost();
    fixture::wall(20000);
    waitWithTime(2);
    const uint64_t after_due = fixture::elapsed();
    fixture::advanceTo(120999);
    assert(fixture::dispatch() && !fixture::proofs);
    fixture::advanceTo(after_due);
    waitWithTime(2);
    assert(fixture::dispatch() && fixture::proofs == 1);
    fixture::wall(9000000);
    assert(fixture::dispatch() && fixture::proofs == 1);

    bmw::focus(home);
    bmw::press(read_action);
    fixture::wall(20000);
    fixture::result_text = "fault-codes 1\nop 1 read all\nunit 12 incomplete 0 -\nunit 63 ok 0 -\nend done\n";
    waitWithTime(2);
    assert(fixture::dispatch() && !fixture::result_text);
    assert(text(home, 1) == "Engine electronics  incomplete response (0 listed)");
    fixture::wall(9000000);
    const unsigned polls = fixture::polls;
    assert(fixture::dispatch() && fixture::polls == polls);
}

static void stationary() {
    bmw::send(0, "{\"RPMSpeed\":0}");
    bmw::send(1, "{\"speedActual\":0}");
}

static void confirm(Unit unit) {
    bmw::focus(confirm_base + unit);
    bmw::press(clear_action + unit);
    bmw::focus(result_base + unit);
}

static void read(unsigned id, const std::string& records, unsigned delay_ms = 0) {
    char header[64];
    snprintf(header, sizeof header, "fault-codes 1\nop %u read all\n", id);
    const std::string result = header + records + "end done\n";
    bmw::focus(home);
    bmw::press(read_action);
    fixture::advanceTo(fixture::elapsed() + delay_ms);
    fixture::result_text = result.c_str();
    fixture::tick();
}

static void readCredit() {
    stationary();
    confirm(engine);
    assert(!fixture::clears && text(result_base, 0) == "Read this unit again before clearing.");
    const uint64_t started = fixture::elapsed();
    read(2, "unit 12 ok 0 AF\nunit 63 ok 0 7A\n", 10000);
    fixture::advanceTo(started + 300000);
    stationary();
    for (unsigned i = 0; i < all; ++i) {
        confirm(Unit(i));
        assert(!fixture::clears && text(result_base + i, 0) == "Read this unit again before clearing.");
    }
}

static void clearOutcomes() {
    fixture::lock_delay_ms = 5001;
    bmw::send(0, "{\"RPMSpeed\":0}");
    bmw::send(1, "{\"speedActual\":0}");
    confirm(engine);
    assert(!fixture::clears && text(result_base, 0) == "Engine speed is unavailable or stale.");
    bmw::send(0, "{\"RPMSpeed\":800}");
    stationary();
    confirm(engine);
    assert(!fixture::clears && text(result_base, 0) == "Stop the engine before clearing.");
    fixture::advanceTo(fixture::elapsed() + 10000);
    stationary();
    confirm(engine);
    fixture::result_text = "fault-codes 1\nop 4 clear 12\nclear 12 blocked-late\nunit 12 no-reply 0 -\nend done\n";
    fixture::tick();
    assert(fixture::clears == 1 && text(result_base, 0) == "Clear not sent: took too long.");
    fixture::advanceTo(fixture::elapsed() + 60000);
    read(5, "unit 12 ok 0 AF\nunit 63 ok 0 7A\n");
    stationary();
    confirm(engine);
    fixture::result_text = "fault-codes 1\nop 6 clear 12\nclear 12 unknown\nunit 12 no-reply 0 -\nend done\n";
    fixture::tick();
    assert(fixture::clears == 2 && text(result_base, 0) == "Clear outcome unknown. Read again before clearing.");
}

int main() {
    FILE* library = fopen(FAULTS_LIBRARY, "w");
    assert(library && fputs("page", library) >= 0 && !fclose(library));
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    Page page(dispatcher, "FaultCodes", bundle, bundle);
    startupAndPoll(page);
    readCredit();
    read(3, "unit 12 ok 0 AF\nunit 63 ok 0 7A\n");
    clearOutcomes();
    page.close();
    // a proven start without an attempt: the page leaves the proof alone
    char folder[160];
    snprintf(folder, sizeof folder, "mkdir -p '%s'", guard_paths.directory);
    FILE* proof = system(folder) ? 0 : fopen(proven_path, "w");
    assert(proof && !fclose(proof) && (!remove(guard_paths.attempt) || page_guard::absent(guard_paths.attempt)));
    Page again(dispatcher, "FaultCodes", bundle, bundle);
    again.schedule();
    fixture::advanceTo(fixture::elapsed() + 130000);
    usleep(20000);
    while (fixture::dispatch()) {}
    assert(fixture::proofs == 1);
    again.close();
    // a reinstall writes another library: the running page no longer owns the proofs
    assert(stillLoaded());
    FILE* replaced = fopen(FAULTS_LIBRARY, "w");
    assert(replaced && fputs("new page", replaced) >= 0 && !fclose(replaced));
    assert(owner() == faults::replaced && prove());
    // a library that cannot be looked at leaves the proof for a later try
    assert(!remove(FAULTS_LIBRARY) && owner() == unknown && !prove());
}
