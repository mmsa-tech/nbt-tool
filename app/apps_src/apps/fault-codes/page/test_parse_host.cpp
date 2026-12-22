// SPDX-License-Identifier: GPL-3.0-only
// the page's parser on a result file the reader wrote: test_parse_host <file> <read|search|clear> <op> [<address>]
#include "apps/fault-codes/page/records.hpp"
#include <stdlib.h>
#include <string.h>

using namespace faults;

int main(int argc, char** argv) {
    if (argc < 4) return 2;
    static Result result;
    Operation op = {strtoull(argv[3], 0, 10), read_memory, all, 0, 0};
    if (!strcmp(argv[2], "search")) op.kind = search_memory;
    if (!strcmp(argv[2], "clear")) {
        op.kind = clear_memory;
        op.unit = 0;
        op.address = argc > 4 ? unsigned(strtoul(argv[4], 0, 16)) : 0;
    }
    FILE* file = fopen(argv[1], "rb");
    if (!file) return 3;
    const bool valid = parseResult(file, op, result);
    fclose(file);
    printf("valid %d ending %d outcome %s\n", valid, result.ending, result.outcome);
    for (unsigned i = 0; i < all && valid; ++i) {
        const UnitResult& u = result.units[i];
        if (!u.present) continue;
        printf("slot %u unit %02X state %d count %u omitted %u name %s\n", i, u.address, u.state, u.count, u.omitted,
               u.name);
        printf("type %02X [%s]\n", u.address, u.type);
        for (unsigned f = 0; f < u.count; ++f)
            printf("fault %02X %s %u %s\n", u.address, u.faults[f].code, u.faults[f].match, u.faults[f].text);
    }
    return valid ? 0 : 1;
}
