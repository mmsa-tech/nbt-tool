// SPDX-License-Identifier: GPL-3.0-only
// state, component, model and image identifiers of page_layout.py
#ifndef APPS_FAULT_CODES_PAGE_LAYOUT_IDS_HPP
#define APPS_FAULT_CODES_PAGE_LAYOUT_IDS_HPP

#include "apps/fault-codes/page/records.hpp"

namespace faults {
// drawn home, unit and detail screens; one confirmation and one result for the unit chosen on home
enum { home = 100, unit_base = 110, confirm_base = 130, result_base = 132, detail = 200 };
enum { up_action = 481, down_action = 482, read_action = 475, search_action = 479 };
enum { open_unit_action = 470, detail_action = 400, clear_action = 480 };
// a drawn screen: a status line, six rows of a bar, a mark and two texts, and the right column of the full layout
enum { rows_shown = 6, status_slot = 0, bar_slot = 1, mark_slot = 2, name_slot = 3, value_slot = 4 };
enum { panel_slot = 30, panel_lines = 6, slot_count = 48 };
// the detail: three lines of description, the status byte and five status bits, each a mark and its name
enum { detail_lines = 1, detail_line_count = 3, detail_status = 5, bits_slot = 10, bit_count = 5 };
enum { image_row = 1, image_row_chosen = 2, image_none = 3, image_red = 4, image_amber = 5, image_blue = 6,
       image_gray = 7, image_row_empty = 9 };
// the confirmation names its unit in row 1

inline unsigned component(unsigned state, unsigned slot) { return 1000 + state * 64 + slot; }
inline unsigned model(unsigned state, unsigned slot) { return component(state, slot) + 10000; }
inline unsigned rowSlot(unsigned row, unsigned part) { return part + 4 * row; }
inline bool isUnit(unsigned state) { return state == unit_base; }
inline bool isConfirm(unsigned state) { return state == confirm_base; }
inline bool isResult(unsigned state) { return state == result_base; }
}
#endif
