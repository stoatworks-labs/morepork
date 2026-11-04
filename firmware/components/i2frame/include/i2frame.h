/*
 * i2frame — the 3-byte frame Interspace / Hive numeric displays take.
 *
 * The wire format is docs/PROTOCOL.md §3–4. Pure C99 with no ESP-IDF in it, so
 * test/run_tests.sh checks it on the host.
 *
 * The encoder can only build the frames PROTOCOL.md lists. Someone else's rig
 * sent a display one undocumented colour byte and it stayed dimmed until a
 * brightness reset, so there is deliberately no "raw bytes" constructor here:
 * whatever a source asks for, only a known frame reaches a display.
 */
#ifndef I2FRAME_H
#define I2FRAME_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define I2FRAME_LEN 3

/* What four digits and a minus sign can show: -9:59 .. 99:59. Irisdown clamps
 * to the same range before encoding. */
#define I2FRAME_MIN_S (-599)
#define I2FRAME_MAX_S 5999

/* Sending cadence (PROTOCOL.md §5): on every change, at least once a second,
 * never more than ten a second. */
#define I2FRAME_REFRESH_MS 1000
#define I2FRAME_MIN_GAP_MS 100

/* Receive side: this much idle line ends a frame. Three bytes at 9600 8N1 take
 * 3.1 ms back to back, and a sender leaves far more than this between frames. */
#define I2FRAME_RX_GAP_MS 5

typedef enum {
    I2_GREEN = 0x01,
    I2_RED   = 0x02,
    I2_AMBER = 0x03,
} i2_colour_t;

typedef enum {
    I2_RESET_25MM, /* Standard display, CDD1i */
    I2_RESET_75MM, /* Big display, CDD3i */
} i2_reset_t;

typedef struct {
    uint8_t b[I2FRAME_LEN];
} i2frame_t;

/* A timer value in whole seconds, as mm:ss. Clamped to [I2FRAME_MIN_S,
 * I2FRAME_MAX_S]; a negative value carries the display's minus sign in the
 * leftmost digit. Here and in i2frame_pairs() a colour outside i2_colour_t
 * becomes red rather than reaching the wire. */
i2frame_t i2frame_seconds(int32_t seconds, i2_colour_t colour);

/* Two digit pairs exactly as the display shows them, left:right. Clock mode
 * uses this for hh:mm. Each pair is clamped to 0..99. */
i2frame_t i2frame_pairs(uint8_t left, uint8_t right, i2_colour_t colour);

/* Blank the display (state byte 0x04, the value proven on a display). */
i2frame_t i2frame_off(void);

/* Interspace's brightness / yellow-balance reset for older displays. */
i2frame_t i2frame_brightness_reset(i2_reset_t which);

bool i2frame_equal(const i2frame_t *a, const i2frame_t *b);

/* ---------------------------------------------------------------- decoding */

typedef enum {
    I2_KIND_TIME,  /* digits and a colour */
    I2_KIND_OFF,   /* 0x04, or Irisdown's 0x00 */
    I2_KIND_RESET, /* a brightness reset */
} i2_kind_t;

typedef struct {
    i2_kind_t   kind;
    i2_colour_t colour;    /* I2_KIND_TIME */
    bool        negative;  /* minus sign in the leftmost digit */
    uint8_t     digits[4]; /* left to right; digits[0] is 0 when negative */
    int32_t     seconds;   /* the digits read as signed mm:ss */
    i2_reset_t  reset;     /* I2_KIND_RESET */
} i2frame_info_t;

/* 0 for a frame PROTOCOL.md allows, -1 for anything else. A frame from the
 * network or the XLR input is decoded before it is passed on, so a bad one
 * from upstream is dropped here rather than forwarded to a display. */
int i2frame_decode(const uint8_t b[I2FRAME_LEN], i2frame_info_t *out);

/* ------------------------------------------------------- receive framing
 *
 * No sync byte, no checksum: a frame is three bytes between idle gaps. Bytes
 * arrive in chunks (one UART RX-timeout event, one datagram) stamped with a
 * millisecond clock. A chunk that starts after a gap of I2FRAME_RX_GAP_MS
 * starts a new frame. More than three bytes before the next gap is not a
 * frame at all, and is dropped until the line goes quiet again. */
typedef struct {
    uint8_t  buf[I2FRAME_LEN];
    size_t   n;
    bool     overrun;
    bool     seen;
    uint32_t last_ms;
} i2frame_rx_t;

void i2frame_rx_init(i2frame_rx_t *rx);

/* Feed one chunk. Returns the number of complete frames written to out (at
 * most max_out). Frames are framed only: decode them before using them. */
size_t i2frame_rx_feed(i2frame_rx_t *rx, const uint8_t *data, size_t len,
                       uint32_t now_ms, i2frame_t *out, size_t max_out);

#endif /* I2FRAME_H */
