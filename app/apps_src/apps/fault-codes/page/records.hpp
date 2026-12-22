// SPDX-License-Identifier: GPL-3.0-only
// the fault reader records consumed by the page
#ifndef APPS_FAULT_CODES_PAGE_RECORDS_HPP
#define APPS_FAULT_CODES_PAGE_RECORDS_HPP

#include <stdint.h>
#include <stdio.h>

namespace faults {
// a unit is a slot of the last read: the reader lists every control unit that answered, in its order
typedef unsigned Unit;
enum { all = 40 };
// read: the units found before; search: every address of the text list, which also renews that list
enum Kind { read_memory, clear_memory, search_memory };
enum Status { missing, ok, no_reply, refused, incomplete, busy };
enum Ending { done, locked, failed };
enum Step { waiting_lock, identifying, reading, clearing, rereading };
enum { fault_limit = 40, text_limit = 160, name_limit = 47, type_limit = 23 };
// how sure a description is: for this variant of the unit, for another one perhaps, or there is none
enum Match { no_text, near_text, exact_text };

struct Operation {
    uint64_t id;
    Kind kind;
    Unit unit;          // clear: the slot of the unit
    unsigned address;   // clear: its diagnostic address
    uint64_t until;
};

struct Fault {
    char code[7];
    unsigned status;
    Match match;
    char text[text_limit + 1];
};

struct UnitResult {
    bool present;       // the slot holds a unit (address 00 is a unit too)
    unsigned address;
    char name[name_limit + 1];
    char type[type_limit + 1];  // the variant, empty when faults.db does not have it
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
    int address;        // -1 for none
    Step step;
};

// the address as the reader writes it, or "all" for -1
const char* addressCode(int address, char (&text)[4]);
const char* operationCode(const Operation& operation, char (&text)[4]);
bool parseResult(FILE* file, const Operation& operation, Result& result);
bool parseProgress(FILE* file, uint64_t id, Progress& progress);
}
#endif
