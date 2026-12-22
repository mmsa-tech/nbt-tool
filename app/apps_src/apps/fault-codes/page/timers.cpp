// SPDX-License-Identifier: GPL-3.0-only
// monotonic wakeups for reader polling, subscriptions and startup proof
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/runtime_paths.hpp"

namespace faults {
namespace {
enum { poll_ms = 500, replacement_ms = 600, proof_retry_ms = 5000, startup_posts = 24 };
enum StartupTask { registration_task, proof_task };
}

bool Page::elapsed(uint64_t delay_ms) const {
    const uint64_t now = page_runtime::now_ms();
    return created_ && now >= created_ && now - created_ >= delay_ms;
}

void Page::schedule() {
    if (!proven()) notice_.start();
    if (!registration_clock_.arm(registration_delay_ms, registration_task))
        post(&registration_, registration_delay_ms);
    // a proven start leaves no attempt, so there is nothing to prove and no flash write is needed
    if (proven() && page_guard::absent(guard_paths.attempt)) {
        proof_done_ = true;
        return;
    }
    if (!proof_clock_.arm(proof_delay_ms, proof_task)) post(&proof_, proof_delay_ms);
}

void Page::startupDue(void* context, unsigned ticket) {
    Page& p = *static_cast<Page*>(context);
    const bool proof = ticket == proof_task;
    pthread_mutex_lock(&p.lock_);
    unsigned& posts = proof ? p.proof_posts_ : p.registration_posts_;
    const bool ask = !p.closing_ && !(proof ? p.proof_done_ : p.subscribed_) && posts < startup_posts;
    if (ask) ++posts;
    pthread_mutex_unlock(&p.lock_);
    if (!ask) return;
    if (proof) {
        p.post(&p.proof_, 0);
        p.proof_clock_.arm(proof_retry_ms, proof_task);
    } else {
        p.post(&p.registration_, 0);
        p.registration_clock_.arm(replacement_ms, registration_task);
    }
}

void Page::prove() {
    pthread_mutex_lock(&lock_);
    if (!closing_ && !proof_done_ && elapsed(proof_delay_ms)) {
        proof_done_ = faults::prove();
    }
    pthread_mutex_unlock(&lock_);
}

// classic stamps even post(0) with wall time, so a spare task can pass a stranded post
void Page::wake(void* context, unsigned ticket) {
    Page& p = *static_cast<Page*>(context);
    Task* task = 0;
    pthread_mutex_lock(&p.lock_);
    if (!p.closing_ && p.pending_ && ticket == p.timer_ && p.queued_ != 3) {
        const unsigned slot = p.queued_ & 1 ? 2 : 1;
        task = slot == 1 ? &p.tick_ : &p.rescue_;
        p.queued_ |= slot;
        p.live_ |= slot;
        if (p.queued_ != 3) p.wakeup_.arm(replacement_ms, ++p.timer_);
    }
    pthread_mutex_unlock(&p.lock_);
    if (task) p.post(task, 0);
}

void Page::dispatch(unsigned slot) {
    pthread_mutex_lock(&lock_);
    queued_ &= ~slot;
    if (closing_ || !(live_ & slot)) {
        pthread_mutex_unlock(&lock_);
        return;
    }
    live_ = 0;
    ++timer_;
    const ReaderEvent event = reader_.poll(page_runtime::now_ms());
    if (event != unchanged) apply(event);
    const bool request = focused_ != 0;
    if (request) draw();
    // drawing lets go of the lock, so the page may have closed or lost focus meanwhile
    pending_ = !closing_ && (focused_ != 0 || reader_.running());
    const bool fallback = pending_ && !wakeup_.arm(poll_ms, ++timer_);
    if (fallback) {
        live_ = slot;
        queued_ |= slot;
    }
    pthread_mutex_unlock(&lock_);
    if (request) requestSamples();
    if (fallback) post(slot == 1 ? &tick_ : &rescue_, poll_ms);
}
}
