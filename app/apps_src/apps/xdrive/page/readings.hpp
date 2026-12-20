// SPDX-License-Identifier: GPL-3.0-only
// controller identity and independent DSC and transfer case readings for one page visit
#ifndef APPS_XDRIVE_PAGE_READINGS_HPP
#define APPS_XDRIVE_PAGE_READINGS_HPP
#include <stdint.h>

namespace xdrive {
enum Field { Dsc, Lmv, Egs, Function, Target, Actual, Count };
enum { identities = 7, signals = 56, lifetime_ms = 1800 };

struct Readings {
    unsigned value[Count], present, refused;
    uint64_t stamp[Count];

    Readings() : value(), present(0), refused(0), stamp() {}

    bool has(unsigned i) const { return (present & (1u << i)) != 0; }

    bool supported() const {
        return (present & identities) == identities &&
               value[Dsc] == 0x0F1BD0 && value[Lmv] == 0x0F1480 && value[Egs] == 0x0F14B0;
    }

    unsigned wanted() const {
        if (refused & identities) return 0;
        if ((present & identities) != identities) return identities & ~present;
        return supported() ? signals & ~refused : 0;
    }

    void reject(unsigned i) {
        if (i >= Count) return;
        refused |= 1u << i;
        present &= ~(1u << i);
        if (i < Function) present &= identities;
    }

    void accept(unsigned i, unsigned raw, uint64_t ms) {
        if (i >= Count || !ms || ms <= stamp[i] || !(wanted() & (1u << i))) return;
        if ((i < Function && (!raw || raw > 0xFFFFFF)) || (i == Function && raw > 255) ||
            (i == Actual && raw > 0xFFFFFF)) {
            reject(i);
            return;
        }
        value[i] = raw;
        stamp[i] = ms;
        present |= 1u << i;
    }

    void expire(uint64_t ms) {
        for (unsigned i = Function; i < Count; ++i)
            if (ms < stamp[i] || ms - stamp[i] > lifetime_ms) present &= ~(1u << i);
    }

    unsigned request() const { return (value[Target] >> 8) & 255; }
    unsigned source() const { return value[Target] & 255; }
    unsigned quality() const { return value[Actual] & 255; }

    // LMV reports unsigned big-endian Nm with a 2500 Nm offset, then its own quality byte
    int torqueNm() const { return int(value[Actual] >> 8) - 2500; }

    bool validTorque() const {
        const unsigned q = quality();
        return has(Actual) && (q == 1 || q == 2 || q == 9 || q == 10) && torqueNm() <= 9999;
    }
};
}
#endif
