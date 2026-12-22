// SPDX-License-Identifier: GPL-3.0-only
// the drawn screens: units with faults first, one unit's faults, one fault, and the clear results
#include "apps/fault-codes/page/page.hpp"
#include <string.h>

namespace faults {
// pixels a text line has in the full layout and beside the split screen; a label keeps 16 on either side.
// a text of one line needs none: iDrive itself ends one that does not fit in "..."
enum { line_width = 940, line_split_width = 612 };

// no less than the width of a character in iDrive's own font, measured in screenshots
static unsigned glyph(char c) {
    if (strchr("ijl.,:;'|!()[] ", c)) return 11;
    if (strchr("frt-/", c)) return 14;
    if (strchr("mwMW", c)) return 29;
    return (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ? 21 : 19;
}

static unsigned width(const char* text) {
    unsigned sum = 0;
    while (*text) sum += glyph(*text++);
    return sum;
}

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
        else if (entry.omitted) snprintf(text, capacity, "%u+", entry.count);
        else snprintf(text, capacity, "%u %s", entry.count, entry.count == 1 ? "fault" : "faults");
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

// home lists units with faults now, then with stored ones, then those without a reading; the rest share one row
enum Rank { with_active, with_stored, unread, without_faults };
static Rank rank(const UnitResult& entry) {
    if (!answered(entry) || (entry.state == incomplete && !entry.count)) return unread;
    return active(entry) ? with_active : entry.count ? with_stored : without_faults;
}

static const unsigned stripes[] = {stripe_red, stripe_amber, stripe_gray, stripe_green};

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

static unsigned badge(const Fault& fault) { return fault.status & 1 ? badge_active : badge_stored; }

// the next line of at most so many pixels, broken at a space where there is one; a last line that does not hold the
// rest ends in "..."
static const char* wrap(const char* text, unsigned pixels, bool last, char* line, size_t capacity) {
    while (*text == ' ') ++text;
    const size_t length = strlen(text);
    if (width(text) <= pixels) {
        snprintf(line, capacity, "%s", text);
        return text + length;
    }
    if (last) pixels -= width("...");
    size_t fits = 0;
    for (unsigned sum = 0; text[fits] && sum + glyph(text[fits]) <= pixels; ++fits) sum += glyph(text[fits]);
    size_t cut = fits;
    while (cut > 1 && text[cut] != ' ') --cut;
    if (text[cut] != ' ') cut = fits;
    snprintf(line, capacity, "%.*s%s", int(cut), text, last ? "..." : "");
    return text + cut;
}

void Page::unitTitle(Unit unit, char* text, size_t capacity) const {
    if (unit >= all || !units_[unit].present) snprintf(text, capacity, "No unit chosen");
    else snprintf(text, capacity, "%s (%02X)", units_[unit].name, units_[unit].address);
}

void Page::listUnits() {
    row_count_ = fine_count_ = 0;
    for (unsigned wanted = with_active; wanted <= without_faults && show_units_; ++wanted)
        for (unsigned i = 0; i < all; ++i) {
            if (!units_[i].present || rank(units_[i]) != Rank(wanted)) continue;
            if (wanted == without_faults) fine_[fine_count_++] = i;
            else rows_[row_count_++] = i;
        }
    // the last row stands for every unit without faults
    if (fine_count_) rows_[row_count_++] = fine_units;
    if (home_index_ >= row_count_) home_index_ = row_count_ ? row_count_ - 1 : 0;
}

void Page::forgetLists() {
    memset(drawn_, 0, sizeof drawn_);
    memset(pictured_, 0, sizeof pictured_);
    ++lists_;
}

static const char* const nothing = "";

// the frame, stripe and badge of a row; image_none leaves them out
bool Page::rowPictures(unsigned state, unsigned r, unsigned frame, unsigned stripe, unsigned badge) {
    return picture(state, rowSlot(r, frame_slot), frame) &&
           picture(state, rowSlot(r, frame_split_slot), frame == image_none ? image_none : frame + row_split) &&
           picture(state, rowSlot(r, stripe_slot), stripe) && picture(state, rowSlot(r, badge_slot), badge);
}

// a text over several lines, the rest of them empty
bool Page::paragraph(unsigned state, unsigned slot, unsigned lines, unsigned pixels, const char* rest) {
    for (unsigned i = 0; i < lines; ++i) {
        char text[192] = "";
        if (*rest) rest = wrap(rest, pixels, i == lines - 1, text, sizeof text);
        if (!row(state, slot + i, text)) return false;
    }
    return true;
}

bool Page::drawHome(unsigned state) {
    listUnits();
    char message[192] = "", text[96], value[32];
    unsigned faults = 0, active_faults = 0, with_faults = 0, units = fine_count_;
    for (unsigned i = 0; i < row_count_; ++i) {
        if (rows_[i] == fine_units) continue;
        const UnitResult& entry = units_[rows_[i]];
        ++units;
        faults += entry.count;
        active_faults += active(entry);
        with_faults += entry.count != 0;
    }
    Progress progress;
    if (reader_.operation.kind != clear_memory && reader_.progress(progress))
        progressLine(progress, message, sizeof message);
    else if (*read_line_) snprintf(message, sizeof message, "%s", read_line_);
    else if (!show_units_) snprintf(message, sizeof message, "Choose Read or Search on the left.");
    else if (!row_count_) snprintf(message, sizeof message, "No control unit answered.");
    const bool summed = !*message;
    if (!row(state, message_slot, message)) return false;
    // two digits have a picture, more go into the line
    const bool digits = summed && faults < 100;
    if (!picture(state, count_slot, !digits ? image_none : image_digit + (faults > 9 ? faults / 10 : faults)) ||
        !picture(state, count_slot + 1, digits && faults > 9 ? image_digit + faults % 10 : image_none)) return false;
    if (digits) snprintf(text, sizeof text, "%s in %u %s", faults == 1 ? "fault" : "faults", with_faults,
                         with_faults == 1 ? "unit" : "units");
    else snprintf(text, sizeof text, "%u faults in %u units", faults, with_faults);
    if (digits && !faults) snprintf(text, sizeof text, "faults");
    if (!row(state, headline_slot, summed ? text : nothing)) return false;
    const unsigned first = home_index_ / rows_shown * rows_shown;
    const unsigned last = first + rows_shown < row_count_ ? first + rows_shown : row_count_;
    if (row_count_ > rows_shown) snprintf(text, sizeof text, "%u units read, rows %u-%u of %u", units, first + 1, last,
                                          row_count_);
    else snprintf(text, sizeof text, "%u units read", units);
    if (!row(state, subline_slot, summed ? text : nothing)) return false;
    const unsigned counts[] = {active_faults, faults - active_faults};
    for (unsigned i = 0; i < 2; ++i) {
        const bool used = summed && counts[i];
        snprintf(text, sizeof text, "%u %s", counts[i], i ? "stored" : "active");
        if (!picture(state, active_dot + 2 * i, !used ? image_none : i ? image_amber : image_red)) return false;
        if (!row(state, active_slot + 2 * i, used ? text : nothing)) return false;
    }
    for (unsigned r = 0; r < rows_shown; ++r) {
        const unsigned index = first + r;
        const bool used = index < row_count_, group = used && rows_[index] == fine_units;
        const UnitResult* entry = used && !group ? &units_[rows_[index]] : 0;
        const unsigned kind = group ? without_faults : entry ? rank(*entry) : unread;
        if (!rowPictures(state, r, !used ? image_none : index == home_index_ ? home_row + row_chosen : home_row,
                         used ? stripes[kind] : image_none, entry && kind == with_active ? badge_active : image_none))
            return false;
        text[0] = value[0] = 0;
        char type[32] = "";
        if (group) {
            snprintf(text, sizeof text, row_count_ == 1 ? "All %u units" : "%u other units", fine_count_);
            snprintf(value, sizeof value, "no faults");
        } else if (entry) {
            snprintf(text, sizeof text, "%s", entry->name);
            snprintf(type, sizeof type, "%s", entry->type);
            shortSummary(*entry, value, sizeof value);
        }
        if (!row(state, rowSlot(r, name_slot), text) || !row(state, rowSlot(r, kind_slot), type) ||
            !row(state, rowSlot(r, value_slot), value)) return false;
    }
    return true;
}

bool Page::drawUnit(unsigned state) {
    listUnits();
    char message[192], status[64] = "";
    const bool chosen = !group_ && selected_ < all && units_[selected_].present;
    const UnitResult* entry = chosen ? &units_[selected_] : 0;
    const unsigned count = group_ ? fine_count_ : !chosen ? 0 :
                           entry->count < unsigned(fault_limit) ? entry->count : unsigned(fault_limit);
    if (fault_index_ >= count) fault_index_ = count ? count - 1 : 0;
    Progress progress;
    if (reader_.operation.kind != clear_memory && reader_.progress(progress))
        progressLine(progress, message, sizeof message);
    else if (*read_line_) snprintf(message, sizeof message, "%s", read_line_);
    else if (group_) {
        snprintf(message, sizeof message, "Units without faults");
        snprintf(status, sizeof status, "%u units", count);
    } else if (!chosen) snprintf(message, sizeof message, "No unit chosen");
    else {
        char title[80];
        // the variant when there is room for it, else the address
        snprintf(title, sizeof title, "%s  %s", entry->name, entry->type);
        if (!*entry->type || width(title) > line_split_width) unitTitle(selected_, title, sizeof title);
        snprintf(message, sizeof message, "%s", title);
        if (entry->omitted) snprintf(status, sizeof status, "%u of %u", count, count + entry->omitted);
        else if (count) snprintf(status, sizeof status, "Fault %u of %u", fault_index_ + 1, count);
    }
    if (!row(state, message_slot, message) || !row(state, state_slot, status)) return false;
    const unsigned first = fault_index_ / rows_shown * rows_shown;
    for (unsigned r = 0; r < rows_shown; ++r) {
        const unsigned index = first + r;
        const bool used = index < count;
        const UnitResult* unit = used && group_ ? &units_[fine_[index]] : 0;
        const Fault* fault = used && !group_ ? &entry->faults[index] : 0;
        if (!rowPictures(state, r, !used ? image_none : index == fault_index_ ? unit_row + row_chosen : unit_row,
                         !used ? image_none : unit ? stripe_green : fault->status & 1 ? stripe_red : stripe_amber,
                         fault ? badge(*fault) : image_none)) return false;
        char code[8] = "", full[192] = "";
        const char* split = full;
        if (unit) {
            snprintf(code, sizeof code, "%02X", unit->address);
            snprintf(full, sizeof full, "%s%s%s", unit->name, *unit->type ? "  " : "", unit->type);
            split = unit->name;
        } else if (fault) {
            snprintf(code, sizeof code, "%s", fault->code);
            snprintf(full, sizeof full, "%s", description(*fault));
        }
        if (!row(state, rowSlot(r, name_slot), code) || !row(state, rowSlot(r, kind_slot), full) ||
            !row(state, rowSlot(r, value_slot), split)) return false;
    }
    // below the rows: the whole text of the chosen fault, or what became of a unit without any
    char below[192] = "";
    if (chosen && count) snprintf(below, sizeof below, "%s", description(entry->faults[fault_index_]));
    else if (chosen) summary(*entry, below, sizeof below);
    return paragraph(state, text_slot, text_lines, line_width, below) &&
           paragraph(state, text_split_slot, text_lines, line_split_width, below);
}

bool Page::drawDetail(unsigned state) {
    const bool open = isUnit(detail_origin_);
    const Unit unit = !open ? Unit(all) : !group_ ? selected_ : detail_index_ < fine_count_ ? fine_[detail_index_] :
                      Unit(all);
    const UnitResult* entry = unit < all && units_[unit].present ? &units_[unit] : 0;
    const Fault* fault = entry && !group_ && detail_index_ < entry->count && detail_index_ < unsigned(fault_limit) ?
                         &entry->faults[detail_index_] : 0;
    const char* message = fault ? nothing : entry && group_ ? "No fault" : "Fault unavailable";
    if (!row(state, message_slot, message)) return false;
    for (unsigned i = 0; i < code_digits; ++i) {
        const char c = fault ? fault->code[i] : 0;
        if (!picture(state, code_slot + i, !c ? image_none : image_digit + (c <= '9' ? c - '0' : (c | 32) - 'a' + 10)))
            return false;
    }
    if (!picture(state, code_badge_slot, fault ? badge(*fault) : image_none)) return false;
    char title[80] = "", text[192] = "";
    if (entry) unitTitle(unit, title, sizeof title);
    if (!row(state, unit_name_slot, title) || !row(state, unit_kind_slot, entry ? entry->type : nothing)) return false;
    if (fault) snprintf(text, sizeof text, "%s", description(*fault));
    else if (entry && group_) snprintf(text, sizeof text, "%s: %s", title, "no pending or confirmed faults");
    if (!paragraph(state, lines_slot, line_count, line_width, text) ||
        !paragraph(state, lines_split_slot, line_count, line_split_width, text)) return false;
    const Match match = fault ? fault->match : no_text;
    return picture(state, sure_dot, match == exact_text ? image_green : match == near_text ? image_amber : image_none) &&
           row(state, sure_slot, match == exact_text ? "Text for this unit version" :
               match == near_text ? "Text of a similar unit, may differ" : nothing);
}

bool Page::drawConfirm(unsigned state) {
    char text[80];
    unitTitle(group_ ? Unit(all) : selected_, text, sizeof text);
    return row(state, 1, text);
}

bool Page::drawResult(unsigned state) {
    if (selected_ >= all) return row(state, 0, "No clear request to show.");
    const Unit unit = selected_;
    char text[192];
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
