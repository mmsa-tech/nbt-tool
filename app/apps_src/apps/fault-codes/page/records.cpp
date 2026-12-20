// SPDX-License-Identifier: GPL-3.0-only
// validation of complete, matching fault reader records
#include "apps/fault-codes/page/record_fields.hpp"
#include <limits.h>

namespace faults {
const char* unitName(Unit unit) { return unit == engine ? "Engine electronics" : "Head unit"; }
const char* unitCode(Unit unit) { return unit == engine ? "12" : unit == head ? "63" : "all"; }

static bool unitLine(char* rest, UnitResult& unit) {
    const char* state = field(rest);
    if (same(state, "ok")) unit.state = ok;
    else if (same(state, "no-reply")) unit.state = no_reply;
    else if (same(state, "incomplete")) unit.state = incomplete;
    else if (same(state, "busy")) unit.state = busy;
    else if (refusal(state)) {
        unit.state = refused;
        strcpy(unit.refusal, state + 8);
    } else return false;
    uint64_t count;
    if (!decimal(field(rest), count) || count > fault_limit || (count && unit.state != ok && unit.state != incomplete))
        return false;
    if (!same(rest, "-") && !hex(rest, strlen(rest))) return false;
    unit.identified = !same(rest, "-");
    unit.count = unsigned(count);
    return true;
}

static bool faultLine(char* rest, Fault& fault) {
    const char* code = field(rest);
    const char* status = field(rest);
    if (!hex(code, 6) || !hex(status, 2) || strlen(rest) > text_limit) return false;
    strcpy(fault.code, code);
    fault.status = unsigned(16 * hexDigit(status[0]) + hexDigit(status[1]));
    strcpy(fault.text, rest);
    return true;
}

static bool clearLine(const char* rest, Result& result) {
    if (*result.outcome || !singleWord(rest, sizeof result.outcome)) return false;
    if (!same(rest, "cleared") && !same(rest, "no-reply") && !same(rest, "unknown") && !refusal(rest) &&
        !(strncmp(rest, "blocked-", 8) == 0 && rest[8])) return false;
    strcpy(result.outcome, rest);
    return true;
}

static bool endLine(const char* rest, Result& result) {
    if (same(rest, "done")) result.ending = done;
    else if (same(rest, "busy")) result.ending = locked;
    else if (strncmp(rest, "failed ", 7) == 0 && singleWord(rest + 7, sizeof result.reason)) {
        result.ending = failed;
        strcpy(result.reason, rest + 7);
    } else return false;
    return true;
}

static bool body(FILE* file, const Operation& op, Result& out) {
    Unit current = all;
    unsigned seen = 0;
    char buffer[192];
    while (line(file, buffer)) {
        char* rest = buffer;
        const char* key = field(rest);
        const bool complete = current == all || seen == out.units[current].count;
        if (same(key, "end")) {
            if (!complete || !endLine(rest, out) || getc(file) != EOF || ferror(file)) return false;
            if (out.ending != done) return true;
            return op.kind == read_memory ? out.units[engine].state && out.units[head].state
                                          : *out.outcome != 0;
        }
        const Unit unit = parseUnit(field(rest));
        if (unit == all || (op.kind == clear_memory && unit != op.unit)) return false;
        UnitResult& entry = out.units[unit];
        if (same(key, "unit")) {
            if (!complete || entry.state || !unitLine(rest, entry)) return false;
            if (op.kind == clear_memory && !*out.outcome) return false;
            current = unit;
            seen = 0;
        } else if (same(key, "fault")) {
            if (unit != current || complete || !faultLine(rest, entry.faults[seen])) return false;
            ++seen;
        } else if (same(key, "more")) {
            uint64_t count;
            if (unit != current || !complete || entry.omitted || entry.count != fault_limit ||
                !decimal(rest, count) || !count || count > UINT_MAX) return false;
            entry.omitted = unsigned(count);
        } else if (same(key, "clear")) {
            if (op.kind != clear_memory || current != all || !clearLine(rest, out)) return false;
        } else return false;
    }
    return false;
}

bool parseResult(FILE* file, const Operation& op, Result& out) {
    memset(&out, 0, sizeof out);
    char buffer[192];
    if (!line(file, buffer) || !same(buffer, "fault-codes 1") || !line(file, buffer)) return false;
    char* rest = buffer;
    if (!opField(rest, op.id) || !same(field(rest), op.kind == read_memory ? "read" : "clear") ||
        !same(rest, unitCode(op.unit))) return false;
    return body(file, op, out);
}

bool parseProgress(FILE* file, uint64_t id, Progress& out) {
    static const char* const steps[] = {"waiting-lock", "identifying", "reading", "clearing", "rereading"};
    char buffer[192];
    if (!line(file, buffer) || getc(file) != EOF || ferror(file)) return false;
    char* rest = buffer;
    if (!opField(rest, id)) return false;
    const char* value = field(rest);
    const Unit unit = parseUnit(value);
    if (unit == all && !same(value, "-")) return false;
    for (unsigned i = 0; i < sizeof steps / sizeof *steps; ++i) {
        if (same(rest, steps[i])) {
            out.unit = unit;
            out.step = Step(i);
            return true;
        }
    }
    return false;
}
}
