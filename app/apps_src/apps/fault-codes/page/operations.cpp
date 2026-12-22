// SPDX-License-Identifier: GPL-3.0-only
// dispatching operations and publishing only complete results
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/journal.hpp"
#include <string.h>

namespace faults {
void Page::startRead(uint64_t now, Kind kind) {
    if (reader_.running()) {
        journal::say("scan ignored action=%s reason=reader_running op=%llu", journal::action(kind),
                     (unsigned long long)reader_.operation.id);
        return;
    }
    detail_origin_ = 0;
    show_units_ = false;
    // a read from the unit screen comes back to the same unit
    chosen_address_ = selected_ < all && units_[selected_].present ? int(units_[selected_].address) : -1;
    memset(units_, 0, sizeof units_);
    forgetLists();
    for (unsigned i = 0; i < all; ++i) permission_.read(Unit(i), missing, false, 0);
    const bool started = reader_.start(kind, all, 0, now);
    strcpy(read_line_, started ? "Starting diagnostic reader ..." : "Could not start the diagnostic reader.");
    journal::launch(reader_.operation, kind, -1, started);
}

void Page::startClear(Unit unit, uint64_t now) {
    char* message = clear_line_[unit];
    const char* blocked = permission_.take(unit, now, reader_.running());
    if (blocked) {
        strcpy(message, blocked);
        journal::blocked(int(units_[unit].address), blocked);
    } else if (!reader_.start(clear_memory, unit, units_[unit].address, now, permission_.until())) {
        strcpy(message, "Could not start the diagnostic reader.");
        journal::launch(reader_.operation, clear_memory, int(units_[unit].address), false);
    } else {
        permission_.started(unit, now);
        detail_origin_ = 0;
        // the slot keeps its unit while the result is awaited
        const unsigned address = units_[unit].address;
        char name[sizeof units_[unit].name];
        strcpy(name, units_[unit].name);
        char type[sizeof units_[unit].type];
        strcpy(type, units_[unit].type);
        memset(&units_[unit], 0, sizeof units_[unit]);
        units_[unit].present = true;
        units_[unit].address = address;
        strcpy(units_[unit].name, name);
        strcpy(units_[unit].type, type);
        forgetLists();
        strcpy(message, "Starting diagnostic reader ...");
        journal::launch(reader_.operation, clear_memory, int(address), true);
    }
}

static const char unknown_clear[] = "Clear outcome unknown. Read again before clearing.";

static void clearOutcome(char* message, size_t capacity, const Result& result) {
    const char* outcome = result.outcome;
    if (!strcmp(outcome, "cleared")) snprintf(message, capacity, "Fault memory cleared.");
    else if (!strcmp(outcome, "unknown") || !strcmp(outcome, "no-reply"))
        snprintf(message, capacity, "%s", unknown_clear);
    else if (!strcmp(outcome, "blocked-late")) snprintf(message, capacity, "Clear not sent: took too long.");
    else if (!strncmp(outcome, "refused-", 8)) snprintf(message, capacity, "Clear refused (%s).", outcome + 8);
    else if (!strncmp(outcome, "blocked-", 8)) snprintf(message, capacity, "Clear blocked (%s).", outcome + 8);
    else snprintf(message, capacity, "Clear outcome unavailable.");
}

void Page::apply(ReaderEvent event) {
    const Operation& operation = reader_.operation;
    const Result& result = reader_.result;
    const bool read = operation.kind != clear_memory;
    char* message = read ? read_line_ : clear_line_[operation.unit];
    const size_t capacity = sizeof read_line_;
    const uint64_t now = page_runtime::now_ms(), elapsed = now > reader_.started() ? now - reader_.started() : 0;
    switch (event) {
    case timed_out:
        strcpy(message, read ? "The reader did not finish within 5 minutes." : unknown_clear);
        journal::unresolved(operation, "page_timeout", elapsed);
        return;
    case invalid_result:
        strcpy(message, read ? "No complete result from the diagnostic reader." : unknown_clear);
        journal::unresolved(operation, "no_valid_result", elapsed);
        return;
    default:
        journal::result(operation, result, elapsed);
    }
    if (result.ending == locked) strcpy(message, "The diagnostic reader is busy.");
    else if (result.ending == failed)
        snprintf(message, capacity, "Diagnostic operation failed (%s).", result.reason);
    else message[0] = 0;
    if (!read && *result.outcome) {
        char outcome[96];
        clearOutcome(outcome, sizeof outcome, result);
        if (*message) {
            char fallback[sizeof read_line_];
            strcpy(fallback, message);
            snprintf(message, capacity, "%s %.63s", outcome, fallback);
        } else strcpy(message, outcome);
    }
    if (read) show_units_ = true;
    forgetLists();
    // a read gives the units new slots: the chosen unit is found again by its address
    const int chosen = read ? chosen_address_ :
                       selected_ < all && units_[selected_].present ? int(units_[selected_].address) : -1;
    for (unsigned i = 0; i < all; ++i) {
        if (!read && i != unsigned(operation.unit)) continue;
        // a clear whose unit was not read again keeps the slot's unit with no reading
        if (!read && !result.units[i].present) continue;
        units_[i] = result.units[i];
        if (read && result.ending == done) {
            permission_.read(Unit(i), units_[i].state, units_[i].identified, reader_.started());
        }
    }
    if (read) {
        selected_ = all;
        for (unsigned i = 0; i < all && chosen >= 0; ++i)
            if (units_[i].present && int(units_[i].address) == chosen) selected_ = i;
    }
}
}
