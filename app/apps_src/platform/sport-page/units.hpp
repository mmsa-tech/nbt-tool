// SPDX-License-Identifier: GPL-3.0-only
// the units a page shows: those set in iDrive, or metric or imperial as chosen in the page's settings
#ifndef PLATFORM_SPORT_PAGE_UNITS_HPP
#define PLATFORM_SPORT_PAGE_UNITS_HPP
#include "platform/sport-page/value.hpp"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

namespace units {
enum Mode { automatic, metric, imperial, modes };
enum Consumption { per_100km, mpg_uk, mpg_us, km_per_litre };
// the settings page of tools/build/unit_settings.py: one radio button, action and tick model per mode
enum Ids { settings_state = 903, first_action = 908, first_tick = 911, settings_focus = 917 };

struct Choice {
    bool miles, fahrenheit, pound_feet, psi;
    Consumption consumption;

    bool operator==(const Choice& other) const {
        return miles == other.miles && fahrenheit == other.fahrenheit && pound_feet == other.pound_feet &&
               psi == other.psi && consumption == other.consumption;
    }
    bool operator!=(const Choice& other) const { return !(*this == other); }
};

// vehicle.units numbers as iDrive reports them; known is false until the first complete reply
struct Car {
    int distance, consumption, temperature, torque, pressure;
    bool known;
};

inline const char* name(Mode mode) {
    return mode == metric ? "metric" : mode == imperial ? "imperial" : "automatic";
}

inline Choice metric_units() {
    const Choice choice = {false, false, false, false, per_100km};
    return choice;
}

// distance 1 km, 2 miles; consumption 1 l/100 km, 2 mpg UK, 3 mpg US, 4 km/l; a car set to US units
// reports temperature 2, sportTorque 2 and airPressure 3
inline bool parse(const char* text, Car& car) {
    const char* const fields[] = {"distance", "consumption", "temperature", "sportTorque", "airPressure"};
    int* const values[] = {&car.distance, &car.consumption, &car.temperature, &car.torque, &car.pressure};
    int64_t read[5];
    for (unsigned i = 0; i < 5; ++i) {
        if (!sport_page::cds::thousandths(text, "units", fields[i], read[i])) return false;
        if (read[i] < 0 || read[i] > 255000 || read[i] % 1000) return false;
    }
    for (unsigned i = 0; i < 5; ++i) *values[i] = int(read[i] / 1000);
    car.known = true;
    return true;
}

inline Choice resolve(Mode mode, const Car& car) {
    Choice choice = metric_units();
    if (mode == imperial) {
        const Choice all = {true, true, true, true, mpg_us};
        return all;
    }
    if (mode != automatic || !car.known) return choice;
    choice.miles = car.distance == 2;
    choice.fahrenheit = car.temperature == 2;
    choice.pound_feet = car.torque == 2;
    choice.psi = car.pressure == 3;
    if (car.consumption >= 1 && car.consumption <= 4) choice.consumption = Consumption(car.consumption - 1);
    return choice;
}

// one word in the app's folder; a missing or unreadable file means automatic
inline Mode load(const char* path) {
    char text[16] = {};
    const int fd = open(path, O_RDONLY);
    if (fd < 0) return automatic;
    const ssize_t got = read(fd, text, sizeof text - 1);
    close(fd);
    if (got <= 0) return automatic;
    for (int mode = metric; mode < modes; ++mode) {
        const size_t length = strlen(name(Mode(mode)));
        if (!strncmp(text, name(Mode(mode)), length) && (text[length] == '\n' || !text[length])) return Mode(mode);
    }
    return automatic;
}

inline bool save(const char* directory, const char* path, const char* temporary, Mode mode) {
    char text[16];
    const int length = snprintf(text, sizeof text, "%s\n", name(mode));
    unlink(temporary);
    const int fd = open(temporary, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return false;
    const bool written = write(fd, text, length) == length && fsync(fd) == 0;
    if (close(fd) != 0 || !written || rename(temporary, path) != 0) {
        unlink(temporary);
        return false;
    }
    const int folder = open(directory, O_RDONLY);
    if (folder >= 0) {
        fsync(folder);
        close(folder);
    }
    return true;
}

// for the page log, e.g. "speed=mph temperature=C torque=Nm pressure=bar consumption=l/100km"
inline void describe(const Choice& choice, char* text, unsigned size) {
    const char* const consumption[] = {"l/100km", "mpg_uk", "mpg_us", "km/l"};
    snprintf(text, size, "speed=%s temperature=%s torque=%s pressure=%s consumption=%s",
             choice.miles ? "mph" : "km/h", choice.fahrenheit ? "F" : "C", choice.pound_feet ? "lb-ft" : "Nm",
             choice.psi ? "psi" : "bar", consumption[choice.consumption]);
}
}
#endif
