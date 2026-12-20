// SPDX-License-Identifier: GPL-3.0-only
// native state, component and model identifiers
#ifndef APPS_FAULT_CODES_PAGE_LAYOUT_IDS_HPP
#define APPS_FAULT_CODES_PAGE_LAYOUT_IDS_HPP

#include "apps/fault-codes/page/records.hpp"

namespace faults {
enum { home = 100, unit_base = 110, confirm_base = 130, result_base = 132 };
enum { detail = 200, detail_action = 400, clear_action = 480 };
enum { read_action = 475, read_again_action = 476 };
// a unit's faults are one list in row 0; the detail screen is one text in row 0
enum { list_row = 0, notice_row = 15, read_row = 17, clear_row = 18, heading_row = 19 };

inline unsigned component(unsigned state, unsigned row) { return 1000 + state * 24 + row; }
inline unsigned model(unsigned state, unsigned row) { return component(state, row) + 10000; }
inline unsigned unitState(Unit unit) { return unit_base + unit; }
inline bool isUnit(unsigned state) { return state >= unit_base && state < unit_base + all; }
inline bool isConfirm(unsigned state) { return state >= confirm_base && state < confirm_base + all; }
inline bool isResult(unsigned state) { return state >= result_base && state < result_base + all; }
inline Unit stateUnit(unsigned state, unsigned base, unsigned stride = 1) {
    return Unit((state - base) / stride);
}
}
#endif
