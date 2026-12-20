// SPDX-License-Identifier: GPL-3.0-only
// arm diagnostics only after the HMI has accepted the first panel
#include "platform/sport-page/page.hpp"
#include "platform/sport-page/launch.hpp"

namespace sport_page {
namespace {
const unsigned reader_starts = 6, reader_retry_ms = 6500;
}

void Page::writePermission() {
    char line[40];
    const int size = permission_.format(line, sizeof line);
    if (size <= 0 || size >= int(sizeof line) || !publish(files.want, files.want_tmp, line, size)) {
        permission_.mask = 0;
        unlink(files.want);
    }
}

// Another page's reader may hold the tunnel for a while after its page closed, so the start repeats.
void Page::requestReader(uint64_t now, unsigned mask) {
    const bool running = alive(reader_);
    if (!running && reader_ > 1) {
        if (readerStarts_ >= reader_starts) note("diagnostic reader stopped, CDS only until next entry");
        reader_ = 0;
    }
    mask &= ~didVisit_.refused;
    if (!running && readerStarts_ >= reader_starts) mask = 0;
    if (!mask && !permission_.mask) return;
    permission_.stamp = now;
    permission_.mask = mask;
    writePermission();
    if (!permission_.mask || running || (readerStarts_ && recent(now, readerAsked_, reader_retry_ms))) return;
    ++readerStarts_;
    readerAsked_ = now;
    unlink(files.did);
    watch_.call("reader start", readerStarts_);
    reader_ = launch(files.reader);
    watch_.returned();
    char text[96];
    snprintf(text, sizeof text, "diagnostic reader %d, start %u, fields %u", int(reader_), readerStarts_, mask);
    reader_ < 1 ? noteError(text) : note(text);
}

bool Page::update(uint64_t now) {
    Sample did[5] = {};
    DidRecord record;
    if (permission_.mask && alive(reader_) && record.readFile()) {
        didVisit_.collect(screen_, record, permission_.mask, now, entered_);
        if (fallback_.loaded) record.fallback(did, now, entered_, permission_.mask, &fallback_);
        else if (dme_fallback) record.fallback(did, now, entered_, permission_.mask);
    }
    SportData data = liveValues(samples_, did, now);
    data.valid &= readings_;
    reportReadings(data.valid);
    if (did[speed].stamp && !recent(now, samples_[speed].stamp, 2200))
        screen_.speed(did[speed].stamp, did[speed].value, true);
    screen_.expire(now);
    unsigned target[max_images];
    screen_.select(data, target);
    if (!apply(target) || !applyTexts(false)) return false;
    if (!started_ || !shown_) return true;
    now = page_runtime::now_ms();
    if (!now) return false;
    // the proof runs from the first shown panel, so a drive with steady values still completes it
    if (!firstShown_) {
        firstShown_ = now;
        note("panel ready");
        watch_.call("program start", 0);
        if (screen_.program() && launch(screen_.program()) < 1) noteError("app program unavailable");
        watch_.returned();
    }
    if (trial_ && firstShown_ && now - firstShown_ >= SPORT_DRAW_PROOF_MS) {
        trial_ = false;
        watch_.call("display proof", 0);
        drawn_ = endDrawing(install_, true);
        watch_.returned();
        drawn_ ? note("image updates stable") : noteError("image stability proof not written");
    }
    const unsigned mask = fallback_.loaded ? demandMask(samples_, now, firstQuery_, true) & fallback_.present() :
                          demandMask(samples_, now, firstQuery_);
    const unsigned wanted = (readings_ & (SPORT_RPM | SPORT_KMH)) | ((readings_ & (SPORT_COOLANT | SPORT_OIL)) >> 1);
    didVisit_.wanted = screen_.wantedDids(now) & 0xFFFFu;
    didVisit_.notify(screen_);
    requestReader(now, didVisit_.wanted | (mask & wanted));
    return true;
}

void Page::dispatch(unsigned slot) {
    const uint64_t run = page_runtime::now_ms();
    watch_.waiting(run);
    pthread_mutex_lock(&lock_);
    queued_ &= ~slot;
    if (closing_ || !(live_ & slot)) {
        watch_.finished();
        pthread_mutex_unlock(&lock_);
        return;
    }
    live_ = 0;
    ++timer_;
    uint64_t now = page_runtime::now_ms();
    watch_.started(run);
    const bool entering = visitPending_;
    visitPending_ = false;
    if (entering) {
        startVisit(now);
        now = page_runtime::now_ms();
    }
    if (shown_ && started_ && (!now || !update(now))) fail(now ? "image refused or clock failed" : "no clock");
    if (started_ && failed_ && hasImage_) blank();
    const bool retry = started_ && failed_ && hasImage_ && (timing_ || blankTries_ < 3);
    const unsigned delay_ms = retry && timing_ ? 150u << blankTries_ : 150;
    pending_ = !closing_ && (visitPending_ || shown_ || retry) && wakeup_.arm(delay_ms, ++timer_);
    if (pending_) watch_.armed(delay_ms);
    if (visitPending_ && !pending_) {
        visitPending_ = false;
        fail("visit timer failed");
    }
    if (shown_ && started_ && !pending_) {
        fail("refresh timer failed");
        if (hasImage_) blank();
    }
    if (!shown_ && (!retry || !pending_)) finishDrawing();
    const bool query = shown_ && pending_ && started_ && !recent(now, created_, 3000);
    if (query && !firstQuery_) firstQuery_ = now;
    pthread_mutex_unlock(&lock_);
    if (query) subscribe();
    if (query) requestCurrent();
    summarize();
    watch_.finished();
}
}
