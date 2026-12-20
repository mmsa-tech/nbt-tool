// SPDX-License-Identifier: GPL-3.0-only
// independent status labels and signed front axle torque on the native xDrive screen
#ifndef APPS_XDRIVE_PAGE_STATUS_HPP
#define APPS_XDRIVE_PAGE_STATUS_HPP
#include "apps/xdrive/page/readings.hpp"
#include "platform/sport-page/convert.hpp"
#include "platform/sport-page/screen.hpp"

namespace sport_page {
void reportXDrive(const xdrive::Readings& data);

class XDrive : public Screen {
public:
    XDrive() : logged_(0), pound_feet_(false) {}
    unsigned first() const { return 200; }
    unsigned count() const { return 37; }
    unsigned readings() const { return 0; }
    void enter() {
        data_ = xdrive::Readings();
        previous_ = data_;
        logged_ = 0;
    }
    void expire(uint64_t ms) { data_.expire(ms); }
    unsigned wantedDids(uint64_t) const { return data_.wanted(); }
    void didReply(unsigned i, unsigned raw, uint64_t ms) { data_.accept(i, raw, ms); }
    void didRefused(unsigned i) { data_.reject(i); }

    void units(const units::Choice& choice) { pound_feet_ = choice.pound_feet; }

    void select(const SportData&, unsigned* ids) {
        draw(data_, pound_feet_, ids);
        const bool status = previous_.present != data_.present || previous_.refused != data_.refused ||
                            previous_.value[xdrive::Function] != data_.value[xdrive::Function] ||
                            previous_.request() != data_.request() || previous_.source() != data_.source();
        // torque alone changes almost every reply; one line per two seconds keeps the log inside its budget
        const uint64_t at = data_.stamp[xdrive::Actual];
        const bool torque = previous_.value[xdrive::Actual] != data_.value[xdrive::Actual] &&
                            (!logged_ || at - logged_ >= torque_log_ms);
        if (status || torque) {
            reportXDrive(data_);
            logged_ = at;
        }
        previous_ = data_;
    }
    void blank(unsigned* ids) { draw(xdrive::Readings(), pound_feet_, ids); }

private:
    enum { torque_log_ms = 2000 };
    xdrive::Readings data_, previous_;
    uint64_t logged_;
    bool pound_feet_;

    static unsigned function(const xdrive::Readings& d) {
        using namespace xdrive;
        if ((d.present & identities) == identities && !d.supported()) return 55006;
        if (!d.has(Function)) return 55002;
        return d.value[Function] == 1 ? 55003 : d.value[Function] == 0 ? 55004 : 55005;
    }

    static unsigned target(const xdrive::Readings& d) {
        if (!d.has(xdrive::Target)) return 55007;
        switch (d.request()) {
            case 0x20: return 55008;
            case 0x28: return 55009;
            case 0x70: return 55010;
            case 0x60: case 0x61: case 0x62: return 55011;
            case 0xE0: return 55012;
            case 0x80: return 55013;
            case 0xFF: return 55015;
            default: return 55014;
        }
    }

    static void torque(const xdrive::Readings& d, bool pound_feet, unsigned* ids) {
        for (unsigned i = 0; i < 5; ++i) ids[i] = 55052;
        if (!d.validTorque()) {
            ids[2] = ids[3] = ids[4] = 55051;
            return;
        }
        const int nm = d.torqueNm();
        const int shown = pound_feet ? units::pound_feet(nm) : nm;
        unsigned magnitude = unsigned(shown < 0 ? -shown : shown), pos = 5;
        do {
            ids[--pos] = 55041 + magnitude % 10;
            magnitude /= 10;
        } while (magnitude);
        if (shown < 0) ids[--pos] = 55051;
    }

    static void draw(const xdrive::Readings& d, bool pound_feet, unsigned* ids) {
        using namespace xdrive;
        ids[0] = 55000;
        ids[1] = pound_feet ? 55053 : 55001;
        ids[2] = function(d);
        ids[3] = target(d);
        ids[4] = !d.has(Target) ? 55016 : d.source() == 1 ? 55017 : d.source() == 15 ? 55018 : 55019;
        ids[5] = !d.has(Actual) ? 55020 : !d.validTorque() ? 55023 : d.quality() > 8 ? 55022 : 55021;
        torque(d, pound_feet, ids + 6);
        const unsigned fields[] = {Function, Target, Target, Actual, Dsc, Lmv, Egs};
        const unsigned bytes[] = {d.value[Function], d.request(), d.source(), d.quality(),
                                  d.value[Dsc], d.value[Lmv], d.value[Egs]};
        unsigned pos = 11;
        for (unsigned i = 0; i < 7; ++i) {
            for (unsigned n = i < 4 ? 2 : 6; n; --n)
                ids[pos++] = d.has(fields[i]) ? 55024 + ((bytes[i] >> (4*(n-1))) & 15) : 55040;
        }
    }
};
}
#endif
