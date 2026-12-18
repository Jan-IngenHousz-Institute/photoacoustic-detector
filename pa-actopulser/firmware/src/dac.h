/*
 * dac.h - ActoPulser MCP4728 (I2C0 0x60, shared with the ADC): DAC channel A..D sets
 * the LED current of channel a..d, I_sense = V_DAC / 2 ohm. Test build only.
 *
 * Two ways to set a channel, both at gain 1:
 *   dac_set_ma   internal 2.048 V reference, 0.5 mV steps; the protocol applies the limits.
 *   dac_set_mv   VDD reference (+3V3), 0.8 mV steps, up to DAC_MAX_MV; no limits. The output
 *                is only as accurate as the 3.3 V rail.
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define DAC_ADDR        0x60
#define DAC_PIN_LDAC    18
#define DAC_RSENSE      2.0f
#define DAC_VREF        2.048f      /* internal reference, gain 1: 0..2.048 V -> 0..1024 mA */
#define DAC_VDD_MV      3300        /* +3V3 from U5 (AP7312): the VDD reference */
#define DAC_MAX_MA      1000        /* LED continuous rating */
#define DAC_MAX_AVG_MA  150         /* peak x duty: keeps Q4 under ~1.1 W average at V+ = 9 V */
#define DAC_MAX_MV      2500        /* dac_set_mv: 1250 mA through 2 ohm */

bool dac_init(void);                            /* LDAC low, all four channels to 0 V */
bool dac_set_ma(int ch, int ma, uint16_t *code_out);
bool dac_set_mv(int ch, int mv, uint16_t *code_out);
bool dac_read_code(int ch, uint16_t *code);
int dac_ma(int ch);                             /* last setting of a channel, mA (voltage / 2 ohm) */
int dac_mv(int ch);                             /* last setting of a channel, mV at the DAC output */
bool dac_vdd_ref(int ch);                       /* last set with dac_set_mv: limits off */
