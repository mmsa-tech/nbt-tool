// SPDX-License-Identifier: GPL-3.0-only
// the MOST diagnostic tunnel and the replies that belong to the outstanding read
#ifndef PLATFORM_SPORT_READER_ROUTE_HPP
#define PLATFORM_SPORT_READER_ROUTE_HPP

#include "platform/most-link/most-link.h"

namespace sport {

enum { kBlock = MOST_TUNNEL_BLOCK, kInst = MOST_TUNNEL_INST, kFunction = MOST_TUNNEL_FKT, kKey = MOST_TUNNEL_KEY,
       kReplyOp = 0xC };

inline bool tunnelMessage(const most_msg& m) {
    return m.fblock == unsigned(kBlock) && m.inst == unsigned(kInst) && m.fkt == unsigned(kFunction);
}

inline bool matches(const most_msg& m, unsigned target, unsigned device) {
    return target && device && m.src == target && m.dst == device && m.op == unsigned(kReplyOp) &&
           tunnelMessage(m);
}

}

#endif
