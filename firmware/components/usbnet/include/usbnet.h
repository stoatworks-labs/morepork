/*
 * USB network device (CDC-NCM): the box over the USB-C cable.
 *
 * Plug it into a laptop and it appears as a second Ethernet adapter on a
 * private point-to-point link: the box is 192.168.7.1 and hands the laptop
 * 192.168.7.2. Browse to http://192.168.7.1/ to set it up. This is the USB
 * route in docs/ROADMAP.md §1, for a box with no screen to show its address.
 *
 * Copied from CANary (github.com/stoatworks-labs/canary,
 * firmware/components/usbnet), where docs/USB-NIC.md explains it in full. usbnet.c is CANary's
 * with only its comments touched; keep it that way, so a fix in one can be
 * carried to the other.
 *
 * WHAT IT COSTS
 *
 * The ESP32-S3 has one USB PHY and two peripherals that want it. The
 * USB_SERIAL_JTAG block owns it out of reset; installing TinyUSB moves the mux
 * to USB-OTG in software (no eFuse burnt, undone by a reset). From then on the
 * USB-C port is a network adapter, not a serial port: no esp_log console over
 * USB and no esptool auto-reset. On this board the console is UART0 on J4 for
 * exactly that reason (hardware/rev-a/SCHEMATIC-PLAN.md §6).
 *
 * THE START DELAY. TinyUSB is installed start_delay_ms after boot (8 s), so
 * every power-up leaves a window in which the port is still USB-Serial-JTAG:
 * long enough for `idf.py flash` to reset the box into download mode with no
 * button pressed. After it, hold BOOT and tap RESET; the ROM is unaffected by
 * the mux and brings USB-Serial-JTAG back for the download.
 *
 * Unlike CANary, NCM is on in this project's sdkconfig.defaults: USB is a
 * setup route here, not an option. Without CONFIG_TINYUSB_NET_MODE_NCM,
 * usbnet_start() returns ESP_ERR_NOT_SUPPORTED without touching anything.
 *
 * NOT YET RUN ON HARDWARE, here or on CANary.
 */
#ifndef USBNET_H
#define USBNET_H

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

/* All addresses host byte order. */
typedef struct {
    uint32_t ip;          /* ours on the USB link */
    uint32_t netmask;
    uint32_t pool_start;  /* first address offered to the host */
    uint32_t pool_end;    /* last; one host, but a laptop that re-plugs before
                           * the lease expires asks for a second */
    uint32_t start_delay_ms; /* console/reflash window before TinyUSB takes the
                              * PHY. 0 installs immediately. */
    const char *if_desc;  /* shown in esp_netif listings and our own logs */
} usbnet_config_t;

/* 192.168.7.0/24 — RFC 1918, and deliberately not 192.168.0/1/2, which is
 * what the venue's own network is most likely to be using. A collision would
 * not merely be untidy: the host would have two interfaces claiming the same
 * subnet and would pick one, so the laptop would reach the box or the venue
 * network but not both. 192.168.7 is the subnet Linux's g_ether and a long
 * tail of USB gadgets have used for the same reason. */
#define USBNET_DEFAULT_CONFIG() (usbnet_config_t) {  \
    .ip              = 0xC0A80701u, /* 192.168.7.1 */\
    .netmask         = 0xFFFFFF00u, /* /24 */        \
    .pool_start      = 0xC0A80702u, /* 192.168.7.2 */\
    .pool_end        = 0xC0A80709u, /* 192.168.7.9 */\
    .start_delay_ms  = 8000,                         \
    .if_desc         = "usb",                        \
}

/* Create the netif and schedule TinyUSB to be installed after the start delay.
 *
 * Returns as soon as that is arranged — NOT once TinyUSB is up, and certainly
 * not once a host has enumerated us. ESP_OK therefore means "this image has a
 * USB network path and it is coming". usbnet_link_up() reports the rest.
 *
 * A TinyUSB install that FAILS is reported by the deferred task, on a console
 * that is by construction still alive at that moment — that being the point of
 * the delay.
 *
 * ESP_ERR_NOT_SUPPORTED if the image was not built with NCM; the caller should
 * treat that as "no USB interface on this build" and carry on. */
esp_err_t usbnet_start(const usbnet_config_t *cfg);

/* Our IPv4 address on the USB link, or 0 when no host is attached. */
uint32_t usbnet_local_ip(void);

/* The netmask that goes with it, 0 when the link is down. */
uint32_t usbnet_netmask(void);

/* True once a host has enumerated us and selected the NCM data interface. */
bool usbnet_link_up(void);

/* True once TinyUSB is installed, i.e. the start delay has elapsed and the PHY
 * has moved. False both before that and if the install failed. */
bool usbnet_stack_up(void);

/* The address the DHCP server last handed out, 0 if none: the only way from
 * this end to see whether the host took a lease or sat on a 169.254 address
 * of its own. */
uint32_t usbnet_host_ip(void);

#endif /* USBNET_H */
