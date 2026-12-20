// SPDX-License-Identifier: GPL-3.0-only
// hand-written result and progress fixtures for the page
#include "apps/fault-codes/page/records.hpp"
#include <assert.h>
#include <string>
#include <string.h>

using namespace faults;

static const Operation read = {42, read_memory, all, 0};
static const Operation clear = {43, clear_memory, head, 0};
static const char header[] = "fault-codes 1\nop 42 read all\n";

static bool result(const std::string& text, const Operation& operation, Result& parsed) {
    FILE* file = tmpfile();
    assert(file);
    assert(fwrite(text.data(), 1, text.size(), file) == text.size());
    rewind(file);
    const bool valid = parseResult(file, operation, parsed);
    fclose(file);
    return valid;
}

static bool progress(const char* line, uint64_t id, Progress& parsed) {
    FILE* file = tmpfile();
    assert(file);
    assert(fputs(line, file) >= 0);
    rewind(file);
    const bool valid = parseProgress(file, id, parsed);
    fclose(file);
    return valid;
}

static void unitStates() {
    Result parsed;
    const std::string prefix = header;
    assert(result(prefix + "unit 12 ok 1 AF\nfault 12 A1B201 AD Low fuel pressure\nunit 63 no-reply 0 -\nend done\n",
                  read, parsed));
    assert(parsed.units[engine].state == ok && parsed.units[head].state == no_reply);
    assert(parsed.units[engine].count == 1 && parsed.units[engine].faults[0].status == 0xad);
    assert(!strcmp(parsed.units[engine].faults[0].code, "A1B201"));
    assert(!strcmp(parsed.units[engine].faults[0].text, "Low fuel pressure"));
    assert(result(prefix + "unit 12 refused-31 0 -\nunit 63 incomplete 1 -\nfault 63 E10001 04 \nend done\n",
                  read, parsed));
    assert(parsed.units[engine].state == refused && !strcmp(parsed.units[engine].refusal, "31"));
    assert(parsed.units[head].state == incomplete && !*parsed.units[head].faults[0].text);
    assert(result(prefix + "unit 12 busy 0 -\nunit 63 ok 0 -\nend done\n", read, parsed));
    assert(parsed.units[engine].state == busy && parsed.units[head].state == ok && !parsed.units[head].count);
    assert(result(prefix + "end busy\n", read, parsed) && parsed.ending == locked);
    assert(result(prefix + "end failed launch\n", read, parsed) && parsed.ending == failed);
}

static void malformedResults() {
    Result parsed;
    const std::string prefix = header;
    const std::string units = "unit 12 ok 0 -\nunit 63 ok 0 -\n";
    assert(!result(prefix + units, read, parsed));
    assert(!result(prefix + units + "end done", read, parsed));
    assert(!result(prefix + units + "end done\nextra\n", read, parsed));
    const Operation wrong = {43, read_memory, all, 0};
    assert(!result(prefix + units + "end done\n", wrong, parsed));
    assert(!result(prefix + "unit 12 ok 0 -\nend done\n", read, parsed));
    assert(!result(prefix + "unit 12 ok 1 -\nunit 63 ok 0 -\nend done\n", read, parsed));
    assert(!result(prefix + "unit 17 ok 0 -\nunit 63 ok 0 -\nend done\n", read, parsed));
    assert(!result(prefix + "unit 12 ok 2 -\nfault 12 A1B201 AD x\nend done\n", read, parsed));
    assert(!result(prefix + "unit 12 ok 1 -\nfault 12 !1B201 AD x\nend done\n", read, parsed));
    assert(!result(prefix + "unit 12 ok 1 -\nfault 12 A1B201 AD " +
                   std::string(121, 'x') + "\nunit 63 ok 0 -\nend done\n", read, parsed));
}

static void moreAndLongText() {
    Result parsed;
    const std::string long_text(120, 'x');
    std::string text = std::string(header) + "unit 12 ok 64 AB\n";
    for (unsigned index = 0; index < fault_limit; ++index)
        text += "fault 12 A1B201 80 " + long_text + "\n";
    assert(result(text + "more 12 5\nunit 63 ok 0 -\nend done\n", read, parsed));
    assert(parsed.units[engine].omitted == 5 && parsed.units[engine].faults[63].text == long_text);
    assert(!result(text + "more 12 5\nmore 12 2\nunit 63 ok 0 -\nend done\n", read, parsed));
}

static void clearResults() {
    Result parsed;
    const std::string clear_header = "fault-codes 1\nop 43 clear 63\n";
    assert(result(clear_header + "clear 63 cleared\nunit 63 ok 0 -\nend done\n", clear, parsed));
    assert(!strcmp(parsed.outcome, "cleared") && parsed.units[head].state == ok);
    assert(result(clear_header + "clear 63 blocked-lock\nend done\n", clear, parsed));
    assert(result(clear_header + "clear 63 refused-31\nunit 63 busy 0 -\nend done\n", clear, parsed));
    assert(result(clear_header + "clear 63 no-reply\nunit 63 no-reply 0 -\nend done\n", clear, parsed));
    assert(!result(clear_header + "clear 12 cleared\nend done\n", clear, parsed));
    assert(!result(clear_header + "clear 63 cleared\nend done\n", read, parsed));
}

static void progressSteps() {
    Progress parsed;
    assert(progress("op 42 - waiting-lock\n", 42, parsed) && parsed.step == waiting_lock && parsed.unit == all);
    assert(progress("op 42 12 identifying\n", 42, parsed) && parsed.step == identifying && parsed.unit == engine);
    assert(progress("op 42 63 reading\n", 42, parsed) && parsed.step == reading && parsed.unit == head);
    assert(progress("op 42 63 clearing\n", 42, parsed) && parsed.step == clearing);
    assert(progress("op 42 63 rereading\n", 42, parsed) && parsed.step == rereading);
    assert(!progress("op 43 63 reading\n", 42, parsed));
    assert(!progress("op 42 63 launching\n", 42, parsed));
    assert(!progress("op 42 63 reading\nextra\n", 42, parsed));
}

int main() {
    unitStates();
    malformedResults();
    moreAndLongText();
    clearResults();
    progressSteps();
}
