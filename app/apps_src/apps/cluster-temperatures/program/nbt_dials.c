/* SPDX-License-Identifier: GPL-3.0-only */
/* nbt_dials (MMSA TECH): oil and coolant temperature in the instrument cluster.
 * The iDrive page starts it and gives it the values through a file in memory; it ends when the page switches it off or
 * stops writing (iDrive restarted: the next page starts it again). It only draws: no control unit is asked or written. */
#include "dials.h"
#include "values.h"
#include "../ram_files.h"
#include "platform/most-link/most-link.h"
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

enum { page_silent_ms = 15000, value_old_ms = 5000, phone_route_s = 15, step_ms = 250 };
static volatile sig_atomic_t stop;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static struct dials dials;
static unsigned cluster;

static void on_signal(int s) { (void)s; stop = 1; }

static unsigned long long now_ms(void)
{
    struct timespec t = {0, 0};
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (unsigned long long)t.tv_sec * 1000 + (unsigned long)t.tv_nsec / 1000000;
}

static void say(const char *text)
{
    const unsigned long long t = now_ms();
    printf("%u.%03u %s\n", (unsigned)(t / 1000), (unsigned)(t % 1000), text);
    fflush(stdout);
}

static int read_text(const char *path, char *text, int size)
{
    const int fd = open(path, O_RDONLY);
    const int n = fd < 0 ? -1 : (int)read(fd, text, size - 1);
    if (fd >= 0) close(fd);
    text[n > 0 ? n : 0] = 0;
    return n > 0;
}

/* only one at a time: a second start (iDrive restarted) waits for the first to notice and end */
static int alone(void)
{
    struct flock whole;
    int fd = open(RAM3_CLUSTER_LOCK, O_RDWR | O_CREAT, 0644), i;
    if (fd < 0) return 1;
    memset(&whole, 0, sizeof whole);
    whole.l_type = F_WRLCK;
    whole.l_whence = SEEK_SET;
    for (i = 0; i < 20; i++) {
        if (fcntl(fd, F_SETLK, &whole) == 0) return 1;
        usleep(100000);
    }
    return 0;
}

/* what a step wants to send, sent after the lock is free: the MOST thread must never wait for them */
enum { OUTBOX = 32 };
static struct { unsigned short fkt; unsigned char fblock, op, len, data[128]; } outbox[OUTBOX];
static unsigned waiting;

static int put_out(unsigned fblock, unsigned fkt, unsigned op, const unsigned char *data, unsigned len, void *user)
{
    (void)user;
    if (waiting == OUTBOX || len > sizeof outbox[0].data) return -1;
    outbox[waiting].fblock = (unsigned char)fblock;
    outbox[waiting].fkt = (unsigned short)fkt;
    outbox[waiting].op = (unsigned char)op;
    outbox[waiting].len = (unsigned char)len;
    memcpy(outbox[waiting++].data, data, len);
    return 0;
}

static void send_all(unsigned to)
{
    unsigned i;
    for (i = 0; i < waiting; i++) {
        most_link_send(to, outbox[i].fblock, 0, outbox[i].fkt, outbox[i].op, outbox[i].data, outbox[i].len);
        usleep(8000);                   /* the control channel is shared */
    }
    waiting = 0;
}

static enum dials_state step(const struct dials_input *in)
{
    enum dials_state state;
    unsigned to;
    pthread_mutex_lock(&lock);
    dials_step(&dials, now_ms(), in);
    state = dials.state;
    to = cluster;
    pthread_mutex_unlock(&lock);
    send_all(to);
    return state;
}

static void on_most(const struct most_msg *m, void *user)
{
    (void)user;
    if (m->fblock != 0x82 || m->inst != 0) return;
    pthread_mutex_lock(&lock);
    /* the cluster is 0101 in most cars and 0102 in some: the one that answers */
    if (m->op == 0xD && m->fkt == 0x201 && m->src != cluster) cluster = m->src;
    if (m->src == cluster) dials_receive(&dials, now_ms(), m->fkt, m->op, m->data, m->len);
    pthread_mutex_unlock(&lock);
}

static int phone_route(void)
{
    struct stat s;
    char text[512];
    const time_t now = time(0);
    if (stat(RAM3_PHONE_ROUTE, &s) != 0) return 0;
    if (now - s.st_mtime > phone_route_s && now >= s.st_mtime) return 0;
    return read_text(RAM3_PHONE_ROUTE, text, sizeof text) && strstr(text, "status=1") != 0;
}

static void write_state(enum dials_state state)
{
    char text[32];
    const int n = snprintf(text, sizeof text, "%d %llu\n", (int)state, now_ms());
    const int fd = open(RAM3_CLUSTER_STATE ".tmp", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return;
    if (write(fd, text, n) == n) rename(RAM3_CLUSTER_STATE ".tmp", RAM3_CLUSTER_STATE);
    close(fd);
}

static unsigned find_cluster(void)
{
    const unsigned listed = most_link_lookup(0x8200);
    return listed ? listed : 0x0101;
}

int main(void)
{
    static const char *const names[] = {"off", "looking for the cluster's field", "the cluster has no such field",
                                        "shown", "a route has the field"};
    enum dials_state told = DIALS_OFF;
    unsigned tick;
    signal(SIGTERM, on_signal);
    signal(SIGINT, on_signal);
    signal(SIGHUP, SIG_IGN);
    if (!alone()) { say("another one runs"); return 0; }
    say("nbt_dials 1.0");
    if (most_link_open("MMSA_DIALS", 0, 0, on_most, 0, 10000) != 0) { say("no MOST link"); return 3; }
    pthread_mutex_lock(&lock);
    cluster = find_cluster();
    dials_init(&dials, put_out, 0);
    pthread_mutex_unlock(&lock);
    for (tick = 0; !stop && most_link_up(); tick++) {
        const unsigned long long now = now_ms();
        struct values v;
        struct dials_input in = {0, 0, NO_VALUE, NO_VALUE};
        char text[160];
        enum dials_state state;
        const int read = read_text(RAM3_CLUSTER_VALUES, text, sizeof text) && values_parse(text, &v);
        if (!read || now - v.beat > page_silent_ms) { say("the page is silent"); break; }
        if (now < v.test_until) {
            in.on = 1;
            in.oil = 102;
            in.coolant = 95;
            in.route = v.route || phone_route();
        } else if (v.on) {
            in.on = 1;
            in.route = v.route || phone_route();
            if (v.oil_at && now - v.oil_at <= value_old_ms) in.oil = v.oil;
            if (v.coolant_at && now - v.coolant_at <= value_old_ms) in.coolant = v.coolant;
        }
        state = step(&in);
        if (state != told) { told = state; say(names[state]); write_state(state); }
        else if (tick % 8 == 0) write_state(state);
        if (!in.on && !v.on) break;
        usleep(step_ms * 1000);
    }
    {
        const struct dials_input off = {0, 0, NO_VALUE, NO_VALUE};
        step(&off);
    }
    write_state(DIALS_OFF);
    usleep(200000);
    most_link_close();
    say("end");
    return 0;
}
