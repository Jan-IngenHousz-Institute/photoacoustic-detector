/*
 * protocol.c - see protocol.h.
 *
 * Commands (plain text lines):
 *   id | status | selftest | ping | dump | start | stop | light on|off
 *   set freq <Hz> | set gain <dB> | set burst <N> | set heartbeat <s>
 *   set hpf 12|96|384|0 | set ch2 0|1 | bootsel | reset
 * Test build (ActoPulser):
 *   set channel a|b|c|d   pulse pin GP19..22 and DAC channel; light off, old channel to 0 mA
 *   set current <mA> | set duty <%>   of the active channel; current x duty <= 150 mA average
 *   set dac_mv <mV>       0..2500: the active channel's DAC voltage on the VDD reference, gain 1.
 *                         Limits off: no peak or average check, also for a later `set duty`.
 *                         `set current` or `set channel` puts the channel back under the limits.
 *   set micbias 0|1 | set input 1|2 | set zin 2500|10000|20000   pickup diagnostics
 *   adc_reset             software reset of the ADC (tests the once-a-second recovery)
 *   i2ctest               SDA/SCL line test and address scan (1.0.5), light off only
 * Replies are single JSON lines (type: id, status, selftest, ack, regs, error,
 * log) and unsolicited data / burst messages while streaming.
 */
#include "protocol.h"
#include "app.h"
#include "i2s_rx.h"
#include "lockin.h"
#include "modulator.h"
#include "dac.h"
#include "selftest.h"
#include "usb_io.h"

#include <ctype.h>
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "hardware/structs/io_bank0.h"
#include "hardware/structs/pads_bank0.h"
#include "hardware/structs/sysinfo.h"
#include "hardware/watchdog.h"
#include "pico/bootrom.h"
#include "pico/time.h"
#include "pico/unique_id.h"

#define MSG_MAX 16384

static char msg[MSG_MAX];
static size_t msg_len;

static const char *b(bool v) { return v ? "true" : "false"; }

static void json_escape(char *dst, size_t n, const char *src) {
    size_t o = 0;
    for (; *src && o + 2 < n; src++) {
        unsigned char c = (unsigned char)*src;
        if (c == '"' || c == '\\') {
            if (o + 3 >= n) break;
            dst[o++] = '\\';
            dst[o++] = (char)c;
        } else if (c < 0x20) {
            dst[o++] = ' ';
        } else {
            dst[o++] = (char)c;
        }
    }
    dst[o] = 0;
}

static void send_msg(usb_msg_kind_t kind) {
    usb_send(msg, msg_len, kind);
}

static void msg_printf(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(msg + msg_len, MSG_MAX - msg_len, fmt, ap);
    va_end(ap);
    if (n > 0) msg_len += (size_t)n < MSG_MAX - msg_len ? (size_t)n : MSG_MAX - msg_len - 1;
}

/* ---- outgoing messages ------------------------------------------------------- */

void proto_log(const char *level, const char *fmt, ...) {
    char text[200], esc[260];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(text, sizeof text, fmt, ap);
    va_end(ap);
    json_escape(esc, sizeof esc, text);
    msg_len = 0;
    msg_printf("{\"type\":\"log\",\"level\":\"%s\",\"msg\":\"%s\"}\n", level, esc);
    send_msg(USB_MSG_CTRL);
}

void proto_error(const char *fmt, ...) {
    char text[200], esc[260];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(text, sizeof text, fmt, ap);
    va_end(ap);
    json_escape(esc, sizeof esc, text);
    msg_len = 0;
    msg_printf("{\"type\":\"error\",\"msg\":\"%s\"}\n", esc);
    send_msg(USB_MSG_CTRL);
}

void proto_send_id(void) {
    char uid[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    pico_get_unique_board_id_string(uid, sizeof uid);
    msg_len = 0;
    msg_printf("{\"type\":\"id\",\"fw\":\"%s\",\"version\":\"%s\",\"proto\":%d,\"fs\":%d,\"block\":%d,"
               "\"bits\":16,\"adc_bits\":24,\"adc\":%s,\"driver\":\"vccs\",\"mod_pin\":%d,"
               "\"bclk_per_frame\":%d,\"fmin\":%.1f,\"fmax\":%.1f,\"sysclk_hz\":%lu,\"hpf_hz\":%d,"
               "\"adc_latency_samples\":%.1f,\"mod_edge_frames\":%.4f,\"table_len\":%d,"
               "\"uid\":\"%s\",\"reset_reason\":\"%s\",\"actopulser\":true,\"channel\":\"%c\",\"max_ma\":%d,\"max_avg_ma\":%d,"
               "\"max_mv\":%d,\"dac_vdd_mv\":%d}\n",
               FW_NAME, FW_VERSION, PROTO_VERSION, FS_HZ, BLOCK, b(app.adc_ok), (int)modulator_pin(),
               BCLK_PER_FRAME, F_MIN_HZ, F_MAX_HZ, (unsigned long)clock_get_hz(clk_sys),
               tlv320_hpf_hz(app.hpf_sel), ADC_LATENCY_SAMPLES, MOD_EDGE_FRAMES, TABLE_LEN,
               uid, app.wd_reboot ? "watchdog" : "power/reset", 'a' + app.channel, DAC_MAX_MA, DAC_MAX_AVG_MA,
               DAC_MAX_MV, DAC_VDD_MV);
    send_msg(USB_MSG_CTRL);
}

void proto_send_status(void) {
    const tlv320_status_t *s = &app.adc_status;
    char ratio[12];
    uint32_t w_entry, w_armed, arm_us;
    modulator_arm_debug(&w_entry, &w_armed, &arm_us);
    if (s->bclk_ratio > 0) snprintf(ratio, sizeof ratio, "%d", s->bclk_ratio);
    else snprintf(ratio, sizeof ratio, "\"invalid\"");
    msg_len = 0;
    msg_printf("{\"type\":\"status\",\"adc\":{\"mode\":\"%s\",\"ch1_on\":%s,\"ch2_on\":%s,\"fs\":\"%s\","
               "\"bclk_ratio\":%s,\"clock_ok\":%s,\"int_latch\":%u},\"adc_ok\":%s,\"freq\":%.4f,"
               "\"p_bclk\":%lu,\"gain_db\":%.1f,\"light\":%s,\"streaming\":%s,\"burst\":%lu,"
               "\"heartbeat_s\":%lu,\"seq\":%lu,\"overruns\":%lu,\"blocks_skipped\":%lu,"
               "\"i2c_errors\":%lu,\"tx_drop_burst\":%lu,\"tx_drop_data\":%lu,\"mod_sync\":\"%s\","
               "\"mod_seq\":%lu,\"block_period_us\":%lu,\"uptime_s\":%lu,\"hpf_hz\":%d,\"ch2\":%s,"
               "\"sysclk_hz\":%lu,\"mod_w_entry\":%lu,\"mod_w_armed\":%lu,\"mod_arm_us\":%lu,\"channel\":\"%c\",\"mod_pin\":%u,\"current_ma\":%d,\"duty\":%.1f,\"micbias\":%s,\"input\":%d,\"zin\":%d,"
               "\"dac_mv\":%d,\"dac_ref\":\"%s\",\"adc_recoveries\":%lu,\"i2c_recoveries\":%lu,"
               "\"i2c_lines\":\"%s\"}\n",
               s->mode ? s->mode : "?", b(s->ch1_on), b(s->ch2_on), s->fs ? s->fs : "?", ratio,
               b(s->clock_ok), s->int_latch, b(app.adc_ok), app.freq, (unsigned long)app.p_bclk,
               app.gain_db, b(app.light), b(app.streaming), (unsigned long)app.burst_every,
               (unsigned long)app.heartbeat_s, (unsigned long)app.seq, (unsigned long)i2s_overruns(),
               (unsigned long)app.blocks_skipped, (unsigned long)app.adc.i2c_errors,
               (unsigned long)usb_drop_burst(), (unsigned long)usb_drop_data(), modulator_sync_str(),
               (unsigned long)app.mod_seq, (unsigned long)i2s_block_period_us(),
               (unsigned long)((time_us_64() - app.t0_us) / 1000000), tlv320_hpf_hz(app.hpf_sel),
               b(app.ch2), (unsigned long)clock_get_hz(clk_sys), (unsigned long)w_entry,
               (unsigned long)w_armed, (unsigned long)arm_us, 'a' + app.channel, modulator_pin(),
               dac_ma(app.channel), modulator_duty() / 10.0, b(app.micbias), app.in_slot + 1, app.zin_ohm,
               dac_mv(app.channel), dac_vdd_ref(app.channel) ? "vdd" : "int",
               (unsigned long)app.adc_recoveries, (unsigned long)app.i2c_recoveries, app.i2c_lines);
    send_msg(USB_MSG_CTRL);
}

void proto_send_data(uint32_t seq, uint64_t t_us) {
    const lockin_result_t *r = &app.last;
    msg_len = 0;
    msg_printf("{\"type\":\"data\",\"seq\":%lu,\"t\":%lu,\"i\":%.1f,\"q\":%.1f,\"amp\":%.7g,"
               "\"amp_db\":%.2f,\"ph\":%.3f,\"rms\":%.7g,\"rms_db\":%.2f,\"peak\":%ld,\"ovl\":%s,"
               "\"clk\":%s,\"freq\":%.4f,\"light\":%s,\"gain\":%.1f,\"dc\":%.7g,\"mod_seq\":%lu,"
               "\"t_us\":%llu}\n",
               (unsigned long)seq, (unsigned long)((t_us - app.t0_us) / 1000), r->i, r->q, r->amp,
               dbfs(r->amp), r->ph_deg, r->rms, dbfs(r->rms), (long)r->peak16, b(r->ovl),
               b(app.adc_status.clock_ok), app.freq, b(app.light), app.gain_db, r->dc,
               (unsigned long)app.mod_seq, (unsigned long long)t_us);
    send_msg(USB_MSG_DATA);
}

static const char b64chars[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/* Left slot of every frame as int16 (top 16 bits of the 24-bit sample), base64. */
void proto_send_burst(uint32_t seq, const int32_t *frames) {
    msg_len = 0;
    msg_printf("{\"type\":\"burst\",\"seq\":%lu,\"n\":%d,\"fs\":%d,\"p_bclk\":%lu,\"ph0\":%.6f,\"b64\":\"",
               (unsigned long)seq, BLOCK, FS_HZ, (unsigned long)app.li.p, app.li.ph0);
    char *o = msg + msg_len;
    uint8_t bytes[6];
    for (uint32_t n = 0; n < BLOCK; n += 3) {          /* 3 samples = 6 bytes = 8 chars */
        for (int k = 0; k < 3; k++) {
            int16_t v = (int16_t)(frames[2 * (n + k)] >> 16);
            bytes[2 * k] = (uint8_t)(v & 0xFF);
            bytes[2 * k + 1] = (uint8_t)((v >> 8) & 0xFF);
        }
        for (int k = 0; k < 6; k += 3) {
            uint32_t t = ((uint32_t)bytes[k] << 16) | ((uint32_t)bytes[k + 1] << 8) | bytes[k + 2];
            *o++ = b64chars[(t >> 18) & 63];
            *o++ = b64chars[(t >> 12) & 63];
            *o++ = b64chars[(t >> 6) & 63];
            *o++ = b64chars[t & 63];
        }
    }
    msg_len = (size_t)(o - msg);
    msg_printf("\"}\n");
    send_msg(USB_MSG_BURST);
}

/* ---- self-test list --------------------------------------------------------- */

static bool st_first;

void proto_selftest_begin(void) {
    msg_len = 0;
    msg_printf("{\"type\":\"selftest\",\"results\":[");
    st_first = true;
}

void proto_selftest_add(const char *name, const char *status, const char *detail) {
    char esc[300];
    json_escape(esc, sizeof esc, detail ? detail : "");
    msg_printf("%s{\"name\":\"%s\",\"status\":\"%s\",\"detail\":\"%s\"}", st_first ? "" : ",", name, status, esc);
    st_first = false;
}

void proto_selftest_end(void) {
    msg_printf("]}\n");
    send_msg(USB_MSG_CTRL);
}

/* ---- commands --------------------------------------------------------------- */

static void ack_bool(const char *key, bool v) {
    msg_len = 0;
    msg_printf("{\"type\":\"ack\",\"key\":\"%s\",\"value\":%s}\n", key, b(v));
    send_msg(USB_MSG_CTRL);
}

static void ack_uint(const char *key, uint32_t v) {
    msg_len = 0;
    msg_printf("{\"type\":\"ack\",\"key\":\"%s\",\"value\":%lu}\n", key, (unsigned long)v);
    send_msg(USB_MSG_CTRL);
}

static bool streq_ci(const char *a, const char *lower) {
    for (; *a && *lower; a++, lower++)
        if (tolower((unsigned char)*a) != *lower) return false;
    return *a == 0 && *lower == 0;
}

static bool is_on(const char *val) {
    return streq_ci(val, "1") || streq_ci(val, "on") || streq_ci(val, "true");
}

/* ADC channel 2 on the right I2S slot. ASI_CH2 resets to "left slot 1", which does not
 * exist with 32-bit slots in a 64-bit frame, so it is moved to right slot 0 here. */
static bool enable_ch2(bool on) {
    bool ok = true;
    if (on) {
        ok &= tlv320_write(&app.adc, TLV_ASI_CH2, 0x20);
        ok &= tlv320_config_channel(&app.adc, 2, false, 2500);
        ok &= tlv320_set_gain(&app.adc, 2, app.gain_db);
        ok &= tlv320_set_volume(&app.adc, 2, 0);
    }
    ok &= tlv320_enable_channels(&app.adc, true, on);
    if (ok) app.ch2 = on;
    return ok;
}

static void cmd_set(const char *key, const char *val) {
    if (streq_ci(key, "freq")) {
        double f = strtod(val, NULL);
        if (!(f >= F_MIN_HZ && f <= F_MAX_HZ)) {
            proto_error("freq %.0f..%.0f Hz", F_MIN_HZ, F_MAX_HZ);
            return;
        }
        app_set_period((uint32_t)lround((double)BCLK_HZ / f));
        msg_len = 0;
        msg_printf("{\"type\":\"ack\",\"key\":\"freq\",\"value\":%.4f,\"p_bclk\":%lu}\n", app.freq,
                   (unsigned long)app.p_bclk);
        send_msg(USB_MSG_CTRL);
    } else if (streq_ci(key, "gain")) {
        double g = strtod(val, NULL);
        int code = (int)lround(g * 2.0);
        if (!app.adc_ok) { proto_error("gain: no ADC"); return; }
        if (code < 0 || code > 84) { proto_error("gain 0..42 dB"); return; }
        app.gain_db = code / 2.0f;
        if (!tlv320_set_gain(&app.adc, 1, app.gain_db)) { proto_error("gain: I2C write failed"); return; }
        if (app.ch2) tlv320_set_gain(&app.adc, 2, app.gain_db);
        msg_len = 0;
        msg_printf("{\"type\":\"ack\",\"key\":\"gain\",\"value\":%.1f}\n", app.gain_db);
        send_msg(USB_MSG_CTRL);
    } else if (streq_ci(key, "duty")) {
        double d = strtod(val, NULL);
        long pm = lround(d * 10.0);
        if (pm < 10 || pm > 500) { proto_error("duty 1..50 %%"); return; }
        if (!dac_vdd_ref(app.channel) && (long)dac_ma(app.channel) * pm > (long)DAC_MAX_AVG_MA * 1000) {
            proto_error("duty: %d mA x %.1f %% exceeds %d mA average (MOSFET heat)", dac_ma(app.channel), pm / 10.0,
                        DAC_MAX_AVG_MA);
            return;
        }
        modulator_set_duty((uint32_t)pm);
        if (app.light) modulator_request_start(app.p_bclk);
        msg_len = 0;
        msg_printf("{\"type\":\"ack\",\"key\":\"duty\",\"value\":%.1f}\n", pm / 10.0);
        send_msg(USB_MSG_CTRL);
    } else if (streq_ci(key, "current")) {
        long ma = strtol(val, NULL, 10);
        if (ma < 0 || ma > DAC_MAX_MA) { proto_error("current 0..%d mA", DAC_MAX_MA); return; }
        if (ma * (long)modulator_duty() > (long)DAC_MAX_AVG_MA * 1000) {
            proto_error("current: %ld mA x %.1f %% exceeds %d mA average (MOSFET heat)", ma, modulator_duty() / 10.0,
                        DAC_MAX_AVG_MA);
            return;
        }
        uint16_t code;
        if (!dac_set_ma(app.channel, (int)ma, &code)) { proto_error("current: DAC write/read-back failed"); return; }
        msg_len = 0;
        msg_printf("{\"type\":\"ack\",\"key\":\"current\",\"value\":%ld,\"code\":%u,\"duty\":%.1f,"
                   "\"channel\":\"%c\"}\n", ma, code, modulator_duty() / 10.0, 'a' + app.channel);
        send_msg(USB_MSG_CTRL);
    } else if (streq_ci(key, "dac_mv")) {
        char *end;
        double v = strtod(val, &end);
        long mv = lround(v);
        if (end == val || mv < 0 || mv > DAC_MAX_MV) { proto_error("dac_mv 0..%d mV", DAC_MAX_MV); return; }
        uint16_t code;
        if (!dac_set_mv(app.channel, (int)mv, &code)) { proto_error("dac_mv: DAC write/read-back failed"); return; }
        msg_len = 0;
        msg_printf("{\"type\":\"ack\",\"key\":\"dac_mv\",\"value\":%ld,\"code\":%u,\"mv_out\":%d,\"ma\":%d,"
                   "\"vref\":\"vdd\",\"vdd_mv\":%d,\"duty\":%.1f,\"channel\":\"%c\"}\n", mv, code,
                   dac_mv(app.channel), dac_ma(app.channel), DAC_VDD_MV, modulator_duty() / 10.0, 'a' + app.channel);
        send_msg(USB_MSG_CTRL);
    } else if (streq_ci(key, "channel")) {
        int ch = -1;
        if (val[0] && !val[1]) {
            int c = tolower((unsigned char)val[0]);
            if (c >= 'a' && c < 'a' + N_CHANNELS) ch = c - 'a';
        }
        if (ch < 0) { proto_error("channel a..d"); return; }
        if (ch != app.channel) {
            app_set_light(false);
            if (!dac_set_ma(app.channel, 0, NULL)) { proto_error("channel: DAC write/read-back failed"); return; }
            if (!modulator_set_pin(PIN_PULSE_A + (unsigned)ch)) { proto_error("channel: modulator busy"); return; }
            app.channel = ch;
        }
        msg_len = 0;
        msg_printf("{\"type\":\"ack\",\"key\":\"channel\",\"value\":\"%c\",\"pin\":%u,\"current\":%d,"
                   "\"duty\":%.1f,\"light\":%s}\n", 'a' + app.channel, modulator_pin(), dac_ma(app.channel),
                   modulator_duty() / 10.0, b(app.light));
        send_msg(USB_MSG_CTRL);
    } else if (streq_ci(key, "micbias")) {
        bool on = is_on(val);
        if (!app.adc_ok) { proto_error("micbias: no ADC"); return; }
        if (!tlv320_power_up(&app.adc, on, true, true)) { proto_error("micbias: I2C write failed"); return; }
        app.micbias = on;
        ack_bool("micbias", on);
    } else if (streq_ci(key, "input")) {
        long n = strtol(val, NULL, 10);
        if (n != 1 && n != 2) { proto_error("input 1|2"); return; }
        if (!app.adc_ok) { proto_error("input: no ADC"); return; }
        if (n == 2 && !app.ch2 && !enable_ch2(true)) { proto_error("input: I2C write failed"); return; }
        app.in_slot = (int)n - 1;
        ack_uint("input", (uint32_t)n);
    } else if (streq_ci(key, "zin")) {
        long ohm = strtol(val, NULL, 10);
        if (ohm != 2500 && ohm != 10000 && ohm != 20000) { proto_error("zin 2500|10000|20000"); return; }
        if (!app.adc_ok) { proto_error("zin: no ADC"); return; }
        bool ok = tlv320_write(&app.adc, TLV_PWR_CFG, 0x00);      /* channel configuration: powered down */
        ok &= tlv320_config_channel(&app.adc, 1, false, (int)ohm);
        ok &= tlv320_power_up(&app.adc, app.micbias, true, true);
        if (!ok) { proto_error("zin: I2C write failed"); return; }
        app.zin_ohm = (int)ohm;
        ack_uint("zin", (uint32_t)ohm);
    } else if (streq_ci(key, "burst")) {
        long n = strtol(val, NULL, 10);
        app.burst_every = n < 0 ? 0 : (uint32_t)n;
        ack_uint("burst", app.burst_every);
    } else if (streq_ci(key, "heartbeat")) {
        long n = strtol(val, NULL, 10);
        app.heartbeat_s = n < 0 ? 0 : (uint32_t)n;
        ack_uint("heartbeat", app.heartbeat_s);
    } else if (streq_ci(key, "hpf")) {
        long hz = strtol(val, NULL, 10);
        int sel = hz == 12 ? 1 : hz == 96 ? 2 : hz == 384 ? 3 : hz == 0 ? 0 : -1;
        if (sel < 0) { proto_error("hpf 12|96|384|0"); return; }
        if (!app.adc_ok) { proto_error("hpf: no ADC"); return; }
        if (!tlv320_set_hpf(&app.adc, sel)) { proto_error("hpf: I2C write failed"); return; }
        app.hpf_sel = sel;
        ack_uint("hpf", (uint32_t)tlv320_hpf_hz(sel));
    } else if (streq_ci(key, "ch2")) {
        bool on = is_on(val);
        if (!app.adc_ok) { proto_error("ch2: no ADC"); return; }
        if (!on && app.in_slot) { proto_error("ch2: in use (set input 1 first)"); return; }
        if (!enable_ch2(on)) { proto_error("ch2: I2C write failed"); return; }
        ack_bool("ch2", on);
    } else {
        proto_error("unknown key %s", key);
    }
}

/* ---- test build: I2C line test and address scan ---------------------------------------------
 * For a board on which every I2C device is silent. Four checks, none of which writes to a device:
 *  1. Idle level against the pad's own pull-down (50 to 80 k). The firmware never enables a pad
 *     pull-up, so a line that reads high has an external pull-up and the MCU pin reaches the bus.
 *  2. One line pulled low (open drain) while the other is read. A line that follows is shorted to
 *     it: SDA and SCL are neighbours on the MCU package.
 *  3. Time to rise after release. Under 1 us with the 1.5 k pull-ups, far longer through leakage.
 *  4. One byte read from every address 0x08 to 0x77, three ways: bit-banged on the pins, then by
 *     the I2C peripheral at 400 kHz and at 100 kHz.
 *  5. The two lines recorded during one peripheral transfer to the DAC and one to the ADC.
 * The PULSE and LDAC pins are only read. A bus that hangs makes the scans take up to 0.4 s, so
 * audio blocks are skipped: light off only. */
static const char *pull_str(uint pin) {
    bool u = gpio_is_pulled_up(pin), d = gpio_is_pulled_down(pin);
    return u && d ? "both" : u ? "up" : d ? "down" : "none";
}

static uint32_t line_rise(uint pin, uint32_t *us) {
    gpio_set_dir(pin, GPIO_OUT);                    /* output latch is 0: pulls the line low */
    sleep_us(20);
    uint64_t t0 = time_us_64();
    gpio_set_dir(pin, GPIO_IN);
    uint32_t n = 0;
    while (!gpio_get(pin) && n < 200000) n++;
    *us = (uint32_t)(time_us_64() - t0);
    return n;
}

static void i2c_scan(const char *name, uint baud) {
    int timeouts = 0, found = 0;
    watchdog_update();
    i2c_set_baudrate(i2c0, baud);
    msg_printf(",\"%s\":{\"found\":[", name);
    for (int a = 0x08; a <= 0x77; a++) {
        uint8_t v;
        int r = i2c_read_timeout_us(i2c0, (uint8_t)a, &v, 1, false, 1500);
        if (r == 1) msg_printf("%s\"0x%02X\"", found++ ? "," : "", a);
        else if (r == PICO_ERROR_TIMEOUT) timeouts++;
    }
    msg_printf("],\"timeouts\":%d}", timeouts);
    watchdog_update();
}

/* One bit-banged clock at about 80 kHz. SCL is low on entry and on exit. False when SCL stays low
 * for 300 us after its release: a device, or a fault, holds it. */
static bool bb_clock(uint sda, uint scl, int *sda_level) {
    gpio_set_dir(scl, GPIO_IN);
    uint32_t t0 = time_us_32();
    while (!gpio_get(scl))
        if (time_us_32() - t0 > 300) return false;
    sleep_us(3);
    *sda_level = gpio_get(sda);
    sleep_us(2);
    gpio_set_dir(scl, GPIO_OUT);
    sleep_us(2);
    return true;
}

/* Bit-banged read of one byte from addr, without the I2C peripheral: START, address + R, the ACK
 * bit, then (if acknowledged) eight data clocks, a NACK and STOP. Returns true on ACK. *hung is
 * the clock number at which SCL stayed low, or -1. *conflicts counts address bits sent as 1 that
 * read back 0, which means something else pulls SDA low. */
static bool bb_probe(uint sda, uint scl, uint8_t addr, int *hung, int *conflicts) {
    uint8_t byte = (uint8_t)((addr << 1) | 1);
    int v = 1;
    bool ack = false;
    *hung = -1;
    gpio_set_dir(sda, GPIO_OUT);                    /* START */
    sleep_us(5);
    gpio_set_dir(scl, GPIO_OUT);
    sleep_us(3);
    for (int i = 0; i < 8; i++) {
        bool bit = byte & (0x80 >> i);
        gpio_set_dir(sda, bit ? GPIO_IN : GPIO_OUT);
        sleep_us(3);
        if (!bb_clock(sda, scl, &v)) { *hung = i; goto stop; }
        if (bit && !v) (*conflicts)++;
    }
    gpio_set_dir(sda, GPIO_IN);                     /* released for the ACK bit */
    sleep_us(3);
    if (!bb_clock(sda, scl, &v)) { *hung = 8; goto stop; }
    ack = !v;
    if (ack) {
        for (int i = 0; i < 9; i++) {               /* the data byte, then NACK: SDA stays released */
            sleep_us(3);
            if (!bb_clock(sda, scl, &v)) { *hung = 9 + i; goto stop; }
        }
    }
stop:
    gpio_set_dir(sda, GPIO_OUT);                    /* STOP: SDA rises while SCL is high */
    sleep_us(3);
    gpio_set_dir(scl, GPIO_IN);
    sleep_us(5);
    gpio_set_dir(sda, GPIO_IN);
    sleep_us(5);
    return ack;
}

/* One transfer by the I2C peripheral at 100 kHz (read one byte from addr), with every change of
 * the two lines recorded for 1.5 ms: bit 0 = SDA, bit 1 = SCL, so 3 is both high. Shows where a
 * transfer that times out stops. */
_Static_assert(PIN_ADC_SCL == PIN_ADC_SDA + 1, "i2c_trace reads SDA and SCL as two neighbouring bits");
static void i2c_trace(uint8_t addr) {
    enum { MAXEV = 48 };
    uint16_t ev_t[MAXEV];
    uint8_t ev_v[MAXEV];
    int n = 0;
    i2c_hw_t *hw = i2c_get_hw(i2c0);
    watchdog_update();
    i2c_set_baudrate(i2c0, 100 * 1000);
    hw->enable = 0;
    hw->tar = addr;
    hw->enable = 1;
    uint32_t first = (gpio_get_all() >> PIN_ADC_SDA) & 3, last = first;
    uint32_t t0 = time_us_32(), t;
    hw->data_cmd = I2C_IC_DATA_CMD_STOP_BITS | I2C_IC_DATA_CMD_CMD_BITS;
    while ((t = time_us_32() - t0) < 1500) {
        uint32_t now = (gpio_get_all() >> PIN_ADC_SDA) & 3;
        if (now != last && n < MAXEV) {
            ev_t[n] = (uint16_t)t;
            ev_v[n] = (uint8_t)now;
            n++;
        }
        last = now;
    }
    uint32_t status = hw->status, raw = hw->raw_intr_stat, abrt = hw->tx_abrt_source;
    uint32_t txflr = hw->txflr, rxflr = hw->rxflr;
    uint32_t con = hw->con, en = hw->enable, en_st = hw->enable_status, tar = hw->tar;
    uint32_t io_sda = io_bank0_hw->io[PIN_ADC_SDA].ctrl, io_scl = io_bank0_hw->io[PIN_ADC_SCL].ctrl;
    uint32_t st_sda = io_bank0_hw->io[PIN_ADC_SDA].status, st_scl = io_bank0_hw->io[PIN_ADC_SCL].status;
    (void)hw->clr_tx_abrt;
    msg_printf(",\"trace_0x%02X\":{\"start\":%lu,\"t_us\":[", addr, (unsigned long)first);
    for (int i = 0; i < n; i++) msg_printf("%s%u", i ? "," : "", ev_t[i]);
    msg_printf("],\"lines\":[");
    for (int i = 0; i < n; i++) msg_printf("%s%u", i ? "," : "", ev_v[i]);
    msg_printf("],\"end\":%lu,\"status\":%lu,\"raw_intr\":%lu,\"abrt_source\":%lu,\"txflr\":%lu,\"rxflr\":%lu,"
               "\"con\":%lu,\"enable\":%lu,\"enable_status\":%lu,\"tar\":%lu,"
               "\"io_ctrl\":[%lu,%lu],\"io_status\":[%lu,%lu]}",
               (unsigned long)last, (unsigned long)status, (unsigned long)raw, (unsigned long)abrt,
               (unsigned long)txflr, (unsigned long)rxflr, (unsigned long)con, (unsigned long)en,
               (unsigned long)en_st, (unsigned long)tar, (unsigned long)io_sda, (unsigned long)io_scl,
               (unsigned long)st_sda, (unsigned long)st_scl);
}

/* Does the I2C peripheral hear the lines? With its TX FIFO empty it stays passive. The IO
 * override then pulls SDA low and lets it go while SCL is high (a START, then a STOP) with the
 * pins still on the I2C function. A peripheral that receives its inputs flags START_DET (0x400)
 * and STOP_DET (0x200) in raw_intr. Also reports the timing registers, the pads and the chip. */
static void i2c_listen(void) {
    i2c_hw_t *hw = i2c_get_hw(i2c0);
    const uint sda = PIN_ADC_SDA, scl = PIN_ADC_SCL;
    i2c_set_baudrate(i2c0, 100 * 1000);             /* disables, sets the counts, enables */
    (void)hw->clr_intr;
    uint32_t raw0 = hw->raw_intr_stat;
    gpio_set_outover(sda, GPIO_OVERRIDE_LOW);
    gpio_set_oeover(sda, GPIO_OVERRIDE_HIGH);       /* SDA driven low */
    sleep_us(40);
    int sda_low = gpio_get(sda), scl_then = gpio_get(scl);
    uint32_t raw1 = hw->raw_intr_stat;
    gpio_set_oeover(sda, GPIO_OVERRIDE_NORMAL);     /* released */
    gpio_set_outover(sda, GPIO_OVERRIDE_NORMAL);
    sleep_us(40);
    uint32_t raw2 = hw->raw_intr_stat, status = hw->status;
    (void)hw->clr_intr;
    msg_printf(",\"listen\":{\"raw_before\":%lu,\"sda_forced_low\":{\"sda\":%d,\"scl\":%d,\"raw\":%lu},"
               "\"raw_after\":%lu,\"status\":%lu},"
               "\"periph\":{\"comp_type\":%lu,\"comp_version\":%lu,\"con\":%lu,\"ss_hcnt\":%lu,\"ss_lcnt\":%lu,"
               "\"fs_hcnt\":%lu,\"fs_lcnt\":%lu,\"spklen\":%lu,\"sda_hold\":%lu,\"pads\":[%lu,%lu]},"
               "\"chip\":{\"chip_id\":%lu,\"version\":%u,\"package_sel\":%lu}",
               (unsigned long)raw0, sda_low, scl_then, (unsigned long)raw1, (unsigned long)raw2,
               (unsigned long)status, (unsigned long)hw->comp_type, (unsigned long)hw->comp_version,
               (unsigned long)hw->con, (unsigned long)hw->ss_scl_hcnt, (unsigned long)hw->ss_scl_lcnt,
               (unsigned long)hw->fs_scl_hcnt, (unsigned long)hw->fs_scl_lcnt, (unsigned long)hw->fs_spklen,
               (unsigned long)hw->sda_hold, (unsigned long)pads_bank0_hw->io[sda],
               (unsigned long)pads_bank0_hw->io[scl], (unsigned long)sysinfo_hw->chip_id,
               (unsigned)rp2350_chip_version(), (unsigned long)sysinfo_hw->package_sel);
}

static void cmd_i2ctest(void) {
    if (app.light) { proto_error("i2ctest: switch the light off first"); return; }
    const uint sda = PIN_ADC_SDA, scl = PIN_ADC_SCL;
    const char *p_sda = pull_str(sda), *p_scl = pull_str(scl);
    bool sda_up = gpio_is_pulled_up(sda), sda_dn = gpio_is_pulled_down(sda);
    bool scl_up = gpio_is_pulled_up(scl), scl_dn = gpio_is_pulled_down(scl);

    gpio_init(scl);                                 /* SIO input, output latch 0. SCL first: the */
    gpio_init(sda);                                 /* peripheral must not see SDA fall alone */
    gpio_set_pulls(sda, false, true);               /* pad pull-down only */
    gpio_set_pulls(scl, false, true);
    sleep_us(200);
    int idle_sda = gpio_get(sda), idle_scl = gpio_get(scl);

    gpio_set_dir(scl, GPIO_OUT);                    /* SCL low, SDA released */
    sleep_us(50);
    int a_scl = gpio_get(scl), a_sda = gpio_get(sda);
    gpio_set_dir(scl, GPIO_IN);
    sleep_us(50);
    gpio_set_dir(sda, GPIO_OUT);                    /* SDA low, SCL released: a START ... */
    sleep_us(50);
    int b_sda = gpio_get(sda), b_scl = gpio_get(scl);
    gpio_set_dir(sda, GPIO_IN);                     /* ... and a STOP */
    sleep_us(50);

    uint32_t us_sda, us_scl;
    uint32_t n_scl = line_rise(scl, &us_scl);
    sleep_us(50);
    uint32_t n_sda = line_rise(sda, &us_sda);
    sleep_us(50);

    uint8_t bb_found[16];                           /* bit-banged scan, without the I2C peripheral */
    int bb_n = 0, bb_hung = 0, bb_hung_addr = 0, bb_hung_bit = -1, bb_conflicts = 0;
    for (int a = 0x08; a <= 0x77; a++) {
        int hung;
        if (bb_probe(sda, scl, (uint8_t)a, &hung, &bb_conflicts)) {
            if (bb_n < 16) bb_found[bb_n] = (uint8_t)a;
            bb_n++;
        }
        if (hung >= 0) {
            if (!bb_hung++) bb_hung_addr = a, bb_hung_bit = hung;
            sleep_us(200);
        }
    }
    int end_sda = gpio_get(sda), end_scl = gpio_get(scl);

    gpio_set_pulls(sda, sda_up, sda_dn);
    gpio_set_pulls(scl, scl_up, scl_dn);
    gpio_set_function(sda, GPIO_FUNC_I2C);
    gpio_set_function(scl, GPIO_FUNC_I2C);

    msg_len = 0;
    msg_printf("{\"type\":\"i2ctest\",\"sda_pin\":%u,\"scl_pin\":%u,\"pad_pulls\":{\"sda\":\"%s\",\"scl\":\"%s\"},"
               "\"idle_pulldown\":{\"sda\":%d,\"scl\":%d},\"scl_low\":{\"scl\":%d,\"sda\":%d},"
               "\"sda_low\":{\"sda\":%d,\"scl\":%d},"
               "\"rise\":{\"sda_us\":%lu,\"sda_polls\":%lu,\"scl_us\":%lu,\"scl_polls\":%lu},"
               "\"ldac\":%d,\"pulse_pins\":[%d,%d,%d,%d]",
               sda, scl, p_sda, p_scl, idle_sda, idle_scl, a_scl, a_sda, b_sda, b_scl,
               (unsigned long)us_sda, (unsigned long)n_sda, (unsigned long)us_scl, (unsigned long)n_scl,
               (int)gpio_get(DAC_PIN_LDAC), (int)gpio_get(PIN_PULSE_A), (int)gpio_get(PIN_PULSE_A + 1),
               (int)gpio_get(PIN_PULSE_A + 2), (int)gpio_get(PIN_PULSE_A + 3));
    msg_printf(",\"bitbang\":{\"found\":[");
    for (int i = 0; i < bb_n && i < 16; i++) msg_printf("%s\"0x%02X\"", i ? "," : "", bb_found[i]);
    msg_printf("],\"scl_hung\":%d,\"first_hung_addr\":\"0x%02X\",\"first_hung_clock\":%d,\"sda_conflicts\":%d,"
               "\"end\":{\"sda\":%d,\"scl\":%d}}",
               bb_hung, bb_hung_addr, bb_hung_bit, bb_conflicts, end_sda, end_scl);
    i2c_trace(DAC_ADDR);                            /* the peripheral as found ... */
    i2c_trace(TLV320_I2C_ADDR);
    i2c_listen();                                   /* ... then a STOP, which frees one stuck on "busy" */
    i2c_scan("scan_400k", 400 * 1000);
    i2c_scan("scan_100k", 100 * 1000);
    i2c_set_baudrate(i2c0, 400 * 1000);
    msg_printf("}\n");
    send_msg(USB_MSG_CTRL);
}

static void cmd_dump(void) {
    msg_len = 0;
    msg_printf("{\"type\":\"regs\",\"regs\":{");
    if (app.adc_ok) {
        for (int r = 0; r < 0x78; r++) {
            uint8_t v = 0;
            tlv320_read(&app.adc, (uint8_t)r, &v);
            msg_printf("%s\"0x%02X\":%u", r ? "," : "", r, v);
        }
    }
    msg_printf("}}\n");
    send_msg(USB_MSG_CTRL);
}

void proto_handle_line(const char *line) {
    app.last_cmd_us = time_us_64();
    char buf[256];
    strncpy(buf, line, sizeof buf - 1);
    buf[sizeof buf - 1] = 0;
    char *save = NULL;
    const char *tok[4] = {NULL, NULL, NULL, NULL};
    int nt = 0;
    for (char *t = strtok_r(buf, " \t", &save); t && nt < 4; t = strtok_r(NULL, " \t", &save)) tok[nt++] = t;
    if (!nt) return;
    const char *cmd = tok[0];

    if (streq_ci(cmd, "ping")) {
        return;
    } else if (streq_ci(cmd, "id")) {
        proto_send_id();
    } else if (streq_ci(cmd, "status")) {
        app_refresh_status();
        proto_send_status();
    } else if (streq_ci(cmd, "selftest")) {
        selftest_run();
    } else if (streq_ci(cmd, "start")) {
        app.streaming = true;
        ack_bool("stream", true);
    } else if (streq_ci(cmd, "stop")) {
        app.streaming = false;
        ack_bool("stream", false);
    } else if (streq_ci(cmd, "light")) {
        bool on = nt > 1 && is_on(tok[1]);
        app_set_light(on);
        ack_bool("light", app.light);
    } else if (streq_ci(cmd, "set") && nt >= 3) {
        cmd_set(tok[1], tok[2]);
    } else if (streq_ci(cmd, "dump")) {
        cmd_dump();
    } else if (streq_ci(cmd, "i2ctest")) {
        cmd_i2ctest();
    } else if (streq_ci(cmd, "bootsel")) {
        app_set_light(false);
        ack_bool("bootsel", true);
        usb_pump();
        sleep_ms(50);
        usb_pump();
        reset_usb_boot(0, 0);
    } else if (streq_ci(cmd, "adc_reset")) {          /* test build: software reset of the ADC, as a
                                                        * supply glitch would do; adc_watch() reconfigures it */
        if (!app.adc_ok) { proto_error("adc_reset: no ADC"); return; }
        tlv320_reset(&app.adc);
        ack_bool("adc_reset", true);
    } else if (streq_ci(cmd, "reset")) {
        app_set_light(false);
        ack_bool("reset", true);
        usb_pump();
        sleep_ms(50);
        usb_pump();
        watchdog_reboot(0, 0, 10);
    } else {
        proto_error("unknown command: %s", line);
    }
}
