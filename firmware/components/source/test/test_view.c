#include <stdio.h>
#include "view.h"

static int checks, fails;
#define CHECK(cond, ...) do {                            \
        checks++;                                        \
        if (!(cond)) { fails++;                          \
            printf("  FAIL: "); printf(__VA_ARGS__);     \
            printf("\n"); }                              \
    } while (0)

static int frame_is(view_t v, uint8_t a, uint8_t b, uint8_t c)
{
    i2frame_t f = view_encode(&v);
    return f.b[0] == a && f.b[1] == b && f.b[2] == c;
}

static void clock(void)
{
    printf("time of day\n");
    /* 2026-10-25 14:07:33 UTC = 1793023653 */
    int64_t t = 1793023653;
    CHECK(frame_is(view_clock(t, 0, false), 0x41, 0x70, 0x01), "14:07 green is 41 70 01");
    CHECK(frame_is(view_clock(t, 3600, false), 0x51, 0x70, 0x01), "UTC+1 is 15:07");
    CHECK(frame_is(view_clock(t, 0, true), 0x20, 0x70, 0x01), "12-hour: 2:07");
    CHECK(frame_is(view_clock(t - 14 * 3600 - 7 * 60, 0, true), 0x21, 0x00, 0x01),
          "12-hour midnight is 12:00");
    CHECK(frame_is(view_clock(t, -15 * 3600, false), 0x32, 0x70, 0x01),
          "UTC-15 crosses back over midnight: 23:07");
}

static void frames(void)
{
    printf("mirrored frames\n");
    bool ok;
    uint8_t good[3] = { 0x21, 0x43, 0x03 }, bad[3] = { 0x21, 0x43, 0x07 },
            off[3] = { 0x21, 0x43, 0x00 }, rst[3] = { 0xF8, 0xFF, 0x40 };
    view_t v = view_from_frame(good, &ok);
    CHECK(ok && frame_is(v, 0x21, 0x43, 0x03), "a valid frame passes through unchanged");
    v = view_from_frame(bad, &ok);
    CHECK(!ok && frame_is(v, 0x00, 0x00, 0x04), "an undocumented state byte becomes off, and says so");
    v = view_from_frame(off, &ok);
    CHECK(ok && frame_is(v, 0x00, 0x00, 0x04), "Irisdown's BLACK (00) goes out as our off (04)");
    v = view_from_frame(rst, &ok);
    CHECK(ok && frame_is(v, 0xF8, 0xFF, 0x40), "a brightness reset passes through");

    view_t forged = view_off();
    forged.kind = VIEW_FRAME;
    forged.frame = (i2frame_t){ { 0x21, 0x43, 0x09 } };
    CHECK(frame_is(forged, 0x00, 0x00, 0x04), "view_encode re-checks a VIEW_FRAME made by hand");
}

static void ident(void)
{
    printf("identify: spelling out 192.168.1.42\n");
    uint32_t ip = (192u << 24) | (168u << 16) | (1u << 8) | 42u;
    uint32_t slot = IDENT_SHOW_MS + IDENT_GAP_MS;
    CHECK(frame_is(view_ident(ip, 0), 0x10, 0x29, 0x03), "192 shows as 01:92 amber");
    CHECK(frame_is(view_ident(ip, IDENT_SHOW_MS - 1), 0x10, 0x29, 0x03), "for the whole show time");
    CHECK(frame_is(view_ident(ip, IDENT_SHOW_MS), 0x00, 0x00, 0x04), "then a blank");
    CHECK(frame_is(view_ident(ip, slot), 0x10, 0x86, 0x03), "168 shows as 01:68");
    CHECK(frame_is(view_ident(ip, 2 * slot), 0x00, 0x10, 0x03), "1 shows as 00:01");
    CHECK(frame_is(view_ident(ip, 3 * slot), 0x00, 0x24, 0x03), "42 shows as 00:42");
    CHECK(frame_is(view_ident(ip, 4 * slot), 0x00, 0x00, 0x04), "a rest after the fourth");
    CHECK(frame_is(view_ident(ip, IDENT_CYCLE_MS), 0x10, 0x29, 0x03), "and round again");
    CHECK(frame_is(view_ident(0, 0), 0x00, 0x00, 0x02), "no address yet: 0:00 red");
}

static void flash(void)
{
    printf("flash\n");
    view_t base = view_off();
    base.kind = VIEW_TIMER;
    base.seconds = 90;
    base.colour = I2_RED;
    CHECK(frame_is(view_flash(&base, 0, 3), 0x10, 0x03, 0x02), "on for the first half");
    CHECK(frame_is(view_flash(&base, FLASH_HALF_MS, 3), 0x00, 0x00, 0x04), "off for the second");
    CHECK(frame_is(view_flash(&base, 5 * FLASH_HALF_MS, 3), 0x00, 0x00, 0x04), "the third flash's off half");
    CHECK(frame_is(view_flash(&base, 6 * FLASH_HALF_MS, 3), 0x10, 0x03, 0x02), "steady after three");
}

static void cadence(void)
{
    printf("cadence\n");
    cadence_t c;
    cadence_init(&c);
    i2frame_t a = i2frame_seconds(100, I2_GREEN), b = i2frame_seconds(99, I2_GREEN);
    CHECK(cadence_due(&c, &a, 0), "the first frame always goes");
    cadence_sent(&c, &a, 0);
    CHECK(!cadence_due(&c, &a, 500), "an unchanged frame waits for the refresh");
    CHECK(cadence_due(&c, &a, 1000), "and goes at 1 s");
    CHECK(!cadence_due(&c, &b, 50), "a change inside the 100 ms gap waits");
    CHECK(cadence_due(&c, &b, 100), "and goes as soon as the gap is up");
    cadence_sent(&c, &b, 0xFFFFFFC0u);
    CHECK(cadence_due(&c, &b, 0x00000400u), "the refresh is timed across the wrap");
}

int main(void)
{
    clock();
    frames();
    ident();
    flash();
    cadence();
    printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
