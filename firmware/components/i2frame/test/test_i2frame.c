#include <stdio.h>
#include <string.h>
#include "i2frame.h"

static int checks, fails;
#define CHECK(cond, ...) do {                            \
        checks++;                                        \
        if (!(cond)) { fails++;                          \
            printf("  FAIL: "); printf(__VA_ARGS__);     \
            printf("\n"); }                              \
    } while (0)

static int bytes_are(i2frame_t f, uint8_t a, uint8_t b, uint8_t c)
{
    return f.b[0] == a && f.b[1] == b && f.b[2] == c;
}

#define FRAME(f) (f).b[0], (f).b[1], (f).b[2]

static void encoder(void)
{
    printf("encoder: the worked frames in PROTOCOL.md\n");
    i2frame_t f;

    f = i2frame_pairs(12, 34, I2_GREEN);
    CHECK(bytes_are(f, 0x21, 0x43, 0x01), "12:34 green is 21 43 01, got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(10 * 60 + 32, I2_AMBER);
    CHECK(bytes_are(f, 0x01, 0x23, 0x03), "10:32 amber is 01 23 03 (manual), got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(5999, I2_GREEN);
    CHECK(bytes_are(f, 0x99, 0x95, 0x01), "99:59 green is 99 95 01 (rig), got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(89 * 60 + 59, I2_GREEN);
    CHECK(bytes_are(f, 0x98, 0x95, 0x01), "89:59 green is 98 95 01 (rig), got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(59, I2_RED);
    CHECK(bytes_are(f, 0x00, 0x95, 0x02), "0:59 red is 00 95 02, got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(-5, I2_RED);
    CHECK(bytes_are(f, 0x0A, 0x50, 0x02), "-0:05 red is 0A 50 02 (Irisdown), got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(-83, I2_RED);
    CHECK(bytes_are(f, 0x1A, 0x32, 0x02), "-1:23 red is 1A 32 02, got %02x %02x %02x", FRAME(f));
    f = i2frame_seconds(-599, I2_RED);
    CHECK(bytes_are(f, 0x9A, 0x95, 0x02), "-9:59 red is 9A 95 02, got %02x %02x %02x", FRAME(f));
    f = i2frame_off();
    CHECK(bytes_are(f, 0x00, 0x00, 0x04), "off is 00 00 04, got %02x %02x %02x", FRAME(f));
    f = i2frame_brightness_reset(I2_RESET_75MM);
    CHECK(bytes_are(f, 0xF8, 0xFF, 0x41), "75 mm reset is F8 FF 41");
    f = i2frame_brightness_reset(I2_RESET_25MM);
    CHECK(bytes_are(f, 0xF8, 0xFF, 0x40), "25 mm reset is F8 FF 40");

    printf("encoder: clamps, never wraps\n");
    f = i2frame_seconds(6000, I2_GREEN);
    CHECK(bytes_are(f, 0x99, 0x95, 0x01), "100:00 clamps to 99:59");
    f = i2frame_seconds(-600, I2_RED);
    CHECK(bytes_are(f, 0x9A, 0x95, 0x02), "-10:00 clamps to -9:59");
    f = i2frame_seconds(-2147483647 - 1, I2_RED);
    CHECK(bytes_are(f, 0x9A, 0x95, 0x02), "INT32_MIN clamps to -9:59 without overflow");
    f = i2frame_pairs(150, 200, I2_GREEN);
    CHECK(bytes_are(f, 0x99, 0x99, 0x01), "pairs clamp to 99:99");

    printf("encoder: no undocumented state byte can be built\n");
    f = i2frame_seconds(60, (i2_colour_t)0x05);
    CHECK(f.b[2] == I2_RED, "colour 0x05 becomes red, got %02x", f.b[2]);
    f = i2frame_pairs(1, 2, (i2_colour_t)0x00);
    CHECK(f.b[2] == I2_RED, "colour 0x00 becomes red, got %02x", f.b[2]);
    int bad = 0;
    for (int s = I2FRAME_MIN_S; s <= I2FRAME_MAX_S; s++)
        for (int c = 1; c <= 3; c++) {
            i2frame_t g = i2frame_seconds(s, (i2_colour_t)c);
            i2frame_info_t info;
            if (i2frame_decode(g.b, &info) != 0 || info.seconds != s ||
                info.colour != (i2_colour_t)c)
                bad++;
        }
    CHECK(bad == 0, "every encodable value decodes back to itself (%d bad)", bad);
}

static void decoder(void)
{
    printf("decoder\n");
    i2frame_info_t info;
    uint8_t ok[3] = { 0x21, 0x43, 0x03 };
    CHECK(i2frame_decode(ok, &info) == 0 && info.kind == I2_KIND_TIME &&
          info.seconds == 12 * 60 + 34 && info.colour == I2_AMBER &&
          info.digits[0] == 1 && info.digits[3] == 4, "21 43 03 is 12:34 amber");

    uint8_t neg[3] = { 0x1A, 0x32, 0x02 };
    CHECK(i2frame_decode(neg, &info) == 0 && info.negative && info.seconds == -83,
          "1A 32 02 is -1:23");

    uint8_t off4[3] = { 0x21, 0x43, 0x04 }, off0[3] = { 0x21, 0x43, 0x00 };
    CHECK(i2frame_decode(off4, &info) == 0 && info.kind == I2_KIND_OFF, "state 04 is off");
    CHECK(i2frame_decode(off0, &info) == 0 && info.kind == I2_KIND_OFF,
          "state 00 (Irisdown BLACK) is off");

    uint8_t rst[3] = { 0xF8, 0xFF, 0x41 };
    CHECK(i2frame_decode(rst, &info) == 0 && info.kind == I2_KIND_RESET &&
          info.reset == I2_RESET_75MM, "F8 FF 41 is the 75 mm reset");

    for (int s = 0x05; s <= 0xFF; s++) {
        uint8_t b[3] = { 0x21, 0x43, (uint8_t)s };
        CHECK(i2frame_decode(b, &info) == -1, "state %02x is refused", s);
    }

    /* The manual's own test frame shows "48:63": the display takes it, we don't. */
    uint8_t m63[3] = { 0x84, 0x36, 0x01 };
    CHECK(i2frame_decode(m63, &info) == 0 && info.seconds == 48 * 60 + 63,
          "84 36 01 decodes as the manual's 48:63 (digits are valid; seconds > 59 is the sender's business)");
    uint8_t hexdig[3] = { 0x21, 0x4B, 0x01 };
    CHECK(i2frame_decode(hexdig, &info) == -1, "a digit nibble of B is refused");
    uint8_t minus_right[3] = { 0xA1, 0x43, 0x01 };
    CHECK(i2frame_decode(minus_right, &info) == -1, "a minus anywhere but the leftmost digit is refused");
    uint8_t fake_reset[3] = { 0xF8, 0xFF, 0x42 };
    CHECK(i2frame_decode(fake_reset, &info) == -1, "F8 FF 42 is not a reset Interspace documents");
}

static void framer(void)
{
    printf("receive framer\n");
    i2frame_rx_t rx;
    i2frame_t out[4];
    uint8_t a[3] = { 0x21, 0x43, 0x01 }, b[3] = { 0x99, 0x95, 0x03 };

    i2frame_rx_init(&rx);
    CHECK(i2frame_rx_feed(&rx, a, 3, 1000, out, 4) == 1 && i2frame_equal(&out[0], &(i2frame_t){ { 0x21, 0x43, 0x01 } }),
          "one chunk of three bytes is one frame");
    CHECK(i2frame_rx_feed(&rx, b, 3, 2000, out, 4) == 1 && out[0].b[0] == 0x99,
          "the next frame after a gap is taken");

    i2frame_rx_init(&rx);
    CHECK(i2frame_rx_feed(&rx, a, 2, 1000, out, 4) == 0, "two bytes are not a frame yet");
    CHECK(i2frame_rx_feed(&rx, a + 2, 1, 1002, out, 4) == 1 && out[0].b[2] == 0x01,
          "a frame split across chunks inside the gap is joined");

    i2frame_rx_init(&rx);
    CHECK(i2frame_rx_feed(&rx, a, 2, 1000, out, 4) == 0, "a partial frame...");
    CHECK(i2frame_rx_feed(&rx, b, 3, 1100, out, 4) == 1 && out[0].b[0] == 0x99,
          "...is dropped when a gap comes first");

    uint8_t six[6] = { 0x21, 0x43, 0x01, 0x99, 0x95, 0x03 };
    i2frame_rx_init(&rx);
    CHECK(i2frame_rx_feed(&rx, six, 6, 1000, out, 4) == 0, "six bytes with no gap are not ours");
    CHECK(i2frame_rx_feed(&rx, a, 1, 1003, out, 4) == 0, "and stay dropped until the line goes quiet");
    CHECK(i2frame_rx_feed(&rx, a, 3, 1010, out, 4) == 1, "then framing starts again");

    i2frame_rx_init(&rx);
    i2frame_rx_feed(&rx, a, 3, 0xFFFFFFF0u, out, 4);
    CHECK(i2frame_rx_feed(&rx, b, 3, 0x00000010u, out, 4) == 1,
          "the gap is measured right across the 49-day wrap");
}

int main(void)
{
    encoder();
    decoder();
    framer();
    printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
