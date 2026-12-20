// SPDX-License-Identifier: GPL-3.0-only
// keep accepted model selections across focus changes
#include "platform/sport-page/page.hpp"

namespace sport_page {
void Page::fail(const char* reason) {
    reportSilence();
    failed_ = true;
    shown_ = false;
    ++faults_;
    watch_.leave();
    char text[96];
    snprintf(text, sizeof text, "page stopped, fault %u: %s", faults_, reason);
    note(text);
    clearRequests();
}

void Page::leave() {
    clearRequests();
    if (!failed_) reportSilence();
    for (unsigned i = 0; i < routeCount_; ++i) routes_[i].poll.blur();
    visitPending_ = started_ = false;
    finishDrawing();
}

void Page::finishDrawing() {
    if (!trial_ || imagePending_) return;
    endDrawing(install_, false);
    trial_ = false;
}

void Page::startVisit(uint64_t now) {
    blankTries_ = 0;
    if (!shown_ && !hasImage_) return;
    watch_.call("display guard", 0);
    const Owner who = drawn_ ? ours : owner(install_);
    if (who == unknown || (!drawn_ && who == ours && !beginDrawing())) {
        watch_.returned();
        if (++guardTries_ < 3) {
            visitPending_ = true;
        } else {
            // without the guard no model may change, so the last images stay until the next visit
            fail("display guard unavailable");
        }
        return;
    }
    watch_.returned();
    trial_ = !drawn_ && who == ours;
    started_ = true;
    screen_.enter();
    memset(written_, 0, sizeof written_);
    entered_ = now;
    fallback_ = Fallback();
    if (screen_.dmeFallback()) fallback_.load(files.guard.directory);
    memset(samples_, 0, sizeof samples_);
    for (unsigned i = 0; i < routeCount_; ++i) {
        routes_[i].poll.refresh();
        routes_[i].received_ms = routes_[i].heard_ms = 0;
        routes_[i].heard = 0;
        routes_[i].quiet = false;
    }
    clearRequests();
    valid_ = changes_ = asks_ = timeouts_ = 0;
    firstQuery_ = firstShown_ = readerAsked_ = 0;
    didVisit_ = DidVisit();
    seen_ = permission_.mask = readerStarts_ = 0;
}

// focus can change while the dispatcher waits for a model call to return
bool Page::apply(const unsigned* target, bool clearing) {
    bool accepted = true;
    for (unsigned i = 0; i < screen_.count(); ++i) {
        if (images_[i] == target[i]) continue;
        imagePending_ = true;
        hasImage_ = true;
        pthread_mutex_unlock(&lock_);
        watch_.call("image", screen_.first() + i);
        const bool ok = updateModel(screen_.first() + i, bmw::ImageID(target[i]));
        watch_.updated(ok);
        pthread_mutex_lock(&lock_);
        imagePending_ = false;
        images_[i] = ok ? target[i] : 0;
        if (!started_) {
            finishDrawing();
            return true;
        }
        if (!ok) {
            if (!clearing) return false;
            accepted = false;
        }
    }
    return accepted;
}

// a text is written when it changed or the visit is new; like images, a call that outlived the visit stops
bool Page::applyTexts(bool clearing) {
    const unsigned count = screen_.textCount() < unsigned(max_texts) ? screen_.textCount() : unsigned(max_texts);
    for (unsigned i = 0; i < count; ++i) {
        char text[text_bytes];
        if (clearing) text[0] = 0;
        else screen_.text(i, text, sizeof text);
        text[sizeof text - 1] = 0;
        if (written_[i] && !strcmp(texts_[i], text)) continue;
        pthread_mutex_unlock(&lock_);
        watch_.call("text", screen_.firstText() + i);
        const bool ok = updateModel(screen_.firstText() + i, text);
        watch_.updated(ok);
        pthread_mutex_lock(&lock_);
        written_[i] = ok;
        if (ok) memcpy(texts_[i], text, sizeof text);
        if (!started_) return true;
        if (!ok && !clearing) return false;
    }
    return true;
}

bool Page::blank() {
    if (blankTries_ < 5) ++blankTries_;
    unsigned empty[max_images];
    screen_.blank(empty);
    const bool ok = apply(empty, true) && applyTexts(true);
    if (started_ && ok) hasImage_ = false;
    return ok;
}
}
