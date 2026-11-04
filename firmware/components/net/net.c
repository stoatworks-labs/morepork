/*
 * net — see net.h.
 *
 * Order: SPI + W5500 -> Ethernet netif -> Wi-Fi (station only, and only if
 * NVS holds credentials) -> mDNS -> SNTP. A missing W5500 is logged and
 * skipped, so a board with a dead Ethernet chip still comes up on Wi-Fi or
 * USB rather than not at all.
 *
 * NOT RUN ON HARDWARE.
 */
#include <stdio.h>
#include <string.h>
#include "esp_check.h"
#include "esp_log.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_eth.h"
#include "esp_mac.h"
#include "esp_wifi.h"
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "lwip/inet.h"
#include "nvs.h"
#include "mdns.h"
#include "board.h"
#include "net.h"

static const char *TAG = "net";

#define NVS_NS        "net"
#define NVS_SSID      "ssid"
#define NVS_PASS      "pass"
#define ETH_SPI_HOST  SPI2_HOST
#define ETH_SPI_HZ    (20 * 1000 * 1000)

static char s_hostname[NET_HOSTNAME_LEN];
static esp_netif_t *s_eth_netif;
static esp_netif_t *s_sta_netif;
static bool s_eth_link;
static bool s_wifi_configured;
static bool s_time_set;

static uint32_t netif_ip(esp_netif_t *n)
{
    esp_netif_ip_info_t info;
    if (!n || esp_netif_get_ip_info(n, &info) != ESP_OK) return 0;
    return ntohl(info.ip.addr);
}

const char *net_hostname(void)
{
    return s_hostname;
}

static bool match_ip(esp_netif_t *n, void *ctx)
{
    uint32_t ip = netif_ip(n);
    return ip != 0 && ip == *(uint32_t *)ctx;
}

bool net_is_local_ip(uint32_t ip)
{
    return ip != 0 && esp_netif_find_if(match_ip, &ip) != NULL;
}

static bool is_usb(esp_netif_t *n, void *ctx)
{
    (void)ctx;
    const char *key = esp_netif_get_ifkey(n);
    return key && strcmp(key, "USB_NCM_DEF") == 0; /* usbnet.c's if_key */
}

uint32_t net_primary_ip(void)
{
    uint32_t ip = netif_ip(s_eth_netif);
    if (!ip) ip = netif_ip(s_sta_netif);
    if (!ip) ip = netif_ip(esp_netif_find_if(is_usb, NULL));
    return ip;
}

void net_status(net_status_t *s)
{
    memset(s, 0, sizeof *s);
    s->eth_link = s_eth_link;
    s->eth_ip = netif_ip(s_eth_netif);
    s->wifi_configured = s_wifi_configured;
    s->wifi_ip = netif_ip(s_sta_netif);
    s->time_set = s_time_set;
}

/* ------------------------------------------------------------ events */

static void on_eth(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg; (void)base; (void)data;
    if (id == ETHERNET_EVENT_CONNECTED) {
        s_eth_link = true;
        ESP_LOGI(TAG, "ethernet link up");
    } else if (id == ETHERNET_EVENT_DISCONNECTED) {
        s_eth_link = false;
        ESP_LOGI(TAG, "ethernet link down");
    }
}

static void on_ip(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg; (void)base;
    if (id == IP_EVENT_ETH_GOT_IP || id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *ev = data;
        ESP_LOGI(TAG, "%s address " IPSTR, id == IP_EVENT_ETH_GOT_IP ? "ethernet" : "wi-fi",
                 IP2STR(&ev->ip_info.ip));
        /* TODO(ROADMAP §1): rewrite the NFC tag's URL here. */
    }
}

static void on_wifi(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg; (void)base; (void)data;
    if (id == WIFI_EVENT_STA_START || id == WIFI_EVENT_STA_DISCONNECTED) {
        if (s_wifi_configured) esp_wifi_connect();
    }
}

static void on_time(struct timeval *tv)
{
    (void)tv;
    if (!s_time_set) ESP_LOGI(TAG, "time set by SNTP");
    s_time_set = true;
}

/* ---------------------------------------------------------- ethernet */

static esp_err_t eth_start(void)
{
    gpio_install_isr_service(0);

    spi_bus_config_t bus = {
        .miso_io_num = BOARD_PIN_ETH_MISO,
        .mosi_io_num = BOARD_PIN_ETH_MOSI,
        .sclk_io_num = BOARD_PIN_ETH_SCLK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
    };
    ESP_RETURN_ON_ERROR(spi_bus_initialize(ETH_SPI_HOST, &bus, SPI_DMA_CH_AUTO), TAG, "spi bus");

    spi_device_interface_config_t dev = {
        .mode = 0,
        .clock_speed_hz = ETH_SPI_HZ,
        .spics_io_num = BOARD_PIN_ETH_CS,
        .queue_size = 20,
    };
    eth_w5500_config_t w5500 = ETH_W5500_DEFAULT_CONFIG(ETH_SPI_HOST, &dev);
    w5500.int_gpio_num = BOARD_PIN_ETH_INT;

    eth_mac_config_t mac_cfg = ETH_MAC_DEFAULT_CONFIG();
    eth_phy_config_t phy_cfg = ETH_PHY_DEFAULT_CONFIG();
    phy_cfg.reset_gpio_num = BOARD_PIN_ETH_RST;

    esp_eth_mac_t *mac = esp_eth_mac_new_w5500(&w5500, &mac_cfg);
    esp_eth_phy_t *phy = esp_eth_phy_new_w5500(&phy_cfg);
    if (!mac || !phy) return ESP_FAIL;

    esp_eth_config_t cfg = ETH_DEFAULT_CONFIG(mac, phy);
    esp_eth_handle_t eth = NULL;
    ESP_RETURN_ON_ERROR(esp_eth_driver_install(&cfg, &eth), TAG, "W5500 not answering");

    /* The W5500 has no MAC of its own: use the one Espressif burnt for
     * Ethernet into this chip. */
    uint8_t addr[6];
    esp_read_mac(addr, ESP_MAC_ETH);
    esp_eth_ioctl(eth, ETH_CMD_S_MAC_ADDR, addr);

    esp_netif_config_t ncfg = ESP_NETIF_DEFAULT_ETH();
    s_eth_netif = esp_netif_new(&ncfg);
    esp_netif_set_hostname(s_eth_netif, s_hostname);
    ESP_RETURN_ON_ERROR(esp_netif_attach(s_eth_netif, esp_eth_new_netif_glue(eth)), TAG, "glue");
    ESP_RETURN_ON_ERROR(esp_event_handler_register(ETH_EVENT, ESP_EVENT_ANY_ID, on_eth, NULL), TAG, "ev");
    return esp_eth_start(eth);
}

/* -------------------------------------------------------------- wi-fi */

static bool load_wifi(wifi_config_t *wc)
{
    nvs_handle_t h;
    memset(wc, 0, sizeof *wc);
    if (nvs_open(NVS_NS, NVS_READONLY, &h) != ESP_OK) return false;
    size_t sl = sizeof wc->sta.ssid, pl = sizeof wc->sta.password;
    bool ok = nvs_get_str(h, NVS_SSID, (char *)wc->sta.ssid, &sl) == ESP_OK && sl > 1;
    if (ok && nvs_get_str(h, NVS_PASS, (char *)wc->sta.password, &pl) != ESP_OK)
        wc->sta.password[0] = 0;
    nvs_close(h);
    return ok;
}

static esp_err_t wifi_start(void)
{
    s_sta_netif = esp_netif_create_default_wifi_sta();
    esp_netif_set_hostname(s_sta_netif, s_hostname);
    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_RETURN_ON_ERROR(esp_wifi_init(&init), TAG, "wifi init");
    ESP_RETURN_ON_ERROR(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_wifi, NULL), TAG, "ev");
    ESP_RETURN_ON_ERROR(esp_wifi_set_mode(WIFI_MODE_STA), TAG, "mode");

    wifi_config_t wc;
    s_wifi_configured = load_wifi(&wc);
    if (s_wifi_configured) esp_wifi_set_config(WIFI_IF_STA, &wc);
    ESP_LOGI(TAG, "wi-fi %s", s_wifi_configured ? (char *)wc.sta.ssid : "not configured");
    return esp_wifi_start();
}

esp_err_t net_set_wifi(const char *ssid, const char *password)
{
    nvs_handle_t h;
    ESP_RETURN_ON_ERROR(nvs_open(NVS_NS, NVS_READWRITE, &h), TAG, "nvs");
    esp_err_t err = (ssid && ssid[0]) ? nvs_set_str(h, NVS_SSID, ssid) : nvs_erase_key(h, NVS_SSID);
    if (err == ESP_ERR_NVS_NOT_FOUND) err = ESP_OK;
    if (err == ESP_OK) nvs_set_str(h, NVS_PASS, password ? password : "");
    if (err == ESP_OK) err = nvs_commit(h);
    nvs_close(h);
    if (err != ESP_OK) return err;

    wifi_config_t wc;
    s_wifi_configured = load_wifi(&wc);
    esp_wifi_disconnect();
    if (s_wifi_configured) {
        esp_wifi_set_config(WIFI_IF_STA, &wc);
        esp_wifi_connect();
    }
    return ESP_OK;
}

/* ---------------------------------------------------------- bring-up */

esp_err_t net_start(void)
{
    uint8_t mac[6] = { 0 };
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(s_hostname, sizeof s_hostname, "morepork-%02x%02x", mac[4], mac[5]);

    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, ESP_EVENT_ANY_ID, on_ip, NULL));

    if (eth_start() != ESP_OK)
        ESP_LOGE(TAG, "no wired Ethernet: carrying on with Wi-Fi and USB");
    if (wifi_start() != ESP_OK)
        ESP_LOGE(TAG, "wi-fi failed to start");

    if (mdns_init() == ESP_OK) {
        mdns_hostname_set(s_hostname);
        mdns_instance_name_set("Morepork countdown driver");
        mdns_service_add(NULL, "_http", "_tcp", 80, NULL, 0);
    }

    esp_sntp_config_t sntp = ESP_NETIF_SNTP_DEFAULT_CONFIG("pool.ntp.org");
    sntp.sync_cb = on_time;
    esp_netif_sntp_init(&sntp);

    ESP_LOGI(TAG, "hostname %s", s_hostname);
    return ESP_OK;
}
