/* SPDX-License-Identifier: GPL-3.0-only */
/* what stands in the cluster's street field, and when: oil and coolant, or nothing while a route is shown there.
   No clock, file or bus in here, so that a PC test can play the cluster. */
#ifndef CLUSTER_TEMPERATURES_DIALS_H
#define CLUSTER_TEMPERATURES_DIALS_H

enum { NO_VALUE = -1000 };
enum dials_state { DIALS_OFF, DIALS_SEARCH, DIALS_NO_FIELD, DIALS_SHOWN, DIALS_ROUTE };

struct dials_input {
    int on;                    /* the switch in iDrive, or the test picture's time */
    int route;                 /* the car's or the phone's route guidance runs */
    int oil, coolant;          /* degrees C, NO_VALUE when not known now */
};

typedef int (*dials_send_fn)(unsigned fblock, unsigned fkt, unsigned op, const unsigned char *data, unsigned len,
                             void *user);

enum { DIALS_PENDING = 96 };
struct dials {
    dials_send_fn send;
    void *user;
    enum dials_state state;
    unsigned frame, street;                /* the cluster's numbers of the frame and the field, 0 unknown */
    int visible;
    int taken;                             /* somebody else wrote into the field after us */
    char line[56];                         /* as written */
    unsigned long long asked, refreshed, drawn, answered, foreign_first, foreign_until, unanswered;
    unsigned rounds, refused, foreign;
    struct { unsigned short fkt; unsigned char first, second; unsigned long long at; } pending[DIALS_PENDING];
    unsigned next;
};

void dials_init(struct dials *d, dials_send_fn send, void *user);
/* one message from the cluster's function block 82 */
void dials_receive(struct dials *d, unsigned long long now, unsigned fkt, unsigned op, const unsigned char *data,
                   unsigned len);
void dials_step(struct dials *d, unsigned long long now, const struct dials_input *in);
#endif
