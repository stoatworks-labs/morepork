/*
 * board.h — Rev A pin map. The same map is hardware/rev-a/SCHEMATIC-PLAN.md §7
 * and hardware/rev-a/scripts/plan.py (from which the schematic is drawn and
 * checked): change all three together.
 *
 * Kept clear of GPIO3/45/46 (straps), 26–32 (module flash) and 33–37 (the
 * N16R8's octal PSRAM).
 */
#ifndef BOARD_H
#define BOARD_H

#define BOARD_PIN_BOOT          0
#define BOARD_PIN_VIN_SENSE     1   /* ADC1_CH0, 100k/12k from +VDC: DC in or USB-C PD, after the OR */
#define BOARD_PIN_IMON_A        2   /* ADC1_CH1 */
#define BOARD_PIN_IMON_B        4   /* ADC1_CH3 */
#define BOARD_PIN_OUT_A_EN      5   /* eFuse SHDN: high = powered; 47k down */
#define BOARD_PIN_OUT_B_EN      6
#define BOARD_PIN_OUT_A_FLT     7   /* low = eFuse fault */
#define BOARD_PIN_OUT_B_FLT     8
#define BOARD_PIN_ETH_INT       9
#define BOARD_PIN_ETH_CS        10
#define BOARD_PIN_ETH_MOSI      11
#define BOARD_PIN_ETH_SCLK      12
#define BOARD_PIN_ETH_MISO      13
#define BOARD_PIN_ETH_RST       14
#define BOARD_PIN_LED_STATUS    15
#define BOARD_PIN_OUT_B_TX      16  /* UART2 TX -> TRS3232E T2IN */
#define BOARD_PIN_OUT_A_TX      17  /* UART1 TX -> T1IN */
#define BOARD_PIN_IN_RX         18  /* UART1 RX <- R1OUT (XLR IN) */
#define BOARD_PIN_BTN_IDENTIFY  21  /* low while held */
#define BOARD_PIN_LED_NET       38
#define BOARD_PIN_NFC_GPO       39
#define BOARD_PIN_OUT_A_READBACK 40 /* UART2 RX <- R2OUT, via a DNP link */
#define BOARD_PIN_I2C_SDA       47
#define BOARD_PIN_I2C_SCL       48

/* VIN_SENSE divider: 100 kΩ over 12 kΩ. */
#define BOARD_VIN_DIV_NUM       112
#define BOARD_VIN_DIV_DEN       12

/* Outputs refuse to power above this, matching the eFuses' 16 V OVP cut-off
 * (SCHEMATIC-PLAN.md §3). The firmware check is the second line, not the
 * first: the eFuse cuts off on its own. */
#define BOARD_VIN_MAX_MV        16000
#define BOARD_VIN_MIN_MV        10500

/* TPS26600 IMON into 47 kΩ: 78.4 µA/A typical gain, so 3.69 V/A, read through
 * the 100 kΩ TI recommends. Below 50 mA the pin sits at its 2 µA offset,
 * 94 mV, so readings under the offset are zero, not a small current. Typical
 * figures (gain ±8.5 %): calibrate against a bench meter on Rev A. */
#define BOARD_IMON_MA_PER_V     271
#define BOARD_IMON_OFFSET_MV    94

#endif /* BOARD_H */
