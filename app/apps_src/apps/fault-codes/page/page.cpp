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
      selected_(all), group_(false), rows_(), fine_(), fine_count_(0), row_count_(0), home_index_(0),
      fault_index_(0), chosen_address_(-1), read_line_(), clear_line_(), drawn_(), shown_(), pictured_() {
    pthread_mutex_init(&lock_, 0);
    pthread_mutex_init(&cds_lock_, 0);
    loaded();
    registerFocus(home);
    bmw::FocusHandler read_handler = {this, pressRead};
    addHandler(read_action, read_handler);
    bmw::FocusHandler search_handler = {this, pressSearch};
    addHandler(search_action, search_handler);
    bmw::FocusHandler select_handler = {this, pressSelect};
    addHandler(open_unit_action, select_handler);
    bmw::FocusHandler up_handler = {this, pressUp}, down_handler = {this, pressDown};
    addHandler(up_action, up_handler);
    addHandler(down_action, down_handler);
    registerFocus(unit_base);
    registerFocus(confirm_base);
    registerFocus(result_base);
    registerFocus(detail);
    bmw::FocusHandler detail_handler = {this, pressDetail};
    addHandler(detail_action, detail_handler);
    bmw::FocusHandler clear_handler = {this, pressClear};
    addHandler(clear_action, clear_handler);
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

// the detail opens on the fault chosen on the unit screen
bool Page::pressDetail(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && isUnit(page.focused_) && (page.group_ || page.selected_ < all)) {
        page.detail_origin_ = page.focused_;
        const bool known = page.fault_index_ < (page.group_ ? page.fine_count_ : page.units_[page.selected_].count);
        page.detail_index_ = known ? page.fault_index_ : unsigned(fault_limit);
    }
    pthread_mutex_unlock(&page.lock_);
    return true;
}

bool Page::pressClear(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    // the press time is taken before the lock, so a wait for it never stretches the two seconds a clear has
    const uint64_t pressed = page_runtime::now_ms();
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && page.focused_ == confirm_base && page.selected_ < all)
        page.permission_.press(page.selected_, pressed);
    pthread_mutex_unlock(&page.lock_);
    return true;
}

// the unit chosen with up and down opens next
bool Page::pressSelect(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && page.focused_ == home) {
        page.listUnits();
        const Unit chosen = page.home_index_ < page.row_count_ ? page.rows_[page.home_index_] : Unit(all);
        page.group_ = chosen == fine_units;
        page.selected_ = page.group_ ? Unit(all) : chosen;
        page.fault_index_ = 0;
        page.detail_origin_ = 0;
        page.forgetLists();
    }
    pthread_mutex_unlock(&page.lock_);
    return true;
}

bool Page::pressUp(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    pthread_mutex_lock(&page.lock_);
    page.step(-1);
    pthread_mutex_unlock(&page.lock_);
    return true;
}

bool Page::pressDown(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    pthread_mutex_lock(&page.lock_);
    page.step(1);
    pthread_mutex_unlock(&page.lock_);
    return true;
}

// moves the chosen row of the focused screen, or the shown fault of the detail, and stops at either end
void Page::step(int by) {
    if (closing_) return;
    unsigned* index = 0;
    unsigned count = 0;
    if (focused_ == home) {
        listUnits();
        index = &home_index_;
        count = row_count_;
    } else if (isUnit(focused_) && (group_ || selected_ < all)) {
        index = &fault_index_;
        count = group_ ? fine_count_ : units_[selected_].count;
    } else if (focused_ == detail && isUnit(detail_origin_) && (group_ || selected_ < all)) {
        index = &detail_index_;
        count = group_ ? fine_count_ : units_[selected_].count;
    }
    if (!index || !count) return;
    if (*index >= count) *index = count - 1;
    else if (by < 0 && *index > 0) --*index;
    else if (by > 0 && *index + 1 < count) ++*index;
    if (focused_ == detail) fault_index_ = detail_index_;
    draw();
}

bool Page::pressSearch(void* object, const bmw::Parcel&) {
    Page& page = *static_cast<Page*>(object);
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_ && page.focused_ == home) page.startRead(page_runtime::now_ms(), search_memory);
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
        if (previous == confirm_base && selected_ < all) startClear(selected_, now);
        else permission_.leave();
        return;
    }
    permission_.leave();
    if (isConfirm(state) && selected_ < all) permission_.visit(selected_, now);
}

}
