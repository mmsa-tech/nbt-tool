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
// the slots of page_layout.py: message is a line of its own when there is nothing else to show
enum { rows_shown = 4, message_slot = 0, slot_count = 48 };
enum { count_slot = 1, headline_slot = 3, subline_slot = 4, active_dot = 5, active_slot = 6, stored_dot = 7,
       stored_slot = 8 };
enum { row_first = 10, row_slots = 7, frame_slot = 0, frame_split_slot = 1, stripe_slot = 2, name_slot = 3,
       kind_slot = 4, badge_slot = 5, value_slot = 6 };
enum { state_slot = 1, text_slot = 2, text_split_slot = 4, text_lines = 2 };
enum { unit_name_slot = 1, unit_kind_slot = 2, lines_slot = 3, lines_split_slot = 6, line_count = 3, code_slot = 10,
       code_digits = 6, code_badge_slot = 16, sure_dot = 17, sure_slot = 18 };
enum { image_none = 1, image_red = 2, image_amber = 3, image_green = 4, image_gray = 5, stripe_red = 6,
       stripe_amber = 7, stripe_green = 8, stripe_gray = 9, badge_active = 20, badge_stored = 21, home_row = 22,
       unit_row = 24, row_chosen = 1, row_split = 4, image_digit = 40 };
// the confirmation names its unit in row 1

inline unsigned component(unsigned state, unsigned slot) { return 1000 + state * 64 + slot; }
inline unsigned model(unsigned state, unsigned slot) { return component(state, slot) + 10000; }
inline unsigned rowSlot(unsigned row, unsigned part) { return row_first + row_slots * row + part; }
inline bool isUnit(unsigned state) { return state == unit_base; }
inline bool isConfirm(unsigned state) { return state == confirm_base; }
inline bool isResult(unsigned state) { return state == result_base; }
}
#endif
