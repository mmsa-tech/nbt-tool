// SPDX-License-Identifier: GPL-3.0-only
// route, routine envelope and bounded MOST fragment collection
#ifndef FAULTS_MOST_WIRE_HPP
#define FAULTS_MOST_WIRE_HPP

#include "apps/fault-codes/reader/protocol.hpp"
#include "platform/most-dsi/most/msg.hpp"

namespace faults {
namespace most = nbt::most;

enum { kBlock = 6, kInst = 0xF0, kFunction = 0x050, kKey = (kBlock << 8) | kInst };
enum { kReplyOp = 0xC };

bool registryTarget(const uint8_t* p, size_t size, unsigned& target);
bool matches(const most::View& m, unsigned target, unsigned device);
most::Msg tunnelRequest(const Request& req, unsigned target);
Reply decodeTunnel(const Request& req, const uint8_t* p, size_t size, bool complete);

class Fragments {
public:
    Fragments() : active_(false), tag_(0) {}
    void reset();
    bool add(const most::View& m, most::MsgClass kind);
    bool active() const { return active_; }
    Reply decode(const Request& req, bool complete) const;

private:
    bool active_;
    uint32_t tag_;
    std::vector<uint8_t> bytes_;
};

}

#endif
