// SPDX-License-Identifier: GPL-3.0-only
// the page "Cluster temperatures": takes oil and coolant from iDrive's own vehicle data, hands them to nbt_dials once
// a second and keeps that program running while the temperatures are switched on, from every start of the head unit on
#include "apps/cluster-temperatures/page/paths.hpp"
#include "apps/cluster-temperatures/page/text.hpp"
#include "apps/cluster-temperatures/program/values.h"
#include "platform/idrive/data_table.hpp"
#include "platform/idrive/hold.hpp"
#include "platform/idrive/program.hpp"
#include "platform/idrive/wakeup.hpp"
#include <new>
#include <signal.h>
#include <stdlib.h>

namespace dials_page {
using page_runtime::Hold;

// one of iDrive's own pictures in a list; 87 is the framework's type of PreinstImageID
class PictureCell : public bmw::Variant::IObjectContainer {
public:
    explicit PictureCell(unsigned picture) : picture_(picture), kind_(87) {}
    virtual unsigned type() const { return 87; }
    virtual IObjectContainer* clone() const { return new PictureCell(picture_); }
private:
    unsigned picture_, kind_;
};

class Page : public bmw::PluginApp {
public:
    Page(bmw::IDispatcher&, const char*, const bmw::Bundle&, const bmw::Bundle&);
    void begin();
    void close();

private:
    enum { state_page = 110, press_on = 120, press_off = 121, press_test = 122 };
    enum { status_row = 130, on_row = 131, off_row = 132, test_row = 133, gap_row = 134 };
    enum { check_mark = 58527, no_mark = 62332 };      // of iDrive's own selection lists
    enum { subscribe_after_ms = 8000, first_start_ms = 20000, proof_after_ms = 60000, test_ms = 10000,
           value_quiet_ms = 2000, start_again_ms = 5000, start_slow_ms = 60000 };
    enum Property { temperature, route, properties };
    enum { spare_posts = 4 };
    struct Work : public bmw::Runnable {
        Page* page;
        bool queued;
        void run() { page->work(this); }
    };
    struct Feed { Page* page; Property id; };

    static bool focus(void*, const bmw::Parcel&);
    static bool pressOn(void*, const bmw::Parcel&);
    static bool pressOff(void*, const bmw::Parcel&);
    static bool pressTest(void*, const bmw::Parcel&);
    static bool receive(void*, const bmw::BasicString<unsigned short>&);
    static void wake(void*, unsigned);
    void second();
    void work(Work*);
    void switchTo(bool);
    void ask(uint64_t);
    void draw(bool);
    void row(unsigned model, bool marked, const char* text, const char* beside);

    page_runtime::Wakeup clock_;
    pthread_mutex_t lock_;
    Work work_[spare_posts];
    Feed feeds_[properties];
    struct values values_;
    uint64_t created_, asked_, started_;
    unsigned starts_;
    pid_t program_;
    bool closing_, focused_, subscribed_, proven_, fresh_;
    char shown_[160];
};

static const char* const property_names[] = {"engine.temperature", "navigation.guidanceStatus"};

Page::Page(bmw::IDispatcher& dispatcher, const char* name, const bmw::Bundle& params, const bmw::Bundle& config)
    : PluginApp(dispatcher, bmw::BasicString<char>(name), params, config), clock_(wake, this), values_(),
      created_(page_runtime::now_ms()), asked_(0), started_(0), starts_(0), program_(-1), closing_(false),
      focused_(false), subscribed_(false), proven_(false), fresh_(false), shown_() {
    pthread_mutex_init(&lock_, 0);
    values_.oil = values_.coolant = no_value;
    values_.on = access(on_path, F_OK) == 0;
    for (unsigned i = 0; i < spare_posts; ++i) {
        work_[i].page = this;
        work_[i].queued = false;
    }
    for (unsigned i = 0; i < properties; ++i) {
        feeds_[i].page = this;
        feeds_[i].id = Property(i);
    }
    bmw::FocusHandler on = {this, pressOn}, off = {this, pressOff}, test = {this, pressTest}, seen = {this, focus};
    addHandler(press_on, on);
    addHandler(press_off, off);
    addHandler(press_test, test);
    addHandler(state_page, 1, seen);
}

void Page::begin() { clock_.arm(1000, 0); }

void Page::wake(void* object, unsigned) {
    Page& page = *static_cast<Page*>(object);
    page.second();
    page.clock_.arm(1000, 0);
}

// on the page's own clock thread: files and the program, never iDrive's thread
void Page::second() {
    const uint64_t now = page_runtime::now_ms();
    char line[160];
    bool start = false, prove_now = false;
    Work* post_now = 0;
    int length;
    {
        Hold hold(lock_);
        if (closing_) return;
        const bool wanted = values_.on || now < values_.test_until;
        values_.beat = now;
        length = values_print(line, sizeof line, &values_);
        const bool alive = program_ > 1 && kill(program_, 0) == 0;
        // the first start waits until iDrive has started; a program that keeps ending is started rarely
        const unsigned rest = starts_ > 5 ? unsigned(start_slow_ms) : unsigned(start_again_ms);
        if (wanted && !alive && now - created_ >= first_start_ms && (!started_ || now - started_ >= rest)) {
            start = true;
            started_ = now;
            ++starts_;
        }
        if (!proven_ && now - created_ >= proof_after_ms) prove_now = proven_ = true;
        // iDrive orders posted work by the wall clock: when it is set, one can wait long, so there are spare ones
        for (unsigned i = 0; i < spare_posts && !post_now; ++i) if (!work_[i].queued) post_now = &work_[i];
        if (post_now) post_now->queued = true;
    }
    const int fd = open(RAM3_CLUSTER_VALUES ".tmp", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) {
        const bool whole = write(fd, line, length) == length;
        ::close(fd);
        if (whole) rename(RAM3_CLUSTER_VALUES ".tmp", RAM3_CLUSTER_VALUES);
    }
    if (start) {
        const char* const args[] = {program_path, 0};
        const int out = open(RAM3_CLUSTER_READER_LOG, O_WRONLY | O_CREAT | O_APPEND, 0644);
        const pid_t pid = out < 0 ? -1 : page_runtime::run_program(args, out);
        if (out >= 0) ::close(out);
        log(pid > 0 ? "nbt_dials started" : "nbt_dials could not start");
        Hold hold(lock_);
        program_ = pid;
    }
    if (prove_now && (!proven() || !page_guard::absent(guard_paths.attempt))) prove();
    if (post_now) post(post_now, 0);
}

void Page::work(Work* done) {
    const uint64_t now = page_runtime::now_ms();
    bool subscribe;
    {
        Hold hold(lock_);
        done->queued = false;
        if (closing_) return;
        subscribe = !subscribed_ && now - created_ >= subscribe_after_ms;
        if (subscribe) subscribed_ = true;
    }
    for (unsigned i = 0; subscribe && i < properties; ++i) {
        bmw::BasicString<char> name(property_names[i]);
        bmw::CdsDelegate handler = {&feeds_[i], receive};
        cdsAddPropertyChangedEventHandler(name, 1000, handler);
    }
    if (subscribe) log("CDS subscribed");
    ask(now);
    draw(false);
}

// CDS reports changes only, and a steady temperature does not change
void Page::ask(uint64_t now) {
    {
        Hold hold(lock_);
        const bool wanted = values_.on || focused_;
        const bool quiet = now - values_.oil_at >= value_quiet_ms || now - values_.coolant_at >= value_quiet_ms;
        if (!subscribed_ || !wanted || !quiet || now - asked_ < value_quiet_ms) return;
        asked_ = now;
    }
    for (unsigned i = 0; i < properties; ++i) {
        bmw::BasicString<char> name(property_names[i]);
        bmw::CdsDelegate handler = {&feeds_[i], receive};
        cdsGetPropertyAsync(name, handler);
    }
}

bool Page::receive(void* object, const bmw::BasicString<unsigned short>& value) {
    const Feed& feed = *static_cast<Feed*>(object);
    Page& page = *feed.page;
    const unsigned short* source = value.data();
    char text[160];
    unsigned n = 0;
    while (source && n < sizeof text - 1 && source[n] && source[n] < 128) {
        text[n] = char(source[n]);
        ++n;
    }
    text[n] = 0;
    const uint64_t now = page_runtime::now_ms();
    Hold hold(page.lock_);
    if (feed.id == route) {
        const int status = number(text, "guidanceStatus");
        page.values_.route = status != no_value && status != 0;
        return true;
    }
    const int oil = number(text, "oil"), coolant = number(text, "engine");
    if (oil != no_value) { page.values_.oil = oil; page.values_.oil_at = now; }
    if (coolant != no_value) { page.values_.coolant = coolant; page.values_.coolant_at = now; }
    if (!page.fresh_ && (oil != no_value || coolant != no_value)) {
        page.fresh_ = true;
        log("CDS temperatures come");
    }
    return true;
}

void Page::row(unsigned model, bool marked, const char* text, const char* beside) {
    // never freed: when iDrive is done with a table is not known, and rows change only while the page is open
    bmw::DataTable<3>* table = new bmw::DataTable<3>;
    table->at(0, 0).impl = new PictureCell(marked ? check_mark : no_mark);
    table->put(0, 1, text);
    if (beside) table->put(0, 2, beside);
    updateModel(model, *table);
}

void Page::draw(bool all) {
    char text[160];
    bool on;
    {
        Hold hold(lock_);
        if (closing_ || !focused_) return;
        const uint64_t now = page_runtime::now_ms();
        int state = -1;
        unsigned long long at = 0;
        char line[32] = "";
        const int fd = open(RAM3_CLUSTER_STATE, O_RDONLY);
        if (fd >= 0) {
            const int got = read(fd, line, sizeof line - 1);
            line[got > 0 ? got : 0] = 0;
            ::close(fd);
        }
        if (sscanf(line, "%d %llu", &state, &at) != 2 || now - at > 6000 || state == 0) state = -1;
        const int oil = now - values_.oil_at <= 5000 ? values_.oil : int(no_value);
        const int coolant = now - values_.coolant_at <= 5000 ? values_.coolant : int(no_value);
        on = values_.on;
        status(text, sizeof text, oil, coolant, state_text(state, on, now < values_.test_until));
        if (!all && !strcmp(text, shown_)) return;
        snprintf(shown_, sizeof shown_, "%s", text);
    }
    row(status_row, false, text, 0);
    if (!all) return;
    row(gap_row, false, " ", 0);
    row(on_row, on, "On", "Oil and coolant in the cluster");
    row(off_row, !on, "Off", "The cluster as it was");
    row(test_row, false, "Test picture", "Oil 102, H2O 95 for 10 s");
}

bool Page::focus(void* object, const bmw::Parcel& parcel) {
    Page& page = *static_cast<Page*>(object);
    bool focused = false;
    if (!parcel.readBool(focused)) return false;
    {
        Hold hold(page.lock_);
        page.focused_ = focused;
    }
    if (focused) {
        session_log::keep(log_paths);
        page.draw(true);
    }
    return true;
}

void Page::switchTo(bool on) {
    {
        Hold hold(lock_);
        if (closing_) return;
        values_.on = on;
        if (!on) values_.test_until = 0;
        starts_ = 0;
        started_ = 0;
    }
    if (on) {
        if (!page_guard::mark(guard_paths.directory, on_path, on_tmp)) log("switch: could not be kept");
    } else {
        unlink(on_path);
        page_guard::sync_directory(guard_paths.directory);
    }
    log(on ? "switched on" : "switched off");
    draw(true);
}

bool Page::pressOn(void* object, const bmw::Parcel&) { static_cast<Page*>(object)->switchTo(true); return true; }
bool Page::pressOff(void* object, const bmw::Parcel&) { static_cast<Page*>(object)->switchTo(false); return true; }
bool Page::pressTest(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    {
        Hold hold(page.lock_);
        page.values_.test_until = page_runtime::now_ms() + test_ms;
        page.started_ = 0;
    }
    log("test picture");
    page.draw(true);
    return true;
}

// iDrive may still hold posted work and handlers after stop, so the object stays
void Page::close() {
    {
        Hold hold(lock_);
        closing_ = true;
    }
    clock_.close();
    if (program_ > 1) kill(program_, SIGTERM);
    for (unsigned i = 0; subscribed_ && i < properties; ++i) {
        bmw::BasicString<char> name(property_names[i]);
        cdsRemovePropertyChangedEventHandler(name);
    }
    stop();
    log("closed");
}

static bmw::PluginApp* create(bmw::IDispatcher& dispatcher, const char* name, const bmw::Bundle& params,
                              const bmw::Bundle& config) {
    if (!allow()) return 0;
    session_log::open(log_paths);
    void* memory = malloc(sizeof(Page));
    Page* page = memory ? new (memory) Page(dispatcher, name, params, config) : 0;
    if (!page || !page->start()) {
        log("start failed");
        return 0;
    }
    page->begin();
    log("ready");
    return page;
}

static void destroy(bmw::PluginApp* app) { static_cast<Page*>(app)->close(); }

struct Descriptor {
    unsigned short major, minor;
    const char* name;
    const char* vendor;
    bmw::PluginApp* (*create)(bmw::IDispatcher&, const char*, const bmw::Bundle&, const bmw::Bundle&);
    void (*destroy)(bmw::PluginApp*);
};
}

extern "C" {
__attribute__((visibility("default"))) dials_page::Descriptor pluginAppInfo =
    {1, 1, "ClusterTemps", "MMSA TECH", dials_page::create, dials_page::destroy};
}
