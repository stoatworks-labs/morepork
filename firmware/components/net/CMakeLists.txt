idf_component_register(
    SRCS "net.c"
    INCLUDE_DIRS "include"
    REQUIRES board esp_netif esp_event esp_eth esp_wifi esp_driver_gpio esp_driver_spi nvs_flash lwip
)
