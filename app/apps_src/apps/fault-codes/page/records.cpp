// SPDX-License-Identifier: GPL-3.0-only
// validation of complete, matching fault reader records
#include "apps/fault-codes/page/record_fields.hpp"
#include <limits.h>

namespace faults {
const char* addressCode(int address, char (&text)[4]) {
    if (address < 0) return "all";
    snprintf(text, sizeof text, "%02X", address);
    return text;
}

const char* operationCode(const Operation& operation, char (&text)[4]) {
    return addressCode(operation.kind == clear_memory ? int(operation.address) : -1, text);
}

static const char* kindName(Kind kind) {
    return kind == read_memory ? "read" : kind == search_memory ? "search" : "clear";
}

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
    const char* variant = field(rest);
    if (!same(variant, "-") && !hex(variant, strlen(variant))) return false;
    unit.identified = !same(variant, "-");
    unit.count = unsigned(count);
    const char* type = field(rest);
    if (!singleWord(type, sizeof unit.type)) return false;
    if (!same(type, "-")) strcpy(unit.type, type);
    for (char* c = unit.type; *c; ++c) if (*c == '_') *c = ' ';
    // the unit's name is the rest of the line
    if (!*rest || strlen(rest) > name_limit) return false;
    strcpy(unit.name, rest);
    return true;
}

static bool faultLine(char* rest, Fault& fault) {
    const char* code = field(rest);
    const char* status = field(rest);
    const char* match = field(rest);
    if (same(match, "exact")) fault.match = exact_text;
    else if (same(match, "near")) fault.match = near_text;
    else if (same(match, "none")) fault.match = no_text;
    else return false;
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
    Unit current = all, slots = 0;
    unsigned seen = 0;
    char buffer[256];
    while (line(file, buffer)) {
        char* rest = buffer;
        const char* key = field(rest);
        const bool complete = current == all || seen == out.units[current].count;
        if (same(key, "end")) {
            if (!complete || !endLine(rest, out) || getc(file) != EOF || ferror(file)) return false;
            if (out.ending != done) return true;
            return op.kind != clear_memory || *out.outcome != 0;
        }
        const int address = parseAddress(field(rest));
        if (address < 0 || (op.kind == clear_memory && unsigned(address) != op.address)) return false;
        // a clear fills the slot it was asked for; a read gives each new unit the next slot
        Unit unit = op.kind == clear_memory ? op.unit : all;
        for (Unit i = 0; op.kind != clear_memory && i < slots; ++i)
            if (out.units[i].present && out.units[i].address == unsigned(address)) unit = i;
        if (unit == all) {
            if (!same(key, "unit") || slots == all) return false;
            unit = slots++;
        }
        UnitResult& entry = out.units[unit];
        if (same(key, "unit")) {
            if (!complete || entry.state || !unitLine(rest, entry)) return false;
            entry.address = unsigned(address);
            entry.present = true;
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
    char buffer[256];
    char code[4];
    if (!line(file, buffer) || !same(buffer, "fault-codes 3") || !line(file, buffer)) return false;
    char* rest = buffer;
    if (!opField(rest, op.id) || !same(field(rest), kindName(op.kind)) || !same(rest, operationCode(op, code)))
        return false;
    return body(file, op, out);
}

bool parseProgress(FILE* file, uint64_t id, Progress& out) {
    static const char* const steps[] = {"waiting-lock", "identifying", "reading", "clearing", "rereading"};
    char buffer[256];
    if (!line(file, buffer) || getc(file) != EOF || ferror(file)) return false;
    char* rest = buffer;
    if (!opField(rest, id)) return false;
    const char* value = field(rest);
    const int address = same(value, "-") ? -1 : parseAddress(value);
    if (address < 0 && !same(value, "-")) return false;
    for (unsigned i = 0; i < sizeof steps / sizeof *steps; ++i) {
        if (same(rest, steps[i])) {
            out.address = address;
            out.step = Step(i);
            return true;
        }
    }
    return false;
}
}
