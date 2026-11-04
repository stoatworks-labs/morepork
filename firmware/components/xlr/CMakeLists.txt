idf_component_register(
    SRCS "xlr.c"
    INCLUDE_DIRS "include"
    REQUIRES i2frame board esp_driver_uart esp_driver_gpio esp_adc esp_timer
)
