// SPDX-License-Identifier: GPL-3.0-only
// HMI delegates and reader records for the offline page flow
#ifndef APPS_FAULT_CODES_PAGE_TEST_PAGE_FRAMEWORK_HPP
#define APPS_FAULT_CODES_PAGE_TEST_PAGE_FRAMEWORK_HPP
// no other app shares the notice in the fixture
#define RAM3_APPS_NOTICE "missing/notice"
#define FAULTS_LIBRARY "fault-library.test"
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/test_page_clock.hpp"
#include "apps/fault-codes/page/test_page_table.hpp"
#include <map>
#include <string>

namespace fixture {
static unsigned reads, clears, polls, revokes;
static const char* result_text;
static const char* progress_text;
static faults::ReaderEvent next_event;
}

namespace bmw {
class IDispatcher {};
class Bundle {};
static std::map<unsigned, FocusHandler> states, actions;
static std::map<unsigned, std::string> models;
static std::map<unsigned, bool> visibility;
static CdsDelegate cds[2];

PluginApp::PluginApp(IDispatcher&, BasicString<char>, const Bundle&, const Bundle&) {}
PluginApp::~PluginApp() {}
void PluginApp::post(Runnable* task, unsigned delay_ms) {
    pthread_mutex_lock(&fixture::posts_lock);
    const fixture::Post post = {task, fixture::wall_ms + delay_ms};
    fixture::posts.push_back(post);
    pthread_mutex_unlock(&fixture::posts_lock);
}

void PluginApp::addHandler(unsigned state, unsigned event, const FocusHandler& handler) {
    assert(event == 1 && handler.object);
    states[state] = handler;
}

void PluginApp::addHandler(unsigned action, const FocusHandler& handler) {
    assert(handler.object);
    actions[action] = handler;
}

void PluginApp::triggerEvent(unsigned) {}
void PluginApp::triggerEvent(unsigned, const Parcel&) {}

bool PluginApp::updateModel(unsigned model, const char* text) {
    duringModel();
    models[model] = text;
    return true;
}

void PluginApp::setProperty(unsigned component, unsigned property, const Parcel& data) {
    if (property == 3) data.readBool(visibility[component]);
}

void PluginApp::cdsAddPropertyChangedEventHandler(BasicString<char>& property, unsigned, const CdsDelegate& route) {
    cds[strcmp(property.data(), "engine.RPMSpeed") != 0] = route;
}

static unsigned cds_gets;
void PluginApp::cdsGetPropertyAsync(BasicString<char>&, const CdsDelegate&) { ++cds_gets; }
static unsigned stopped;
static void send(unsigned id, const char* text);
void PluginApp::cdsRemovePropertyChangedEventHandler(BasicString<char>&) { assert(false); }
void PluginApp::stop() {
    ++stopped;
    assert(cds[0].object && cds[1].object);
    send(0, "{\"RPMSpeed\":700}");
    const unsigned reads = fixture::reads;
    const FocusHandler& action = actions[faults::read_action];
    assert(action.function(action.object, Parcel(true)));
    assert(fixture::reads == reads);
}

static void focus(unsigned state, bool active = true) {
    assert(states.count(state));
    const FocusHandler& route = states[state];
    assert(route.function(route.object, Parcel(active)));
}

static void press(unsigned id, int row = -1) {
    pressed_row = row;
    assert(actions.count(id));
    const FocusHandler& route = actions[id];
    assert(route.function(route.object, Parcel(true)));
}

static void send(unsigned id, const char* text) {
    unsigned short payload[160];
    assert(strlen(text) < sizeof payload / sizeof *payload);
    unsigned i = 0;
    do payload[i] = static_cast<unsigned char>(text[i]); while (text[i++]);
    const CdsDelegate& route = cds[id];
    assert(route.function(route.object, BasicString<unsigned short>(payload)));
}
}

namespace faults {
Reader::Reader(uint64_t) : operation(), result(), child_(0), started_(0), expired_(false) {}

bool Reader::start(Kind kind, Unit unit, uint64_t now, uint64_t until) {
    assert(!running() && (kind == read_memory || (until > now && until <= now + 2000)));
    ++(kind == read_memory ? fixture::reads : fixture::clears);
    const Operation next = {operation.id + 1, kind, unit, until};
    operation = next;
    started_ = now;
    child_ = 1;
    return true;
}
void Reader::revoke(uint64_t now) {
    fixture::revokes += running() && operation.kind == clear_memory && now <= operation.until + 50;
}
static FILE* record(const char* text) {
    FILE* file = tmpfile();
    assert(file && fputs(text, file) >= 0);
    rewind(file);
    return file;
}

ReaderEvent Reader::poll(uint64_t) {
    ++fixture::polls;
    if (fixture::next_event != unchanged) {
        child_ = 0;
        const ReaderEvent event = fixture::next_event;
        fixture::next_event = unchanged;
        return event;
    }
    if (!running() || !fixture::result_text) return unchanged;
    child_ = 0;
    FILE* file = record(fixture::result_text);
    fixture::result_text = 0;
    const bool valid = parseResult(file, operation, result);
    fclose(file);
    return valid ? result_ready : invalid_result;
}

bool Reader::progress(Progress& out) const {
    if (!running() || !fixture::progress_text) return false;
    FILE* file = record(fixture::progress_text);
    const bool valid = parseProgress(file, operation.id, out);
    fclose(file);
    return valid;
}
}
#endif
