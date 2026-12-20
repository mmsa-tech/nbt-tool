// SPDX-License-Identifier: GPL-3.0-only
// ask the instrument cluster once for the trip distance, write it for the page and exit
#include "apps/trip-and-fuel/distance_record.hpp"
#include "apps/trip-and-fuel/ram_files.h"
#include "platform/most-link/most-link.h"
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

namespace {
enum { asks = 3, reply_ms = 2000, link_ms = 5000, limit_s = 15 };

pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
int answer = -1;

uint64_t now() {
    timespec time = {0, 0};
    clock_gettime(CLOCK_MONOTONIC, &time);
    return uint64_t(time.tv_sec) * 1000 + unsigned(time.tv_nsec) / 1000000;
}

void receive(const most_msg* m, void*) {
    if (m->src != trip::cluster || m->fblock != trip::block || m->inst != trip::instance ||
        m->fkt != trip::travel_data || m->op != trip::status) return;
    const int km = trip::distance(m->data, m->len);
    pthread_mutex_lock(&lock);
    if (km >= 0) answer = km;
    pthread_mutex_unlock(&lock);
}

int answered() {
    pthread_mutex_lock(&lock);
    const int km = answer;
    pthread_mutex_unlock(&lock);
    return km;
}

bool ask() {
    return most_link_send(trip::cluster, trip::block, trip::instance, trip::travel_data, trip::get, NULL, 0) == 0;
}

bool publish(int km) {
    char line[40];
    const int size = trip::format(line, sizeof line, now(), km);
    if (size <= 0 || size >= int(sizeof line)) return false;
    const int fd = open(RAM3_TRIP_DISTANCE ".new", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return false;
    const bool written = write(fd, line, size) == size;
    return close(fd) == 0 && written && rename(RAM3_TRIP_DISTANCE ".new", RAM3_TRIP_DISTANCE) == 0;
}

const char* run() {
    const unsigned short key = trip::block << 8 | trip::instance;
    if (most_link_open("MMSA_TRIP", &key, 1, &receive, NULL, link_ms) != 0) return "no MOST link";
    for (unsigned i = 0; i < asks; ++i) {
        if (!ask()) return "request not sent";
        for (unsigned waited = 0; waited < reply_ms && answered() < 0; waited += 20) usleep(20000);
        if (answered() >= 0) return publish(answered()) ? NULL : "distance not written";
    }
    return "no answer from the cluster";
}
}

int main() {
    // the default action of the alarm ends the process, also when a DSI call blocks
    alarm(limit_s);
    signal(SIGPIPE, SIG_IGN);
    const int sink = open("/dev/null", O_WRONLY);
    if (sink < 0 || dup2(sink, STDOUT_FILENO) < 0) return 1;
    const char* error = run();
    if (error) fprintf(stderr, "nbt_trip %s\n", error);
    else fputs("nbt_trip distance received\n", stderr);
    // DSI retains callbacks until process exit
    _exit(error != NULL);
}
