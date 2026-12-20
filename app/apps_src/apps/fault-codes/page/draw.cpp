// SPDX-License-Identifier: GPL-3.0-only
// native string models for summaries and clear results, and Richtext lists for faults and their details
#include "apps/fault-codes/page/page.hpp"
#include "platform/idrive/data_table.hpp"
#include <ctype.h>
#include <string.h>

namespace faults {
static void summary(const UnitResult& entry, char* text, size_t capacity) {
    switch (entry.state) {
    case ok:
        if (entry.omitted) snprintf(text, capacity, "%u faults shown, %u more", entry.count, entry.omitted);
        else if (entry.count) snprintf(text, capacity, "%u %s", entry.count, entry.count == 1 ? "fault" : "faults");
        else snprintf(text, capacity, "no pending or confirmed faults");
        break;
    case no_reply: snprintf(text, capacity, "no reply"); break;
    case refused: snprintf(text, capacity, "refused (%s)", entry.refusal); break;
    case incomplete: snprintf(text, capacity, "incomplete response (%u listed)", entry.count); break;
    case busy: snprintf(text, capacity, "diagnostic reader busy"); break;
    default: snprintf(text, capacity, "no reading");
    }
}

static void progressLine(const Progress& progress, char* text, size_t capacity) {
    static const char* const steps[] = {
        "Waiting for diagnostic reader ...", "Identifying", "Reading", "Clearing", "Reading again"
    };
    if (progress.step == waiting_lock || progress.unit == all) {
        snprintf(text, capacity, "%s%s", steps[progress.step], progress.step == waiting_lock ? "" : " ...");
        return;
    }
    char unit[32];
    snprintf(unit, sizeof unit, "%s", unitName(progress.unit));
    unit[0] = char(tolower(unit[0]));
    snprintf(text, capacity, "%s %s ...", steps[progress.step], unit);
}

static const char* description(const Fault& fault) {
    return fault.text[0] ? fault.text : "Description unavailable";
}

bool Page::drawHome(unsigned state) {
    char text[160];
    for (unsigned i = 0; i < all; ++i) {
        char status[96];
        summary(units_[i], status, sizeof status);
        snprintf(text, sizeof text, "%s  %s", unitName(Unit(i)), status);
        if (!row(state, i + 1, show_units_ ? text : "", true)) return false;
    }
    Progress progress;
    if (reader_.operation.kind == read_memory && reader_.progress(progress)) progressLine(progress, text, sizeof text);
    else snprintf(text, sizeof text, "%s", read_line_);
    return row(state, 3, text, true);
}

void Page::forgetLists() {
    memset(listed_, 0, sizeof listed_);
    detailed_ = false;
    ++lists_;
}

bool Page::drawUnit(unsigned state) {
    const Unit unit = stateUnit(state, unit_base);
    const UnitResult& entry = units_[unit];
    char text[160];
    if (!listed_[unit]) {
        // iDrive wraps each row of a Richtext list, so the whole description is shown
        bmw::DataTable<1> rows;
        for (unsigned i = 0; i < entry.count && i < unsigned(fault_limit); ++i) {
            const Fault& fault = entry.faults[i];
            snprintf(text, sizeof text, "%s %s. %s", fault.code, description(fault), presence(fault.status));
            rows.put(i, 0, text);
        }
        const unsigned lists = lists_;
        bool ok = false;
        if (!send(model(state, list_row), rows, ok)) return false;
        listed_[unit] = ok && lists == lists_;
    }
    summary(entry, text, sizeof text);
    if (!row(state, heading_row, text)) return false;
    if (entry.omitted) snprintf(text, sizeof text, "%u additional faults were omitted by the reader.", entry.omitted);
    else text[0] = 0;
    return row(state, notice_row, text, true);
}

bool Page::drawResult(unsigned state) {
    const Unit unit = stateUnit(state, result_base);
    char text[160];
    Progress progress;
    if (reader_.operation.kind == clear_memory && reader_.operation.unit == unit && reader_.progress(progress))
        progressLine(progress, text, sizeof text);
    else snprintf(text, sizeof text, "%s", *clear_line_[unit] ? clear_line_[unit] : "No clear request to show.");
    if (!row(state, 0, text)) return false;
    if (units_[unit].state) summary(units_[unit], text, sizeof text);
    else text[0] = 0;
    return row(state, 1, text, true);
}

bool Page::drawDetail(unsigned) {
    if (detailed_) return true;
    const Unit unit = isUnit(detail_origin_) ? stateUnit(detail_origin_, unit_base) : all;
    const Fault* fault = unit != all && detail_index_ < units_[unit].count ? &units_[unit].faults[detail_index_] : 0;
    char text[512];
    if (!fault) snprintf(text, sizeof text, "Fault unavailable");
    else {
        static const char* const labels[] = {
            "Test failed now", "Pending", "Confirmed", "Failed since last clear", "Warning lamp requested"
        };
        static const unsigned masks[] = {1, 4, 8, 32, 128};
        int used = snprintf(text, sizeof text, "%s  %s\n%s", fault->code, unitName(unit), description(*fault));
        for (unsigned i = 0; i < 5 && used > 0 && unsigned(used) < sizeof text; ++i) {
            used += snprintf(text + used, sizeof text - used, "\n%s: %s", labels[i],
                             fault->status & masks[i] ? "Yes" : "No");
        }
    }
    // one Richtext cell: iDrive wraps the description and keeps the line breaks
    bmw::DataTable<1> lines;
    lines.put(0, 0, text);
    const unsigned lists = lists_;
    bool ok = false;
    if (!send(model(detail, list_row), lines, ok)) return false;
    detailed_ = ok && lists == lists_;
    return true;
}
}
