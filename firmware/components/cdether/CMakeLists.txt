idf_component_register(
    SRCS "cdether.c"
    INCLUDE_DIRS "include"
    REQUIRES i2frame net lwip esp_timer
)
