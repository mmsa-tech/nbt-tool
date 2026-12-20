/* SPDX-License-Identifier: GPL-3.0-only */
/* MMSA TECH's MOST client over DSYSMOSTServer (libsys_dsi_base.so.2), the one of nbt_xdrive and hud_cam 0.3 */
#ifndef PLATFORM_MOST_LINK_MOST_LINK_H
#define PLATFORM_MOST_LINK_MOST_LINK_H

#ifdef __cplusplus
extern "C" {
#endif

/* one received message; data is valid only during the callback */
struct most_msg {
    unsigned tx, var_tag, var_val, dst, src, fblock, inst, fkt, op, len;
    const unsigned char *data;
};

typedef void (*most_rx_fn)(const struct most_msg *m, void *user);

/* connect as client name, register the function block keys (block << 8 | instance) for our messages;
   0 when connected within timeout_ms, -1 otherwise */
int most_link_open(const char *name, const unsigned short *keys, int key_count, most_rx_fn rx, void *user,
                   int timeout_ms);
int most_link_up(void);
unsigned most_link_device(void);
/* the device the MOST registry lists for a key, 0 while unknown */
unsigned most_link_lookup(unsigned key);
/* bumped whenever a registry notification changes a key's device */
unsigned most_link_registry_changes(void);
int most_link_send(unsigned dst, unsigned fblock, unsigned inst, unsigned fkt, unsigned op,
                   const unsigned char *data, unsigned len);
void most_link_close(void);

/* the diagnosis tunnel 06.F0 function 050, routine 31 01 0F 0B */
enum { MOST_TUNNEL_BLOCK = 0x06, MOST_TUNNEL_INST = 0xF0, MOST_TUNNEL_FKT = 0x050, MOST_TUNNEL_KEY = 0x06F0 };
/* one UDS request to a control unit through the tunnel; the answer's length (answer[0] 0x7F refused),
   -1 no answer, -2 the tunnel refused the routine */
int most_uds(unsigned ecu, const unsigned char *req, unsigned req_len, unsigned char *answer, unsigned cap,
             int timeout_ms);

#ifdef __cplusplus
}
#endif
#endif
