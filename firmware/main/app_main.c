/*
 * Morepork, the countdown display driver: drives Interspace / Hive numeric displays over
 * XLR, with a web UI. See ../README.md and docs/.
 *
 * Bring-up order matters in one place: the XLR outputs first, so the eFuse
 * enables are in a known state before anything else can take time, then the
 * show (which owns them), then the networks it reports over.
 *
 * NOT RUN ON HARDWARE. There is no board yet.
 */
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "nvs_flash.h"
#include "cdether.h"
#include "net.h"
#include "show.h"
#include "usbnet.h"
#include "webui.h"
#include "xlr.h"

static const char *TAG = "main";

void app_main(void)
{
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    ESP_ERROR_CHECK(xlr_init(show_on_xlr_frame));
    ESP_ERROR_CHECK(show_start());

    net_start();
    usbnet_config_t usb = USBNET_DEFAULT_CONFIG();
    err = usbnet_start(&usb);
    if (err != ESP_OK && err != ESP_ERR_NOT_SUPPORTED)
        ESP_LOGE(TAG, "usb network: %s", esp_err_to_name(err));

    if (cdether_start(show_on_udp_frame) != ESP_OK)
        ESP_LOGE(TAG, "udp/36700 unavailable: no network mirroring or CDEther output");
    ESP_ERROR_CHECK(webui_start());
}
