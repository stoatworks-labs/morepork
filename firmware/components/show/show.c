/*
 * show — see show.h.
 *
 * Settings (sources, thresholds, the UTC offset, which outputs are on) live
 * in RAM only for now: a reboot comes back to the defaults below. Saving them
 * to NVS is the next job here.
 *
 * NOT RUN ON HARDWARE.
 */
#include <string.h>
#include <time.h>
#include "esp_log.h"
#include "esp_timer.h"
#include "driver/gpio.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "board.h"
#include "cdether.h"
#include "net.h"
#include "view.h"
#include "show.h"

static const char *TAG = "show";

#define STATUS_EVERY_MS  250
#define BUTTON_HOLD_MS   50
#define CLOCK_VALID_FROM 1735689600 /* 2025-01-01: before this, SNTP hasn't answered */

static const char *const SOURCE_NAMES[SHOW_SRC_COUNT] = {
    "timer", "clock", "xlr_in", "udp_in", "off",
};

typedef struct {
    view_t   view;
    uint32_t at_ms;
    bool     heard;
} mirror_t;

static SemaphoreHandle_t s_lock;
static countdown_t s_timer;
static show_out_t s_out[XLR_OUTPUTS];
static cadence_t s_cadence[XLR_OUTPUTS];
static cadence_t s_udp_cadence;
static bool s_reset_pending[XLR_OUTPUTS];
static i2_reset_t s_reset_which[XLR_OUTPUTS];
static mirror_t s_xlr_in, s_udp_in;
static uint32_t s_udp_src;
static uint32_t s_bad_frames;
static bool s_identify_ui, s_identify_btn;
static uint32_t s_identify_since;
static unsigned s_flash_count;
static uint32_t s_flash_since;
static int32_t s_utc_offset_s;
static int32_t s_vin_mv;
static bool s_vin_ok;

static int64_t now_ms64(void) { return esp_timer_get_time() / 1000; }
static uint32_t now_ms(void)  { return (uint32_t)now_ms64(); }

#define LOCK()   xSemaphoreTake(s_lock, portMAX_DELAY)
#define UNLOCK() xSemaphoreGive(s_lock)

const char *show_source_name(show_source_t s)
{
    return s < SHOW_SRC_COUNT ? SOURCE_NAMES[s] : "?";
}

bool show_source_from_name(const char *name, show_source_t *out)
{
    for (int i = 0; i < SHOW_SRC_COUNT; i++)
        if (name && strcmp(name, SOURCE_NAMES[i]) == 0) {
            *out = (show_source_t)i;
            return true;
        }
    return false;
}

/* ------------------------------------------------------------ commands */

void show_timer(show_timer_op_t op, int64_t arg_ms)
{
    LOCK();
    int64_t now = now_ms64();
    switch (op) {
    case SHOW_GO:           cd_go(&s_timer, now); break;
    case SHOW_PAUSE:        cd_pause(&s_timer, now); break;
    case SHOW_TOGGLE:       cd_toggle(&s_timer, now); break;
    case SHOW_RESET:        cd_reset(&s_timer); break;
    case SHOW_JOG:          cd_jog(&s_timer, arg_ms); break;
    case SHOW_SET_DURATION: cd_set_duration(&s_timer, arg_ms); break;
    }
    UNLOCK();
}

void show_timer_configure(const cd_config_t *cfg)
{
    LOCK();
    cd_configure(&s_timer, cfg);
    UNLOCK();
}

void show_set_source(int out, show_source_t src)
{
    if (out < 0 || out >= XLR_OUTPUTS || src >= SHOW_SRC_COUNT) return;
    LOCK();
    s_out[out].source = src;
    UNLOCK();
}

void show_set_power(int out, bool on)
{
    if (out < 0 || out >= XLR_OUTPUTS) return;
    LOCK();
    s_out[out].want_power = on;
    UNLOCK();
}

void show_set_identify(bool on)
{
    LOCK();
    if (on && !s_identify_ui && !s_identify_btn) s_identify_since = now_ms();
    s_identify_ui = on;
    UNLOCK();
}

void show_flash(unsigned count)
{
    LOCK();
    s_flash_count = count;
    s_flash_since = now_ms();
    UNLOCK();
}

void show_brightness_reset(int out, i2_reset_t which)
{
    if (out < 0 || out >= XLR_OUTPUTS) return;
    LOCK();
    s_reset_pending[out] = true;
    s_reset_which[out] = which;
    UNLOCK();
}

void show_set_utc_offset(int32_t seconds)
{
    LOCK();
    s_utc_offset_s = seconds;
    UNLOCK();
}

/* -------------------------------------------------------------- inputs */

static void mirror_in(mirror_t *m, const uint8_t b[I2FRAME_LEN], uint32_t at)
{
    bool ok;
    view_t v = view_from_frame(b, &ok);
    LOCK();
    if (ok) {
        m->view = v;
        m->at_ms = at;
        m->heard = true;
    } else {
        s_bad_frames++;
    }
    UNLOCK();
}

void show_on_xlr_frame(const uint8_t b[I2FRAME_LEN], uint32_t now)
{
    mirror_in(&s_xlr_in, b, now);
}

void show_on_udp_frame(const uint8_t b[I2FRAME_LEN], uint32_t src_ip, uint32_t now)
{
    mirror_in(&s_udp_in, b, now);
    LOCK();
    s_udp_src = src_ip;
    UNLOCK();
}

/* ---------------------------------------------------------------- tick */

static view_t mirror_view(const mirror_t *m, uint32_t now)
{
    if (!m->heard || (uint32_t)(now - m->at_ms) > SHOW_MIRROR_TIMEOUT_MS) return view_off();
    return m->view;
}

static view_t source_view(show_source_t src, uint32_t now)
{
    switch (src) {
    case SHOW_SRC_TIMER: {
        cd_view_t cv;
        cd_view(&s_timer, now_ms64(), &cv);
        return view_from_countdown(&cv);
    }
    case SHOW_SRC_CLOCK: {
        time_t t = time(NULL);
        if (t < CLOCK_VALID_FROM) return view_off();
        return view_clock((int64_t)t, s_utc_offset_s, false);
    }
    case SHOW_SRC_XLR_IN: return mirror_view(&s_xlr_in, now);
    case SHOW_SRC_UDP_IN: return mirror_view(&s_udp_in, now);
    case SHOW_SRC_OFF:
    default:             return view_off();
    }
}

static void power_and_status(void)
{
    s_vin_mv = xlr_vin_mv();
    s_vin_ok = s_vin_mv >= BOARD_VIN_MIN_MV && s_vin_mv <= BOARD_VIN_MAX_MV;
    for (int i = 0; i < XLR_OUTPUTS; i++) {
        xlr_status(i, &s_out[i].status);
        bool on = s_out[i].want_power && s_vin_ok;
        if (on != s_out[i].status.powered) xlr_set_power(i, on);
    }
}

static void tick(uint32_t now)
{
    bool identify = s_identify_ui || s_identify_btn;
    uint32_t ip = identify ? net_primary_ip() : 0;

    for (int i = 0; i < XLR_OUTPUTS; i++) {
        i2frame_t f;
        if (s_reset_pending[i]) {
            /* Sent once, on its own, outside the cadence: it isn't a time. */
            f = i2frame_brightness_reset(s_reset_which[i]);
            s_reset_pending[i] = false;
            ESP_LOGI(TAG, "output %c: brightness reset %02x %02x %02x", 'A' + i, f.b[0], f.b[1], f.b[2]);
            xlr_send(i, &f);
            cadence_sent(&s_cadence[i], &f, now);
            continue;
        }
        view_t v = source_view(s_out[i].source, now);
        if (s_flash_count) v = view_flash(&v, now - s_flash_since, s_flash_count);
        if (identify) v = view_ident(ip, now - s_identify_since);
        f = view_encode(&v);
        if (cadence_due(&s_cadence[i], &f, now)) {
            xlr_send(i, &f);
            cadence_sent(&s_cadence[i], &f, now);
            s_out[i].frame = f;
        }
    }

    /* The network gets output A, unless A is repeating the network. */
    if (s_out[0].source != SHOW_SRC_UDP_IN &&
        cadence_due(&s_udp_cadence, &s_out[0].frame, now)) {
        cdether_send(&s_out[0].frame);
        cadence_sent(&s_udp_cadence, &s_out[0].frame, now);
    }
}

static void show_task(void *arg)
{
    (void)arg;
    uint32_t last_status = 0, held_ms = 0;
    TickType_t wake = xTaskGetTickCount();
    for (;;) {
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(SHOW_TICK_MS));
        uint32_t now = now_ms();

        bool pressed = gpio_get_level(BOARD_PIN_BTN_IDENTIFY) == 0;
        held_ms = pressed ? held_ms + SHOW_TICK_MS : 0;

        LOCK();
        bool btn = held_ms >= BUTTON_HOLD_MS;
        if (btn && !s_identify_btn && !s_identify_ui) s_identify_since = now;
        s_identify_btn = btn;
        if ((uint32_t)(now - last_status) >= STATUS_EVERY_MS) {
            power_and_status();
            last_status = now;
        }
        tick(now);
        UNLOCK();
    }
}

esp_err_t show_start(void)
{
    s_lock = xSemaphoreCreateMutex();
    if (!s_lock) return ESP_ERR_NO_MEM;

    cd_config_t cfg = cd_default_config();
    cd_init(&s_timer, &cfg);
    for (int i = 0; i < XLR_OUTPUTS; i++) {
        s_out[i].source = SHOW_SRC_TIMER;
        s_out[i].want_power = true;
        s_out[i].frame = i2frame_off();
        cadence_init(&s_cadence[i]);
    }
    cadence_init(&s_udp_cadence);

    gpio_config_t btn = { .pin_bit_mask = 1ULL << BOARD_PIN_BTN_IDENTIFY, .mode = GPIO_MODE_INPUT,
                          .pull_up_en = GPIO_PULLUP_ENABLE };
    gpio_config(&btn);

    if (xTaskCreate(show_task, "show", 4096, NULL, 12, NULL) != pdPASS) return ESP_ERR_NO_MEM;
    return ESP_OK;
}

void show_snapshot(show_snapshot_t *s)
{
    memset(s, 0, sizeof *s);
    LOCK();
    uint32_t now = now_ms();
    s->timer_cfg = s_timer.cfg;
    cd_view(&s_timer, now_ms64(), &s->timer);
    memcpy(s->out, s_out, sizeof s->out);
    s->identify = s_identify_ui || s_identify_btn;
    s->vin_mv = s_vin_mv;
    s->vin_ok = s_vin_ok;
    s->utc_offset_s = s_utc_offset_s;
    s->xlr_in_age_ms = s_xlr_in.heard ? now - s_xlr_in.at_ms : UINT32_MAX;
    s->udp_in_age_ms = s_udp_in.heard ? now - s_udp_in.at_ms : UINT32_MAX;
    s->udp_in_src = s_udp_src;
    s->bad_frames = s_bad_frames;
    UNLOCK();
}
