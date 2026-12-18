"""
test_measurement.py - test of the recorded FFT measurement (Measurement box: Name, FFT length, Averages, Run)
against the simulated detector, no hardware needed.

    pc-gui\\.venv\\Scripts\\python.exe pc-gui\\test_measurement.py

First without the GUI: the day folder and the numbering (existing files that start with a number count), the
FftRecord's start rule, frame count, spectrum amplitude, a gap in the sample stream, a setting that changes
mid-run, and a file written and read back. Then the real GUI off-screen in a temporary folder with pa_sim's
detector, 10x faster than real time: a complete run (file, header, spectrum, blocks, samples, the FFT tab,
the locked controls), the next number for the next run, a sweep record in the same numbering, Abort, LIGHT
OFF, a dark run, an empty name, and closing the window during a run. Prints PASS/FAIL per check; exit code 0
when everything passes.
"""
import base64
import math
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("PA_SIM_SPEED", "10")
WORK = tempfile.mkdtemp(prefix="pa-measurement-test-")
os.chdir(WORK)                                  # the data folder is created in the launch folder

import numpy as np                              # noqa: E402
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox   # noqa: E402

import pa_gui                                   # noqa: E402
import pa_limits                                # noqa: E402
import pa_record                                # noqa: E402
import pa_sim                                   # noqa: E402

failures = []


def check(ok, what):
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        failures.append(what)
    return ok


def touch(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").close()


# ------------------------------------------------------------------ numbering
base = os.path.join(WORK, "numbering")
check(pa_record.next_number(os.path.join(base, "missing")) == 1, "next_number of a missing folder is 1")
for n in ("01_redLED.csv", "03_swir.json", "notes.txt", "x_12.txt", ".record-1.tmp", "7days.txt"):
    touch(os.path.join(base, n))
check(pa_record.next_number(base) == 4, "next_number counts 01_ and 03_, not notes.txt, x_12, .tmp or 7days")
touch(os.path.join(base, "004_leaf.txt"))
check(pa_record.next_number(base) == 5, "next_number after 004_leaf.txt is 5")
t = time.mktime((2026, 12, 17, 23, 59, 0, 0, 0, -1))
check(pa_record.day_folder(base, t) == os.path.join(base, "261217"), "day folder YYMMDD: 261217")
k, p = pa_record.numbered_path(WORK, "leaf A", t)
check(k == 1 and p == os.path.join(WORK, "261217", "001_leaf A.txt"), "numbered_path: 261217/001_leaf A.txt")
touch(p)
k2, p2 = pa_record.free_path(p)
check(k2 == 2 and os.path.basename(p2) == "002_leaf A.txt", "free_path renumbers a name that exists: 002_leaf A.txt")
check(pa_record.free_path(p2) == (None, p2), "free_path keeps a free name")

# ------------------------------------------------------------------ FftRecord without the GUI
GAIN = 12.0


def sim_at(f, light=True):
    sim = pa_sim.SimSerial(speed=1)
    sim.close()                                  # no thread: blocks on demand
    sim.p, sim.freq = pa_limits.snap_frequency(f)
    sim.light, sim.gain = light, GAIN
    return sim


def feed(rec, sim, n, drop=()):
    """n blocks from the simulator into rec; bursts of the blocks numbered in drop are lost. Returns the
    first reason add_block gave, or None."""
    for _ in range(n):
        d, b = sim.make_block()
        why = rec.add_block(d)
        if why:
            return why
        if d["seq"] not in drop:
            rec.add_burst(np.frombuffer(base64.b64decode(b["b64"]), "<i2"), b)
        if rec.done():
            return None
    return None


cal = pa_limits.Calibration()
sim = sim_at(2500.0)
expect = {"light": True, "freq": sim.freq, "gain": GAIN}
rec = pa_record.FftRecord("unit", os.path.join(WORK, "unit.txt"), [("note", [("k", "v")])], cal, 4, 9, 7, expect)
check(rec.progress()[0] == 0.0 and abs(rec.progress()[1] - 2.0) < 1e-9,
      "progress before the start: 0, 2.0 s left for 9 frames of 0.4 s")
blocks_needed = None
fracs = []
for j in range(60):
    d, b = sim.make_block()
    rec.add_block(d)
    rec.add_burst(np.frombuffer(base64.b64decode(b["b64"]), "<i2"), b)
    fracs.append(rec.progress()[0])
    if rec.done():
        blocks_needed = j + 1
        break
check(rec.first_seq == 1, "starts at the second matching block (seq 1)")
check(rec.frames_done == 9 and blocks_needed == 1 + (9 + 1) * 4 // 2,
      "9 frames of 4 blocks with 50 %% overlap: 20 blocks after the one before the start (%s fed)" % blocks_needed)
check(all(b >= a for a, b in zip(fracs, fracs[1:])) and fracs[-1] == 1.0, "progress rises to 1")
f, db = rec.spectrum()
check(len(f) == 4 * 4800 // 2 + 1 and abs(f[1] - 2.5) < 1e-9, "spectrum: 0.4 s frames, 2.5 Hz bins")
amp_exp = abs(sim.model.response(sim.freq, GAIN))
res = dict(rec.analyse())
pk = res["peak_dbfs"]
check(-1.6 < pk - pa_limits.dbfs(amp_exp) < 0.1,
      "spectrum peak %.2f dBFS vs simulated %.2f dBFS (Hann scalloping at most 1.42 dB low)"
      % (pk, pa_limits.dbfs(amp_exp)))
noise_exp = pa_limits.dbfs(2 * sim.model.noise_rms_fs * math.sqrt(1.5 / (4 * 4800)))   # sine-peak scale, per bin
check(abs(res["noise_dbfs_per_bin"] - noise_exp) < 3, "noise floor %.1f dBFS/bin, expected about %.1f"
      % (res["noise_dbfs_per_bin"], noise_exp))
check(abs(res["lockin_amp_fs"] / amp_exp - 1) < 0.01, "lock-in vector mean within 1 %% of the simulated amplitude "
      "(%.4g vs %.4g)" % (res["lockin_amp_fs"], amp_exp))
check(len(res["harmonics_dbfs"]) == 7 and res["harmonics_dbfs"][2] > res["noise_dbfs_per_bin"] + 20
      and res["harmonics_dbfs"][1] < res["noise_dbfs_per_bin"] + 10,
      "harmonics: 3rd well above the noise, 2nd not (square-wave drive)")
check(len(rec.in_fft) == 20 and rec.in_fft == rec.seqs, "every block after the start is in a frame")
rec.finish("complete")
rec.write()
r = pa_record.read_record(rec.path)
m = r["meta"]
check(m.get("record.format") == pa_record.FFT_FORMAT and m.get("record.number") == "7"
      and m.get("record.frames_averaged") == "9" and m.get("record.light") == "1", "file: format, number, frames, light")
check(m.get("fft.frame_blocks") == "4" and m.get("fft.frames_requested") == "9" and m.get("note.k") == "v",
      "file: fft settings and metadata sections")
check(np.allclose(r["spectrum"]["freq_hz"], f) and np.allclose(r["spectrum"]["amp_dbfs"], db, atol=6e-4),
      "file: spectrum read back = computed spectrum")
check(len(r["blocks"]["seq"]) == 20 and np.all(r["blocks"]["in_fft"] == 1) and len(r["samples"]) == 20
      and r["sample_step"] == {}, "file: 20 blocks, all in the FFT, 20 rows of samples")
x = np.concatenate([r["samples"][s] for s in sorted(r["samples"])][:4]) / 32768.0
w = np.hanning(len(x))
db0 = 20 * np.log10(np.maximum(2 * np.abs(np.fft.rfft(x * w)) / w.sum(), 1e-12))
i = int(round(rec.f_mod() / 2.5))
check(abs(db0[i - 1:i + 2].max() - pk) < 1.0, "the first frame recomputed from [samples] has the same peak")

# start rule: blocks at other settings are waited for; a change after the start stops the run
sim = sim_at(2500.0, light=False)
rec = pa_record.FftRecord("wait", os.path.join(WORK, "wait.txt"), [], cal, 2, 3, 1, expect)
why = feed(rec, sim, 5)
check(why is None and rec.first_seq is None and rec.waited == 5, "waits while the light is still off")
sim.light, sim.mod_seq = True, sim.mod_seq + 1
why = feed(rec, sim, 1)
check(rec.first_seq is None, "the first light-on block does not start the run")
feed(rec, sim, 1)
check(rec.first_seq == 6, "the second light-on block does (seq 6)")
sim.light = False
why = feed(rec, sim, 1)
check(why == "the light switched off", "light off mid-run: '%s'" % why)
rec = pa_record.FftRecord("gain", os.path.join(WORK, "g.txt"), [], cal, 2, 30, 1, expect)
sim = sim_at(2500.0)
feed(rec, sim, 4)
sim.gain = 18.0
why = feed(rec, sim, 1)
check(why == "the ADC gain changed to 18.0 dB", "gain change mid-run: '%s'" % why)
rec = pa_record.FftRecord("never", os.path.join(WORK, "n.txt"), [], cal, 2, 3, 1, dict(expect, gain=30.0))
why = feed(rec, sim_at(2500.0), pa_record.FftRecord.WAIT_BLOCKS)
check(why is not None and why.startswith("the device does not report the settings shown"),
      "gives up after %d blocks at other settings" % pa_record.FftRecord.WAIT_BLOCKS)

# a burst lost on the USB link: the frame around it is dropped, the run goes on
sim = sim_at(2500.0)
rec = pa_record.FftRecord("gap", os.path.join(WORK, "gap.txt"), [], cal, 4, 5, 1, expect)
feed(rec, sim, 2 + 5, drop={6})
check(rec.gaps == 0 and rec.frames_done == 1, "before the gap: one frame")
feed(rec, sim, 40)
check(rec.done() and rec.gaps == 1 and rec.missing_samples() == [6], "after the gap: done, 1 gap, block 6 without samples")
check(5 not in rec.in_fft and 7 in rec.in_fft and 3 in rec.in_fft,
      "the half-collected frame's block 5 is not in the FFT, blocks 3 and 7 are")
rec.finish("complete")
rec.write()
r = pa_record.read_record(rec.path)
check(r["meta"]["record.frames_dropped_at_gaps"] == "1" and r["meta"]["record.blocks_without_samples"] == "1",
      "file: gap and lost samples counted in the header")

# ------------------------------------------------------------------ GUI
names, asked = [], []        # what the user types in the name dialog: "" = keep what it offers, None = Cancel


def fake_get_text(parent, title, label, mode=None, text=""):
    n = names.pop(0) if names else None
    return ("", False) if n is None else (n or text, True)


QInputDialog.getText = staticmethod(fake_get_text)
QMessageBox.question = staticmethod(lambda parent, title, text, *a, **k: (asked.append(text),
                                                                          QMessageBox.StandardButton.Yes)[1])
QMessageBox.warning = staticmethod(lambda *a, **k: asked.append("warning: " + str(a[2] if len(a) > 2 else "")))
pa_sim.enable()
app = QApplication([])


def pump(cond, timeout):
    t_end = time.time() + timeout
    while time.time() < t_end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.003)
    app.processEvents()
    return cond()


win = pa_gui.MainWindow()
win.refresh_ports()
win.port_combo.setCurrentIndex(win.port_combo.findData(pa_sim.PORT))
win.toggle_connect()
check(pump(lambda: win.fw is not None, 5), "connected to the simulator")
win.gain_spin.setValue(GAIN)
win.freq_spin.setValue(3000.0)
win.set_light(True)
check(pump(lambda: win.light_on, 3), "modulation on")
pump(lambda: False, 0.5)
day = pa_record.day_folder(win.data_dir)


def run(name, blocks, frames, timeout=60):
    win.meas_name.setText(name)
    win.meas_blocks.setValue(blocks)
    win.meas_frames.setValue(frames)
    win.btn_meas.click()
    started = win.meas is not None
    locked = started and not win.freq_spin.isEnabled() and not win.gain_spin.isEnabled() \
        and not win.btn_record.isEnabled() and not win.btn_sweep.isEnabled() and win.btn_kill.isEnabled()
    done = pump(lambda: win.meas is None, timeout)
    return started, locked, done


check("1 s frames, 1 Hz bins; takes 13 s" in (win.meas_blocks.setValue(10) or win.meas_frames.setValue(25)
                                             or win.meas_info.text()), "info: %s" % win.meas_info.text())
started, locked, done = run("leaf A", 5, 9)
check(started and locked and done, "run 1: started, controls locked, finished")
p1 = os.path.join(day, "001_leaf A.txt")
if check(os.path.isfile(p1), "run 1 saved as %s" % os.path.relpath(p1, win.data_dir)):
    r = pa_record.read_record(p1)
    m = r["meta"]
    check(m.get("record.status") == "complete" and m.get("record.frames_averaged") == "9"
          and m.get("record.light") == "1", "header: complete, 9 frames, light on")
    check(m.get("software.gui") == "pa_gui %s" % pa_gui.GUI_VERSION and m.get("device.firmware.version") == pa_sim.FW_VERSION
          and m.get("measurement.adc_gain_db") == "12" and "device status at end.seq" in m
          and m.get("calibration.mic_sensitivity_dbv_pa") == "-38" and "gui settings.meas_frames" in m
          and "columns of [spectrum].amp_dbfs" in m, "header: software, device, settings, status, calibration, columns")
    f_mod = float(m["result.f_mod_hz"])
    amp_exp = abs(win.dev.ser.model.response(f_mod, GAIN))
    check(abs(f_mod - win.freq_actual) < 1e-3 and -1.6 < float(m["result.peak_dbfs"]) - pa_limits.dbfs(amp_exp) < 0.1,
          "result: peak %s dBFS at %.2f Hz (simulated %.2f dBFS)" % (m["result.peak_dbfs"], f_mod, pa_limits.dbfs(amp_exp)))
    check(len(r["spectrum"]["freq_hz"]) == 5 * 4800 // 2 + 1, "spectrum: 0.5 s frames")
    nb = len(r["blocks"]["seq"])
    check(nb == 25 and np.all(r["blocks"]["light"] == 1) and len(r["samples"]) == nb,
          "blocks: 25 (9 frames of 5 blocks, half overlap), all light on, all with samples")
    with open(p1, encoding="utf-8") as fh:
        head = fh.read(20000)
    check(WORK not in head and os.path.expanduser("~") not in head, "header holds no folder path")
check(win.spec_hold is not None and not win.btn_fft_live.isHidden() and "001_leaf A" in win.spec_label.text(),
      "FFT tab keeps the run's spectrum, Back to live offered")
check(win.freq_spin.isEnabled() and win.btn_record.isEnabled() and win.btn_meas.text() == "Run",
      "controls unlocked, button back to Run")
check("001_leaf A.txt" in win.meas_label.text() and "9 of 9 frames" in win.meas_label.text(),
      "label: %s" % win.meas_label.text())
win.btn_fft_live.click()
check(win.spec_hold is None and win.btn_fft_live.isHidden(), "Back to live")

touch(os.path.join(day, "07_old.csv"))
started, locked, done = run("leaf A", 2, 3)
check(done and os.path.isfile(os.path.join(day, "008_leaf A.txt")), "the same name again after 07_old.csv: 008_leaf A.txt")

win.sweep_from.setValue(2000)
win.sweep_to.setValue(4000)
win.sweep_points.setValue(3)
win.sweep_settle.setValue(1)
win.sweep_blocks.setValue(2)
names.append("")                                 # accept what the dialog offers: the Name field
win.btn_record.click()
pump(lambda: win.record is None and win.sweep is None, 30)
check(os.path.isfile(os.path.join(day, "009_leaf A.txt")), "a recorded sweep takes the next number, 009")

win.meas_note.setText("cell closed, LED 1 cm away")
win.meas_name.setText("aborted")
win.meas_blocks.setValue(10)
win.meas_frames.setValue(50)
win.btn_meas.click()
pump(lambda: win.meas is not None and win.meas.frames_done >= 2, 30)
win.btn_meas.click()                             # Abort
check(pump(lambda: win.meas is None, 5), "Abort ends the run")
r = pa_record.read_record(os.path.join(day, "010_aborted.txt"))
check(r["meta"].get("record.status") == "aborted by user" and int(r["meta"]["record.frames_averaged"]) >= 2
      and len(r["spectrum"]["freq_hz"]) > 0, "aborted run saved with its frames, status says why")
check(r["meta"].get("record.note") == "cell closed, LED 1 cm away", "note saved in the header")

win.meas_name.setText("light off pressed")
win.btn_meas.click()
pump(lambda: win.meas is not None and win.meas.frames_done >= 1, 30)
win.btn_kill.click()
check(pump(lambda: win.meas is None and not win.light_on, 5), "LIGHT OFF ends the run and the light")
r = pa_record.read_record(os.path.join(day, "011_light off pressed.txt"))
check(r["meta"].get("record.status") == "aborted: LIGHT OFF pressed", "status: aborted: LIGHT OFF pressed")

started, locked, done = run("dark", 5, 3)
r = pa_record.read_record(os.path.join(day, "012_dark.txt"))
check(done and r["meta"].get("record.light") == "0" and float(r["meta"]["result.lockin_amp_fs"]) < 1e-5,
      "dark run: light 0, lock-in at the noise level")

asked.clear()
win.meas_name.setText("  ")
win.btn_meas.click()
check(win.meas is None and any("Type a name" in q for q in asked), "an empty name is refused")

win.set_light(True)
pump(lambda: win.light_on, 3)
pump(lambda: False, 0.3)
win.meas_name.setText("closed early")
win.btn_meas.click()
pump(lambda: win.meas is not None and win.meas.frames_done >= 1, 30)
win.close()
r = pa_record.read_record(os.path.join(day, "013_closed early.txt"))
check(r["meta"].get("record.status") == "aborted: window closed", "closing the window saves the run")

print()
print("%d check(s) failed: %s" % (len(failures), "; ".join(failures)) if failures else "all checks passed")
print("test folder:", WORK)
sys.exit(1 if failures else 0)
