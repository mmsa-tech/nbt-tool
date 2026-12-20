// SPDX-License-Identifier: GPL-3.0-only
// OPTION > Settings: the units the page shows, kept in the app's folder, and the units set in iDrive
#include "platform/sport-page/page.hpp"

namespace sport_page {
namespace {
const Feed car_units = {"vehicle.units", 10000, 30000, false};
}

void Page::configureUnits() {
    if (routeCount_ < capacity) {
        unitRoute_ = routeCount_;
        routes_[routeCount_].page = this;
        routes_[routeCount_].index = routeCount_;
        routes_[routeCount_++].feed = car_units;
    }
    for (int mode = 0; mode < units::modes; ++mode) {
        unitChoices_[mode].page = this;
        unitChoices_[mode].mode = units::Mode(mode);
        const bmw::FocusHandler choose = {&unitChoices_[mode], chooseUnits};
        addHandler(units::first_action + mode, choose);
    }
    const bmw::FocusHandler opened = {this, settingsFocus};
    addHandler(units::settings_state, 1, opened);
    unitMode_ = units::load(files.units);
    showUnits("start");
}

// under the page lock; why names what changed for the log
void Page::showUnits(const char* why) {
    const units::Choice choice = units::resolve(unitMode_, car_);
    if (choice == units_ && strcmp(why, "start")) return;
    units_ = choice;
    screen_.units(choice);
    char shown[96], text[159];
    units::describe(choice, shown, sizeof shown);
    snprintf(text, sizeof text, "units %s mode=%s car=%s %s", why, units::name(unitMode_),
             car_.known ? "known" : "unknown", shown);
    note(text);
}

// under the page lock: a complete vehicle.units reply
void Page::receiveUnits(const char* text) {
    units::Car car = units::Car();
    if (!text || !units::parse(text, car)) return;
    if (car_.known && car.distance == car_.distance && car.consumption == car_.consumption &&
        car.temperature == car_.temperature && car.torque == car_.torque && car.pressure == car_.pressure) return;
    char line[159];
    snprintf(line, sizeof line, "units car distance=%d consumption=%d temperature=%d torque=%d pressure=%d",
             car.distance, car.consumption, car.temperature, car.torque, car.pressure);
    note(line);
    car_ = car;
    showUnits("car");
}

// the radio buttons are checkboxes underneath: a press may untick the ticked one, so all three are sent again
void Page::tickUnits() {
    pthread_mutex_lock(&lock_);
    const units::Mode mode = unitMode_;
    pthread_mutex_unlock(&lock_);
    for (int i = 0; i < units::modes; ++i) updateModel(units::first_tick + i, i == mode);
}

bool Page::settingsFocus(void* object, const bmw::Parcel& parcel) {
    Page& p = *static_cast<Page*>(object);
    bool active = false;
    if (!parcel.readBool(active)) return false;
    if (active) p.tickUnits();
    return true;
}

bool Page::chooseUnits(void* object, const bmw::Parcel&) {
    const UnitChoice& choice = *static_cast<UnitChoice*>(object);
    Page& p = *choice.page;
    pthread_mutex_lock(&p.lock_);
    const units::Mode before = p.unitMode_;
    const bool changed = !p.closing_ && before != choice.mode;
    if (changed) {
        p.unitMode_ = choice.mode;
        p.showUnits("chosen");
    }
    pthread_mutex_unlock(&p.lock_);
    if (changed && !units::save(files.guard.directory, files.units, files.units_tmp, choice.mode)) {
        // back to the kept choice, so the radio buttons show what the next start will use
        noteError("units setting not saved");
        pthread_mutex_lock(&p.lock_);
        if (!p.closing_ && p.unitMode_ == choice.mode) {
            p.unitMode_ = before;
            p.showUnits("not saved");
        }
        pthread_mutex_unlock(&p.lock_);
    }
    p.tickUnits();
    return true;
}
}
