// SPDX-License-Identifier: GPL-3.0-only
// what the drawn screens show for a read of the car, and the way through them to a clear: the page's own code with
// iDrive and the reader process replaced. Builds with Zig on Windows too (test_page_pc.py).
#include <map>
#include <string>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <stdint.h>
#define private public
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/cds_samples.hpp"
#undef private

using namespace faults;

static int failures;
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); ++failures; } } while (0)

uint64_t test_clock_ms = 1000000;
static std::map<unsigned, std::string> texts;
static std::map<unsigned, unsigned> pictures;
static unsigned reads, clears;

namespace bmw {
class IDispatcher {};
class Bundle {};
template<> BasicString<char>::BasicString(const char* text) : characters_(strdup(text)) {}
template<> BasicString<char>::~BasicString() { free(characters_); }
Parcel::Parcel(bool value) : storage_() { storage_[0] = value; }
bool Parcel::readBool(bool& value) const { value = storage_[0] != 0; return true; }
ImageID::ImageID(unsigned id) : words_() { words_[0] = id; }
PluginApp::PluginApp(IDispatcher&, BasicString<char>, const Bundle&, const Bundle&) {}
PluginApp::~PluginApp() {}
void PluginApp::addHandler(unsigned, unsigned, const FocusHandler&) {}
void PluginApp::addHandler(unsigned, const FocusHandler&) {}
void PluginApp::post(Runnable*, unsigned) {}
void PluginApp::triggerEvent(unsigned) {}
void PluginApp::triggerEvent(unsigned, const Parcel&) {}
void PluginApp::setProperty(unsigned, unsigned, const Parcel&) {}
bool PluginApp::updateModel(unsigned id, const char* text) { texts[id] = text; return true; }
bool PluginApp::updateModel(unsigned id, const ImageID& image) {
    memcpy(&pictures[id], &image, sizeof(unsigned));
    return true;
}
}

namespace faults {
Reader::Reader(uint64_t) : operation(), result(), child_(0), started_(0), expired_(false) {}
bool Reader::start(Kind kind, Unit unit, unsigned address, uint64_t now, uint64_t until) {
    ++(kind == clear_memory ? clears : reads);
    const Operation next = {operation.id + 1, kind, unit, address, until};
    operation = next;
    started_ = now;
    child_ = 1;
    return true;
}
bool Reader::progress(Progress& out) const {
    out.address = 0x12;
    out.step = reading;
    return running();
}
// no timers: the test finishes a read itself
void Page::wake(void*, unsigned) {}
void Page::startupDue(void*, unsigned) {}
void Page::dispatch(unsigned) {}
void Page::prove() {}
void Page::subscribe() {}
}

static std::string text(unsigned state, unsigned slot) { return texts[model(state, slot)]; }
static unsigned image(unsigned state, unsigned slot) { return pictures[model(state, slot)]; }
static std::string cell(unsigned state, unsigned row, unsigned part) { return text(state, rowSlot(row, part)); }
static unsigned art(unsigned state, unsigned row, unsigned part) { return image(state, rowSlot(row, part)); }

static void focus(Page& page, unsigned state) {
    if (page.focused_) {
        const bmw::Parcel off(false);
        Page::focus(&page.routes_[page.focused_], off);
    }
    const bmw::Parcel on(true);
    Page::focus(&page.routes_[state], on);
}

static void finish(Page& page, const char* what, const std::string& units) {
    char head[80];
    snprintf(head, sizeof head, "fault-codes 3\nop %llu %s\n", (unsigned long long)page.reader_.operation.id, what);
    FILE* file = tmpfile();
    if (!file) abort();
    const std::string all_text = head + units + "end done\n";
    fwrite(all_text.data(), 1, all_text.size(), file);
    rewind(file);
    const bool valid = parseResult(file, page.reader_.operation, page.reader_.result);
    fclose(file);
    CHECK(valid);
    page.reader_.child_ = 0;
    test_clock_ms += 1000;
    pthread_mutex_lock(&page.lock_);
    page.apply(valid ? result_ready : invalid_result);
    page.draw();
    pthread_mutex_unlock(&page.lock_);
}

static const char car[] =
    "unit 63 ok 1 0F1A30 NBT Head unit\nfault 63 B7F811 08 exact Antenna 1: open circuit\n"
    "unit 00 ok 0 0A0001 - Junction box\n"
    "unit 12 ok 3 0F1810 MEVD17.2.4_N20 Engine\n"
    "fault 12 119301 AF exact Rail pressure sensor, electrical: Short circuit to ground, and then a good deal more "
    "text than two lines of a split screen hold for anybody\n"
    "fault 12 2A2800 2C near Camshaft sensor\nfault 12 FFFFF0 08 none \n"
    "unit 72 refused-11 0 - - Seat\n"
    "unit 56 ok 0 0A5601 - Roof\n"
    "unit 40 ok 1 0A4001 - Car access\nfault 40 804415 08 near Key\n";

int main() {
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    const bmw::Parcel press(true);
    static Page page(dispatcher, "FaultCodes", bundle, bundle);

    focus(page, home);
    CHECK(text(home, message_slot) == "Choose Read or Search on the left." && text(home, headline_slot).empty());
    CHECK(art(home, 0, frame_slot) == image_none && image(home, count_slot) == image_none);
    Page::pressRead(&page, press);
    Page::pressRead(&page, press);
    CHECK(reads == 1);
    pthread_mutex_lock(&page.lock_);
    page.draw();
    pthread_mutex_unlock(&page.lock_);
    CHECK(text(home, message_slot) == "Reading unit 12 ...");
    finish(page, "read all", car);

    // faults now first, then stored ones, then the unit without a reading, then one row for all the others
    CHECK(text(home, message_slot).empty());
    CHECK(image(home, count_slot) == image_digit + 5 && image(home, count_slot + 1) == image_none);
    CHECK(text(home, headline_slot) == "faults in 3 units" && text(home, subline_slot) == "6 units read, rows 1-4 of 5");
    CHECK(text(home, active_slot) == "1 active" && text(home, stored_slot) == "4 stored");
    CHECK(cell(home, 0, name_slot) == "Engine" && cell(home, 0, kind_slot) == "MEVD17.2.4 N20");
    CHECK(cell(home, 0, value_slot) == "3 faults" && art(home, 0, badge_slot) == badge_active);
    CHECK(art(home, 0, frame_slot) == home_row + row_chosen && art(home, 1, frame_slot) == home_row);
    CHECK(art(home, 0, frame_split_slot) == home_row + row_chosen + row_split);
    CHECK(art(home, 0, stripe_slot) == stripe_red && art(home, 1, stripe_slot) == stripe_amber);
    CHECK(cell(home, 1, name_slot) == "Head unit" && cell(home, 2, name_slot) == "Car access");
    CHECK(cell(home, 3, name_slot) == "Seat" && cell(home, 3, value_slot) == "refused");
    for (unsigned i = 0; i < 9; ++i) Page::pressDown(&page, press);
    CHECK(cell(home, 0, name_slot) == "2 other units" && cell(home, 0, value_slot) == "no faults");
    CHECK(art(home, 0, stripe_slot) == stripe_green && art(home, 1, frame_slot) == image_none);

    // the units without faults: a list of their own, with nothing to clear
    Page::pressSelect(&page, press);
    focus(page, unit_base);
    CHECK(text(unit_base, message_slot) == "Units without faults" && cell(unit_base, 0, kind_slot) == "Junction box");
    CHECK(cell(unit_base, 1, name_slot) == "56" && art(unit_base, 0, badge_slot) == image_none);
    Page::pressDown(&page, press);
    Page::pressDetail(&page, press);
    focus(page, detail);
    CHECK(text(detail, message_slot) == "No fault" && text(detail, unit_name_slot) == "Roof (56)");
    CHECK(image(detail, code_slot) == image_none && text(detail, sure_slot).empty());
    focus(page, confirm_base);
    Page::pressClear(&page, press);
    focus(page, result_base);
    CHECK(!clears && text(result_base, 0) == "No clear request to show.");

    // the engine
    focus(page, home);
    for (unsigned i = 0; i < 9; ++i) Page::pressUp(&page, press);
    Page::pressSelect(&page, press);
    focus(page, unit_base);
    CHECK(text(unit_base, message_slot) == "Engine  MEVD17.2.4 N20" && text(unit_base, state_slot) == "Fault 1 of 3");
    CHECK(cell(unit_base, 0, name_slot) == "119301" && art(unit_base, 0, badge_slot) == badge_active);
    CHECK(art(unit_base, 1, badge_slot) == badge_stored && cell(unit_base, 2, kind_slot) == "Description unavailable");
    // a long text breaks at a space, and its last line says that there is more
    const std::string first_line = text(unit_base, text_slot), second = text(unit_base, text_split_slot + 1);
    CHECK(first_line.find("Rail pressure sensor, electrical: Short") == 0 && first_line.size() < 60);
    CHECK(second.size() > 20 && second.substr(second.size() - 3) == "...");
    CHECK(text(unit_base, text_split_slot).size() < text(unit_base, text_slot).size());
    Page::pressDetail(&page, press);
    focus(page, detail);
    CHECK(image(detail, code_slot) == image_digit + 1 && image(detail, code_slot + 2) == image_digit + 9);
    CHECK(image(detail, code_badge_slot) == badge_active && text(detail, unit_kind_slot) == "MEVD17.2.4 N20");
    CHECK(text(detail, sure_slot) == "Text for this unit version" && image(detail, sure_dot) == image_green);
    Page::pressDown(&page, press);
    CHECK(text(detail, sure_slot) == "Text of a similar unit, may differ" && image(detail, sure_dot) == image_amber);
    CHECK(image(detail, code_badge_slot) == badge_stored);
    CHECK(image(detail, code_slot + 1) == image_digit + 10);
    Page::pressDown(&page, press);
    CHECK(text(detail, sure_slot).empty() && text(detail, lines_slot) == "Description unavailable");
    CHECK(image(detail, code_slot) == image_digit + 15 && image(detail, code_slot + 5) == image_digit);

    // a clear needs the engine off, the car standing, the confirmation and its button; one press sends one clear
    focus(page, unit_base);
    focus(page, confirm_base);
    CHECK(text(confirm_base, 1) == "Engine (12)");
    test_clock_ms += 100;
    Page::pressClear(&page, press);
    focus(page, result_base);
    CHECK(!clears && !text(result_base, 0).empty());
    test_clock_ms += 30000;
    page.permission_.samples[0] = decodeSample("{\"RPMSpeed\":0}", 0, test_clock_ms);
    page.permission_.samples[1] = decodeSample("{\"speedActual\":0}", 1, test_clock_ms);
    focus(page, confirm_base);
    focus(page, result_base);
    CHECK(!clears);
    focus(page, confirm_base);
    test_clock_ms += 100;
    Page::pressClear(&page, press);
    focus(page, result_base);
    CHECK(clears == 1 && page.reader_.operation.address == 0x12);
    finish(page, "clear 12", "clear 12 cleared\nunit 12 ok 0 0F1810 MEVD17.2.4_N20 Engine\n");
    CHECK(text(result_base, 0) == "Fault memory cleared." && text(result_base, 1) == "no pending or confirmed faults");
    focus(page, unit_base);
    CHECK(text(unit_base, text_slot) == "no pending or confirmed faults" && art(unit_base, 0, frame_slot) == image_none);
    focus(page, home);
    CHECK(cell(home, 0, name_slot) == "Head unit" && text(home, headline_slot) == "faults in 2 units");
    CHECK(image(home, active_dot) == image_none && text(home, active_slot).empty());

    // a car without faults
    Page::pressRead(&page, press);
    finish(page, "read all", "unit 00 ok 0 01 - Junction box\nunit 12 ok 0 0F1810 MEVD17.2.4_N20 Engine\n");
    CHECK(cell(home, 0, name_slot) == "All 2 units" && image(home, count_slot) == image_digit);
    CHECK(text(home, headline_slot) == "faults" && text(home, subline_slot) == "2 units read");
    // no picture has more digits than two
    std::string many;
    for (unsigned u = 1; u <= 3; ++u) {
        char line[96];
        snprintf(line, sizeof line, "unit %02X ok 40 01 - U\n", u);
        many += line;
        for (unsigned f = 0; f < 40; ++f) {
            snprintf(line, sizeof line, "fault %02X %06X 08 none \n", u, f);
            many += line;
        }
    }
    Page::pressRead(&page, press);
    finish(page, "read all", many);
    CHECK(text(home, headline_slot) == "120 faults in 3 units" && image(home, count_slot) == image_none);
    printf("%d failed\n", failures);
    return failures ? 1 : 0;
}
