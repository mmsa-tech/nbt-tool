// SPDX-License-Identifier: GPL-3.0-only
// names for the reader's exit codes and the negative response codes a control unit or the head unit sends
#ifndef PLATFORM_SPORT_READER_NRC_HPP
#define PLATFORM_SPORT_READER_NRC_HPP

namespace sport {
inline const char* nrcName(unsigned nrc) {
    switch (nrc) {
        case 0x10: return "general_reject";
        case 0x11: return "service_not_supported";
        case 0x12: return "subfunction_not_supported";
        case 0x13: return "invalid_length_or_format";
        case 0x21: return "busy_repeat_request";
        case 0x22: return "conditions_not_correct";
        case 0x31: return "request_out_of_range";
        case 0x33: return "security_access_denied";
        case 0x78: return "response_pending";
        default: return "unknown";
    }
}

inline const char* statusName(int status) {
    switch (status) {
        case 0: return "ok";
        case 2: return "usage";
        case 3: return "link";
        case 4: return "registry";
        case 5: return "exchange";
        case 6: return "local";
        case 7: return "locked";
        case 8: return "silent";
        case 9: return "head_unit_refused";
        default: return "unknown";
    }
}
}
#endif
