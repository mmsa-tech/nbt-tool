// SPDX-License-Identifier: GPL-3.0-only
// detail selection, reread and head unit clear in the page fixture
#ifndef APPS_FAULT_CODES_PAGE_TEST_PAGE_DETAIL_HPP
#define APPS_FAULT_CODES_PAGE_TEST_PAGE_DETAIL_HPP

static std::string detailText() {
    const std::vector<std::string>& lines = bmw::lists[model(detail, list_row)];
    assert(lines.size() == 1);
    return lines[0];
}

static void headDetails() {
    bmw::focus(home);
    bmw::press(read_action);
    fixture::result_text = "fault-codes 1\nop 6 read all\nunit 12 ok 3 -\n"
                           "fault 12 120308 01 A\nfault 12 13A901 04 B\nfault 12 2A2F00 08 C\n"
                           "unit 63 ok 2 -\nfault 63 B70001 08 Display signal missing\n"
                           "fault 63 B70002 01 Audio amplifier output signal outside the expected range\nend done\n";
    fixture::tick();
    const unsigned unit = unitState(head);
    bmw::focus(unit);
    assert(bmw::lists[model(unit, list_row)].size() == 2);
    assert(bmw::lists[model(unit, list_row)][1] ==
           "B70002 Audio amplifier output signal outside the expected range. Present");
    bmw::press(detail_action, 0);
    assert(detailText() == "B70001  Head unit\nDisplay signal missing\nTest failed now: No\nPending: No\n"
                           "Confirmed: Yes\nFailed since last clear: No\nWarning lamp requested: No");
    bmw::focus(detail);
    bmw::focus(unit);
    bmw::press(detail_action, 1);
    bmw::focus(unit, false);
    bmw::focus(detail);
    assert(detailText().find("B70002  Head unit\nAudio amplifier output signal outside the expected range\n"
                             "Test failed now: Yes\n") == 0);
    bmw::focus(unit);
    bmw::press(detail_action, 7);
    assert(detailText() == "Fault unavailable");
}

static void staleDetail() {
    const unsigned unit = unitState(head);
    bmw::focus(unit);
    bmw::press(read_again_action);
    bmw::focus(detail);
    assert(detailText() == "Fault unavailable");
    fixture::result_text = "fault-codes 1\nop 7 read all\nunit 12 ok 0 -\nunit 63 ok 2 7A\n"
                           "fault 63 B70003 08 A\nfault 63 B70004 01 B\nend done\n";
    fixture::tick();
    assert(detailText() == "Fault unavailable");
    bmw::focus(unit);
    assert(bmw::lists[model(unit, list_row)].size() == 2);
    bmw::press(detail_action, 1);
    assert(detailText().find("B70004  Head unit\n") == 0);
}

static void clearHead() {
    fixture::advanceTo(fixture::elapsed() + 60000);
    stationary();
    bmw::focus(confirm_base + head);
    bmw::press(clear_action + head);
    bmw::focus(result_base + head);
    assert(fixture::clears == 2 && !fixture::revokes);
    // the engine starting while the clear waits stops the reader before it sends
    bmw::send(0, "{\"RPMSpeed\":800}");
    assert(fixture::revokes == 1);
    // after the clear's last moment the reader is left to report what the unit answered
    fixture::advanceTo(fixture::elapsed() + 2100);
    bmw::send(0, "{\"RPMSpeed\":800}");
    assert(fixture::revokes == 1);
    fixture::result_text = "fault-codes 1\nop 8 clear 63\nclear 63 cleared\nunit 63 ok 0 -\nend done\n";
    fixture::tick();
    assert(text(result_base + head, 0) == "Fault memory cleared.");
    assert(text(result_base + head, 1) == "no pending or confirmed faults");
    bmw::focus(result_base + head, false);
    bmw::focus(result_base + head);
    assert(fixture::clears == 2);
}

static void sharedDetails() {
    std::string units;
    for (unsigned i = 0; i < all; ++i) {
        units += std::string("unit ") + unitCode(Unit(i)) + " ok 64 -\n";
        for (unsigned index = 0; index < 64; ++index) {
            char fault[48];
            snprintf(fault, sizeof fault, "fault %s %06X 04 \n", unitCode(Unit(i)), 0xA00000 + (i << 12) + index);
            units += fault;
        }
    }
    bmw::focus(home);
    bmw::press(read_action);
    const std::string records = "fault-codes 1\nop 9 read all\n" + units + "end done\n";
    fixture::result_text = records.c_str();
    fixture::tick();
    for (unsigned i = 0; i < all; ++i) {
        const unsigned origin = unitState(Unit(i));
        bmw::focus(origin);
        const std::vector<std::string> rows = bmw::lists[model(origin, list_row)];
        assert(rows.size() == unsigned(fault_limit));
        for (unsigned row = 0; row < rows.size(); ++row) {
            const std::string code = rows[row].substr(0, 6);
            bmw::press(detail_action, int(row));
            bmw::focus(origin, false);
            bmw::focus(detail);
            assert(detailText().find(code + "  " + unitName(Unit(i)) + "\n") == 0);
            bmw::lists.erase(model(origin, list_row));
            bmw::focus(detail, false);
            bmw::focus(origin);
            assert(bmw::lists[model(origin, list_row)] == rows);
        }
    }
}

static void focusHead() {
    bmw::focus(unitState(engine), false);
    bmw::focus(unitState(head));
}

// a split change can blur a screen while its list goes to iDrive: the lock is free then, and the new screen is drawn
static void blurDuringList() {
    bmw::focus(home);
    bmw::focus(home, false);
    bmw::lists.clear();
    bmw::inside_model = focusHead;
    bmw::focus(unitState(engine));
    assert(!bmw::inside_model);
    assert(bmw::lists[model(unitState(head), list_row)].size() == unsigned(fault_limit));
    assert(bmw::models[model(unitState(head), heading_row)] == "64 faults");
    bmw::focus(unitState(head), false);
}

#endif
