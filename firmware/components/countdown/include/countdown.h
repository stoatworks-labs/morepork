/*
 * countdown — the timer engine: count down or up, pause, jog, amber and red
 * thresholds, overtime.
 *
 * Pure C99 and clock-free: every call takes "now" in milliseconds from a
 * monotonic clock the caller owns (esp_timer on the board, a plain counter in
 * the host tests). Nothing here knows about displays beyond the colour enum.
 *
 * This is the local source in stage 0 and the core of the hosted timer in
 * stage 3 (docs/ROADMAP.md), so it carries the Irisdown-style operations from
 * the start: go, pause, toggle, reset, jog, change the duration while running.
 */
#ifndef COUNTDOWN_H
#define COUNTDOWN_H

#include <stdbool.h>
#include <stdint.h>
#include "i2frame.h"

typedef enum { CD_STOPPED, CD_RUNNING, CD_PAUSED } cd_state_t;
typedef enum { CD_DOWN, CD_UP } cd_direction_t;

typedef struct {
    cd_direction_t direction;
    int64_t duration_ms; /* the target; 0 with CD_UP is an open count up */
    int64_t amber_ms;    /* amber once this much or less is left */
    int64_t red_ms;      /* red once this much or less is left */
    bool    past_zero;   /* down: run on into overtime; up: run past the target */
} cd_config_t;

typedef struct {
    cd_config_t cfg;
    cd_state_t  state;
    int64_t     banked_ms;  /* elapsed time from runs that have ended */
    int64_t     started_ms; /* now when the current run began */
} countdown_t;

typedef struct {
    cd_state_t  state;
    int64_t     elapsed_ms;
    int64_t     remaining_ms; /* to the target; negative past it */
    int32_t     display_s;    /* what the digits show, signed */
    i2_colour_t colour;
    bool        over;         /* the target has been reached */
} cd_view_t;

/* A 10-minute countdown, amber at 3:00 and red at 1:00 (Irisdown's defaults),
 * counting on past zero. */
cd_config_t cd_default_config(void);

void cd_init(countdown_t *c, const cd_config_t *cfg);
void cd_go(countdown_t *c, int64_t now_ms);
void cd_pause(countdown_t *c, int64_t now_ms);
void cd_toggle(countdown_t *c, int64_t now_ms);

/* Stop and go back to the start. The configuration is kept. */
void cd_reset(countdown_t *c);

/* Change the target. Keeps the elapsed time, so a running countdown carries
 * on from the new duration (Interspace's "Update"). Negative becomes 0. */
void cd_set_duration(countdown_t *c, int64_t duration_ms);

/* Add (or with a negative delta, take away) time from the target. */
void cd_jog(countdown_t *c, int64_t delta_ms);

/* Replace the thresholds, direction and past-zero setting. Keeps the elapsed
 * time and the run state. */
void cd_configure(countdown_t *c, const cd_config_t *cfg);

int64_t cd_elapsed(const countdown_t *c, int64_t now_ms);

/* What the timer shows at now_ms.
 *
 * Counting down, the digits show the remaining time rounded UP while there is
 * time left, so 0:01 is on the display for the last second and 0:00 appears
 * at the moment time runs out. Past zero they show the overrun rounded down:
 * 0:00 for the first second, then -0:01. Counting up, they show elapsed time
 * rounded down. Colour is judged on the displayed digits, so the digits and
 * the colour always change together: with red at 1:00, 1:01 is amber and 1:00
 * is red. Past the target is always red. */
void cd_view(const countdown_t *c, int64_t now_ms, cd_view_t *out);

#endif /* COUNTDOWN_H */
