/*
 * i2frame — encoder, decoder and receive framer. See include/i2frame.h and
 * docs/PROTOCOL.md §3–5.
 */
#include <string.h>
#include "i2frame.h"

/* Nibble-swapped BCD: the LOW nibble is the left digit. 12 -> 0x21. */
static uint8_t pair(uint8_t left_digit, uint8_t right_digit)
{
    return (uint8_t)((right_digit << 4) | left_digit);
}

static uint8_t bcd_pair(uint8_t v)
{
    return pair((uint8_t)(v / 10), (uint8_t)(v % 10));
}

#define MINUS_NIBBLE 0xA
#define STATE_BLACK  0x00 /* Irisdown's BLACK; accepted, never sent */
#define STATE_OFF    0x04
#define RESET_LEAD   0xF8
#define RESET_MID    0xFF
#define RESET_25MM   0x40
#define RESET_75MM   0x41

static bool colour_ok(uint8_t c)
{
    return c == I2_GREEN || c == I2_RED || c == I2_AMBER;
}

i2frame_t i2frame_seconds(int32_t seconds, i2_colour_t colour)
{
    if (seconds < I2FRAME_MIN_S) seconds = I2FRAME_MIN_S;
    if (seconds > I2FRAME_MAX_S) seconds = I2FRAME_MAX_S;
    bool neg = seconds < 0;
    uint32_t mag = (uint32_t)(neg ? -seconds : seconds);
    uint8_t mm = (uint8_t)(mag / 60), ss = (uint8_t)(mag % 60);

    i2frame_t f;
    /* After the clamp a negative value is under ten minutes, so the tens of
     * minutes digit is free for the minus sign. */
    f.b[0] = neg ? pair(MINUS_NIBBLE, mm) : bcd_pair(mm);
    f.b[1] = bcd_pair(ss);
    f.b[2] = colour_ok((uint8_t)colour) ? (uint8_t)colour : I2_RED;
    return f;
}

i2frame_t i2frame_pairs(uint8_t left, uint8_t right, i2_colour_t colour)
{
    if (left > 99) left = 99;
    if (right > 99) right = 99;
    i2frame_t f;
    f.b[0] = bcd_pair(left);
    f.b[1] = bcd_pair(right);
    f.b[2] = colour_ok((uint8_t)colour) ? (uint8_t)colour : I2_RED;
    return f;
}

i2frame_t i2frame_off(void)
{
    i2frame_t f = { { 0x00, 0x00, STATE_OFF } };
    return f;
}

i2frame_t i2frame_brightness_reset(i2_reset_t which)
{
    i2frame_t f = { { RESET_LEAD, RESET_MID,
                      which == I2_RESET_75MM ? RESET_75MM : RESET_25MM } };
    return f;
}

bool i2frame_equal(const i2frame_t *a, const i2frame_t *b)
{
    return memcmp(a->b, b->b, I2FRAME_LEN) == 0;
}

int i2frame_decode(const uint8_t b[I2FRAME_LEN], i2frame_info_t *out)
{
    memset(out, 0, sizeof *out);

    if (b[0] == RESET_LEAD && b[1] == RESET_MID &&
        (b[2] == RESET_25MM || b[2] == RESET_75MM)) {
        out->kind  = I2_KIND_RESET;
        out->reset = b[2] == RESET_75MM ? I2_RESET_75MM : I2_RESET_25MM;
        return 0;
    }
    if (b[2] == STATE_OFF || b[2] == STATE_BLACK) {
        /* Irisdown keeps the live digits in a BLACK frame; they mean nothing
         * to a blank display, so they aren't checked. */
        out->kind = I2_KIND_OFF;
        return 0;
    }
    if (!colour_ok(b[2])) return -1;

    uint8_t d[4] = {
        (uint8_t)(b[0] & 0x0F), (uint8_t)(b[0] >> 4),
        (uint8_t)(b[1] & 0x0F), (uint8_t)(b[1] >> 4),
    };
    bool neg = d[0] == MINUS_NIBBLE;
    if (neg) d[0] = 0;
    for (int i = 0; i < 4; i++)
        if (d[i] > 9) return -1;

    out->kind     = I2_KIND_TIME;
    out->colour   = (i2_colour_t)b[2];
    out->negative = neg;
    memcpy(out->digits, d, sizeof d);
    int32_t s = (d[0] * 10 + d[1]) * 60 + d[2] * 10 + d[3];
    out->seconds = neg ? -s : s;
    return 0;
}

void i2frame_rx_init(i2frame_rx_t *rx)
{
    memset(rx, 0, sizeof *rx);
}

size_t i2frame_rx_feed(i2frame_rx_t *rx, const uint8_t *data, size_t len,
                       uint32_t now_ms, i2frame_t *out, size_t max_out)
{
    size_t got = 0;
    if (len == 0) return 0;

    /* Unsigned subtraction: right across the 49-day wrap of a ms counter. */
    if (!rx->seen || (uint32_t)(now_ms - rx->last_ms) >= I2FRAME_RX_GAP_MS) {
        rx->n = 0;
        rx->overrun = false;
    }
    rx->seen = true;
    rx->last_ms = now_ms;

    for (size_t i = 0; i < len; i++) {
        if (rx->overrun) continue;
        if (rx->n == I2FRAME_LEN) {
            rx->overrun = true;
            continue;
        }
        rx->buf[rx->n++] = data[i];
    }

    /* A frame is complete at the end of a chunk holding exactly three bytes
     * since the last gap. A chunk ends on an idle line (UART RX timeout) or
     * a whole datagram. A fourth byte in the same chunk means the burst is
     * not ours, and nothing is emitted for it; one in a later chunk before
     * the gap can't recall a frame already emitted, it only stops anything
     * more being taken from that burst. */
    if (!rx->overrun && rx->n == I2FRAME_LEN) {
        if (got < max_out) memcpy(out[got++].b, rx->buf, I2FRAME_LEN);
        rx->n = 0;
        rx->overrun = true; /* nothing more until the next gap */
    }
    return got;
}
