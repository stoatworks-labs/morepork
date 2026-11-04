/*
 * cdether — UDP 36700 send and receive. See cdether.h.
 *
 * One socket, bound to 0.0.0.0:36700 with broadcast on, does both. lwIP sends
 * a limited broadcast out of the default interface only. Irisdown opens one
 * socket per interface so every network gets a copy; doing the same here
 * (Ethernet, Wi-Fi, USB) is a TODO once more than one is up at a time on the
 * bench.
 *
 * NOT RUN ON HARDWARE.
 */
#include <string.h>
#include "esp_log.h"
#include "esp_timer.h"
#include "lwip/sockets.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "net.h"
#include "cdether.h"

static const char *TAG = "cdether";

static int s_sock = -1;
static cdether_frame_cb_t s_on_frame;

static void rx_task(void *arg)
{
    (void)arg;
    uint8_t buf[32];
    for (;;) {
        struct sockaddr_in from;
        socklen_t flen = sizeof from;
        int n = recvfrom(s_sock, buf, sizeof buf, 0, (struct sockaddr *)&from, &flen);
        if (n < 0) {
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        uint32_t src = ntohl(from.sin_addr.s_addr);
        if (n != I2FRAME_LEN || net_is_local_ip(src)) continue;
        if (s_on_frame) s_on_frame(buf, src, (uint32_t)(esp_timer_get_time() / 1000));
    }
}

esp_err_t cdether_start(cdether_frame_cb_t on_frame)
{
    s_on_frame = on_frame;
    s_sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (s_sock < 0) return ESP_FAIL;

    int on = 1;
    setsockopt(s_sock, SOL_SOCKET, SO_REUSEADDR, &on, sizeof on);
    setsockopt(s_sock, SOL_SOCKET, SO_BROADCAST, &on, sizeof on);

    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_port = htons(CDETHER_PORT),
        .sin_addr.s_addr = htonl(INADDR_ANY),
    };
    if (bind(s_sock, (struct sockaddr *)&addr, sizeof addr) < 0) {
        ESP_LOGE(TAG, "bind :%d failed", CDETHER_PORT);
        close(s_sock);
        s_sock = -1;
        return ESP_FAIL;
    }
    xTaskCreate(rx_task, "cdether_rx", 3072, NULL, 8, NULL);
    ESP_LOGI(TAG, "listening and sending on udp/%d", CDETHER_PORT);
    return ESP_OK;
}

esp_err_t cdether_send(const i2frame_t *f)
{
    if (s_sock < 0) return ESP_ERR_INVALID_STATE;
    struct sockaddr_in to = {
        .sin_family = AF_INET,
        .sin_port = htons(CDETHER_PORT),
        .sin_addr.s_addr = htonl(INADDR_BROADCAST),
    };
    int n = sendto(s_sock, f->b, I2FRAME_LEN, 0, (struct sockaddr *)&to, sizeof to);
    /* No route (no interface up yet) is normal at boot; not worth a log line
     * ten times a second. */
    return n == I2FRAME_LEN ? ESP_OK : ESP_FAIL;
}
