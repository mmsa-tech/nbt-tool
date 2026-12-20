// SPDX-License-Identifier: GPL-3.0-only
// MOST worker and callback state for one diagnostic operation
#ifndef FAULTS_MOST_TRANSPORT_HPP
#define FAULTS_MOST_TRANSPORT_HPP

#include "apps/fault-codes/reader/most_wire.hpp"
#include "apps/fault-codes/reader/timing.hpp"
#include "platform/most-dsi/most/client.hpp"

namespace faults {

class Tunnel {
public:
    Tunnel();
    bool open(Millis deadline_ms);
    Reply ask(const Request& req, Millis deadline_ms, Millis started_ms = -1);

private:
    static void* worker(void* self);
    static void registry(uint32_t id, const uint8_t* p, uint32_t size, void* self);
    static void link(most::LinkState state, void* self);
    static void receive(const most::View& m, most::MsgClass kind, void* self);
    bool send();
    void accept(const Reply& reply, Millis at_ms);

    most::Client client_;
    pthread_mutex_t lock_;
    pthread_cond_t wake_;
    unsigned target_, device_;
    bool broken_, ready_, dispatch_, attempted_, sent_, finished_, active_;
    Millis started_ms_;
    Request request_;
    ReplyWindow window_;
    Reply reply_;
    Fragments fragments_;
};

struct Guard {
    pthread_mutex_t& lock;
    explicit Guard(pthread_mutex_t& m) : lock(m) { pthread_mutex_lock(&lock); }
    ~Guard() { pthread_mutex_unlock(&lock); }
};

}

#endif
