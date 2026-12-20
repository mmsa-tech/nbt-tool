// SPDX-License-Identifier: GPL-3.0-only
// what the page's log tells about its data and its visits; called under the page's lock
#include "platform/sport-page/page.hpp"

namespace sport_page {
namespace {
const unsigned quiet_ms = 4000, max_changes = 40;
const char* const reading_names[] = {"rpm", "speed", "torque", "coolant", "oil"};
}

void Page::reportSilence() {
    if (!started_ || routeCount_ == builtins || !entered_) return;
    const uint64_t now = page_runtime::now_ms();
    if (now < entered_ || now - entered_ < 10000) return;
    for (unsigned i = builtins; i < routeCount_; ++i) {
        Subscription& route = routes_[i];
        if (route.received_ms || route.silent) continue;
        char message[159];
        snprintf(message, sizeof message, "CDS %s silent", route.feed.property);
        note(message);
        route.silent = true;
    }
}

void Page::expireGet(unsigned index, uint64_t now) {
    if (!routes_[index].poll.expire(now)) return;
    ++timeouts_;
    watch_.trouble();
    char message[128];
    snprintf(message, sizeof message, "CDS GET timed out for %s, %u in a row%s", routes_[index].feed.property,
             routes_[index].poll.misses(), routes_[index].poll.disabled() ? ", not asked again" : "");
    note(message);
}

void Page::reportQuiet(Subscription& route, uint64_t now) {
    const uint64_t last = route.heard_ms;
    if (route.quiet || !shown_ || !last || last < entered_ || now < last || now - last < quiet_ms) return;
    route.quiet = true;
    watch_.trouble();
    char message[96];
    snprintf(message, sizeof message, "CDS %s quiet for %u ms", route.feed.property, unsigned(now - last));
    note(message);
}

// A gap with no "page loop" line beside it means that no data came, not that the page stood still.
void Page::reportGap(Subscription& route, uint64_t now) {
    const uint64_t last = route.heard_ms;
    route.heard_ms = now;
    route.quiet = false;
    ++route.heard;
    watch_.heard();
    if (!shown_ || !last || last < entered_ || now < last || now - last < quiet_ms) return;
    char message[96];
    snprintf(message, sizeof message, "CDS %s back after %u ms", route.feed.property, unsigned(now - last));
    note(message);
}

void Page::reportReadings(unsigned valid) {
    if (valid == valid_) return;
    const bool lost = valid_ & ~valid;
    valid_ = valid;
    if (lost) watch_.trouble();
    if (++changes_ > max_changes) return;
    char text[96];
    int used = snprintf(text, sizeof text, "readings valid:%s", valid ? "" : " none");
    for (unsigned i = 0; i < 5; ++i)
        if (valid & (1u << i)) used += snprintf(text + used, sizeof text - used, " %s", reading_names[i]);
    note(text);
}

void Page::reportFocus(bool enter, bool leave) {
    const uint64_t now = page_runtime::now_ms();
    char text[96] = "focus=0";
    if (enter) {
        focusedSince_ = now;
        snprintf(text, sizeof text, "focus=1 visit %u, faults %u%s", ++visits_, faults_,
                 shown_ ? "" : ", page stopped");
    } else if (leave) {
        snprintf(text, sizeof text, "focus=0 after %u ms", unsigned(now - focusedSince_));
    } else return;
    if (enter) session_log::keep(files.log);
    if (enter && shown_) watch_.enter();
    if (leave) watch_.leave();
    note(text);
}

// events per property and the age of the last one
void Page::summarize() {
    char text[380];
    if (!watch_.summary(text, 230)) return;
    unsigned heard[capacity], asks, timeouts;
    uint64_t last[capacity];
    bool missing[capacity];
    pthread_mutex_lock(&lock_);
    const uint64_t now = page_runtime::now_ms();
    for (unsigned i = 0; i < routeCount_; ++i) {
        heard[i] = routes_[i].heard;
        last[i] = routes_[i].heard_ms;
        missing[i] = routes_[i].quiet || (!last[i] && page_runtime::since(entered_, now) > 10000);
        routes_[i].heard = 0;
    }
    asks = asks_;
    timeouts = timeouts_;
    asks_ = timeouts_ = 0;
    pthread_mutex_unlock(&lock_);
    size_t used = strlen(text);
    used += snprintf(text + used, sizeof text - used, "; asked %u, timed out %u; events/age", asks, timeouts);
    for (unsigned i = 0; i < routeCount_ && used < sizeof text - 1; ++i) {
        const char* property = routes_[i].feed.property;
        if (!property) continue;
        const char* dot = strrchr(property, '.');
        const char* name = dot ? dot + 1 : property;
        used += snprintf(text + used, sizeof text - used, " %s%s %u/%u", missing[i] ? "MISSING " : "", name, heard[i],
                         page_runtime::since(last[i], now));
    }
    note(text);
}
}
