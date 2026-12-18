"""Light on/off lock-in runs on the pa-detector test build for the ActoPulser.

usage: python pa_lockin.py COM7 --freqs 1000,3000 --runs 300x20,0x20 --gain 30 --on 4 --off 3 --cycles 3
--runs: <current mA>x<duty %> pairs; current 0 is the electrical control (modulation, no LED current).
Amplitudes are the firmware lock-in values: sine peak as a fraction of full scale.
"""
import argparse
import json
import time

import numpy as np
import serial

MIC_V_PER_PA = 10 ** (-38 / 20)
FS_PEAK_V = 2.0 * np.sqrt(2)
SKIP = 3


class Dev:
    def __init__(self, port):
        self.s = serial.Serial(port, timeout=0.02)
        self.s.dtr = True
        time.sleep(0.3)
        self.s.reset_input_buffer()
        self.buf = b""
        self.last_ping = 0.0

    def send(self, line):
        self.s.write((line + "\n").encode())

    def pump(self):
        now = time.time()
        if now - self.last_ping > 0.5:
            self.send("ping")
            self.last_ping = now
        self.buf += self.s.read(self.s.in_waiting or 1)
        out = []
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
        return out

    def cmd(self, line, key, timeout=2.0):
        self.send(line)
        t = time.time() + timeout
        while time.time() < t:
            for m in self.pump():
                if m.get("type") == "error":
                    raise RuntimeError(f"{line}: {m}")
                if m.get("type") == "ack" and m.get("key") == key:
                    return m
        raise RuntimeError(f"no ack for {line}")

    def collect(self, seconds):
        t = time.time() + seconds
        blocks = []
        while time.time() < t:
            for m in self.pump():
                if m.get("type") == "data":
                    blocks.append(m)
                elif m.get("type") in ("error", "log"):
                    print("   ", m)
        return blocks


def z(blocks):
    return np.array([b["amp"] * np.exp(1j * np.deg2rad(b["ph"])) for b in blocks])


def to_mpa(amp, gain):
    return amp * FS_PEAK_V / 10 ** (gain / 20) / MIC_V_PER_PA * 1e3


def run(dev, f, ma, duty, gain, on_s, off_s, cycles):
    dev.cmd(f"set freq {f}", "freq")
    dev.cmd("set duty 10", "duty")               # lowest first so the current check passes
    dev.cmd(f"set current {ma}", "current")
    dev.cmd(f"set duty {duty}", "duty")
    on_all, off_all, per_cycle = [], [], []
    for c in range(cycles):
        dev.cmd("light off", "light")
        off = [b for b in dev.collect(off_s) if not b["light"]][SKIP:]
        dev.cmd("light on", "light")
        on = [b for b in dev.collect(on_s) if b["light"]][SKIP:]
        dev.cmd("light off", "light")
        off_all += off
        on_all += on
        if on:
            per_cycle.append(z(on).mean())
    dev.cmd("set current 0", "current")
    zon, zoff = z(on_all), z(off_all)
    m = zon.mean()
    # noise of one block from the light-off blocks (reference free-runs: pure noise)
    sig1 = np.sqrt(np.mean(np.abs(zoff - zoff.mean()) ** 2)) if len(zoff) > 2 else np.nan
    se = sig1 / np.sqrt(len(zon))
    ph_cyc = np.angle(np.array(per_cycle), deg=True)
    spread = (np.ptp(np.unwrap(np.deg2rad(ph_cyc))) * 180 / np.pi) if len(per_cycle) > 1 else np.nan
    amp = abs(m)
    print(f"  {f:6.0f} Hz  {ma:5d} mA {duty:4.1f} %  on {len(zon):3d} blk: "
          f"{20*np.log10(amp):7.1f} dBFS ({to_mpa(amp, gain)*1e3:8.2f} uPa pk)  ph {np.angle(m, deg=True):7.1f} deg  "
          f"SNR {amp/se:6.1f}  noise/blk {20*np.log10(sig1):6.1f} dBFS  "
          f"cycle phases {', '.join(f'{p:.0f}' for p in ph_cyc)} (spread {spread:.0f})")
    rms_on = np.median([b["rms"] for b in on_all])
    rms_off = np.median([b["rms"] for b in off_all])
    if abs(20 * np.log10(rms_on / rms_off)) > 1:
        print(f"         broadband rms changed: on {20*np.log10(rms_on):.1f} / off {20*np.log10(rms_off):.1f} dBFS")
    return dict(f=f, ma=ma, duty=duty, amp=amp, ph=float(np.angle(m, deg=True)), snr=amp / se,
                noise=sig1, cycles=[complex(c) for c in per_cycle])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--freqs", default="1000,3000")
    ap.add_argument("--runs", default="300x20,0x20")
    ap.add_argument("--gain", type=float, default=30)
    ap.add_argument("--on", type=float, default=4)
    ap.add_argument("--off", type=float, default=3)
    ap.add_argument("--cycles", type=int, default=3)
    ap.add_argument("--out")
    a = ap.parse_args()
    dev = Dev(a.port)
    try:
        dev.cmd("light off", "light")
        dev.cmd(f"set gain {a.gain}", "gain")
        print(f"gain {a.gain} dB, light {a.on} s on / {a.off} s off x {a.cycles} cycles, first {SKIP} blocks after a switch skipped")
        res = []
        for f in [float(x) for x in a.freqs.split(",")]:
            for r in a.runs.split(","):
                ma, duty = r.split("x")
                res.append(run(dev, f, int(ma), float(duty), a.gain, a.on, a.off, a.cycles))
        if a.out:
            json.dump(res, open(a.out, "w"), default=str, indent=1)
    finally:
        for line in ("light off", "set current 0"):
            dev.send(line)
        time.sleep(0.3)
        dev.s.close()


if __name__ == "__main__":
    main()
