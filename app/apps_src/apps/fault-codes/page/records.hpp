// SPDX-License-Identifier: GPL-3.0-only
// the fault reader records consumed by the page
#ifndef APPS_FAULT_CODES_PAGE_RECORDS_HPP
#define APPS_FAULT_CODES_PAGE_RECORDS_HPP

#include <stdint.h>
#include <stdio.h>

namespace faults {
enum Unit { engine, head, all };
enum Kind { read_memory, clear_memory };
enum Status { missing, ok, no_reply, refused, incomplete, busy };
enum Ending { done, locked, failed };
enum Step { waiting_lock, identifying, reading, clearing, rereading };
enum { fault_limit = 64, text_limit = 120 };

struct Operation {
    uint64_t id;
    Kind kind;
    Unit unit;
    uint64_t until;
};

struct Fault {
    char code[7];
    unsigned status;
    char text[text_limit + 1];
};

struct UnitResult {
    Status state;
    bool identified;
    unsigned count, omitted;
    char refusal[3];
    Fault faults[fault_limit];
};

struct Result {
    Ending ending;
    char reason[64], outcome[64];
    UnitResult units[all];
};

struct Progress {
    Unit unit;
    Step step;
};

const char* unitName(Unit unit);
const char* unitCode(Unit unit);
bool parseResult(FILE* file, const Operation& operation, Result& result);
bool parseProgress(FILE* file, uint64_t id, Progress& progress);
}
#endif
