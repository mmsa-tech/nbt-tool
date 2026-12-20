// SPDX-License-Identifier: GPL-3.0-only
// fixed requests and decoded diagnostic replies
#ifndef FAULTS_PROTOCOL_HPP
#define FAULTS_PROTOCOL_HPP

#include <stddef.h>
#include <stdint.h>
#include <vector>

namespace faults {

enum { kEngine = 0x12, kHead = 0x63, kListed = 64, kReplyBytes = 4096 };
enum State { kOk, kNoReply, kRefused, kIncomplete, kBusy, kPending, kRoutineRefused,
             kLink, kLate, kUnknown, kUnrelated };
enum Service { kIdentify = 0x22, kRead = 0x19, kClear = 0x14 };

struct Request {
    uint8_t bytes[4];
    size_t size;
    explicit Request(Service service);
    uint8_t service() const { return bytes[0]; }
};

struct Fault { unsigned code, status; };

struct Reply {
    State state;
    unsigned nrc, total;
    size_t bytes;
    char variant[7];
    std::vector<Fault> faults;
    explicit Reply(State state = kNoReply) : state(state), nrc(0), total(0), bytes(0), variant() {}
};

inline unsigned be16(const uint8_t* p) { return (unsigned(p[0]) << 8) | p[1]; }
Reply decode(const Request& req, const uint8_t* p, size_t size, bool complete);
Reply clearReply(Reply reply);
Reply negative(unsigned nrc, size_t size, State refusal);

}

#endif
