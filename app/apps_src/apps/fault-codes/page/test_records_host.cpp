// SPDX-License-Identifier: GPL-3.0-only
// hand-written result and progress fixtures for the page (format 3: every unit of the car)
#include "apps/fault-codes/page/records.hpp"
#include <stdlib.h>
#include <string>
#include <string.h>

using namespace faults;

static int failures;
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); ++failures; } } while (0)

static const Operation read_op = {42, read_memory, all, 0, 0};
static const Operation search_op = {44, search_memory, all, 0, 0};
static const Operation clear_op = {43, clear_memory, 3, 0x29, 0};

static bool result(const std::string& text, const Operation& operation, Result& parsed) {
    FILE* file = tmpfile();
    if (!file) abort();
    fwrite(text.data(), 1, text.size(), file);
    rewind(file);
    const bool valid = parseResult(file, operation, parsed);
    fclose(file);
    return valid;
}

static bool progress(const char* line, uint64_t id, Progress& parsed) {
    FILE* file = tmpfile();
    if (!file) abort();
    fputs(line, file);
    rewind(file);
    const bool valid = parseProgress(file, id, parsed);
    fclose(file);
    return valid;
}

int main() {
    static Result r;
    // several units, each in the next slot, with names and faults
    const std::string many = "fault-codes 3\nop 42 read all\n"
        "unit 63 ok 0 01A2B3 - Head unit\n"
        "unit 12 ok 2 0F1810 MEVD17.2.4_N20 Engine\n"
        "fault 12 2A2800 2F exact Camshaft sensor\n"
        "fault 12 CD8B04 08 none \n"
        "unit 29 no-reply 0 - - Stability control (DSC)\n"
        "unit 18 refused-11 0 0A0B0C - Gearbox\n"
        "end done\n";
    CHECK(result(many, read_op, r));
    CHECK(r.ending == done);
    CHECK(r.units[0].address == 0x63 && r.units[0].state == ok && !r.units[0].count);
    CHECK(r.units[1].address == 0x12 && r.units[1].count == 2 && !strcmp(r.units[1].name, "Engine"));
    CHECK(!strcmp(r.units[1].faults[0].code, "2A2800") && r.units[1].faults[0].status == 0x2F);
    CHECK(!strcmp(r.units[1].faults[0].text, "Camshaft sensor") && !r.units[1].faults[1].text[0]);
    CHECK(!strcmp(r.units[1].type, "MEVD17.2.4 N20") && !r.units[0].type[0]);
    CHECK(r.units[1].faults[0].match == exact_text && r.units[1].faults[1].match == no_text);
    CHECK(r.units[2].address == 0x29 && r.units[2].state == no_reply && !strcmp(r.units[2].name, "Stability control (DSC)"));
    CHECK(r.units[3].state == refused && !strcmp(r.units[3].refusal, "11"));
    CHECK(!r.units[4].present);
    // a search answers as a search; a read record does not count for it
    CHECK(!result(many, search_op, r));
    std::string searched = many;
    searched.replace(searched.find("op 42 read"), 10, "op 44 search");
    CHECK(result(searched, search_op, r));
    // format 1 and a unit line without its name are refused
    CHECK(!result("fault-codes 2\nop 42 read all\nend done\n", read_op, r));
    CHECK(!result("fault-codes 3\nop 42 read all\nunit 12 ok 0 0B1C2D\nend done\n", read_op, r));
    // a fault of a unit not announced, more faults than announced, no end: refused
    CHECK(!result("fault-codes 3\nop 42 read all\nfault 12 2A2800 2F near x\nend done\n", read_op, r));
    CHECK(!result("fault-codes 3\nop 42 read all\nunit 12 ok 1 01 - E\nfault 12 2A2800 2F near x\n"
                  "fault 12 2A2801 2F near x\nend done\n", read_op, r));
    CHECK(!result("fault-codes 3\nop 42 read all\nunit 12 ok 0 01 - E\n", read_op, r));
    // a fault line without how sure its text is
    CHECK(!result("fault-codes 3\nop 42 read all\nunit 12 ok 1 01 - E\nfault 12 2A2800 2F x\nend done\n", read_op, r));
    // an empty read is a valid "nothing answered"
    CHECK(result("fault-codes 3\nop 42 read all\nend done\n", read_op, r) && !r.units[0].present);
    // address 00 (the junction box) is a unit like any other
    CHECK(result("fault-codes 3\nop 42 read all\nunit 00 ok 0 01 - Junction box\nend done\n", read_op, r) &&
          r.units[0].present && !r.units[0].address && !strcmp(r.units[0].name, "Junction box"));
    // more units than slots
    std::string full = "fault-codes 3\nop 42 read all\n";
    for (unsigned i = 1; i <= all + 1; ++i) {
        char line[64];
        snprintf(line, sizeof line, "unit %02X ok 0 01 - U\n", i);
        full += line;
    }
    CHECK(!result(full + "end done\n", read_op, r));
    // a clear fills the slot it asked for, for its own address only
    CHECK(result("fault-codes 3\nop 43 clear 29\nclear 29 cleared\nunit 29 ok 0 0C0D0E - DSC\nend done\n", clear_op, r));
    CHECK(!strcmp(r.outcome, "cleared") && r.units[3].address == 0x29 && r.units[3].state == ok && !r.units[0].present);
    CHECK(!result("fault-codes 3\nop 43 clear 29\nclear 29 cleared\nunit 12 ok 0 01 - E\nend done\n", clear_op, r));
    CHECK(!result("fault-codes 3\nop 43 clear 29\nunit 29 ok 0 01 - E\nend done\n", clear_op, r));
    CHECK(result("fault-codes 3\nop 43 clear 29\nclear 29 blocked-busy\nunit 29 busy 0 - - DSC\nend done\n", clear_op, r));
    // progress names an address or none
    Progress p;
    CHECK(progress("op 42 29 identifying\n", 42, p) && p.address == 0x29 && p.step == identifying);
    CHECK(progress("op 42 - waiting-lock\n", 42, p) && p.address == -1 && p.step == waiting_lock);
    CHECK(progress("op 42 00 reading\n", 42, p) && p.address == 0);
    CHECK(!progress("op 41 29 reading\n", 42, p));
    CHECK(!progress("op 42 F4 reading\n", 42, p));
    char code[4];
    CHECK(!strcmp(addressCode(0x0A, code), "0A") && !strcmp(operationCode(read_op, code), "all"));
    CHECK(!strcmp(addressCode(0, code), "00") && !strcmp(addressCode(-1, code), "all"));
    CHECK(!strcmp(operationCode(clear_op, code), "29"));
    printf("%d failed\n", failures);
    return failures ? 1 : 0;
}
