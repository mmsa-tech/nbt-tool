// SPDX-License-Identifier: GPL-3.0-only
// the Boost screen: engine speed, road speed, torque and both temperatures on installed scales
#ifndef APPS_BOOST_SPORT_PAGE_BOOST_HPP
#define APPS_BOOST_SPORT_PAGE_BOOST_HPP
#include "apps/boost-sport/page/models.hpp"
#include "apps/boost-sport/page/scales.hpp"
#include "platform/sport-page/sport-page.hpp"

#include "apps/boost-sport/home.h"

namespace sport_page {
class Boost : public Screen {
public:
    Boost() : units_(units::metric_units()) { scales_.select(8000, 700); }
    unsigned first() const { return Models::start; }
    bool dmeFallback() const { return true; }
    unsigned count() const { return sizeof(Models().ids) / sizeof(unsigned); }
    void select(const SportData& data, unsigned* ids) {
        Models target;
        target.select(data, scales_, units_);
        copy(target, ids);
    }
    void blank(unsigned* ids) { select(SportData(), ids); }
    void enter() { configure(); }
    void units(const units::Choice& choice) { units_ = choice; }

private:
    void configure() {
        const int fd = open(SPORT_HOME "/scales.cfg", O_RDONLY | O_NONBLOCK);
        unsigned rpm = 0, nm = 0;
        if (fd >= 0) {
            char text[33];
            struct stat st;
            const ssize_t n = fstat(fd, &st) == 0 && S_ISREG(st.st_mode) ? read(fd, text, sizeof text) : -1;
            close(fd);
            if (n > 0 && n == st.st_size && sport_config::parse(text, size_t(n), rpm, nm) && scales_.select(rpm, nm))
                return;
        }
        note("invalid or absent scales.cfg, using 8000 rpm 700 Nm");
        scales_.select(8000, 700);
    }
    Scales scales_;
    units::Choice units_;
};
}
#endif
