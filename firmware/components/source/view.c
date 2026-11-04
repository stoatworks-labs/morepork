/*
 * view — see include/view.h.
 */
#include <string.h>
#include "view.h"

i2frame_t view_encode(const view_t *v)
{
    switch (v->kind) {
    case VIEW_TIMER: return i2frame_seconds(v->seconds, v->colour);
    case VIEW_CLOCK: return i2frame_pairs(v->hh, v->mm, v->colour);
    case VIEW_FRAME: {
        /* Re-check: a VIEW_FRAME should only ever come from view_from_frame(),
         * but this is the last stop before the wire. */
        i2frame_info_t info;
        if (i2frame_decode(v->frame.b, &info) == 0) return v->frame;
        return i2frame_off();
    }
    case VIEW_OFF:
    default:
        return i2frame_off();
    }
}

view_t view_off(void)
{
    view_t v;
    memset(&v, 0, sizeof v);
    v.kind = VIEW_OFF;
    return v;
}

view_t view_from_countdown(const cd_view_t *cv)
{
    view_t v = view_off();
    v.kind = VIEW_TIMER;
    v.seconds = cv->display_s;
    v.colour = cv->colour;
    return v;
}

view_t view_clock(int64_t unix_s, int32_t utc_offset_s, bool twelve_hour)
{
    int64_t local = unix_s + utc_offset_s;
    int64_t day_s = local % 86400;
    if (day_s < 0) day_s += 86400;

    view_t v = view_off();
    v.kind = VIEW_CLOCK;
    v.hh = (uint8_t)(day_s / 3600);
    v.mm = (uint8_t)((day_s / 60) % 60);
    if (twelve_hour) {
        v.hh %= 12;
        if (v.hh == 0) v.hh = 12;
    }
    v.colour = I2_GREEN;
    return v;
}

view_t view_from_frame(const uint8_t b[I2FRAME_LEN], bool *ok)
{
    i2frame_info_t info;
    view_t v = view_off();
    *ok = i2frame_decode(b, &info) == 0;
    if (!*ok || info.kind == I2_KIND_OFF) return v;
    /* A brightness reset passes through as well: a CDTap's Tools button
     * should reach the displays behind this box too. */
    v.kind = VIEW_FRAME;
    memcpy(v.frame.b, b, I2FRAME_LEN);
    return v;
}

view_t view_ident(uint32_t ip, uint32_t ms_since_start)
{
    view_t v = view_off();
    if (ip == 0) {
        v.kind = VIEW_TIMER;
        v.seconds = 0;
        v.colour = I2_RED;
        return v;
    }
    uint32_t t = ms_since_start % IDENT_CYCLE_MS;
    uint32_t slot = t / (IDENT_SHOW_MS + IDENT_GAP_MS);
    uint32_t in_slot = t % (IDENT_SHOW_MS + IDENT_GAP_MS);
    if (slot >= 4 || in_slot >= IDENT_SHOW_MS) return v; /* gap or rest */

    uint8_t octet = (uint8_t)(ip >> (24 - 8 * slot));
    /* Right-hand three digits: 192 -> 01:92, which the display shows as 1:92
     * because it blanks a leading zero itself. */
    v.kind = VIEW_CLOCK;
    v.hh = (uint8_t)(octet / 100);
    v.mm = (uint8_t)(octet % 100);
    v.colour = I2_AMBER;
    return v;
}

view_t view_flash(const view_t *base, uint32_t ms_since_start, unsigned count)
{
    if (ms_since_start >= 2u * FLASH_HALF_MS * count) return *base;
    if ((ms_since_start / FLASH_HALF_MS) % 2u == 1u) return view_off();
    return *base;
}

void cadence_init(cadence_t *c)
{
    memset(c, 0, sizeof *c);
}

bool cadence_due(const cadence_t *c, const i2frame_t *f, uint32_t now_ms)
{
    if (!c->sent) return true;
    uint32_t since = now_ms - c->last_ms; /* unsigned: survives the wrap */
    if (since < I2FRAME_MIN_GAP_MS) return false;
    if (!i2frame_equal(&c->last, f)) return true;
    return since >= I2FRAME_REFRESH_MS;
}

void cadence_sent(cadence_t *c, const i2frame_t *f, uint32_t now_ms)
{
    c->last = *f;
    c->last_ms = now_ms;
    c->sent = true;
}
