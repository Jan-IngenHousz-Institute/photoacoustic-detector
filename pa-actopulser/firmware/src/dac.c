/*
 * dac.c - see dac.h. Same command bytes as ActoPulser firmware src/mcp4728.cpp:
 * multi-write 01000 DAC1 DAC0 UDAC=0 updates the input register only (no EEPROM).
 */
#include "dac.h"
#include <math.h>
#include "hardware/gpio.h"
#include "hardware/i2c.h"

#define TIMEOUT_US 5000

static uint16_t set_code[4];
static bool set_vdd[4];

/* Data bytes: [VREF PD1 PD0 Gx D11..D8] [D7..D0]. VREF 1 = internal, 0 = VDD; Gx 0 = gain 1. */
static bool write_code(int ch, uint16_t code, bool vdd) {
    uint8_t buf[3];
    buf[0] = (uint8_t)(0x40 | ((ch & 3) << 1));
    buf[1] = (uint8_t)((vdd ? 0x00 : 0x80) | ((code >> 8) & 0x0F));   /* PD normal, gain 1 */
    buf[2] = (uint8_t)(code & 0xFF);
    return i2c_write_timeout_us(i2c0, DAC_ADDR, buf, 3, false, TIMEOUT_US) == 3;
}

/* 24 bytes: per channel 3 bytes of DAC register, then 3 of EEPROM. */
static bool read_reg(int ch, uint16_t *code, bool *vdd) {
    uint8_t buf[24];
    if (i2c_read_timeout_us(i2c0, DAC_ADDR, buf, sizeof buf, false, TIMEOUT_US) != (int)sizeof buf) return false;
    const uint8_t *reg = buf + 6 * (ch & 3);
    *code = (uint16_t)(((reg[1] & 0x0F) << 8) | reg[2]);
    *vdd = (reg[1] & 0x80) == 0;
    return true;
}

bool dac_read_code(int ch, uint16_t *code) {
    bool vdd;
    return read_reg(ch, code, &vdd);
}

static bool set(int ch, uint16_t code, bool vdd) {
    if (!write_code(ch, code, vdd)) return false;
    uint16_t back;
    bool back_vdd;
    if (!read_reg(ch, &back, &back_vdd) || back != code || back_vdd != vdd) return false;
    set_code[ch & 3] = code;
    set_vdd[ch & 3] = vdd;
    return true;
}

bool dac_init(void) {
    gpio_init(DAC_PIN_LDAC);
    gpio_set_dir(DAC_PIN_LDAC, GPIO_OUT);
    gpio_put(DAC_PIN_LDAC, 0);
    bool ok = true;
    for (int ch = 0; ch < 4; ch++) ok &= write_code(ch, 0, false);
    for (int ch = 0; ch < 4; ch++) set_code[ch] = 0, set_vdd[ch] = false;
    return ok;
}

bool dac_set_ma(int ch, int ma, uint16_t *code_out) {
    if (ma < 0) ma = 0;
    if (ma > DAC_MAX_MA) ma = DAC_MAX_MA;
    long code = lroundf((float)ma * 1e-3f * DAC_RSENSE / DAC_VREF * 4096.0f);
    if (code > 4095) code = 4095;
    if (!set(ch, (uint16_t)code, false)) return false;
    if (code_out) *code_out = (uint16_t)code;
    return true;
}

bool dac_set_mv(int ch, int mv, uint16_t *code_out) {
    if (mv < 0) mv = 0;
    if (mv > DAC_MAX_MV) mv = DAC_MAX_MV;
    long code = lround((double)mv / DAC_VDD_MV * 4096.0);
    if (code > 4095) code = 4095;
    if (!set(ch, (uint16_t)code, true)) return false;
    if (code_out) *code_out = (uint16_t)code;
    return true;
}

int dac_mv(int ch) {
    double full = set_vdd[ch & 3] ? DAC_VDD_MV : DAC_VREF * 1000.0;
    return (int)lround(set_code[ch & 3] * full / 4096.0);
}

int dac_ma(int ch) { return (int)lround(dac_mv(ch) / DAC_RSENSE); }

bool dac_vdd_ref(int ch) { return set_vdd[ch & 3]; }
