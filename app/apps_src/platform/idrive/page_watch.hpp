// SPDX-License-Identifier: GPL-3.0-only
// tells from a second thread what a page was doing while it stood still, also when a call never returns
#ifndef PLATFORM_IDRIVE_PAGE_WATCH_HPP
#define PLATFORM_IDRIVE_PAGE_WATCH_HPP
#include "platform/idrive/hold.hpp"
#include "platform/idrive/page_counts.hpp"
#include "platform/idrive/wakeup.hpp"

namespace page_runtime {
class PageWatch {
public:
    typedef void (*Say)(const char*);
    typedef uint64_t (*Clock)();

    PageWatch(Say say, Clock clock)
        : say_(say), clock_(clock), timer_(observe, this), counts_(), due_(0), fired_(0), posted_(0),
          refreshed_(0), since_(0), heard_(0), call_(0), number_(0), next_(first_ms), lines_(0), last_run_(0),
          shown_(false), refreshing_(false) {
        pthread_mutex_init(&lock_, 0);
    }
    void enter() {
        Hold hold(lock_);
        restart(clock_());
        refreshed_ = heard_ = due_ = fired_ = posted_ = 0;
        call_ = 0;
        refreshing_ = false;
        next_ = first_ms;
        lines_ = last_run_ = 0;
        shown_ = true;
        timer_.arm(check_ms, 0);
    }
    void leave() { Hold hold(lock_); shown_ = false; }
    void close() { leave(); timer_.close(); }
    void armed(unsigned delay_ms) { Hold hold(lock_); due_ = clock_() + delay_ms; next_ = first_ms; }
    void fired(uint64_t now) { Hold hold(lock_); if (!fired_) { fired_ = now; posted_ = 0; } }
    void posted() { Hold hold(lock_); posted_ = clock_(); }
    void heard() { Hold hold(lock_); heard_ = clock_(); }

    // iDrive runs the refresh; now is taken before the page's lock, so that waiting for the lock counts as such
    void waiting(uint64_t now) { Hold hold(lock_); begin("page lock", 0, now); }
    void started(uint64_t now) {
        pthread_mutex_lock(&lock_);
        const unsigned gap = since(refreshed_, now), queue = since(fired_, now);
        const unsigned late = fired_ ? since(due_, fired_) : 0;
        const unsigned lock = since(now, clock_());
        counts_.refreshed(gap, late, queue);
        PageCounts::most(counts_.lock_ms, lock);
        const bool stood = shown_ && gap >= first_ms;
        const unsigned before = last_run_;
        counts_.trouble |= stood;
        refreshing_ = true;
        refreshed_ = now;
        due_ = fired_ = posted_ = 0;
        begin("page work", 0, now);
        pthread_mutex_unlock(&lock_);
        if (!stood) return;
        char text[160];
        snprintf(text, sizeof text, "page loop stood still for %u ms: timer late %u, iDrive queue %u, "
                 "lock %u, refresh before it %u", gap, late, queue, lock, before);
        say_(text);
    }
    void finished() {
        Hold hold(lock_);
        if (refreshing_) last_run_ = since(refreshed_, clock_());
        if (refreshing_) PageCounts::most(counts_.run_ms, last_run_);
        refreshing_ = false;
        call_ = 0;
    }

    void call(const char* name, unsigned number) { Hold hold(lock_); begin(name, number, clock_()); }
    // an image model answered
    void updated(bool accepted) { end(true, accepted); }
    // any other call came back, which says nothing about what it achieved
    void returned() { end(false, true); }
    void trouble() { Hold hold(lock_); counts_.trouble = true; }

    // true when a line is due: soon after trouble, else seldom
    bool summary(char* text, unsigned size) {
        pthread_mutex_lock(&lock_);
        const uint64_t now = clock_();
        const unsigned window_ms = since(counts_.since_ms, now);
        const PageCounts counts = counts_;
        const bool due = shown_ && window_ms >= (counts.trouble ? trouble_ms : fine_ms);
        if (due) restart(now);
        pthread_mutex_unlock(&lock_);
        if (due) counts.format(text, size, window_ms);
        return due;
    }

private:
    enum { check_ms = 500, first_ms = 1000, slow_ms = 200, trouble_ms = 5000, fine_ms = 30000,
           max_lines = 20 };

    void restart(uint64_t now) { counts_ = PageCounts(); counts_.since_ms = now; }
    void begin(const char* name, unsigned number, uint64_t now) {
        call_ = name;
        number_ = number;
        since_ = now;
        next_ = first_ms;
    }

    void end(bool image, bool accepted) {
        const uint64_t now = clock_();
        pthread_mutex_lock(&lock_);
        const unsigned took_ms = since(since_, now);
        if (image) counts_.updated(number_, took_ms, accepted);
        const bool bad = !accepted || took_ms >= slow_ms;
        counts_.trouble |= bad;
        const bool tell = bad && lines_ < max_lines;
        lines_ += tell;
        const char* const name = call_ ? call_ : "call";
        const unsigned number = number_;
        begin(refreshing_ ? "page work" : 0, 0, now);
        pthread_mutex_unlock(&lock_);
        if (!tell) return;
        char text[96];
        snprintf(text, sizeof text, "%s %u %s after %u ms", name, number, accepted ? "returned" : "refused", took_ms);
        say_(text);
    }

    static void observe(void* context, unsigned) { static_cast<PageWatch*>(context)->check(); }
    void check() {
        pthread_mutex_lock(&lock_);
        const uint64_t now = clock_();
        const char* what = !fired_ ? "no timer" : posted_ ? "iDrive does not run it" : "iDrive does not take it";
        const Stall stall = {call_, what, number_, since(call_ ? since_ : due_, now), since(heard_, now), heard_ != 0};
        const bool again = shown_, stuck = shown_ && stall.age_ms >= next_;
        if (stuck) {
            next_ = next_ < 5000 ? 5000 : next_ < 15000 ? 15000 : next_ + 30000;
            counts_.trouble = true;
        }
        pthread_mutex_unlock(&lock_);
        char text[160];
        if (stuck) stall.format(text, sizeof text);
        if (stuck) say_(text);
        if (again) timer_.arm(check_ms, 0);
    }

    Say say_;
    Clock clock_;
    Wakeup timer_;
    pthread_mutex_t lock_;
    PageCounts counts_;
    uint64_t due_, fired_, posted_, refreshed_, since_, heard_;
    const char* call_;
    unsigned number_, next_, lines_, last_run_;
    bool shown_, refreshing_;
};
}
#endif
