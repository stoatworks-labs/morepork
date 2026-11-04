idf_component_register(
    SRCS "webui.c"
    INCLUDE_DIRS "include"
    EMBED_TXTFILES "www/index.html"
    REQUIRES esp_http_server esp_timer json lwip show net
)
