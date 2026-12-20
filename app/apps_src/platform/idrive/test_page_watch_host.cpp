// SPDX-License-Identifier: GPL-3.0-only
// what the watch says about a late, stuck, refused and healthy refresh; its clock is set by the test
#include "platform/idrive/page_watch.hpp"
#include <assert.h>
#include <string.h>
#include <string>
#include <unistd.h>

static volatile uint64_t clock_ms = 100000;
static uint64_t now() { return clock_ms; }
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static std::string said;
static void say(const char* text) {
    page_runtime::Hold hold(lock);
    said += text;
    said += '\n';
}

static bool told(const char* text) {
    for (int tries = 0; tries < 40; ++tries) {
        {
            page_runtime::Hold hold(lock);
            if (said.find(text) != std::string::npos) return true;
        }
        usleep(50000);
    }
    return false;
}

static void clear() { page_runtime::Hold hold(lock); said.clear(); }

static char text[300];

static void standing(page_runtime::PageWatch& watch) {
    watch.enter();
    watch.armed(0);
    clock_ms += 1200;
    assert(told("STUCK without a refresh for 1200 ms: no timer, no data yet"));
    watch.fired(now());
    clock_ms += 4000;
    assert(told("iDrive does not take it"));
    watch.posted();
    watch.heard();
    clock_ms += 10000;
    assert(told("STUCK without a refresh for 15200 ms: iDrive does not run it, last data 10000 ms ago"));
}

static void calls(page_runtime::PageWatch& watch) {
    // waiting for the page's lock, then a call that takes long and one that is refused
    watch.waiting(now());
    clock_ms += 1000;
    assert(told("STUCK in page lock 0 for 1000 ms"));
    watch.started(now());
    watch.call("image", 203);
    clock_ms += 1500;
    assert(told("STUCK in image 203 for 1500 ms"));
    watch.updated(true);
    watch.call("image", 204);
    watch.updated(false);
    assert(told("image 203 returned after 1500 ms\nimage 204 refused after 0 ms\n"));
    watch.finished();
    clock_ms += 3000;
    watch.started(now());
    assert(told("page loop stood still for 4500 ms"));
    watch.finished();
    assert(watch.summary(text, sizeof text) && strstr(text, "TROUBLE in") == text);
    assert(strstr(text, "2 images, 1 refused"));
}

static void healthy(page_runtime::PageWatch& watch) {
    // a healthy page says so every 30 seconds only
    clear();
    for (int i = 0; i < 199; ++i) {
        watch.armed(150);
        clock_ms += 150;
        watch.started(now());
        watch.finished();
        assert(!watch.summary(text, sizeof text));
    }
    clock_ms += 150;
    assert(watch.summary(text, sizeof text) && strstr(text, "on time for 30 s: 199 refreshes") == text);

    // a proof that ends while the page is hidden leaves nothing behind for the next visit
    watch.leave();
    watch.call("startup proof", 0);
    watch.returned();
    clock_ms += 60000;
    watch.enter();
    usleep(700000);
    assert(said.empty());
}

int main() {
    page_runtime::PageWatch watch(say, now);
    standing(watch);
    calls(watch);
    healthy(watch);
    watch.close();
    puts("Page watch passed");
    return 0;
}
