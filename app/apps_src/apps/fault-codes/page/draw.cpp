// SPDX-License-Identifier: GPL-3.0-only
// the drawn screens: rows chosen with up and down, the right column of the full layout, and the clear results
#include "apps/fault-codes/page/page.hpp"
#include <string.h>

namespace faults {
// characters that fit a label of the drawn screens in iDrive's own font
enum { row_chars = 25, panel_chars = 16, detail_chars = 36 };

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

// the short form in the right of a home row
static void shortSummary(const UnitResult& entry, char* text, size_t capacity) {
    switch (entry.state) {
    case ok:
        if (!entry.count) snprintf(text, capacity, "OK");
        else snprintf(text, capacity, "%u%s %s", entry.count, entry.omitted ? "+" : "", entry.count == 1 ? "fault" : "faults");
        break;
    case no_reply: snprintf(text, capacity, "no reply"); break;
    case refused: snprintf(text, capacity, "refused"); break;
    case incomplete: snprintf(text, capacity, "%u?", entry.count); break;
    case busy: snprintf(text, capacity, "busy"); break;
    default: snprintf(text, capacity, "-");
    }
}

static unsigned active(const UnitResult& entry) {
    unsigned count = 0;
    for (unsigned i = 0; i < entry.count && i < unsigned(fault_limit); ++i) count += entry.faults[i].status & 1;
    return count;
}

static bool answered(const UnitResult& entry) {
    return entry.state == ok || entry.state == incomplete;
}

static unsigned mark(const UnitResult& entry) {
    if (!answered(entry)) return image_gray;
    if (active(entry)) return image_red;
    return entry.count ? image_amber : image_blue;
}

static void progressLine(const Progress& progress, char* text, size_t capacity) {
    static const char* const steps[] = {
        "Waiting for diagnostic reader ...", "Identifying", "Reading", "Clearing", "Reading again"
    };
    if (progress.step == waiting_lock || progress.address < 0) {
        snprintf(text, capacity, "%s%s", steps[progress.step], progress.step == waiting_lock ? "" : " ...");
        return;
    }
    snprintf(text, capacity, "%s unit %02X ...", steps[progress.step], progress.address);
}

static const char* description(const Fault& fault) {
    return fault.text[0] ? fault.text : "Description unavailable";
}

static const char* presence(const Fault& fault) {
    return fault.status & 1 ? "Active now" : "Stored";
}

// the next line of at most width characters, broken at a space where there is one; a last line that does not hold
// the rest ends in "..."
static const char* wrap(const char* text, unsigned width, bool last, char* line, size_t capacity) {
    while (*text == ' ') ++text;
    size_t length = strlen(text);
    if (length <= width) {
        snprintf(line, capacity, "%s", text);
        return text + length;
    }
    if (last) width -= 3;
    size_t cut = width;
    while (cut > 1 && text[cut] != ' ') --cut;
    if (text[cut] != ' ') cut = width;
    snprintf(line, capacity, "%.*s%s", int(cut), text, last ? "..." : "");
    return text + cut;
}

void Page::unitTitle(Unit unit, char* text, size_t capacity) const {
    if (unit >= all || !units_[unit].present) snprintf(text, capacity, "No unit chosen");
    else snprintf(text, capacity, "%s (%02X)", units_[unit].name, units_[unit].address);
}

void Page::listUnits() {
    row_count_ = 0;
    for (unsigned i = 0; i < all && show_units_; ++i)
        if (units_[i].present) rows_[row_count_++] = i;
    if (home_index_ >= row_count_) home_index_ = row_count_ ? row_count_ - 1 : 0;
}

void Page::forgetLists() {
    memset(drawn_, 0, sizeof drawn_);
    memset(pictured_, 0, sizeof pictured_);
    ++lists_;
}

// a row of a drawn screen, empty when there is nothing to show in it
static const char* const nothing = "";

bool Page::drawHome(unsigned state) {
    listUnits();
    char text[160], value[32];
    unsigned faults = 0, active_faults = 0, with_faults = 0, silent = 0;
    for (unsigned i = 0; i < row_count_; ++i) {
        const UnitResult& entry = units_[rows_[i]];
        if (!answered(entry)) ++silent;
        faults += entry.count;
        active_faults += active(entry);
        with_faults += entry.count != 0;
    }
    Progress progress;
    if (reader_.operation.kind != clear_memory && reader_.progress(progress))
        progressLine(progress, text, sizeof text);
    else if (*read_line_) snprintf(text, sizeof text, "%s", read_line_);
    else if (!show_units_) snprintf(text, sizeof text, "Choose Read or Search on the left.");
    else if (!row_count_) snprintf(text, sizeof text, "No control unit answered.");
    else snprintf(text, sizeof text, "%u %s in %u of %u units", faults, faults == 1 ? "fault" : "faults",
                  with_faults, row_count_);
    if (!row(state, status_slot, text)) return false;
    const unsigned first = home_index_ / rows_shown * rows_shown;
    for (unsigned r = 0; r < rows_shown; ++r) {
        const unsigned index = first + r;
        const bool used = index < row_count_;
        const UnitResult* entry = used ? &units_[rows_[index]] : 0;
        if (!picture(state, rowSlot(r, bar_slot), !used ? image_row_empty : index == home_index_ ?
                     image_row_chosen : image_row)) return false;
        if (!picture(state, rowSlot(r, mark_slot), used ? mark(*entry) : image_none)) return false;
        if (used) {
            unitTitle(rows_[index], text, sizeof text);
            shortSummary(*entry, value, sizeof value);
        }
        if (!row(state, rowSlot(r, name_slot), used ? text : nothing)) return false;
        if (!row(state, rowSlot(r, value_slot), used ? value : nothing)) return false;
    }
    char lines[panel_lines][64] = {};
    if (show_units_ && row_count_) {
        snprintf(lines[0], sizeof lines[0], "FAULTS: %u", faults);
        snprintf(lines[1], sizeof lines[1], "%u active, %u stored", active_faults, faults - active_faults);
        snprintf(lines[2], sizeof lines[2], "%u of %u units", with_faults, row_count_);
        if (silent) snprintf(lines[3], sizeof lines[3], "%u without reading", silent);
        const unsigned last = first + rows_shown < row_count_ ? first + rows_shown : row_count_;
        snprintf(lines[5], sizeof lines[5], "Units %u-%u of %u", first + 1, last, row_count_);
    }
    for (unsigned i = 0; i < panel_lines; ++i)
        if (!row(state, panel_slot + i, lines[i])) return false;
    return true;
}

bool Page::drawUnit(unsigned state) {
    char text[160];
    const bool chosen = selected_ < all && units_[selected_].present;
    const UnitResult* entry = chosen ? &units_[selected_] : 0;
    const unsigned count = chosen ? (entry->count < unsigned(fault_limit) ? entry->count : unsigned(fault_limit)) : 0;
    if (fault_index_ >= count) fault_index_ = count ? count - 1 : 0;
    Progress progress;
    if (reader_.operation.kind != clear_memory && reader_.progress(progress)) progressLine(progress, text, sizeof text);
    else if (!chosen) snprintf(text, sizeof text, "No unit chosen");
    else {
        char title[80], status[96];
        unitTitle(selected_, title, sizeof title);
        summary(*entry, status, sizeof status);
        snprintf(text, sizeof text, "%s: %s", title, status);
    }
    if (!row(state, status_slot, text)) return false;
    const unsigned first = fault_index_ / rows_shown * rows_shown;
    for (unsigned r = 0; r < rows_shown; ++r) {
        const unsigned index = first + r;
        const bool used = index < count;
        const Fault* fault = used ? &entry->faults[index] : 0;
        if (!picture(state, rowSlot(r, bar_slot), !used ? image_row_empty : index == fault_index_ ?
                     image_row_chosen : image_row)) return false;
        if (!picture(state, rowSlot(r, mark_slot), !used ? image_none : fault->status & 1 ? image_red : image_amber))
            return false;
        if (used) wrap(description(*fault), row_chars, true, text, sizeof text);
        if (!row(state, rowSlot(r, name_slot), used ? fault->code : nothing)) return false;
        if (!row(state, rowSlot(r, value_slot), used ? text : nothing)) return false;
    }
    // the right column: the chosen fault with as much of its description as fits
    char lines[panel_lines][64] = {};
    if (count) {
        const Fault& fault = entry->faults[fault_index_];
        snprintf(lines[0], sizeof lines[0], "%s", fault.code);
        snprintf(lines[1], sizeof lines[1], "%s", presence(fault));
        const char* rest = description(fault);
        for (unsigned i = 2; i < panel_lines - 1 && *rest; ++i)
            rest = wrap(rest, panel_chars, i == panel_lines - 2, lines[i], sizeof lines[i]);
        snprintf(lines[panel_lines - 1], sizeof lines[0], "Fault %u of %u", fault_index_ + 1, count);
    }
    for (unsigned i = 0; i < panel_lines; ++i)
        if (!row(state, panel_slot + i, lines[i])) return false;
    return true;
}

bool Page::drawDetail(unsigned state) {
    const Unit unit = isUnit(detail_origin_) ? selected_ : Unit(all);
    const Fault* fault = unit < all && detail_index_ < units_[unit].count && detail_index_ < unsigned(fault_limit) ?
                         &units_[unit].faults[detail_index_] : 0;
    char text[160], lines[detail_line_count][96] = {};
    if (!fault) snprintf(text, sizeof text, "Fault unavailable");
    else {
        char title[80];
        unitTitle(unit, title, sizeof title);
        snprintf(text, sizeof text, "%s  %s", fault->code, title);
        const char* rest = description(*fault);
        for (unsigned i = 0; i < detail_line_count && *rest; ++i)
            rest = wrap(rest, detail_chars, i == detail_line_count - 1, lines[i], sizeof lines[i]);
    }
    if (!row(state, status_slot, text)) return false;
    for (unsigned i = 0; i < detail_line_count; ++i)
        if (!row(state, detail_lines + i, lines[i])) return false;
    if (fault) snprintf(text, sizeof text, "Status %02X, %s", fault->status & 0xFF, presence(*fault));
    if (!row(state, detail_status, fault ? text : nothing)) return false;
    static const char* const labels[] = {
        "Failed now", "Pending", "Confirmed", "Failed since clear", "Warning lamp"
    };
    static const unsigned masks[] = {1, 4, 8, 32, 128};
    for (unsigned i = 0; i < bit_count; ++i) {
        const unsigned image = !fault ? image_none : fault->status & masks[i] ? image_blue : image_gray;
        if (!picture(state, bits_slot + 2 * i, image)) return false;
        if (!row(state, bits_slot + 2 * i + 1, fault ? labels[i] : nothing)) return false;
    }
    return true;
}

bool Page::drawConfirm(unsigned state) {
    char text[80];
    unitTitle(selected_, text, sizeof text);
    return row(state, 1, text);
}

bool Page::drawResult(unsigned state) {
    if (selected_ >= all) return row(state, 0, "No clear request to show.");
    const Unit unit = selected_;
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
}
