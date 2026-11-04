/*
 * cdether — the display protocol on UDP 36700, as Interspace's CDEther, the
 * CDTap's built-in sender, Irisdown and StageTimer2 all speak it
 * (docs/PROTOCOL.md §6): one 3-byte frame per broadcast datagram.
 *
 * Sends what an output shows, so CDEther receivers and CDVs on the LAN follow
 * this box. Listens as well, so an output can mirror a CDTap or a PC timer.
 * Datagrams from this box's own addresses are ignored: hearing our own
 * broadcast back must never become a source.
 */
#ifndef CDETHER_H
#define CDETHER_H

#include <stdint.h>
#include "esp_err.h"
#include "i2frame.h"

#define CDETHER_PORT 36700

/* A 3-byte datagram from someone else, not yet decoded. */
typedef void (*cdether_frame_cb_t)(const uint8_t b[I2FRAME_LEN], uint32_t src_ip,
                                   uint32_t now_ms);

esp_err_t cdether_start(cdether_frame_cb_t on_frame);

/* Broadcast one frame to 255.255.255.255:36700. */
esp_err_t cdether_send(const i2frame_t *f);

#endif /* CDETHER_H */
