/* ESP32 DevKit V1. UART0 only. No radio, motor or relay driver. */
#include "board.h"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_random.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static board_t board;
static line_t line;

static uint32_t millis(void)
{
    return (uint32_t)(esp_timer_get_time()/1000);
}

#ifdef CONFIG_SC_LED_BENCH
_Static_assert(CONFIG_SC_LED_PIN != CONFIG_SC_STOP_PIN && CONFIG_SC_LED_PIN != CONFIG_SC_PHOTO_PIN &&
               CONFIG_SC_STOP_PIN != CONFIG_SC_PHOTO_PIN, "Use separate bench pins");

static void init_board(uint32_t boot)
{
#ifdef CONFIG_SC_ALARM_BENCH
    ESP_ERROR_CHECK(gpio_set_level(GPIO_NUM_33, 0));
    ESP_ERROR_CHECK(gpio_set_direction(GPIO_NUM_33, GPIO_MODE_OUTPUT));
#endif
    ESP_ERROR_CHECK(gpio_set_level(CONFIG_SC_LED_PIN, 0));
    ESP_ERROR_CHECK(gpio_set_direction(CONFIG_SC_LED_PIN, GPIO_MODE_OUTPUT));
    gpio_config_t inputs = {.pin_bit_mask=(1ULL << CONFIG_SC_STOP_PIN) | (1ULL << CONFIG_SC_PHOTO_PIN),
                            .mode=GPIO_MODE_INPUT, .pull_up_en=GPIO_PULLUP_ENABLE};
    ESP_ERROR_CHECK(gpio_config(&inputs));
    board_init(&board, boot, CONFIG_SC_MAX_REPLY_MS, CONFIG_SC_LEASE_MS);
}

static void refresh(void)
{
    tick(&board, millis(), gpio_get_level(CONFIG_SC_STOP_PIN), !gpio_get_level(CONFIG_SC_PHOTO_PIN));
    ESP_ERROR_CHECK(gpio_set_level(CONFIG_SC_LED_PIN, board.state == ACTIVE));
#ifdef CONFIG_SC_ALARM_BENCH
    ESP_ERROR_CHECK(gpio_set_level(GPIO_NUM_33, board.alarm));
#endif
}
#else
static void init_board(uint32_t boot)
{
    board_init(&board, boot, SC_RESPONSE, SC_LEASE);
}

static void refresh(void)
{
    tick(&board, millis(), true, false);
}
#endif

static void transmit(char *bytes, int n)
{
    /* Never wait for space. A partial line fails CRC at the receiver. */
    if (n > 0) uart_tx_chars(UART_NUM_0, bytes, n);
}

void app_main(void)
{
    uint32_t boot = esp_random();
    init_board(boot);
    refresh();
    ESP_ERROR_CHECK(esp_task_wdt_add(NULL));
    const uart_config_t uart = {.baud_rate=115200, .data_bits=UART_DATA_8_BITS,
        .parity=UART_PARITY_DISABLE, .stop_bits=UART_STOP_BITS_1,
        .flow_ctrl=UART_HW_FLOWCTRL_DISABLE, .source_clk=UART_SCLK_DEFAULT};
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_0, &uart));
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 1024, 0, 0, NULL, 0));
    char bytes[64], out[SC_LINE];
    transmit(out, encode(out, (frame_t){'B', {boot}}));
    uint32_t diag = millis();
    for (;;) {
        refresh();
        int n = uart_read_bytes(UART_NUM_0, bytes, sizeof bytes, 0);
        for (int i = 0; i < n; ++i) {
            frame_t f;
            int complete = decode(&line, bytes[i], &f);
            if (complete < 0) ++board.rejected;
            if (complete != 1) continue;
            refresh();
            int size = receive(&board, millis(), f, out);
            refresh();
            transmit(out, size);
        }
        if (millis()-diag >= 1000) {
            diag = millis();
            transmit(out, encode(out, (frame_t){'D', {boot, board.rejected, board.expiries}}));
        }
        ESP_ERROR_CHECK(esp_task_wdt_reset());
        vTaskDelay(1);
    }
}
