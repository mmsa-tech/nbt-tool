// SPDX-License-Identifier: GPL-3.0-only
// validate the Boost diagnostic route and extract the DME reply
#include "apps/fault-codes/reader/most_wire.hpp"
#include <algorithm>

namespace faults {

bool registryTarget(const uint8_t* p, size_t size, unsigned& target) {
    if (!p || size < 4 || (size - 4) % 4 || most::rdLe32(p) != (size - 4) / 4) return false;
    unsigned address = 0;
    for (size_t i = 4; i < size; i += 4) {
        if (most::rdLe16(p + i + 2) != kKey) continue;
        const unsigned candidate = most::rdLe16(p + i);
        if (!candidate) continue;
        if (candidate == 0xFFFF || (address && candidate != address)) return false;
        address = candidate;
    }
    if (target && address != target) return false;
    target = address;
    return true;
}

bool matches(const most::View& m, unsigned target, unsigned device) {
    return target && device && m.src == target && m.dst == device && m.op == kReplyOp &&
           m.fblock == kBlock && m.inst == kInst && m.fkt == kFunction;
}

most::Msg tunnelRequest(const Request& req, unsigned target) {
    most::Msg msg = most::Msg();
    msg.dst = target;
    msg.inst = kInst;
    msg.fblock = kBlock;
    msg.fkt = kFunction;
    msg.varTag = 1;
    msg.hdrTag = 0xFFFF;
    const uint8_t prefix[] = {kHead, kInst, 0x31, 1, 0x0F, 0x0B, kEngine, 0, uint8_t(req.size)};
    msg.data.assign(prefix, prefix + sizeof prefix);
    msg.data.insert(msg.data.end(), req.bytes, req.bytes + req.size);
    return msg;
}

static bool anotherService(const Request& req, const uint8_t* p, size_t size) {
    if (!size || (p[0] == 0x7F && size != 3)) return false;
    const int service = p[0] == 0x7F ? p[1] : p[0] - 0x40;
    return service != req.service() && (service == kIdentify || service == kRead || service == kClear);
}

Reply decodeTunnel(const Request& req, const uint8_t* p, size_t size, bool complete) {
    Reply reply(kIncomplete);
    reply.bytes = size;
    if (size < 2 || p[0] != kInst || p[1] != kHead) return reply;
    if (complete && size == 5 && p[2] == 0x7F && p[3] == 0x31)
        return negative(p[4], size, kRoutineRefused);
    if (size < 9 || p[2] != 0x71 || p[3] != 1 || be16(p + 4) != 0x0F0B || p[6] != kEngine)
        return reply;
    const size_t declared = be16(p + 7);
    const bool full = complete && size - 9 == declared;
    if (full && anotherService(req, p + 9, declared)) reply.state = kUnrelated;
    else reply = decode(req, p + 9, std::min(size - 9, declared), full);
    reply.bytes = size;
    return reply;
}

void Fragments::reset() {
    active_ = false;
    bytes_.clear();
}

bool Fragments::add(const most::View& m, most::MsgClass kind) {
    if (kind == most::kSegFirst) {
        if (active_) return false;
        active_ = true;
        tag_ = m.hdrTag;
    } else if (!active_ || tag_ != m.hdrTag) {
        return false;
    }
    const size_t used = std::min(m.len, kReplyBytes - bytes_.size());
    if (used) bytes_.insert(bytes_.end(), m.data, m.data + used);
    return used == m.len;
}

Reply Fragments::decode(const Request& req, bool complete) const {
    return decodeTunnel(req, bytes_.empty() ? NULL : &bytes_[0], bytes_.size(), complete);
}

}
