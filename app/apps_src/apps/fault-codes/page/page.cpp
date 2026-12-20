// SPDX-License-Identifier: GPL-3.0-only
// focus transitions, confirmation intent and page timers
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/runtime_paths.hpp"
#include <string.h>

namespace faults {

Page::Page(bmw::IDispatcher& dispatcher, const char* name, const bmw::Bundle& params, const bmw::Bundle& config)
    : PluginApp(dispatcher, bmw::BasicString<char>(name), params, config),
      tick_(*this, &Page::tick), rescue_(*this, &Page::rescue), proof_(*this, &Page::prove),
      registration_(*this, &Page::subscribe), wakeup_(wake, this), proof_clock_(startupDue, this),
      registration_clock_(startupDue, this), notice_(*this, log), created_(page_runtime::now_ms()),
      permission_(created_),
      reader_(created_), asked_(), focused_(0), last_focused_(0), detail_origin_(0), detail_index_(fault_limit),
      timer_(0), queued_(0), live_(0),
      proof_posts_(0), registration_posts_(0), proof_done_(false), closing_(false), subscribed_(false),
      pending_(false), show_units_(false), visit_(0), lists_(0), drawing_(false), again_(false), units_(),
      read_line_(), clear_line_(), listed_(), detailed_(false), drawn_(), shown_() {
    pthread_mutex_init(&lock_, 0);
    pthread_mutex_init(&cds_lock_, 0);
    loaded();
    registerFocus(home);
    bmw::FocusHandler read_handler = {this, pressRead};
    addHandler(read_action, read_handler);
    addHandler(read_again_action, read_handler);
    for (unsigned state = unit_base; state <= detail; ++state) {
        if (isUnit(state) || isConfirm(state) || isResult(state) || state == detail) registerFocus(state);
    }
    bmw::FocusHandler detail_handler = {this, pressDetail};
    addHandler(detail_action, detail_handler);
    for (unsigned i = 0; i < all; ++i) {
        clear_routes_[i].page = this;
        clear_routes_[i].id = i;
        bmw::FocusHandler handler = {&clear_routes_[i], pressClear};
        addHandler(clear_action + i, handler);
    }
    for (unsigned i = 0; i < 2; ++i) {
        cds_routes_[i].page = this;
        cds_routes_[i].id = i;
    }
}

void Page::registerFocus(unsigned state) {
    routes_[state].page = this;
    routes_[state].id = state;
    bmw::FocusHandler handler = {&routes_[state], focus};
    addHandler(state, 1, handler);
}

bool Page::focus(void* object, const bmw::Parcel& parcel) {
    const Route& route = *static_cast<Route*>(object);
    Page& page = *route.page;
    bool focused = false;
    if (!parcel.readBool(focused)) return false;
    pthread_mutex_lock(&page.lock_);
    bool schedule = false;
    if (!page.closing_ && focused) {
        // the first visit is when there is something worth keeping
        session_log::keep(log_paths);
        if (page.focused_ != route.id) page.switchScreen(route.id, page_runtime::now_ms());
        page.draw();
        schedule = !page.pending_;
        page.pending_ = true;
    } else if (page.focused_ == route.id) {
        page.focused_ = 0;
        ++page.visit_;
    }
    const unsigned ticket = schedule ? ++page.timer_ : 0;
    pthread_mutex_unlock(&page.lock_);
    if (schedule) wake(&page, ticket);
    return true;
}

// iDrive passes the row of the list that was pressed
bool Page::pressDetail(void* object, const bmw::Parcel& parcel) {
    Page& page = *static_cast<Page*>(object);
    int row = -1;
    if (!parcel.readInt32(row)) row = -1;
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && isUnit(page.focused_)) {
        page.detail_origin_ = page.focused_;
        const Unit unit = stateUnit(page.detail_origin_, unit_base);
        const bool known = row >= 0 && unsigned(row) < page.units_[unit].count;
        page.detail_index_ = known ? unsigned(row) : unsigned(fault_limit);
        page.detailed_ = false;
        // the list is ready when its screen comes; a draw already running leaves it to that focus
        if (!page.drawing_) {
            page.drawing_ = true;
            page.drawDetail(detail);
            page.drawing_ = false;
            if (page.again_) page.draw();
        }
        page.detailed_ = false;
    }
    pthread_mutex_unlock(&page.lock_);
    return true;
}

bool Page::pressClear(void* object, const bmw::Parcel&) {
    const Route& route = *static_cast<Route*>(object);
    Page& page = *route.page;
    // the press time is taken before the lock, so a wait for it never stretches the two seconds a clear has
    const uint64_t pressed = page_runtime::now_ms();
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && page.focused_ == confirm_base + route.id) page.permission_.press(Unit(route.id), pressed);
    pthread_mutex_unlock(&page.lock_);
    return true;
}

bool Page::pressRead(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && (page.focused_ == home || isUnit(page.focused_)))
        page.startRead(page_runtime::now_ms());
    pthread_mutex_unlock(&page.lock_);
    return true;
}

void Page::switchScreen(unsigned state, uint64_t now) {
    const unsigned previous = last_focused_;
    focused_ = last_focused_ = state;
    ++visit_;
    memset(drawn_, 0, sizeof drawn_);
    forgetLists();
    if (isResult(state)) {
        const Unit unit = stateUnit(state, result_base);
        if (previous == confirm_base + unsigned(unit)) startClear(unit, now);
        else permission_.leave();
        return;
    }
    permission_.leave();
    if (isConfirm(state)) permission_.visit(stateUnit(state, confirm_base), now);
}

}
