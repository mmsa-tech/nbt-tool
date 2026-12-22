// SPDX-License-Identifier: GPL-3.0-only
// iDrive callbacks and page state for fault memory
#ifndef APPS_FAULT_CODES_PAGE_PAGE_HPP
#define APPS_FAULT_CODES_PAGE_PAGE_HPP

#include "apps/fault-codes/page/layout_ids.hpp"
#include "apps/fault-codes/page/paging.hpp"
#include "apps/fault-codes/page/permission.hpp"
#include "apps/fault-codes/page/reader.hpp"
#include "platform/idrive/idrive_framework.hpp"
#include "platform/idrive/notice.hpp"
#include "platform/idrive/wakeup.hpp"
#include <pthread.h>
#include <stddef.h>

namespace faults {
class Page : public bmw::PluginApp {
public:
    Page(bmw::IDispatcher& dispatcher, const char* name, const bmw::Bundle& params, const bmw::Bundle& config);
    void schedule();
    void close();

private:
    class Task : public bmw::Runnable {
    public:
        Task(Page& page, void (Page::*run)()) : page_(page), run_(run) {}
        void run() { (page_.*run_)(); }

    private:
        Page& page_;
        void (Page::*run_)();
    };

    struct Route { Page* page; unsigned id; };
    static bool focus(void* object, const bmw::Parcel& parcel);
    static bool pressRead(void* object, const bmw::Parcel& parcel);
    static bool pressSearch(void* object, const bmw::Parcel& parcel);
    static bool pressSelect(void* object, const bmw::Parcel& parcel);
    static bool pressUp(void* object, const bmw::Parcel& parcel);
    static bool pressDown(void* object, const bmw::Parcel& parcel);
    void step(int by);
    static bool pressDetail(void* object, const bmw::Parcel& parcel);
    static bool pressClear(void* object, const bmw::Parcel& parcel);
    static bool receive(void* object, const bmw::BasicString<unsigned short>& value);
    void registerFocus(unsigned state);
    void switchScreen(unsigned state, uint64_t now);
    static void wake(void* context, unsigned ticket);
    static void startupDue(void* context, unsigned ticket);
    void dispatch(unsigned slot);
    void tick() { dispatch(1); }
    void rescue() { dispatch(2); }
    bool elapsed(uint64_t delay_ms) const;
    void prove();
    void subscribe();
    void requestSamples();
    void startRead(uint64_t now, Kind kind = read_memory);
    void startClear(Unit unit, uint64_t now);
    void apply(ReaderEvent event);

    void draw();
    bool drawHome(unsigned state);
    bool drawUnit(unsigned state);
    bool drawDetail(unsigned state);
    bool drawResult(unsigned state);
    bool drawConfirm(unsigned state);
    void unitTitle(Unit unit, char* text, size_t capacity) const;
    bool row(unsigned state, unsigned index, const char* text, bool hide_empty = false);
    bool picture(unsigned state, unsigned slot, unsigned image);
    bool rowPictures(unsigned state, unsigned row, unsigned frame, unsigned stripe, unsigned badge);
    bool paragraph(unsigned state, unsigned slot, unsigned lines, unsigned pixels, const char* text);
    void listUnits();
    template<class Value> bool send(unsigned id, const Value& value, bool& ok);
    bool property(unsigned id, unsigned key, const bmw::Parcel& value);
    void forgetLists();

    enum { registration_delay_ms = 3000, proof_delay_ms = 120000 };
    Task tick_, rescue_, proof_, registration_;
    page_runtime::Wakeup wakeup_, proof_clock_, registration_clock_;
    page_runtime::Notice notice_;
    const uint64_t created_;
    Permission permission_;
    Reader reader_;
    pthread_mutex_t lock_, cds_lock_;
    Route routes_[detail + 1], cds_routes_[2];
    uint64_t asked_[2];
    unsigned focused_, last_focused_, detail_origin_, detail_index_;
    unsigned timer_, queued_, live_, proof_posts_, registration_posts_;
    bool proof_done_;
    bool closing_, subscribed_, pending_, show_units_;
    // one thread draws at a time with the lock let go around each iDrive call; a visit ends on any focus change
    unsigned visit_, lists_;
    bool drawing_, again_;
    UnitResult units_[all];
    // the unit opened from home (group_: the row of the units without faults), the units home lists in order,
    // and the row chosen with up and down there and on the unit screen
    Unit selected_;
    enum { fine_units = all + 1 };
    bool group_;
    Unit rows_[all + 1], fine_[all];
    unsigned fine_count_, row_count_, home_index_, fault_index_;
    int chosen_address_;    // the unit open when a read started, -1 for none
    char read_line_[160], clear_line_[all][160];
    // a text or a picture goes to iDrive only when it changed or its screen came back
    bool drawn_[slot_count];
    char shown_[slot_count][192];
    unsigned pictured_[slot_count];
};
}
#endif
