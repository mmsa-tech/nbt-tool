// SPDX-License-Identifier: GPL-3.0-only
// loopback diagnostic transport for the head unit
#ifndef FAULTS_HSFZ_HPP
#define FAULTS_HSFZ_HPP

#include "apps/fault-codes/reader/timing.hpp"

namespace faults {

class Hsfz {
public:
    Hsfz() : socket_(-1) {}
    ~Hsfz() { disconnect(); }
    Reply ask(const Request& req, Millis deadline_ms, Millis started_ms = -1);

private:
    Hsfz(const Hsfz&);
    Hsfz& operator=(const Hsfz&);
    bool connectLocal(Millis deadline_ms);
    void disconnect();
    Reply receive(const Request& req, ReplyWindow& window);
    int socket_;
};

}

#endif
