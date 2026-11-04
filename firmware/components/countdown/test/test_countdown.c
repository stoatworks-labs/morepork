#include <stdio.h>
#include "countdown.h"

static int checks, fails;
#define CHECK(cond, ...) do {                            \
        checks++;                                        \
        if (!(cond)) { fails++;                          \
            printf("  FAIL: "); printf(__VA_ARGS__);     \
            printf("\n"); }                              \
    } while (0)

static cd_view_t at(const countdown_t *c, int64_t now)
{
    cd_view_t v;
    cd_view(c, now, &v);
    return v;
}

static void down(void)
{
    printf("count down: rounding at the edges\n");
    countdown_t c;
    cd_config_t cfg = cd_default_config(); /* 10:00, amber 3:00, red 1:00, past zero */
    cd_init(&c, &cfg);

    CHECK(at(&c, 0).display_s == 600 && at(&c, 0).state == CD_STOPPED, "stopped shows the full 10:00");
    cd_go(&c, 1000);
    CHECK(at(&c, 1000).display_s == 600, "10:00 at the start");
    CHECK(at(&c, 1001).display_s == 600, "still 10:00 1 ms in (rounded up)");
    CHECK(at(&c, 1999).display_s == 600, "still 10:00 999 ms in");
    CHECK(at(&c, 2000).display_s == 599, "9:59 one second in");

    int64_t end = 1000 + 600 * 1000;
    CHECK(at(&c, end - 1).display_s == 1, "0:01 for the last second");
    CHECK(at(&c, end).display_s == 0 && at(&c, end).over, "0:00 the moment time runs out");
    CHECK(at(&c, end + 999).display_s == 0, "0:00 for the first second over");
    CHECK(at(&c, end + 1000).display_s == -1, "then -0:01");
    CHECK(at(&c, end + 83 * 1000).display_s == -83, "-1:23 after 83 s over");

    printf("count down: colours change with the digits\n");
    CHECK(at(&c, end - 181 * 1000).colour == I2_GREEN, "3:01 is green");
    CHECK(at(&c, end - 180 * 1000).colour == I2_AMBER, "3:00 is amber");
    CHECK(at(&c, end - 180 * 1000 - 500).colour == I2_GREEN, "3:00.5 left still shows 3:01, green");
    CHECK(at(&c, end - 61 * 1000).colour == I2_AMBER, "1:01 is amber");
    CHECK(at(&c, end - 60 * 1000).colour == I2_RED, "1:00 is red");
    CHECK(at(&c, end + 5000).colour == I2_RED, "overtime is red");

    printf("count down: no past zero holds 0:00\n");
    cfg.past_zero = false;
    cd_configure(&c, &cfg);
    CHECK(at(&c, end + 60 * 1000).display_s == 0 && at(&c, end + 60 * 1000).colour == I2_RED,
          "holds 0:00 red");
}

static void controls(void)
{
    printf("pause, resume, reset\n");
    countdown_t c;
    cd_config_t cfg = cd_default_config();
    cd_init(&c, &cfg);
    cd_go(&c, 0);
    cd_pause(&c, 30 * 1000);
    CHECK(at(&c, 90 * 1000).display_s == 570, "paused at 9:30 stays 9:30");
    CHECK(at(&c, 90 * 1000).state == CD_PAUSED, "and says it's paused");
    cd_go(&c, 100 * 1000);
    CHECK(at(&c, 110 * 1000).display_s == 560, "resumes from where it paused");
    cd_go(&c, 115 * 1000);
    CHECK(at(&c, 120 * 1000).display_s == 550, "go while running changes nothing");
    cd_toggle(&c, 120 * 1000);
    CHECK(c.state == CD_PAUSED, "toggle pauses a running timer");
    cd_toggle(&c, 125 * 1000);
    CHECK(c.state == CD_RUNNING, "and resumes a paused one");
    cd_reset(&c);
    CHECK(at(&c, 200 * 1000).display_s == 600 && c.state == CD_STOPPED, "reset goes back to 10:00, stopped");
    cd_pause(&c, 210 * 1000);
    CHECK(c.state == CD_STOPPED, "pause does nothing to a stopped timer");

    printf("jog and update while running\n");
    cd_go(&c, 0);
    cd_jog(&c, 60 * 1000);
    CHECK(at(&c, 10 * 1000).display_s == 650, "+1:00 jog: 11:00 - 0:10 = 10:50");
    cd_jog(&c, -2 * 60 * 1000);
    CHECK(at(&c, 10 * 1000).display_s == 530, "-2:00 jog: 8:50");
    cd_set_duration(&c, 5 * 60 * 1000);
    CHECK(at(&c, 10 * 1000).display_s == 290, "update to 5:00 keeps the elapsed 0:10: 4:50");
    cd_jog(&c, -60 * 60 * 1000);
    CHECK(c.cfg.duration_ms == 0, "a jog can't take the duration below zero");
    CHECK(at(&c, 10 * 1000).display_s == -10, "and the timer is then 10 s over");

    printf("a clock that steps backwards doesn't run the timer backwards\n");
    cd_init(&c, &cfg);
    cd_go(&c, 5000);
    CHECK(at(&c, 4000).display_s == 600, "now before the start counts as no time elapsed");
}

static void up(void)
{
    printf("count up\n");
    countdown_t c;
    cd_config_t cfg = cd_default_config();
    cfg.direction = CD_UP;
    cfg.duration_ms = 5 * 60 * 1000;
    cfg.amber_ms = 60 * 1000;
    cfg.red_ms = 30 * 1000;
    cd_init(&c, &cfg);
    cd_go(&c, 0);
    CHECK(at(&c, 0).display_s == 0, "starts at 0:00");
    CHECK(at(&c, 999).display_s == 0, "0:00 for the first second (rounded down)");
    CHECK(at(&c, 1000).display_s == 1, "0:01 after one");
    CHECK(at(&c, 239 * 1000).colour == I2_GREEN, "3:59, 1:01 to go, green");
    CHECK(at(&c, 240 * 1000).colour == I2_AMBER, "4:00, 1:00 to go, amber");
    CHECK(at(&c, 270 * 1000).colour == I2_RED, "4:30, 0:30 to go, red");
    CHECK(at(&c, 300 * 1000).over && at(&c, 300 * 1000).display_s == 300, "5:00 is the target");
    CHECK(at(&c, 330 * 1000).display_s == 330, "past zero runs on past the target");
    cfg.past_zero = false;
    cd_configure(&c, &cfg);
    CHECK(at(&c, 330 * 1000).display_s == 300, "without it, holds the target");

    cfg.duration_ms = 0;
    cd_configure(&c, &cfg);
    CHECK(at(&c, 3600 * 1000).colour == I2_GREEN && !at(&c, 3600 * 1000).over,
          "an open count up never turns red");
}

int main(void)
{
    down();
    controls();
    up();
    printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
