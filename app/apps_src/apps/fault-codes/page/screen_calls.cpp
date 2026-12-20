// SPDX-License-Identifier: GPL-3.0-only
// iDrive model and property calls made without the page lock, one drawing thread at a time
#include "apps/fault-codes/page/page.hpp"
#include <string.h>

namespace faults {
// iDrive may wait inside a call for the blur of a split change, whose handler takes the page lock, so the lock is
// let go around every call; a call that outlived its visit or the page commits nothing
template<class Value> bool Page::send(unsigned id, const Value& value, bool& ok) {
    const unsigned visit = visit_;
    pthread_mutex_unlock(&lock_);
    ok = updateModel(id, value);
    pthread_mutex_lock(&lock_);
    return visit == visit_ && !closing_;
}
template bool Page::send(unsigned, const bmw::ImageID&, bool&);
template bool Page::send(unsigned, const char* const&, bool&);

bool Page::property(unsigned id, unsigned key, const bmw::Parcel& value) {
    const unsigned visit = visit_;
    pthread_mutex_unlock(&lock_);
    setProperty(id, key, value);
    pthread_mutex_lock(&lock_);
    return visit == visit_ && !closing_;
}

// false when the visit ended during the call
bool Page::row(unsigned state, unsigned index, const char* text, bool hide_empty) {
    if (drawn_[index] && !strcmp(shown_[index], text)) return true;
    bool ok = false;
    if (!send(model(state, index), static_cast<const char*>(text), ok)) return false;
    drawn_[index] = ok;
    if (ok) snprintf(shown_[index], sizeof shown_[index], "%s", text);
    if (!hide_empty) return true;
    static bmw::Parcel show(true), hide(false);
    return property(component(state, index), 3, *text ? show : hide) &&
           property(component(state, index), 1, *text ? show : hide);
}

bool Page::picture(unsigned state, unsigned slot, unsigned image) {
    if (pictured_[slot] == image) return true;
    bool ok = false;
    if (!send(model(state, slot), bmw::ImageID(image), ok)) return false;
    pictured_[slot] = ok ? image : 0;
    return true;
}

// a second caller only asks for another pass, which the drawing thread makes for the screen focused by then
void Page::draw() {
    if (drawing_) {
        again_ = true;
        return;
    }
    drawing_ = true;
    do {
        again_ = false;
        if (focused_ == home) drawHome(focused_);
        else if (isUnit(focused_)) drawUnit(focused_);
        else if (focused_ == detail) drawDetail(focused_);
        else if (isResult(focused_)) drawResult(focused_);
        else if (isConfirm(focused_)) drawConfirm(focused_);
    } while (again_ && !closing_);
    drawing_ = false;
}
}
