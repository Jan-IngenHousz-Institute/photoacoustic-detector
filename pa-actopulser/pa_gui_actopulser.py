"""
pa_gui_actopulser.py - the photoacoustic detector GUI (photoacoustic-detector/pc-gui/pa_gui.py)
with the controls of the ActoPulser test firmware: LED channel, current, duty, and a DAC voltage
that bypasses the current limits.

    python pa_gui_actopulser.py [--sim] [--check]        (or run_gui_actopulser.bat)

The stock GUI is used unchanged; this file only adds rows to its Excitation group and the
matching commands (`set channel`, `set current`, `set duty`, firmware >= 1.0.2 test;
`set dac_mv`, firmware >= 1.0.3 test). Rules it keeps:
  - the current starts at 0 mA on every connection and on every channel change;
  - current x duty stays under the firmware's average-current cap (channel MOSFET heat), so
    raising the duty lowers the current first;
  - "Override limits" sets the DAC voltage instead (0 to 2.5 V, VDD reference, gain x1) with no
    peak or average check. It is off at every connection, and turning it off brings the
    current back under the limits;
  - the current goes back to 0 mA on disconnect;
  - channel, current, duty and override are locked while a measurement runs.
Measurements and recorded sweeps land in photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt next to this file
(the folder the .bat starts in) and carry the drive settings in their header.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GUI_DIR = os.path.normpath(os.path.join(HERE, "..", "pc-gui"))
if not os.path.isfile(os.path.join(GUI_DIR, "pa_gui.py")):
    sys.exit("pa_gui.py not found in %s" % GUI_DIR)
sys.path.insert(0, GUI_DIR)

import pa_gui                                                       # noqa: E402
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QLabel, QSpinBox  # noqa: E402

PULSE_GPIO = {"a": 19, "b": 20, "c": 21, "d": 22}
DEFAULT_MAX_MA = 1000
DEFAULT_MAX_AVG_MA = 150
DEFAULT_MAX_MV = 2500
RSENSE = 2.0                                # ohm, I = V_DAC / RSENSE
WARN, ALARM = "#ef6c00", "#c62828"


class ActoPulserWindow(pa_gui.MainWindow):
    def __init__(self):
        self.ap_ok = False                  # connected firmware has the ActoPulser commands
        self.ap_max_ma = DEFAULT_MAX_MA
        self.ap_max_avg_ma = DEFAULT_MAX_AVG_MA
        self.ap_max_mv = None               # None: the firmware has no `set dac_mv`
        self.ap_vdd_mv = 3300
        self.ap_code = None                 # DAC code of the last dac_mv ack
        self.ap_cur_code = None             # DAC code of the last current ack
        super().__init__()
        self.setWindowTitle(self.windowTitle() + "  -  ActoPulser test build")

    # ------------------------------------------------------------------ UI --
    def _group_excitation(self):
        g = super()._group_excitation()
        g.setTitle("Excitation (ActoPulser channel)")
        f = g.layout()
        self.ch_combo = QComboBox()
        for ch, pin in PULSE_GPIO.items():
            self.ch_combo.addItem("%s  (PULSE%s, GP%d)" % (ch, ch, pin), ch)
        self.ch_combo.setCurrentIndex(2)
        self.ch_combo.setToolTip("Changing the channel switches the light off and sets the current to 0.")
        self.ch_combo.currentIndexChanged.connect(self.on_channel_changed)
        self.cur_spin = QSpinBox()
        self.cur_spin.setRange(0, DEFAULT_MAX_MA)
        self.cur_spin.setSingleStep(50)
        self.cur_spin.setSuffix(" mA")
        self.cur_spin.setKeyboardTracking(False)
        self.cur_spin.setToolTip("Peak LED current while the pulse is high (DAC voltage / 2 ohm). "
                                 "Starts at 0 mA on every connection.")
        self.cur_spin.valueChanged.connect(self.on_current_changed)
        self.duty_spin = QDoubleSpinBox()
        self.duty_spin.setRange(1, 50)
        self.duty_spin.setDecimals(1)
        self.duty_spin.setSingleStep(1)
        self.duty_spin.setSuffix(" %")
        self.duty_spin.setValue(15)
        self.duty_spin.setKeyboardTracking(False)
        self.duty_spin.setToolTip("High time of the pulse as a share of the modulation period.")
        self.duty_spin.valueChanged.connect(self.on_duty_changed)
        self.ovr_check = QCheckBox("Override limits: set the DAC voltage")
        self.ovr_check.setToolTip(
            "Sets the channel's DAC voltage directly, 0 to 2.5 V (VDD reference, gain x1); LED current = "
            "V / 2 ohm.\nNo peak or average current check: the channel MOSFET (SC-70) and the 2 ohm sense "
            "resistor can overheat.\nOff at every connection. Turning it off brings the current back under "
            "the limits.")
        self.ovr_check.toggled.connect(self.on_override_toggled)
        self.mv_spin = QDoubleSpinBox()
        self.mv_spin.setRange(0, DEFAULT_MAX_MV / 1000.0)
        self.mv_spin.setDecimals(3)
        self.mv_spin.setSingleStep(0.05)
        self.mv_spin.setSuffix(" V")
        self.mv_spin.setKeyboardTracking(False)
        self.mv_spin.setToolTip("DAC output while the pulse is high, set in 1 mV steps (the DAC itself has "
                                "3.3 V / 4096 = 0.8 mV steps, as accurate as the 3.3 V rail).")
        self.mv_spin.valueChanged.connect(self.on_mv_changed)
        self.drive_label = QLabel("")
        self.drive_label.setWordWrap(True)
        f.insertRow(0, "Channel", self.ch_combo)
        f.insertRow(1, "LED current", self.cur_spin)
        f.insertRow(2, "Duty", self.duty_spin)
        f.insertRow(3, self.ovr_check)
        f.insertRow(4, "DAC voltage", self.mv_spin)
        f.insertRow(5, self.drive_label)
        self.freq_spin.setToolTip("Pulse repetition rate. The period is a whole number of I2S bit clocks "
                                  "(64 per sample), so the frequency snaps to 3.072 MHz / P.")
        self.update_enabled()
        self.update_drive_label()
        return g

    def allowed_ma(self, duty):
        return int(min(self.ap_max_ma, self.ap_max_avg_ma * 100.0 / duty))

    def override(self):
        return self.ovr_check.isChecked()

    def drive_ma(self):
        """Peak current set-point: DAC voltage / 2 ohm with the override on, else the mA box."""
        return self.mv_spin.value() * 1000.0 / RSENSE if self.override() else float(self.cur_spin.value())

    def update_enabled(self):
        connected = self.dev.is_open()
        live = connected and self.ap_ok and not self.measuring()
        base = (live or not connected) and not self.measuring()   # offline the rows stay editable
        can_override = live and self.ap_max_mv is not None
        self.ch_combo.setEnabled(base)
        self.duty_spin.setEnabled(base)
        self.cur_spin.setEnabled(base and not self.override())
        self.ovr_check.setEnabled(can_override)
        self.mv_spin.setEnabled(can_override and self.override())

    def update_drive_label(self):
        duty = self.duty_spin.value()
        style = ""
        if not self.override():
            self.cur_spin.blockSignals(True)
            self.cur_spin.setMaximum(self.allowed_ma(duty))
            self.cur_spin.blockSignals(False)
            text = "average %.0f mA of %d mA allowed (max %d mA at this duty)" % (
                self.cur_spin.value() * duty / 100.0, self.ap_max_avg_ma, self.allowed_ma(duty))
        else:
            ma = self.drive_ma()
            avg = ma * duty / 100.0
            text = "limits off: %.0f mA peak, %.0f mA average (V / 2 ohm)" % (ma, avg)
            if self.ap_code is not None:
                text += ", DAC code %d" % self.ap_code
            style = "color:%s;" % WARN
            if ma > self.ap_max_ma or avg > self.ap_max_avg_ma:
                text += ". Above the %d mA peak / %d mA average the board was sized for" % (
                    self.ap_max_ma, self.ap_max_avg_ma)
                style = "color:%s;font-weight:bold;" % ALARM
        if self.dev.is_open() and self.fw and not self.ap_ok:
            text, style = "this firmware has no ActoPulser commands", ""
        self.drive_label.setText(text)
        self.drive_label.setStyleSheet(style)

    def set_quiet(self, widget, setter, value):
        widget.blockSignals(True)
        setter(value)
        widget.blockSignals(False)

    def override_off_quietly(self):
        self.set_quiet(self.ovr_check, self.ovr_check.setChecked, False)
        self.set_quiet(self.mv_spin, self.mv_spin.setValue, 0.0)
        self.ap_code = None

    # ------------------------------------------------------------- commands --
    def live(self):
        return self.dev.is_open() and self.ap_ok

    def on_channel_changed(self, *_):
        self.set_quiet(self.cur_spin, self.cur_spin.setValue, 0)
        self.set_quiet(self.mv_spin, self.mv_spin.setValue, 0.0)
        self.ap_code = None
        self.update_drive_label()
        if self.live():
            self.dev.send("set channel %s" % self.ch_combo.currentData())
        self.clear_history()

    def on_current_changed(self, *_):
        self.update_drive_label()
        if self.live():
            self.dev.send("set current %d" % self.cur_spin.value())
        self.reset_fft()
        self.reset_fold()

    def on_mv_changed(self, *_):
        self.ap_code = None
        self.update_drive_label()
        if self.live() and self.override():
            self.dev.send("set dac_mv %d" % round(self.mv_spin.value() * 1000))
        self.reset_fft()
        self.reset_fold()

    def on_override_toggled(self, on):
        duty = self.duty_spin.value()
        if on:                              # same drive, now as a voltage
            v = self.cur_spin.value() * RSENSE / 1000.0
            self.set_quiet(self.mv_spin, self.mv_spin.setValue, v)
            self.log("limits off: DAC voltage set directly, 0 to %.1f V, no peak or average current check"
                     % (self.mv_spin.maximum()), ALARM)
            cmd = "set dac_mv %d" % round(v * 1000)
        else:                               # back under the limits, lowered if needed
            ma = int(round(self.mv_spin.value() * 1000.0 / RSENSE))
            allowed = self.allowed_ma(duty)
            if ma > allowed:
                self.log("limits on: LED current lowered to %d mA (%d mA average at %.1f %% duty)" % (
                    allowed, self.ap_max_avg_ma, duty), WARN)
                ma = allowed
            else:
                self.log("limits on: %d mA" % ma)
            self.set_quiet(self.cur_spin, self.cur_spin.setMaximum, allowed)
            self.set_quiet(self.cur_spin, self.cur_spin.setValue, ma)
            self.ap_code = None
            cmd = "set current %d" % ma
        self.update_enabled()
        self.update_drive_label()
        if self.live():
            self.dev.send(cmd)
        self.reset_fft()
        self.reset_fold()

    def on_duty_changed(self, *_):
        duty = self.duty_spin.value()
        allowed = self.allowed_ma(duty)
        lowered = not self.override() and self.cur_spin.value() > allowed
        if lowered:                         # the firmware would refuse the duty: lower the current first
            self.set_quiet(self.cur_spin, self.cur_spin.setValue, allowed)
            self.log("LED current lowered to %d mA to stay under %d mA average at %.1f %% duty" % (
                allowed, self.ap_max_avg_ma, duty), WARN)
        self.update_drive_label()
        if self.live():
            if lowered:
                self.dev.send("set current %d" % allowed)
            self.dev.send("set duty %.1f" % duty)
        self.reset_fft()
        self.reset_fold()

    def push_all_settings(self):
        super().push_all_settings()
        if not self.ap_ok:
            return
        self.override_off_quietly()
        self.set_quiet(self.cur_spin, self.cur_spin.setValue, 0)
        d = self.dev
        d.send("set channel %s" % self.ch_combo.currentData())
        d.send("set current 0")
        d.send("set duty %.1f" % self.duty_spin.value())
        self.update_enabled()
        self.update_drive_label()

    # --------------------------------------------------------------- device --
    def on_ident(self, msg):
        self.ap_ok = bool(msg.get("actopulser"))
        self.ap_max_ma = int(msg.get("max_ma", DEFAULT_MAX_MA))
        self.ap_max_avg_ma = int(msg.get("max_avg_ma", DEFAULT_MAX_AVG_MA))
        self.ap_max_mv = msg.get("max_mv")
        self.ap_vdd_mv = int(msg.get("dac_vdd_mv", 3300))
        if self.ap_max_mv is not None:
            self.mv_spin.setMaximum(int(self.ap_max_mv) / 1000.0)
        self.override_off_quietly()
        super().on_ident(msg)               # calls push_all_settings
        if not self.ap_ok:
            self.log("this firmware is not the ActoPulser test build: channel, current and duty are not sent",
                     WARN)
        elif self.ap_max_mv is None:
            self.log("this firmware has no DAC voltage command: Override limits needs 1.0.3-actopulser-test",
                     WARN)
        self.update_enabled()
        self.update_drive_label()

    def on_connected(self, ok):
        super().on_connected(ok)
        if not ok:
            self.ap_ok = False
            self.override_off_quietly()
            self.update_enabled()
            self.update_drive_label()

    def on_ack(self, msg):
        super().on_ack(msg)
        k, v = msg.get("key"), msg.get("value")
        if k == "channel":
            i = self.ch_combo.findData(v)
            if i >= 0:
                self.set_quiet(self.ch_combo, self.ch_combo.setCurrentIndex, i)
            self.set_quiet(self.cur_spin, self.cur_spin.setValue, int(msg.get("current", 0)))
            self.log("channel %s on GP%s, %s mA" % (v, msg.get("pin"), msg.get("current")))
        elif k == "current":
            self.set_quiet(self.cur_spin, self.cur_spin.setValue, int(v))
            self.ap_cur_code = msg.get("code")
            self.log("channel %s: %d mA (DAC code %s) at %.1f %% duty" % (
                msg.get("channel"), int(v), msg.get("code"), msg.get("duty", 0.0)))
        elif k == "dac_mv":
            self.set_quiet(self.mv_spin, self.mv_spin.setValue, int(v) / 1000.0)
            self.ap_code = msg.get("code")
            self.log("channel %s: DAC %.3f V (code %s, VDD reference %.2f V) -> %s mA at %.1f %% duty, limits off"
                     % (msg.get("channel"), int(v) / 1000.0, msg.get("code"), msg.get("vdd_mv", 3300) / 1000.0,
                        msg.get("ma"), msg.get("duty", 0.0)), WARN)
        elif k == "duty":
            self.set_quiet(self.duty_spin, self.duty_spin.setValue, float(v))
        else:
            return
        self.update_drive_label()

    def toggle_connect(self):
        if self.live():
            self.dev.send("light off")
            self.dev.send("set current 0")
        super().toggle_connect()

    def closeEvent(self, ev):
        if self.live():
            self.dev.send("light off")
            self.dev.send("set current 0")
        super().closeEvent(ev)

    # ------------------------------------------------------ records, config --
    def set_run_lock(self, locked):
        super().set_run_lock(locked)
        self.update_enabled()

    def extra_metadata(self):
        over = self.override()
        ma, duty = self.drive_ma(), self.duty_spin.value()
        return [("actopulser drive", [
            ("channel", self.ch_combo.currentData()),
            ("pulse_gpio", PULSE_GPIO.get(self.ch_combo.currentData())),
            ("limits", "off (DAC voltage set directly)" if over else "on"),
            ("dac_v", round(self.mv_spin.value() if over else ma * RSENSE / 1000.0, 4)),
            ("dac_reference", "VDD %.2f V" % (self.ap_vdd_mv / 1000.0) if over else "internal 2.048 V"),
            ("dac_code", self.ap_code if over else self.ap_cur_code),
            ("sense_resistor_ohm", RSENSE),
            ("led_current_ma_peak", round(ma, 1)), ("duty_percent", duty),
            ("average_current_ma", round(ma * duty / 100.0, 1)),
            ("firmware_limits", "%d mA peak, %d mA average" % (self.ap_max_ma, self.ap_max_avg_ma))])]

    def config_dict(self):                  # the override is never saved: it starts off every time
        c = super().config_dict()
        c.update(ap_channel=self.ch_combo.currentData(), ap_duty=self.duty_spin.value())
        return c

    def apply_config(self, c):
        super().apply_config(c)
        i = self.ch_combo.findData(c.get("ap_channel", "c"))
        if i >= 0:
            self.ch_combo.setCurrentIndex(i)
        self.duty_spin.setValue(c.get("ap_duty", 15))


def main():
    pa_gui.MainWindow = ActoPulserWindow        # pa_gui.main() builds whatever this name holds
    pa_gui.main()


if __name__ == "__main__":
    main()
