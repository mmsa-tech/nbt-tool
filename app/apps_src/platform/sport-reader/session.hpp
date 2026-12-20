// SPDX-License-Identifier: GPL-3.0-only
// page demand and the lifetime of a single outstanding read
#ifndef PLATFORM_SPORT_READER_SESSION_HPP
#define PLATFORM_SPORT_READER_SESSION_HPP

#include "platform/sport-reader/records.hpp"

namespace sport {

class Session {
public:
    Session() : metric_(0), refused_(0), phase_(kReady), status_(kOk), received_(false), sending_(false),
                drop_(false), sample_(), reply_ms_(0), due_ms_(0), deadline_ms_(0), started_ms_(0) {}

    Status status() const { return status_; }
    unsigned metric() const { return metric_; }
    bool queued() const { return phase_ == kQueued; }
    // how long until the next read may go, while none is in flight
    long long idleMs(long long now_ms) const {
        return phase_ == kReady && status_ == kOk && due_ms_ > now_ms ? due_ms_ - now_ms : 0;
    }

    const Event& event() const { return event_; }

    void fail(Status status, const char* error) {
        if (status_ != kOk) return;
        event_.error = error;
        status_ = status;
    }

    bool check(long long now_ms) {
        if (now_ms < 0) fail(kLocal, "clock");
        if (phase_ != kReady && now_ms >= deadline_ms_ && (!received_ || sending_))
            fail(kExchange, sending_ ? "blocked-send" : "timeout");
        return status_ == kOk;
    }

    void restrictTo(unsigned mask) {
        if (mask > allChannels()) fail(kLocal, "bad-demand");
        if (mask & bit(metric_)) return;
        if (queued()) phase_ = kReady;
        if (phase_ == kReading) drop_ = true;
    }

    bool queue(unsigned mask, long long now_ms) {
        if (mask > allChannels()) fail(kLocal, "bad-demand");
        mask &= ~refused_;
        if (!check(now_ms) || !mask || phase_ != kReady || now_ms < due_ms_) return false;
        while (!(mask & bit(metric_))) metric_ = (metric_ + 1) % channelCount;
        phase_ = kQueued;
        event_ = Event();
        event_.index = metric_;
        event_.id = channel(metric_).did;
        received_ = false;
        deadline_ms_ = now_ms + kReplyMs;
        return true;
    }

    bool begin(unsigned mask, long long now_ms) {
        restrictTo(mask);
        if (!check(now_ms) || !queued()) return false;
        phase_ = kReading;
        started_ms_ = now_ms;
        sending_ = true;
        received_ = drop_ = false;
        deadline_ms_ = now_ms + kReplyMs;
        return true;
    }

    void sent(bool success, long long now_ms) {
        if (!check(now_ms)) return;
        if (!sending_ || !success) fail(kLink, "send");
        sending_ = false;
    }

    void receive(const uint8_t* p, size_t size, long long now_ms) {
        if (!check(now_ms)) return;
        if (phase_ != kReading || received_) { fail(kExchange, "unexpected-reply"); return; }
        switch (decode(metric_, p, size, sample_)) {
            case kValue:
                received_ = true;
                reply_ms_ = now_ms;
                event_.raw = sample_.raw;
                event_.bytes = sample_.bytes;
                event_.elapsed_ms = now_ms - started_ms_;
                return;
            case kPending: deadline_ms_ = started_ms_ + kPendingMs; return;
            case kRefused:
                event_.nrc = sample_.nrc;
                if (size == 5 || !sample_.nrc) { fail(kExchange, size == 5 ? "hu-nrc" : "bad-reply"); return; }
                received_ = true;
                event_.error = "ecu-nrc";
                return;
            default: fail(kExchange, "bad-reply");
        }
    }

    // the tunnel has no transaction ID, so a failed session cannot accept another read
    bool take(Samples& out, long long now_ms) {
        if (!check(now_ms) || phase_ != kReading || sending_ || !received_) return false;
        if (event_.nrc) {
            refused_ |= bit(metric_);
            out.refused = refused_;
            out.time_ms[metric_] = 0;
            out.raw[metric_] = 0;
        } else if (!drop_) {
            out.time_ms[metric_] = reply_ms_;
            out.raw[metric_] = sample_.raw;
        }
        phase_ = kReady;
        due_ms_ = now_ms + kGapMs + 1;
        metric_ = (metric_ + 1) % channelCount;
        return event_.nrc || !drop_;
    }

private:
    enum Phase { kReady, kQueued, kReading };
    unsigned metric_, refused_;
    Phase phase_;
    Status status_;
    bool received_, sending_, drop_;
    Reading sample_;
    Event event_;
    long long reply_ms_, due_ms_, deadline_ms_, started_ms_;
};

}

#endif
