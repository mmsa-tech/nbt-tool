// SPDX-License-Identifier: GPL-3.0-only
// dispatching operations and publishing only complete results
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/journal.hpp"
#include <string.h>

namespace faults {
void Page::startRead(uint64_t now) {
    if (reader_.running()) {
        journal::say("scan ignored action=read reason=reader_running op=%llu",
                     (unsigned long long)reader_.operation.id);
        return;
    }
    detail_origin_ = 0;
    show_units_ = false;
    memset(units_, 0, sizeof units_);
    forgetLists();
    for (unsigned i = 0; i < all; ++i) permission_.read(Unit(i), missing, false, 0);
    const bool started = reader_.start(read_memory, all, now);
    strcpy(read_line_, started ? "Starting diagnostic reader ..." : "Could not start the diagnostic reader.");
    journal::launch(reader_.operation, read_memory, all, started);
}

void Page::startClear(Unit unit, uint64_t now) {
    char* message = clear_line_[unit];
    const char* blocked = permission_.take(unit, now, reader_.running());
    if (blocked) {
        strcpy(message, blocked);
        journal::blocked(unit, blocked);
    } else if (!reader_.start(clear_memory, unit, now, permission_.until())) {
        strcpy(message, "Could not start the diagnostic reader.");
        journal::launch(reader_.operation, clear_memory, unit, false);
    } else {
        permission_.started(unit, now);
        detail_origin_ = 0;
        memset(&units_[unit], 0, sizeof units_[unit]);
        forgetLists();
        strcpy(message, "Starting diagnostic reader ...");
        journal::launch(reader_.operation, clear_memory, unit, true);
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
    const bool read = operation.kind == read_memory;
    char* message = read ? read_line_ : clear_line_[operation.unit];
    const size_t capacity = sizeof read_line_;
    const uint64_t now = page_runtime::now_ms(), elapsed = now > reader_.started() ? now - reader_.started() : 0;
    switch (event) {
    case timed_out:
        strcpy(message, read ? "The reader did not finish within 120 seconds." : unknown_clear);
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
    for (unsigned i = 0; i < all; ++i) {
        if (!read && i != unsigned(operation.unit)) continue;
        units_[i] = result.units[i];
        if (read && result.ending == done) {
            permission_.read(Unit(i), units_[i].state, units_[i].identified, reader_.started());
        }
    }
}
}
