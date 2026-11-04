/*
 * xlr — UARTs, eFuse control and readings for the XLR ports. See xlr.h.
 *
 * NOT RUN ON HARDWARE. There is no board yet.
 */
#include <string.h>
#include "esp_log.h"
#include "esp_timer.h"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "board.h"
#include "xlr.h"

static const char *TAG = "xlr";

#define UART_OUT_A  UART_NUM_1 /* also the input's RX */
#define UART_OUT_B  UART_NUM_2
#define UART_BAUD   9600
#define RX_BUF      256
#define TX_BUF      0          /* blocking writes: 3 bytes take 3.1 ms */
#define RX_TIMEOUT_SYMBOLS 3   /* one UART_DATA event per frame */

static const uart_port_t s_uart[XLR_OUTPUTS] = { UART_OUT_A, UART_OUT_B };
static const gpio_num_t s_en[XLR_OUTPUTS]  = { BOARD_PIN_OUT_A_EN, BOARD_PIN_OUT_B_EN };
static const gpio_num_t s_flt[XLR_OUTPUTS] = { BOARD_PIN_OUT_A_FLT, BOARD_PIN_OUT_B_FLT };
static const adc_channel_t s_imon[XLR_OUTPUTS] = { ADC_CHANNEL_1, ADC_CHANNEL_3 }; /* GPIO2, GPIO4 */
#define VIN_CHANNEL ADC_CHANNEL_0                                                   /* GPIO1 */

static bool s_powered[XLR_OUTPUTS];
static QueueHandle_t s_rx_queue;
static xlr_frame_cb_t s_on_input;
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali;

static uint32_t now_ms(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000);
}

static esp_err_t uart_setup(uart_port_t port, int tx, int rx, QueueHandle_t *queue)
{
    const uart_config_t cfg = {
        .baud_rate  = UART_BAUD,
        .data_bits  = UART_DATA_8_BITS,
        .parity     = UART_PARITY_DISABLE,
        .stop_bits  = UART_STOP_BITS_1,
        .flow_ctrl  = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(port, RX_BUF, TX_BUF, queue ? 8 : 0, queue, 0));
    ESP_ERROR_CHECK(uart_param_config(port, &cfg));
    ESP_ERROR_CHECK(uart_set_pin(port, tx, rx, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
    /* No inversion: the TRS3232E inverts, so an idle-high UART is an idle
     * negative (mark) line, which is standard RS-232. */
    return ESP_OK;
}

static void input_task(void *arg)
{
    (void)arg;
    i2frame_rx_t rx;
    i2frame_rx_init(&rx);
    uint8_t buf[64];
    i2frame_t frames[4];
    uart_event_t ev;

    for (;;) {
        if (xQueueReceive(s_rx_queue, &ev, portMAX_DELAY) != pdTRUE) continue;
        switch (ev.type) {
        case UART_DATA: {
            int n = uart_read_bytes(UART_OUT_A, buf, ev.size < sizeof buf ? ev.size : sizeof buf, 0);
            if (n <= 0) break;
            size_t got = i2frame_rx_feed(&rx, buf, (size_t)n, now_ms(), frames, 4);
            for (size_t i = 0; i < got; i++)
                if (s_on_input) s_on_input(frames[i].b, now_ms());
            break;
        }
        case UART_FIFO_OVF:
        case UART_BUFFER_FULL:
            uart_flush_input(UART_OUT_A);
            xQueueReset(s_rx_queue);
            i2frame_rx_init(&rx);
            break;
        default:
            /* Framing and parity errors are what an unplugged or phantom-
             * powered input looks like; the framer drops what they leave. */
            break;
        }
    }
}

static void adc_setup(void)
{
    adc_oneshot_unit_init_cfg_t unit = { .unit_id = ADC_UNIT_1 };
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&unit, &s_adc));
    adc_oneshot_chan_cfg_t ch = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT };
    ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, VIN_CHANNEL, &ch));
    for (int i = 0; i < XLR_OUTPUTS; i++)
        ESP_ERROR_CHECK(adc_oneshot_config_channel(s_adc, s_imon[i], &ch));

    adc_cali_curve_fitting_config_t cal = {
        .unit_id = ADC_UNIT_1, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    if (adc_cali_create_scheme_curve_fitting(&cal, &s_cali) != ESP_OK) {
        ESP_LOGW(TAG, "no ADC calibration: VIN and IMON read uncalibrated");
        s_cali = NULL;
    }
}

static int32_t adc_mv(adc_channel_t ch)
{
    int raw = 0, mv = 0;
    if (adc_oneshot_read(s_adc, ch, &raw) != ESP_OK) return -1;
    if (s_cali && adc_cali_raw_to_voltage(s_cali, raw, &mv) == ESP_OK) return mv;
    return raw * 3100 / 4095; /* rough, for a part with no calibration */
}

esp_err_t xlr_init(xlr_frame_cb_t on_input)
{
    s_on_input = on_input;

    /* Enables: outputs, low. A software reset may have left them held on
     * (xlr_set_power), so read that state back rather than forcing off a
     * room that was lit before the reboot. Unchecked: whether the input path
     * reads a held pad this early after a reset. If it reads 0 the firmware
     * thinks the output is off while the hold keeps it on, until the show
     * layer sets it, which is wrong in the safe direction. Check on Rev A. */
    for (int i = 0; i < XLR_OUTPUTS; i++) {
        s_powered[i] = gpio_get_level(s_en[i]) == 1;
        gpio_config_t en = { .pin_bit_mask = 1ULL << s_en[i], .mode = GPIO_MODE_INPUT_OUTPUT };
        if (!s_powered[i]) gpio_set_level(s_en[i], 0);
        ESP_ERROR_CHECK(gpio_config(&en));
        gpio_config_t flt = { .pin_bit_mask = 1ULL << s_flt[i], .mode = GPIO_MODE_INPUT,
                              .pull_up_en = GPIO_PULLUP_ENABLE };
        ESP_ERROR_CHECK(gpio_config(&flt));
    }

    uart_setup(UART_OUT_A, BOARD_PIN_OUT_A_TX, BOARD_PIN_IN_RX, &s_rx_queue);
    ESP_ERROR_CHECK(uart_set_rx_timeout(UART_OUT_A, RX_TIMEOUT_SYMBOLS));
    uart_setup(UART_OUT_B, BOARD_PIN_OUT_B_TX, BOARD_PIN_OUT_A_READBACK, NULL);
    adc_setup();

    xTaskCreate(input_task, "xlr_in", 3072, NULL, 10, NULL);
    ESP_LOGI(TAG, "outputs A %s, B %s", s_powered[0] ? "held on" : "off",
             s_powered[1] ? "held on" : "off");
    return ESP_OK;
}

esp_err_t xlr_send(int out, const i2frame_t *f)
{
    if (out < 0 || out >= XLR_OUTPUTS) return ESP_ERR_INVALID_ARG;
    int n = uart_write_bytes(s_uart[out], f->b, I2FRAME_LEN);
    return n == I2FRAME_LEN ? ESP_OK : ESP_FAIL;
}

void xlr_set_power(int out, bool on)
{
    if (out < 0 || out >= XLR_OUTPUTS) return;
    gpio_hold_dis(s_en[out]);
    gpio_set_level(s_en[out], on ? 1 : 0);
    gpio_hold_en(s_en[out]);
    if (s_powered[out] != on)
        ESP_LOGI(TAG, "output %c %s", 'A' + out, on ? "on" : "off");
    s_powered[out] = on;
}

void xlr_status(int out, xlr_out_status_t *s)
{
    memset(s, 0, sizeof *s);
    if (out < 0 || out >= XLR_OUTPUTS) return;
    s->powered = s_powered[out];
    s->fault = gpio_get_level(s_flt[out]) == 0;
    s->imon_mv = adc_mv(s_imon[out]);
    if (BOARD_IMON_MA_PER_V <= 0 || s->imon_mv < 0) {
        s->current_ma = -1;
    } else {
        int32_t mv = s->imon_mv - BOARD_IMON_OFFSET_MV;
        s->current_ma = mv > 0 ? mv * BOARD_IMON_MA_PER_V / 1000 : 0;
    }
}

int32_t xlr_vin_mv(void)
{
    int32_t mv = adc_mv(VIN_CHANNEL);
    if (mv < 0) return -1;
    return mv * BOARD_VIN_DIV_NUM / BOARD_VIN_DIV_DEN;
}
