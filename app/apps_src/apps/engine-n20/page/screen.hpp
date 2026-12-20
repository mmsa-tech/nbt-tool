// SPDX-License-Identifier: GPL-3.0-only
// route the reader's replies to the Engine N20 panel: a drawn frame, four cylinder marks and iDrive labels
#ifndef APPS_ENGINE_N20_PAGE_SCREEN_HPP
#define APPS_ENGINE_N20_PAGE_SCREEN_HPP
#include "apps/engine-n20/page/engine.hpp"
#include "apps/engine-n20/home.h"
#include "platform/sport-page/sport-page.hpp"
#include "platform/sport-page/images.hpp"
#include "platform/sport-channels/sport-channels.hpp"

namespace sport_page {
// panel/layout.py: model 31 the frame, 32..35 the marks of cylinders 1..4, labels from model 200
enum { engine_frame = 31, engine_marks = 32, engine_texts = 200 };
enum { image_frame = 56000, image_mark = 56010 };

struct EngineModels : ImageSet<31, 35> {
    void select(const engine::State& state, uint64_t now) {
        at(engine_frame) = image_frame;
        for (unsigned c = 0; c < 4; ++c) at(engine_marks + c) = image_mark + engine::mark(state, c, now);
    }
};

class Engine : public Screen {
public:
    Engine() : state_(), now_(0), loaded_(false), logged_() {
        // the MEVD17.2.4 scales of reader/files.cpp, for a page without a channels file
        static const struct { unsigned did; double mul; bool sign; } builtin[engine::channel_count] = {
            {0x4B23, 1, false}, {0x4B32, 1, false}, {0x4B31, 1, false}, {0x4B25, 1, false},
            {0x4A49, 0.1, true}, {0x4A4D, 0.1, true}, {0x4A4A, 0.1, true}, {0x4A4C, 0.1, true},
            {0x59F3, 0.1, true}, {0x59F7, 0.1, true}, {0x59F1, 0.1, true}, {0x59F5, 0.1, true},
            {0x4602, 0.001, false}, {0x4603, 0.001, false}, {0x5807, 0.00003052, false}, {0x5806, 0.00003052, false}
        };
        for (unsigned i = 0; i < engine::channel_count; ++i) {
            sport::ChannelScale& c = builtin_[i];
            c.ecu = 0x12;
            c.did = builtin[i].did;
            c.bytes = 2;
            c.mul = builtin[i].mul;
            c.sign = builtin[i].sign;
            c.present = true;
        }
    }
    unsigned first() const { return EngineModels::start; }
    unsigned count() const { return sizeof(EngineModels().ids) / sizeof(unsigned); }
    unsigned firstText() const { return engine_texts; }
    unsigned textCount() const { return engine::text_count; }
    void text(unsigned i, char* out, unsigned capacity) const { engine::text(state_, i, now_, out, capacity); }

    void enter() {
        state_ = engine::State();
        loaded_ = sport::readChannels(ENGINE_CHANNELS, scales_, engine::channel_count);
        for (unsigned i = 0; i < engine::channel_count; ++i) {
            if (!loaded_) scales_[i] = builtin_[i];
            // a value the car's table lacks shows n/a and is never asked
            if (!scales_[i].present) engine::refuse(state_, i);
        }
    }
    void useChannels(const sport::ChannelScale* scales) {
        for (unsigned i = 0; i < engine::channel_count; ++i) scales_[i] = scales[i];
        loaded_ = true;
    }
    void expire(uint64_t ms) { now_ = ms; }
    unsigned readings() const { return 0; }
    void select(const SportData&, unsigned* ids) { render(state_, now_, ids); }
    void blank(unsigned* ids) { render(engine::State(), 0, ids); }

    unsigned wantedDids(uint64_t ms) const { return engine::wanted(state_, ms); }
    void didReply(unsigned i, unsigned raw, uint64_t ms) {
        if (i >= unsigned(engine::channel_count) || !ms) return;
        const sport::ChannelScale& c = scales_[i];
        if (!c.present || (c.bytes < 4 && raw >> (8 * c.bytes))) return;
        engine::accept(state_, i, sport::scaled(c, raw), ms);
        if (engine::counter(i) && !logged_[i]) {
            logged_[i] = true;
            char line[64];
            snprintf(line, sizeof line, "DID %04X first raw=%u", c.did, raw);
            note(line);
        }
    }
    void didRefused(unsigned i) {
        if (i >= unsigned(engine::channel_count)) return;
        engine::refuse(state_, i);
        char line[48];
        snprintf(line, sizeof line, "DID %04X refused", scales_[i].did);
        note(line);
    }

private:
    static void render(const engine::State& state, uint64_t now, unsigned* ids) {
        EngineModels target;
        target.select(state, now);
        copy(target, ids);
    }
    engine::State state_;
    uint64_t now_;
    sport::ChannelScale builtin_[engine::channel_count], scales_[engine::channel_count];
    bool loaded_, logged_[engine::channel_count];
};
}
#endif
