idf_component_register(
    SRCS "show.c"
    INCLUDE_DIRS "include"
    REQUIRES countdown i2frame source xlr cdether net board esp_driver_gpio esp_timer
)
