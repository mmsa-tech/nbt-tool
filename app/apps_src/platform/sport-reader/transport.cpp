// SPDX-License-Identifier: GPL-3.0-only
// one reader thread sends on the registered tunnel while the main thread watches the deadline
#include "platform/sport-reader/transport.hpp"
#include "platform/sport-reader/files.hpp"
#include "platform/sport-reader/route.hpp"

namespace sport {

Transport::Transport() : stop_(NULL), target_(0), device_(0), fixed_(0), up_(false), due_ms_(0) {}

bool Transport::start(const volatile sig_atomic_t* stop, unsigned fixed) {
    stop_ = stop;
    fixed_ = fixed;
    const long long now_ms = nowMs();
    due_ms_ = now_ms + 5000;
    pthread_t sender;
    return now_ms >= 0 && !pthread_mutex_init(&lock_, NULL) && !pthread_cond_init(&wake_, NULL) &&
           pthread_create(&sender, NULL, &worker, this) == 0;
}

void Transport::receive(const most_msg* frame, void* self) {
    Transport& t = *static_cast<Transport*>(self);
    Guard guard(t.lock_);
    if (!t.up_ || !matches(*frame, t.target_, t.device_)) return;
    t.session_.receive(frame->data, frame->len, nowMs());
}

// the tunnel's device must stay the one the registry named first
void Transport::watchLink() {
    if (!up_) return;
    if (!most_link_up()) { session_.fail(kLink, "link-lost"); return; }
    const unsigned listed = most_link_lookup(kKey);
    if (!target_) target_ = listed;
    else if (listed != target_) session_.fail(kRegistry, "registry-change");
}

Status Transport::poll(unsigned mask, Samples& samples, bool& updated, Event& event) {
    Guard guard(lock_);
    const long long now_ms = nowMs();
    updated = false;
    session_.restrictTo(mask);
    if (session_.check(now_ms)) {
        watchLink();
        if (!up_ || !target_) {
            if (now_ms >= due_ms_) session_.fail(up_ ? kRegistry : kLink, up_ ? "no-tunnel" : "no-link");
        } else if (session_.status() == kOk) {
            updated = session_.take(samples, now_ms);
            if (session_.queue(mask, now_ms)) pthread_cond_signal(&wake_);
        }
    }
    event = session_.event();
    return session_.status();
}

long long Transport::idleMs() {
    Guard guard(lock_);
    return session_.idleMs(nowMs());
}

Status Transport::settled(Event& event) {
    Guard guard(lock_);
    if (session_.status() == kOk && !most_link_up()) session_.fail(kLink, "link-lost");
    event = session_.event();
    return session_.status();
}

void* Transport::worker(void* self) {
    Transport& t = *static_cast<Transport*>(self);
    const unsigned short key = kKey;
    const bool open = most_link_open("MMSA_SPORT", &key, 1, &receive, &t, 5000) == 0;
    {
        Guard guard(t.lock_);
        if (!open) { t.session_.fail(kLink, "registration"); return NULL; }
        t.device_ = most_link_device();
        t.up_ = true;
        if (!t.device_) t.session_.fail(kLink, "device");
        t.due_ms_ = nowMs() + 3000;
    }
    while (t.send()) {}
    return NULL;
}

bool Transport::send() {
    uint8_t bytes[requestBytes];
    unsigned size, target;
    {
        Guard guard(lock_);
        while (session_.status() == kOk && !session_.queued()) pthread_cond_wait(&wake_, &lock_);
        if (*stop_ || session_.status() != kOk) return false;
        size = request(session_.metric(), bytes);
        target = target_;
        if (!target || !size || !most_link_up() || most_link_device() != device_) session_.fail(kLink, "route-invalid");
        const Demand permission = fixed_ ? Demand() : demand();
        const long long now_ms = nowMs();
        const unsigned allowed = fixed_ ? fixed_ : permission.at(now_ms);
        if (*stop_) return false;
        if (!session_.begin(allowed, now_ms)) return session_.status() == kOk;
    }
    // DSI send can block even after the response callback
    const bool success = most_link_send(target, kBlock, kInst, kFunction, 0, bytes, size) == 0;
    Guard guard(lock_);
    session_.sent(success, nowMs());
    return session_.status() == kOk;
}

}
