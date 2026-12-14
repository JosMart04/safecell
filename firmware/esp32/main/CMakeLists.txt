idf_component_register(SRCS "main.c" "../../common/board.c" "../../common/wire.c"
    INCLUDE_DIRS "../../common"
    PRIV_REQUIRES esp_driver_uart esp_driver_gpio esp_timer esp_system esp_hw_support)
