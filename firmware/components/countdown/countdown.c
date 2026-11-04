/*
 * countdown — see include/countdown.h.
 */
#include <string.h>
#include "countdown.h"

cd_config_t cd_default_config(void)
{
    cd_config_t cfg = {
        .direction   = CD_DOWN,
        .duration_ms = 10 * 60 * 1000,
        .amber_ms    = 3 * 60 * 1000,
        .red_ms      = 1 * 60 * 1000,
        .past_zero   = true,
    };
    return cfg;
}

void cd_init(countdown_t *c, const cd_config_t *cfg)
{
    memset(c, 0, sizeof *c);
    c->cfg = *cfg;
    if (c->cfg.duration_ms < 0) c->cfg.duration_ms = 0;
    c->state = CD_STOPPED;
}

int64_t cd_elapsed(const countdown_t *c, int64_t now_ms)
{
    if (c->state != CD_RUNNING) return c->banked_ms;
    int64_t run = now_ms - c->started_ms;
    return c->banked_ms + (run > 0 ? run : 0);
}

void cd_go(countdown_t *c, int64_t now_ms)
{
    if (c->state == CD_RUNNING) return;
    c->started_ms = now_ms;
    c->state = CD_RUNNING;
}

void cd_pause(countdown_t *c, int64_t now_ms)
{
    if (c->state != CD_RUNNING) return;
    c->banked_ms = cd_elapsed(c, now_ms);
    c->state = CD_PAUSED;
}

void cd_toggle(countdown_t *c, int64_t now_ms)
{
    if (c->state == CD_RUNNING) cd_pause(c, now_ms);
    else cd_go(c, now_ms);
}

void cd_reset(countdown_t *c)
{
    c->banked_ms = 0;
    c->started_ms = 0;
    c->state = CD_STOPPED;
}

void cd_set_duration(countdown_t *c, int64_t duration_ms)
{
    c->cfg.duration_ms = duration_ms > 0 ? duration_ms : 0;
}

void cd_jog(countdown_t *c, int64_t delta_ms)
{
    cd_set_duration(c, c->cfg.duration_ms + delta_ms);
}

void cd_configure(countdown_t *c, const cd_config_t *cfg)
{
    cd_config_t next = *cfg;
    if (next.duration_ms < 0) next.duration_ms = 0;
    c->cfg = next;
}

/* Integer division rounding towards +inf / -inf, for non-negative divisors. */
static int64_t div_ceil(int64_t a, int64_t b)  { return a >= 0 ? (a + b - 1) / b : -((-a) / b); }
static int64_t div_floor(int64_t a, int64_t b) { return a >= 0 ? a / b : -((-a + b - 1) / b); }

static i2_colour_t colour_for(int64_t left_s, const cd_config_t *cfg)
{
    if (left_s * 1000 > cfg->amber_ms) return I2_GREEN;
    if (left_s * 1000 > cfg->red_ms)   return I2_AMBER;
    return I2_RED;
}

void cd_view(const countdown_t *c, int64_t now_ms, cd_view_t *out)
{
    const cd_config_t *cfg = &c->cfg;
    int64_t elapsed = cd_elapsed(c, now_ms);
    int64_t remaining = cfg->duration_ms - elapsed;

    memset(out, 0, sizeof *out);
    out->state = c->state;
    out->elapsed_ms = elapsed;
    out->remaining_ms = remaining;

    if (cfg->direction == CD_DOWN) {
        int64_t shown = remaining > 0 ? div_ceil(remaining, 1000)
                                      : -div_floor(-remaining, 1000);
        out->over = remaining <= 0;
        if (out->over && !cfg->past_zero) shown = 0;
        out->display_s = (int32_t)shown;
        out->colour = out->over ? I2_RED : colour_for(shown, cfg);
        return;
    }

    int64_t shown = div_floor(elapsed, 1000);
    bool target = cfg->duration_ms > 0;
    out->over = target && remaining <= 0;
    if (out->over && !cfg->past_zero) shown = cfg->duration_ms / 1000;
    out->display_s = (int32_t)shown;
    if (!target)        out->colour = I2_GREEN;
    else if (out->over) out->colour = I2_RED;
    else                out->colour = colour_for(cfg->duration_ms / 1000 - shown, cfg);
}
