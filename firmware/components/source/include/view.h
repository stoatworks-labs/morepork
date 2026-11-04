/*
 * view — what an output should show, whichever source decided it, and when
 * to put it on the wire.
 *
 * Every source (the local timer, the time of day, a mirrored CDTap, and later
 * stagetimer.io and Ontime, docs/ROADMAP.md) hands the output a view_t. The
 * output turns it into a frame with view_encode(), so i2frame's guarantee
 * (only documented frames reach a display) holds for all of them.
 *
 * Pure C99, host-tested by test/run_tests.sh.
 */
#ifndef VIEW_H
#define VIEW_H

#include <stdbool.h>
#include <stdint.h>
#include "i2frame.h"
#include "countdown.h"

typedef enum {
    VIEW_OFF,   /* blank */
    VIEW_TIMER, /* signed seconds as mm:ss */
    VIEW_CLOCK, /* hh:mm */
    VIEW_FRAME, /* a frame already decoded and passed as valid (mirroring) */
} view_kind_t;

typedef struct {
    view_kind_t kind;
    int32_t     seconds;  /* VIEW_TIMER */
    uint8_t     hh, mm;   /* VIEW_CLOCK */
    i2_colour_t colour;   /* VIEW_TIMER, VIEW_CLOCK */
    i2frame_t   frame;    /* VIEW_FRAME */
} view_t;

i2frame_t view_encode(const view_t *v);

view_t view_off(void);
view_t view_from_countdown(const cd_view_t *cv);

/* Time of day from Unix seconds plus the local UTC offset. Green, as the
 * CDTap shows it. twelve_hour shows 1..12. */
view_t view_clock(int64_t unix_s, int32_t utc_offset_s, bool twelve_hour);

/* A frame from the XLR input or UDP 36700. Anything i2frame_decode() refuses
 * comes back as VIEW_OFF with ok = false, so a bad frame upstream blanks
 * nothing that wasn't already blank and is never forwarded. */
view_t view_from_frame(const uint8_t b[I2FRAME_LEN], bool *ok);

/* ---------------------------------------------------------------- identify
 *
 * Hold the identify button and the displays spell out the box's IPv4 address
 * (docs/ROADMAP.md §1): each octet in the right-hand three digits, amber, for
 * IDENT_SHOW_MS, a blank of IDENT_GAP_MS between octets and IDENT_REST_MS
 * after the fourth, then round again. ip is host byte order, a.b.c.d with a
 * in the top byte. 0.0.0.0 (no address yet) shows 0:00 red. */
#define IDENT_SHOW_MS 2000u
#define IDENT_GAP_MS  400u
#define IDENT_REST_MS 1600u
#define IDENT_CYCLE_MS (4u * (IDENT_SHOW_MS + IDENT_GAP_MS) + IDENT_REST_MS)

view_t view_ident(uint32_t ip, uint32_t ms_since_start);

/* ------------------------------------------------------------------ flash
 *
 * Flash alternates the view with blank, FLASH_HALF_MS each, count times. How
 * a CDTap flashes is still to be captured (docs/BENCH-PLAN.md §4); this is the
 * placeholder until it is. */
#define FLASH_HALF_MS 500u

view_t view_flash(const view_t *base, uint32_t ms_since_start, unsigned count);

/* --------------------------------------------------------------- cadence
 *
 * docs/PROTOCOL.md §5: send on every change, refresh at least every
 * I2FRAME_REFRESH_MS, never closer than I2FRAME_MIN_GAP_MS. One per output. */
typedef struct {
    i2frame_t last;
    uint32_t  last_ms;
    bool      sent;
} cadence_t;

void cadence_init(cadence_t *c);

/* True if f should go out now. The caller sends it and then calls
 * cadence_sent(). A change that arrives inside the minimum gap is not lost:
 * it is still "changed" on the next call after the gap. */
bool cadence_due(const cadence_t *c, const i2frame_t *f, uint32_t now_ms);
void cadence_sent(cadence_t *c, const i2frame_t *f, uint32_t now_ms);

#endif /* VIEW_H */
