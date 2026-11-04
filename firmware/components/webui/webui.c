/*
 * webui — see webui.h. The command set is docs/API.md: change both together.
 *
 * NOT RUN ON HARDWARE.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "esp_check.h"
#include "esp_log.h"
#include "esp_http_server.h"
#include "esp_timer.h"
#include "lwip/inet.h"
#include "cJSON.h"
#include "net.h"
#include "show.h"
#include "webui.h"

static const char *TAG = "webui";

#define MAX_BODY     1024
#define MAX_CLIENTS  8

extern const char index_html_start[] asm("_binary_index_html_start");
extern const char index_html_end[]   asm("_binary_index_html_end");

static httpd_handle_t s_server;

static const char *colour_name(i2_colour_t c)
{
    switch (c) {
    case I2_GREEN: return "green";
    case I2_AMBER: return "amber";
    case I2_RED:   return "red";
    default:       return "?";
    }
}

static const char *state_name(cd_state_t s)
{
    switch (s) {
    case CD_RUNNING: return "running";
    case CD_PAUSED:  return "paused";
    default:         return "stopped";
    }
}

static void add_ip(cJSON *o, const char *k, uint32_t ip)
{
    char b[16];
    snprintf(b, sizeof b, "%u.%u.%u.%u", (unsigned)(ip >> 24), (unsigned)(ip >> 16) & 0xFF,
             (unsigned)(ip >> 8) & 0xFF, (unsigned)ip & 0xFF);
    cJSON_AddStringToObject(o, k, ip ? b : "");
}

static void add_age(cJSON *o, const char *k, uint32_t age)
{
    if (age == UINT32_MAX) cJSON_AddNullToObject(o, k);
    else cJSON_AddNumberToObject(o, k, age);
}

/* Caller frees. */
static char *state_json(void)
{
    show_snapshot_t s;
    net_status_t n;
    show_snapshot(&s);
    net_status(&n);

    cJSON *root = cJSON_CreateObject();
    cJSON *t = cJSON_AddObjectToObject(root, "timer");
    cJSON_AddStringToObject(t, "state", state_name(s.timer.state));
    cJSON_AddNumberToObject(t, "display_s", s.timer.display_s);
    cJSON_AddNumberToObject(t, "remaining_ms", (double)s.timer.remaining_ms);
    cJSON_AddStringToObject(t, "colour", colour_name(s.timer.colour));
    cJSON_AddBoolToObject(t, "over", s.timer.over);
    cJSON_AddStringToObject(t, "direction", s.timer_cfg.direction == CD_UP ? "up" : "down");
    cJSON_AddNumberToObject(t, "duration_ms", (double)s.timer_cfg.duration_ms);
    cJSON_AddNumberToObject(t, "amber_ms", (double)s.timer_cfg.amber_ms);
    cJSON_AddNumberToObject(t, "red_ms", (double)s.timer_cfg.red_ms);
    cJSON_AddBoolToObject(t, "past_zero", s.timer_cfg.past_zero);

    cJSON *outs = cJSON_AddArrayToObject(root, "outputs");
    for (int i = 0; i < XLR_OUTPUTS; i++) {
        cJSON *o = cJSON_CreateObject();
        char fr[9];
        snprintf(fr, sizeof fr, "%02x %02x %02x", s.out[i].frame.b[0], s.out[i].frame.b[1],
                 s.out[i].frame.b[2]);
        cJSON_AddStringToObject(o, "source", show_source_name(s.out[i].source));
        cJSON_AddBoolToObject(o, "want_power", s.out[i].want_power);
        cJSON_AddBoolToObject(o, "powered", s.out[i].status.powered);
        cJSON_AddBoolToObject(o, "fault", s.out[i].status.fault);
        cJSON_AddNumberToObject(o, "current_ma", s.out[i].status.current_ma);
        cJSON_AddStringToObject(o, "frame", fr);
        cJSON_AddItemToArray(outs, o);
    }

    cJSON_AddBoolToObject(root, "identify", s.identify);
    cJSON_AddNumberToObject(root, "vin_mv", s.vin_mv);
    cJSON_AddBoolToObject(root, "vin_ok", s.vin_ok);
    cJSON_AddNumberToObject(root, "utc_offset_s", s.utc_offset_s);

    cJSON *in = cJSON_AddObjectToObject(root, "inputs");
    add_age(in, "xlr_age_ms", s.xlr_in_age_ms);
    add_age(in, "udp_age_ms", s.udp_in_age_ms);
    add_ip(in, "udp_src", s.udp_in_src);
    cJSON_AddNumberToObject(in, "bad_frames", s.bad_frames);

    cJSON *net = cJSON_AddObjectToObject(root, "net");
    cJSON_AddStringToObject(net, "hostname", net_hostname());
    cJSON_AddBoolToObject(net, "eth_link", n.eth_link);
    add_ip(net, "eth_ip", n.eth_ip);
    cJSON_AddBoolToObject(net, "wifi_configured", n.wifi_configured);
    add_ip(net, "wifi_ip", n.wifi_ip);
    cJSON_AddBoolToObject(net, "time_set", n.time_set);

    char *out = cJSON_PrintUnformatted(root);
    cJSON_Delete(root);
    return out;
}

/* ------------------------------------------------------------ commands */

static int out_index(const cJSON *c)
{
    const cJSON *o = cJSON_GetObjectItem(c, "out");
    if (!cJSON_IsNumber(o) || o->valueint < 0 || o->valueint >= XLR_OUTPUTS) return -1;
    return o->valueint;
}

static double num(const cJSON *c, const char *k, double dflt)
{
    const cJSON *v = cJSON_GetObjectItem(c, k);
    return cJSON_IsNumber(v) ? v->valuedouble : dflt;
}

/* NULL on success, else a reason for the client. */
static const char *run_command(const char *body)
{
    cJSON *c = cJSON_Parse(body);
    if (!c) return "not JSON";
    const char *err = NULL;
    const cJSON *jcmd = cJSON_GetObjectItem(c, "cmd");
    const char *cmd = cJSON_IsString(jcmd) ? jcmd->valuestring : "";

    if      (!strcmp(cmd, "go"))       show_timer(SHOW_GO, 0);
    else if (!strcmp(cmd, "pause"))    show_timer(SHOW_PAUSE, 0);
    else if (!strcmp(cmd, "toggle"))   show_timer(SHOW_TOGGLE, 0);
    else if (!strcmp(cmd, "reset"))    show_timer(SHOW_RESET, 0);
    else if (!strcmp(cmd, "jog"))      show_timer(SHOW_JOG, (int64_t)num(c, "ms", 0));
    else if (!strcmp(cmd, "duration")) show_timer(SHOW_SET_DURATION, (int64_t)num(c, "ms", 0));
    else if (!strcmp(cmd, "config")) {
        show_snapshot_t s;
        show_snapshot(&s);
        cd_config_t cfg = s.timer_cfg;
        const cJSON *dir = cJSON_GetObjectItem(c, "direction");
        if (cJSON_IsString(dir)) cfg.direction = strcmp(dir->valuestring, "up") ? CD_DOWN : CD_UP;
        cfg.amber_ms = (int64_t)num(c, "amber_ms", (double)cfg.amber_ms);
        cfg.red_ms = (int64_t)num(c, "red_ms", (double)cfg.red_ms);
        const cJSON *pz = cJSON_GetObjectItem(c, "past_zero");
        if (cJSON_IsBool(pz)) cfg.past_zero = cJSON_IsTrue(pz);
        show_timer_configure(&cfg);
    } else if (!strcmp(cmd, "source")) {
        show_source_t src;
        const cJSON *s = cJSON_GetObjectItem(c, "source");
        int o = out_index(c);
        if (o < 0 || !cJSON_IsString(s) || !show_source_from_name(s->valuestring, &src))
            err = "needs out (0/1) and a known source";
        else show_set_source(o, src);
    } else if (!strcmp(cmd, "power")) {
        int o = out_index(c);
        if (o < 0) err = "needs out (0/1)";
        else show_set_power(o, cJSON_IsTrue(cJSON_GetObjectItem(c, "on")));
    } else if (!strcmp(cmd, "identify")) {
        show_set_identify(cJSON_IsTrue(cJSON_GetObjectItem(c, "on")));
    } else if (!strcmp(cmd, "flash")) {
        double n = num(c, "count", 3);
        show_flash(n < 1 ? 1 : n > 20 ? 20 : (unsigned)n);
    } else if (!strcmp(cmd, "brightness_reset")) {
        const cJSON *size = cJSON_GetObjectItem(c, "size");
        int o = out_index(c);
        if (o < 0 || !cJSON_IsString(size)) err = "needs out (0/1) and size (25mm/75mm)";
        else if (!strcmp(size->valuestring, "75mm")) show_brightness_reset(o, I2_RESET_75MM);
        else if (!strcmp(size->valuestring, "25mm")) show_brightness_reset(o, I2_RESET_25MM);
        else err = "size is 25mm or 75mm";
    } else if (!strcmp(cmd, "utc_offset")) {
        show_set_utc_offset((int32_t)num(c, "s", 0));
    } else if (!strcmp(cmd, "wifi")) {
        const cJSON *ssid = cJSON_GetObjectItem(c, "ssid"), *pw = cJSON_GetObjectItem(c, "password");
        if (!cJSON_IsString(ssid)) err = "needs ssid";
        else if (net_set_wifi(ssid->valuestring, cJSON_IsString(pw) ? pw->valuestring : "") != ESP_OK)
            err = "could not save";
    } else {
        err = "unknown cmd";
    }
    cJSON_Delete(c);
    return err;
}

/* ------------------------------------------------------------ handlers */

static esp_err_t send_json(httpd_req_t *r, const char *body)
{
    httpd_resp_set_type(r, "application/json");
    httpd_resp_set_hdr(r, "Cache-Control", "no-store");
    return httpd_resp_sendstr(r, body);
}

static esp_err_t h_index(httpd_req_t *r)
{
    httpd_resp_set_type(r, "text/html; charset=utf-8");
    /* EMBED_TXTFILES adds a NUL, which the end symbol counts. */
    return httpd_resp_send(r, index_html_start, index_html_end - index_html_start - 1);
}

static esp_err_t h_state(httpd_req_t *r)
{
    char *j = state_json();
    if (!j) return httpd_resp_send_500(r);
    esp_err_t e = send_json(r, j);
    free(j);
    return e;
}

static esp_err_t h_cmd(httpd_req_t *r)
{
    if (r->content_len <= 0 || r->content_len > MAX_BODY) {
        httpd_resp_set_status(r, "413 Payload Too Large");
        return send_json(r, "{\"error\":\"body\"}");
    }
    char buf[MAX_BODY + 1];
    int got = 0;
    while (got < (int)r->content_len) {
        int n = httpd_req_recv(r, buf + got, r->content_len - got);
        if (n <= 0) return ESP_FAIL;
        got += n;
    }
    buf[got] = 0;
    const char *err = run_command(buf);
    if (err) {
        char b[96];
        snprintf(b, sizeof b, "{\"error\":\"%s\"}", err);
        httpd_resp_set_status(r, "400 Bad Request");
        return send_json(r, b);
    }
    return send_json(r, "{\"ok\":true}");
}

static esp_err_t h_ws(httpd_req_t *r)
{
    if (r->method == HTTP_GET) return ESP_OK; /* handshake */

    httpd_ws_frame_t f = { .type = HTTPD_WS_TYPE_TEXT };
    ESP_RETURN_ON_ERROR(httpd_ws_recv_frame(r, &f, 0), TAG, "ws len");
    if (f.len == 0 || f.len > MAX_BODY) return ESP_OK;
    char buf[MAX_BODY + 1];
    f.payload = (uint8_t *)buf;
    ESP_RETURN_ON_ERROR(httpd_ws_recv_frame(r, &f, f.len), TAG, "ws recv");
    buf[f.len] = 0;
    const char *err = run_command(buf);
    if (err) ESP_LOGW(TAG, "ws command refused: %s", err);
    return ESP_OK;
}

/* ---------------------------------------------------------------- push */

static void push_work(void *arg)
{
    (void)arg;
    size_t n = MAX_CLIENTS;
    int fds[MAX_CLIENTS];
    if (httpd_get_client_list(s_server, &n, fds) != ESP_OK) return;
    char *j = NULL;
    for (size_t i = 0; i < n; i++) {
        if (httpd_ws_get_fd_info(s_server, fds[i]) != HTTPD_WS_CLIENT_WEBSOCKET) continue;
        if (!j && !(j = state_json())) return;
        httpd_ws_frame_t f = { .type = HTTPD_WS_TYPE_TEXT, .payload = (uint8_t *)j, .len = strlen(j) };
        httpd_ws_send_frame_async(s_server, fds[i], &f);
    }
    free(j);
}

static void push_timer(void *arg)
{
    (void)arg;
    if (s_server) httpd_queue_work(s_server, push_work, NULL);
}

esp_err_t webui_start(void)
{
    httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
    cfg.max_open_sockets = MAX_CLIENTS;
    cfg.lru_purge_enable = true;
    cfg.stack_size = 8192;
    ESP_RETURN_ON_ERROR(httpd_start(&s_server, &cfg), TAG, "httpd");

    static const httpd_uri_t routes[] = {
        { .uri = "/",          .method = HTTP_GET,  .handler = h_index },
        { .uri = "/api/state", .method = HTTP_GET,  .handler = h_state },
        { .uri = "/api/cmd",   .method = HTTP_POST, .handler = h_cmd },
        { .uri = "/ws",        .method = HTTP_GET,  .handler = h_ws, .is_websocket = true },
    };
    for (size_t i = 0; i < sizeof routes / sizeof routes[0]; i++)
        httpd_register_uri_handler(s_server, &routes[i]);

    const esp_timer_create_args_t t = { .callback = push_timer, .name = "webui_push" };
    esp_timer_handle_t h;
    ESP_RETURN_ON_ERROR(esp_timer_create(&t, &h), TAG, "timer");
    esp_timer_start_periodic(h, WEBUI_PUSH_MS * 1000);
    ESP_LOGI(TAG, "http://%s.local/", net_hostname());
    return ESP_OK;
}
