/*
 * show — owns what each output shows, and puts it on the wire.
 *
 * One task, every SHOW_TICK_MS: for each XLR output, ask its source for a
 * view, lay identify and flash over it, encode it (i2frame: only documented
 * frames) and send it when the cadence says so. Output A's frame also goes out
 * on UDP 36700, unless A is itself mirroring UDP. It also switches each
 * output's 12 V, and won't while VIN is outside BOARD_VIN_MIN_MV ..
 * BOARD_VIN_MAX_MV.
 *
 * Every function here is safe to call from any task (the web UI, the input
 * callbacks).
 *
 * Sources today: the local timer (one, shared by both outputs, Irisdown
 * style), the time of day, and mirroring the XLR input or UDP 36700. The
 * roadmap's stagetimer.io and Ontime sources (docs/ROADMAP.md §2–3) will be
 * more entries in show_source_t, each producing a view_t; nothing below the
 * source changes for them.
 */
#ifndef SHOW_H
#define SHOW_H

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "countdown.h"
#include "i2frame.h"
#include "xlr.h"

#define SHOW_TICK_MS      10
#define SHOW_MIRROR_TIMEOUT_MS 3000 /* a mirrored source this quiet has gone */

typedef enum {
    SHOW_SRC_TIMER,
    SHOW_SRC_CLOCK,
    SHOW_SRC_XLR_IN,
    SHOW_SRC_UDP_IN,
    SHOW_SRC_OFF,
    SHOW_SRC_COUNT
} show_source_t;

typedef enum {
    SHOW_GO,
    SHOW_PAUSE,
    SHOW_TOGGLE,
    SHOW_RESET,
    SHOW_JOG,          /* arg: ms to add (negative takes away) */
    SHOW_SET_DURATION, /* arg: ms */
} show_timer_op_t;

const char *show_source_name(show_source_t s);
bool show_source_from_name(const char *name, show_source_t *out);

esp_err_t show_start(void);

void show_timer(show_timer_op_t op, int64_t arg_ms);
void show_timer_configure(const cd_config_t *cfg);

void show_set_source(int out, show_source_t src);
void show_set_power(int out, bool on);
void show_set_identify(bool on);
void show_flash(unsigned count);
void show_brightness_reset(int out, i2_reset_t which);
void show_set_utc_offset(int32_t seconds);

/* Input callbacks, for xlr_init() and cdether_start(). */
void show_on_xlr_frame(const uint8_t b[I2FRAME_LEN], uint32_t now_ms);
void show_on_udp_frame(const uint8_t b[I2FRAME_LEN], uint32_t src_ip, uint32_t now_ms);

typedef struct {
    show_source_t    source;
    bool             want_power;
    i2frame_t        frame;  /* last sent */
    xlr_out_status_t status;
} show_out_t;

typedef struct {
    cd_config_t timer_cfg;
    cd_view_t   timer;
    show_out_t  out[XLR_OUTPUTS];
    bool        identify;
    int32_t     vin_mv;
    bool        vin_ok;
    int32_t     utc_offset_s;
    uint32_t    xlr_in_age_ms;  /* UINT32_MAX: never heard */
    uint32_t    udp_in_age_ms;
    uint32_t    udp_in_src;     /* host byte order */
    uint32_t    bad_frames;     /* refused by i2frame_decode, both inputs */
} show_snapshot_t;

void show_snapshot(show_snapshot_t *s);

#endif /* SHOW_H */
