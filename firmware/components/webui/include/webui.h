/*
 * webui — the box's only screen. HTTP on port 80 over every interface
 * (Ethernet, Wi-Fi, USB at 192.168.7.1).
 *
 *   GET  /            the page (www/index.html, embedded in the image)
 *   GET  /api/state   everything show_snapshot() and net_status() know, as JSON
 *   POST /api/cmd     one command, JSON, same shape as over the WebSocket
 *   GET  /ws          WebSocket: state pushed every WEBUI_PUSH_MS; commands in
 *
 * Commands are listed in docs/API.md. There is no login yet: anyone on the
 * network can drive the displays, as with a CDTap's built-in CDEther. That
 * changes before the box goes near a show (docs/ROADMAP.md §1).
 */
#ifndef WEBUI_H
#define WEBUI_H

#include "esp_err.h"

#define WEBUI_PUSH_MS 250

esp_err_t webui_start(void);

#endif /* WEBUI_H */
