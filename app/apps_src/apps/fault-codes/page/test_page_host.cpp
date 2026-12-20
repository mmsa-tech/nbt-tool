// SPDX-License-Identifier: GPL-3.0-only
// simulated focus, buttons, CDS and RAM records through the page
#include "apps/fault-codes/page/test_page_framework.hpp"
#include "apps/fault-codes/ram_files.h"

using namespace faults;

static std::string text(unsigned state, unsigned slot) {
    return bmw::models[model(state, slot)];
}

static bool visible(unsigned state, unsigned slot) {
    return bmw::visibility[component(state, slot)];
}

static void stationary() {
    bmw::send(0, "{\"RPMSpeed\":0}");
    bmw::send(1, "{\"speedActual\":0}");
}

static void readPage() {
    bmw::focus(home);
    assert(!visible(home, 1));
    bmw::press(read_action);
    bmw::press(read_action);
    assert(fixture::reads == 1);
    fixture::progress_text = "op 1 12 reading\n";
    fixture::tick();
    assert(text(home, 3) == "Reading engine electronics ...");
    fixture::result_text = "fault-codes 1\nop 1 read all\nunit 12 ok 1 AF\n"
                           "fault 12 A1B201 AD \nunit 63 no-reply 0 -\nend done\n";
    fixture::tick();
    assert(visible(home, 1) && text(home, 1) == "Engine electronics  1 fault");
    assert(visible(home, 2) && text(home, 2) == "Head unit  no reply");
    assert(!visible(home, 3));
    const unsigned unit = unitState(engine);
    bmw::focus(unit);
    const std::vector<std::string>& rows = bmw::lists[model(unit, list_row)];
    assert(rows.size() == 1 && rows[0] == "A1B201 Description unavailable. Present");
    assert(text(unit, heading_row) == "1 fault" && !visible(unit, notice_row));
    bmw::press(detail_action, 0);
    bmw::focus(detail);
    assert(bmw::lists[model(detail, list_row)].size() == 1);
    assert(bmw::lists[model(detail, list_row)][0] ==
           "A1B201  Engine electronics\nDescription unavailable\nTest failed now: Yes\nPending: Yes\n"
           "Confirmed: Yes\nFailed since last clear: Yes\nWarning lamp requested: Yes");
}

static void clearPage() {
    fixture::advanceTo(33000);
    stationary();
    bmw::focus(result_base);
    assert(fixture::clears == 0);
    bmw::focus(confirm_base);
    bmw::focus(confirm_base, false);
    bmw::focus(result_base);
    assert(!fixture::clears);
    assert(text(result_base, 0) == "Open confirmation and select Clear now.");
    bmw::focus(confirm_base + head);
    bmw::press(clear_action + head);
    bmw::focus(result_base + head);
    assert(!fixture::clears);
    assert(text(result_base + head, 0) == "Read this unit again before clearing.");
    bmw::focus(confirm_base);
    bmw::press(clear_action);
    bmw::focus(confirm_base, false);
    bmw::focus(result_base);
    assert(fixture::clears == 1);
    fixture::progress_text = "op 2 12 rereading\n";
    fixture::tick();
    assert(text(result_base, 0) == "Reading again engine electronics ...");
    fixture::result_text = "fault-codes 1\nop 2 clear 12\nclear 12 cleared\nunit 12 ok 0 AF\nend done\n";
    fixture::tick();
    assert(text(result_base, 0) == "Fault memory cleared." && text(result_base, 1) == "no pending or confirmed faults");
    bmw::focus(result_base, false);
    bmw::focus(result_base);
    assert(fixture::clears == 1 && text(result_base, 0) == "Fault memory cleared.");
}

static void staleResults() {
    bmw::focus(home);
    bmw::press(read_action);
    fixture::result_text = "fault-codes 1\nop 2 read all\nunit 12 ok 0 -\nunit 63 ok 0 -\nend done\n";
    fixture::tick();
    assert(!visible(home, 1) && text(home, 3) == "No complete result from the diagnostic reader.");
    bmw::press(read_action);
    fixture::result_text = "fault-codes 1\nop 4 read all\nunit 12 ok 0 -\nunit 63 ok 0 -\n";
    fixture::tick();
    assert(!visible(home, 1) && text(home, 3) == "No complete result from the diagnostic reader.");
    bmw::press(read_action);
    fixture::next_event = timed_out;
    fixture::tick();
    assert(text(home, 3) == "The reader did not finish within 120 seconds.");
}

#include "apps/fault-codes/page/test_page_detail.hpp"

static void silentCds() {
    bmw::focus(home);
    const unsigned before = bmw::cds_gets;
    for (unsigned i = 0; i < 12; ++i) {
        fixture::tick();
    }
    const unsigned asked = bmw::cds_gets - before;
    assert(asked >= 2 && asked <= 6);
}

// the page log names each launch, verdict, unit and blocked clear
static void journalLines() {
    FILE* file = fopen(RAM3_FAULTS_PAGE_LOG, "r");
    assert(file);
    std::string text;
    char chunk[512];
    for (size_t got; (got = fread(chunk, 1, sizeof chunk, file)) > 0;) text.append(chunk, got);
    fclose(file);
    const char* wanted[] = {"scan launch action=read ecu=all op=", "scan result op=", "action=clear ecu=12",
                            "scan unit op=", " ecu=63 state=", "clear blocked ecu=12 sent=no reason=\""};
    for (unsigned i = 0; i < sizeof wanted / sizeof *wanted; ++i) assert(text.find(wanted[i]) != std::string::npos);
}

int main() {
    assert(!system("mkdir -p \"$(dirname " RAM3_FAULTS_PAGE_LOG ")\""));
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    Page page(dispatcher, "FaultCodes", bundle, bundle);
    page.schedule();
    fixture::advanceTo(4000);
    fixture::waitForPost();
    assert(fixture::dispatch());
    for (unsigned i = 0; i < 2; ++i) assert(bmw::cds[i].object);
    readPage();
    clearPage();
    staleResults();
    headDetails();
    staleDetail();
    clearHead();
    sharedDetails();
    blurDuringList();
    silentCds();
    journalLines();
    page.close();
    assert(bmw::stopped == 1);
}
