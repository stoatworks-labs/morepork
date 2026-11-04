/*
 * xlr — the two display outputs and the controller input.
 *
 * Each output is a UART (9600 8N1) through the TRS3232E onto pin 2, and an
 * eFuse switching 12 V onto pin 3 (hardware/rev-a/SCHEMATIC-PLAN.md §3–4). The
 * input is UART1's RX from a CDTap or CDTouch, framed by i2frame_rx.
 *
 * Outputs come up unpowered: the eFuse enables are pulled down in hardware
 * and nothing here turns them on. Whoever owns the show (components/show)
 * decides, after checking VIN.
 */
#ifndef XLR_H
#define XLR_H

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "i2frame.h"

#define XLR_OUTPUTS 2

/* Called from the input task for every complete frame on the XLR input,
 * framed but NOT decoded: the receiver decides what is valid. */
typedef void (*xlr_frame_cb_t)(const uint8_t b[I2FRAME_LEN], uint32_t now_ms);

typedef struct {
    bool    powered;    /* enable is on */
    bool    fault;      /* eFuse FLT is low */
    int32_t current_ma; /* from IMON at typical gain (board.h); -1 if unreadable */
    int32_t imon_mv;    /* the raw reading, for the bench */
} xlr_out_status_t;

esp_err_t xlr_init(xlr_frame_cb_t on_input);

/* Send one frame on an output. Three bytes in one write: no gap inside it. */
esp_err_t xlr_send(int out, const i2frame_t *f);

/* Switch an output's 12 V. The level is held across a software reset
 * (gpio_hold), so a panic reboot doesn't blank the displays. */
void xlr_set_power(int out, bool on);

void xlr_status(int out, xlr_out_status_t *s);

/* +VDC, the outputs' rail (DC in or USB-C PD), in mV, from VIN_SENSE. */
int32_t xlr_vin_mv(void);

#endif /* XLR_H */
