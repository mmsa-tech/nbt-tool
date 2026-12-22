// SPDX-License-Identifier: GPL-3.0-only
// how a fault row tells whether the fault is present
#ifndef APPS_FAULT_CODES_PAGE_PAGING_HPP
#define APPS_FAULT_CODES_PAGE_PAGING_HPP

#include "apps/fault-codes/page/records.hpp"

namespace faults {
inline const char* presence(unsigned status) {
    return status & 1 ? "Present" : "Not currently present";
}
}
#endif
