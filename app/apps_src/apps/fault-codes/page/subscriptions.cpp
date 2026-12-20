// SPDX-License-Identifier: GPL-3.0-only
// subscriptions and current-value requests for the clear interlocks
#include "apps/fault-codes/page/page.hpp"
#include "apps/fault-codes/page/cds_samples.hpp"
#include "apps/fault-codes/page/runtime_paths.hpp"

namespace faults {
static const char* const properties[] = {"engine.RPMSpeed", "driving.speedActual"};

void Page::subscribe() {
    pthread_mutex_lock(&cds_lock_);
    pthread_mutex_lock(&lock_);
    const bool add = !closing_ && !subscribed_ && elapsed(registration_delay_ms);
    pthread_mutex_unlock(&lock_);
    if (add) {
        for (unsigned i = 0; i < 2; ++i) {
            bmw::BasicString<char> property(properties[i]);
            bmw::CdsDelegate handler = {&cds_routes_[i], receive};
            cdsAddPropertyChangedEventHandler(property, 200, handler);
        }
        pthread_mutex_lock(&lock_);
        subscribed_ = true;
        pthread_mutex_unlock(&lock_);
        log("CDS subscribed");
    }
    pthread_mutex_unlock(&cds_lock_);
}

void Page::requestSamples() {
    pthread_mutex_lock(&cds_lock_);
    for (unsigned i = 0; subscribed_ && i < 2; ++i) {
        pthread_mutex_lock(&lock_);
        // one outstanding request per value: a CDS that never answers is asked again only after 3 s
        const uint64_t now = page_runtime::now_ms();
        const Sample& current = permission_.samples[i];
        const uint64_t sample = current.value >= 0 ? current.stamp : 0;
        const bool request = !closing_ && focused_ && !fresh(now, sample, 1500) &&
                             (sample >= asked_[i] || !fresh(now, asked_[i], 3000));
        if (request) asked_[i] = now;
        pthread_mutex_unlock(&lock_);
        if (request) {
            bmw::BasicString<char> property(properties[i]);
            bmw::CdsDelegate handler = {&cds_routes_[i], receive};
            cdsGetPropertyAsync(property, handler);
        }
    }
    pthread_mutex_unlock(&cds_lock_);
}

bool Page::receive(void* object, const bmw::BasicString<unsigned short>& value) {
    const uint64_t stamp = page_runtime::now_ms();
    const Route& route = *static_cast<Route*>(object);
    Page& page = *route.page;
    const unsigned short* source = value.data();
    char text[160];
    unsigned used = 0;
    while (source && used < sizeof text - 1 && source[used] && source[used] < 128) {
        text[used] = char(source[used]);
        ++used;
    }
    text[used] = 0;
    const Sample sample = decodeSample(source && !source[used] ? text : 0, route.id, stamp);
    pthread_mutex_lock(&page.lock_);
    if (!page.closing_) page.permission_.sample(route.id, sample);
    // engine running, car moving or a reading lost: a clear still waiting is not sent
    if (sample.value != 0) page.reader_.revoke(stamp);
    pthread_mutex_unlock(&page.lock_);
    return true;
}

void Page::close() {
    pthread_mutex_lock(&cds_lock_);
    pthread_mutex_lock(&lock_);
    closing_ = true;
    permission_.leave();
    reader_.revoke(page_runtime::now_ms());
    focused_ = 0;
    ++visit_;
    pthread_mutex_unlock(&lock_);
    pthread_mutex_unlock(&cds_lock_);
    registration_clock_.close();
    proof_clock_.close();
    wakeup_.close();
    notice_.close();
    // cds handlers stay registered until dispatch stops
    stop();
}
}
