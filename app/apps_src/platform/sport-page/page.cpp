// SPDX-License-Identifier: GPL-3.0-only
// one toolbar state with a racing flag and the factory Back behavior, filled by the app's screen
#include "platform/sport-page/page.hpp"

namespace sport_page {
namespace {
const unsigned proof_ms = SPORT_PROOF_MS, max_faults = 3, proof_tries = 3, proof_asks = 24;
}

Page::Page(bmw::IDispatcher& d, const char* name, const bmw::Bundle& params, const bmw::Bundle& config,
           Screen& screen)
    : PluginApp(d, bmw::BasicString<char>(name), params, config),
      proof_(*this, &Page::prove), tick_(*this, &Page::tick), rescue_(*this, &Page::rescue),
      wakeup_(wake, this), proofClock_(proofDue, this), notice_(*this, note),
      watch_(note, &page_runtime::now_ms),
      install_(installed()),
      routes_(), routeCount_(builtins), unitRoute_(capacity), unitChoices_(),
      unitMode_(units::automatic), car_(), units_(units::metric_units()), permission_(), didVisit_(), samples_(),
      focused_(false), shown_(false), pending_(false), closing_(false), started_(false), failed_(false),
      hasImage_(false),
      subscribed_(false), proofDone_(present(files.proven)), drawn_(present(files.displayed)), trial_(false),
      imagePending_(false), visitPending_(false),
      screen_(screen), timing_(screen.timing()), readings_(screen.readings()), images_(), texts_(), written_(),
      seen_(0), timer_(0), queued_(0), live_(0), blankTries_(0), guardTries_(0),
      faults_(0), readerStarts_(0), proofTries_(0), proofAsks_(0),
      visits_(0), valid_(0), changes_(0), asks_(0), timeouts_(0),
      created_(page_runtime::now_ms()), entered_(0),
      firstQuery_(0), firstShown_(0), readerAsked_(0), focusedSince_(0), reader_(0) {
    screen_.blank(images_);
    pthread_mutex_init(&lock_, 0);
    pthread_mutex_init(&cds_lock_, 0);
    configure();
    bmw::FocusHandler state = {this, focus}, flag = {this, refresh};
    addHandler(10, 1, state);
    addHandler(21, flag);
    configureUnits();
}

// Classic timestamps even post(0) with wall time. One spare slot can pass a
// stranded message after a backward clock step. Late duplicates do no work.
void Page::wake(void* context, unsigned ticket) {
    Page& p = *static_cast<Page*>(context);
    const uint64_t woke = page_runtime::now_ms();
    Task* task = 0;
    pthread_mutex_lock(&p.lock_);
    if (!p.closing_ && p.pending_ && ticket == p.timer_ && p.queued_ != 3) {
        const unsigned slot = (p.queued_ & 1) ? 2 : 1;
        task = slot == 1 ? &p.tick_ : &p.rescue_;
        p.queued_ |= slot;
        p.live_ |= slot;
        if (p.queued_ != 3) p.wakeup_.arm(600, ++p.timer_);
    }
    pthread_mutex_unlock(&p.lock_);
    if (!task) return;
    p.watch_.fired(woke);
    p.post(task, 0);
    p.watch_.posted();
}

// Delayed posts carry that wall time too, so the proof waits on elapsed time.
void Page::schedule() {
    if (proofDone_) return;
    if (!proofClock_.arm(proof_ms, 0)) post(&proof_, proof_ms);
    notice_.start();
}

// A post stamped before the clock was set back would wait, so the request repeats.
void Page::proofDue(void* context, unsigned) {
    Page& p = *static_cast<Page*>(context);
    pthread_mutex_lock(&p.lock_);
    const bool ask = !p.closing_ && !p.proofDone_ && p.proofAsks_ < proof_asks;
    if (ask) ++p.proofAsks_;
    pthread_mutex_unlock(&p.lock_);
    if (!ask) return;
    p.post(&p.proof_, 0);
    p.proofClock_.arm(5000, 0);
}

void Page::prove() {
    pthread_mutex_lock(&lock_);
    const uint64_t age = page_runtime::now_ms() - created_;
    const bool open = !closing_ && !proofDone_;
    if (open && age >= proof_ms) {
        // a write that failed is tried again when the clock asks next
        watch_.call("startup proof", 0);
        const bool proven = proveStart(install_);
        watch_.returned();
        proofDone_ = proven || ++proofTries_ >= proof_tries;
        proven ? note("startup proven") : noteError("startup proof failed");
    }
    pthread_mutex_unlock(&lock_);
    if (open && age < proof_ms) post(&proof_, proof_ms - unsigned(age));
}

bool Page::focus(void* object, const bmw::Parcel& parcel) {
    Page& p = *static_cast<Page*>(object);
    bool active = false;
    const bool ok = parcel.readBool(active);
    pthread_mutex_lock(&p.lock_);
    const bool focused = ok && active && !p.closing_;
    const bool enter = focused && !p.focused_, leave = !focused && p.focused_;
    p.focused_ = focused;
    if (enter) {
        if (p.faults_ < max_faults) p.failed_ = false;
        p.shown_ = !p.failed_;
        p.guardTries_ = 0;
        p.visitPending_ = true;
    }
    if (!focused) {
        p.shown_ = false;
        p.leave();
    }
    const bool queue = enter && (!p.pending_ || (p.blankTries_ && !p.live_));
    if (queue) p.pending_ = true;
    const unsigned ticket = queue ? ++p.timer_ : 0;
    p.reportFocus(enter, leave);
    if (queue) p.watch_.armed(0);
    pthread_mutex_unlock(&p.lock_);
    if (queue) wake(&p, ticket);
    return ok;
}

bool Page::refresh(void* object, const bmw::Parcel&) {
    Page& p = *static_cast<Page*>(object);
    pthread_mutex_lock(&p.lock_);
    const bool live = p.shown_ && !p.closing_ && !p.failed_;
    if (live) for (unsigned i = 0; i < p.routeCount_; ++i) p.routes_[i].poll.refresh();
    pthread_mutex_unlock(&p.lock_);
    return live;
}

// The CDS handlers stay registered: removing one could meet a delivery that is looking it up.
void Page::close() {
    pthread_mutex_lock(&cds_lock_);
    pthread_mutex_lock(&lock_);
    closing_ = true;
    focused_ = shown_ = false;
    leave();
    pthread_mutex_unlock(&lock_);
    pthread_mutex_unlock(&cds_lock_);
    proofClock_.close();
    notice_.close();
    wakeup_.close();
    watch_.close();
    stop();
}
}
