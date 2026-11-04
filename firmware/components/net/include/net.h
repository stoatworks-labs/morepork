/*
 * net — wired Ethernet (W5500), Wi-Fi station, mDNS and SNTP.
 *
 * The USB network adapter is components/usbnet, which brings up its own
 * netif; everything here that asks "is this one of our addresses" covers it
 * too, because it walks every netif.
 *
 * Setup routes that aren't here yet (docs/ROADMAP.md §1): BLE provisioning
 * and the NFC tag. Until then Wi-Fi credentials go in through the web UI over
 * Ethernet or USB.
 */
#ifndef NET_H
#define NET_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"

#define NET_HOSTNAME_LEN 20

typedef struct {
    bool     eth_link;
    uint32_t eth_ip;   /* host byte order, 0 if none */
    bool     wifi_configured;
    uint32_t wifi_ip;
    bool     time_set; /* SNTP has answered */
} net_status_t;

esp_err_t net_start(void);

/* "morepork-XXXX", XXXX from the last two bytes of the MAC. Also the mDNS
 * name, so the box is morepork-XXXX.local. */
const char *net_hostname(void);

/* The address to tell a person: wired, else Wi-Fi, else the USB link. 0 when
 * there is none. This is what the identify button spells out. */
uint32_t net_primary_ip(void);

/* True for any address on any of our netifs, including USB. */
bool net_is_local_ip(uint32_t ip_host_order);

void net_status(net_status_t *s);

/* Save Wi-Fi station credentials to NVS and (re)connect. An empty SSID
 * forgets them. */
esp_err_t net_set_wifi(const char *ssid, const char *password);

#endif /* NET_H */
