// SPDX-License-Identifier: GPL-3.0-only
// decode UDS replies and retain complete records from damaged fault lists
#include "apps/fault-codes/reader/protocol.hpp"
#include <stdio.h>

namespace faults {

Request::Request(Service service) : bytes(), size(service == kClear ? 4 : 3) {
    bytes[0] = service;
    bytes[1] = service == kIdentify ? 0xF1 : service == kRead ? 0x02 : 0xFF;
    bytes[2] = service == kIdentify ? 0x50 : service == kRead ? 0x0C : 0xFF;
    bytes[3] = 0xFF;
}

Reply clearReply(Reply reply) {
    if (reply.state != kOk && reply.state != kRefused && reply.state != kRoutineRefused) reply.state = kUnknown;
    return reply;
}

Reply negative(unsigned nrc, size_t size, State refusal) {
    Reply reply(nrc == 0x78 ? kPending : refusal);
    reply.nrc = nrc;
    reply.bytes = size;
    return reply;
}

Reply decode(const Request& req, const uint8_t* p, size_t size, bool complete) {
    Reply reply(kIncomplete);
    reply.bytes = size;
    if (!size) return reply;
    if (complete && size == 3 && p[0] == 0x7F && p[1] == req.service())
        return negative(p[2], size, kRefused);
    if (p[0] != req.service() + 0x40) return reply;
    if (req.service() == kClear) {
        if (complete && size == 1) reply.state = kOk;
    } else if (req.service() == kIdentify) {
        if (complete && size >= 6 && p[1] == 0xF1 && p[2] == 0x50) {
            snprintf(reply.variant, sizeof reply.variant, "%02X%02X%02X", p[3], p[4], p[5]);
            reply.state = kOk;
        }
    } else if (size >= 3 && p[1] == 0x02) {
        for (size_t i = 3; i + 4 <= size; i += 4) {
            const Fault fault = {(unsigned(p[i]) << 16) | be16(p + i + 1), p[i + 3]};
            if (reply.total++ < kListed) reply.faults.push_back(fault);
        }
        if (complete && (p[2] & req.bytes[2]) && (size - 3) % 4 == 0) reply.state = kOk;
    }
    return reply;
}

}
