// SPDX-License-Identifier: GPL-3.0-only
// what the page log says about each read and clear, one key=value line per decision
#ifndef APPS_FAULT_CODES_PAGE_JOURNAL_HPP
#define APPS_FAULT_CODES_PAGE_JOURNAL_HPP

#include "apps/fault-codes/page/records.hpp"
#include "apps/fault-codes/page/runtime_paths.hpp"
#include <stdarg.h>

namespace faults {
namespace journal {
inline const char* action(Kind kind) { return kind == read_memory ? "read" : "clear"; }

inline const char* state(Status status) {
    static const char* const names[] = {"missing", "ok", "no_reply", "refused", "incomplete", "busy"};
    return names[status];
}

inline const char* ending(Ending end) { return end == done ? "done" : end == locked ? "locked" : "failed"; }

inline void say(const char* format, ...) __attribute__((format(printf, 1, 2)));
inline void say(const char* format, ...) {
    char line[200];
    va_list args;
    va_start(args, format);
    vsnprintf(line, sizeof line, format, args);
    va_end(args);
    log(line);
}

inline void launch(const Operation& op, Kind kind, Unit unit, bool started) {
    if (started) say("scan launch action=%s ecu=%s op=%llu result=started", action(kind), unitCode(unit),
                     (unsigned long long)op.id);
    else say("scan launch action=%s ecu=%s op=na result=failed", action(kind), unitCode(unit));
}

// the reason is the sentence the driver sees, so the log names the same check
inline void blocked(Unit unit, const char* reason) {
    say("clear blocked ecu=%s sent=no reason=\"%s\"", unitCode(unit), reason);
}

inline void unresolved(const Operation& op, const char* why, uint64_t elapsed_ms) {
    say("scan unresolved op=%llu action=%s ecu=%s reason=%s elapsed_ms=%llu limit_ms=120000 clear=%s",
        (unsigned long long)op.id, action(op.kind), unitCode(op.unit), why, (unsigned long long)elapsed_ms,
        op.kind == clear_memory ? "unknown" : "na");
}

// one line for the verdict, then one per unit the operation covered
inline void result(const Operation& op, const Result& r, uint64_t elapsed_ms) {
    say("scan result op=%llu action=%s ecu=%s end=%s reason=%s clear=%s elapsed_ms=%llu", (unsigned long long)op.id,
        action(op.kind), unitCode(op.unit), ending(r.ending), *r.reason ? r.reason : "na",
        *r.outcome ? r.outcome : "na", (unsigned long long)elapsed_ms);
    for (unsigned i = 0; i < all; ++i) {
        if (op.unit != all && op.unit != Unit(i)) continue;
        const UnitResult& u = r.units[i];
        say("scan unit op=%llu ecu=%s state=%s listed=%u omitted=%u nrc=%s", (unsigned long long)op.id,
            unitCode(Unit(i)), state(u.state), u.count, u.omitted, *u.refusal ? u.refusal : "na");
    }
}
}
}
#endif
