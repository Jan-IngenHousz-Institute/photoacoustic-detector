"""Pickup diagnostics on the pa-detector test build for the ActoPulser.

usage: python pickup_tests.py PORT <test> [options] --out file.json

tests
  gain      lock-in amplitude of the pickup against the ADC's analog gain. A source ahead of
            the PGA (microphone, flex, input pins) keeps its input-referred level, so its dBFS
            reading follows the gain; a source behind the PGA keeps its dBFS reading.
  channels  the same pulse on each ActoPulser channel in turn (needs firmware >= 1.0.2 test).
  fold      pulse waveform of the pickup: raw samples averaged over the modulation period,
            and the transfer function pickup / LED current from its harmonics.
  adc       pickup with the microphone unpowered, on the open second ADC input, and against
            the ADC input impedance (needs firmware >= 1.0.2 test).
  current   pickup against the LED current: linear (electrical, LED heat) or not (resistor, MOSFET heat).

Amplitudes are sine peak as a fraction of full scale (the firmware lock-in value).
"""
import argparse
import base64
import json
import time

import numpy as np

from pa_lockin import Dev, SKIP, z

FS = 48000
BCLK = 3072000
ADC_DELAY = 17.1            # samples, decimation filter group delay
MOD_EDGE_FRAMES = 32.76 / 64


def referred(amp, gain):
    """Lock-in amplitude -> peak volts at the ADC input (differential)."""
    return amp * 2.0 * np.sqrt(2) / 10 ** (gain / 20)


def measure(dev, on_s, off_s, cycles):
    """Vector mean of the light-on blocks, noise of one block from the light-off blocks."""
    on_all, off_all, per_cycle = [], [], []
    for _ in range(cycles):
        dev.cmd("light off", "light")
        off_all += [b for b in dev.collect(off_s) if not b["light"]][SKIP:]
        dev.cmd("light on", "light")
        on = [b for b in dev.collect(on_s) if b["light"]][SKIP:]
        dev.cmd("light off", "light")
        on_all += on
        if on:
            per_cycle.append(z(on).mean())
    zon, zoff = z(on_all), z(off_all)
    m = zon.mean()
    sig1 = float(np.sqrt(np.mean(np.abs(zoff - zoff.mean()) ** 2)))
    se = sig1 / np.sqrt(len(zon))
    return dict(amp=float(abs(m)), ph=float(np.angle(m, deg=True)), se=float(se), snr=float(abs(m) / se),
                re=float(m.real), im=float(m.imag), n_on=len(zon),
                rms_on=float(np.median([b["rms"] for b in on_all])),
                rms_off=float(np.median([b["rms"] for b in off_all])),
                ovl=int(sum(b["ovl"] for b in on_all + off_all)),
                cycle_ph=[float(np.angle(c, deg=True)) for c in per_cycle])


def set_drive(dev, ma, duty):
    dev.cmd("set duty 5", "duty")               # lowest first so the average-current check passes
    dev.cmd(f"set current {ma}", "current")
    dev.cmd(f"set duty {duty}", "duty")


def db(x):
    return 20 * np.log10(x) if x > 0 else -200.0


def line(tag, r, gain):
    print(f"  {tag:<26s} {db(r['amp']):7.1f} dBFS  {referred(r['amp'], gain)*1e9:9.1f} nV pk at the input  "
          f"ph {r['ph']:7.1f} deg  SNR {r['snr']:5.1f}  rms on/off {db(r['rms_on']):.1f}/{db(r['rms_off']):.1f} dBFS"
          f"{'  OVERLOAD' if r['ovl'] else ''}", flush=True)


def test_gain(dev, a):
    res = []
    for f in a.freqs:
        dev.cmd(f"set freq {f}", "freq")
        set_drive(dev, a.ma, a.duty)
        print(f"{f:.0f} Hz, {a.ma} mA x {a.duty} %", flush=True)
        for g in a.gains:
            dev.cmd(f"set gain {g}", "gain")
            dev.collect(1.0)                    # PGA settling
            r = measure(dev, a.on, a.off, a.cycles)
            r.update(f=f, gain=g, ma=a.ma, duty=a.duty)
            line(f"gain {g:4.1f} dB", r, g)
            res.append(r)
    return res


def test_channels(dev, a):
    """--chan c:1000:15,d:300:15,...  (channel:mA:duty %). A channel with no LED still passes
    V+ / 150 ohm through its bleed resistor and MOSFET: a current pulse that never leaves the board."""
    res = []
    dev.cmd(f"set gain {a.gain}", "gain")
    for f in a.freqs:
        dev.cmd(f"set freq {f}", "freq")
        print(f"{f:.0f} Hz, gain {a.gain} dB", flush=True)
        for spec in a.chan:
            ch, ma, duty = spec.split(":")
            ack = dev.cmd(f"set channel {ch}", "channel")
            set_drive(dev, int(ma), float(duty))
            r = measure(dev, a.on, a.off, a.cycles)
            fund = 2 / np.pi * np.sin(np.pi * float(duty) / 100) * int(ma) * 1e-3      # A peak at f_mod
            r.update(f=f, gain=a.gain, ch=ch, pin=ack["pin"], ma=int(ma), duty=float(duty), fund_a=fund,
                     uv_per_a=referred(r["amp"], a.gain) / fund * 1e6)
            line(f"ch {ch} (GP{ack['pin']}) {ma} mA {duty} %", r, a.gain)
            print(f"  {'':26s} set-point fundamental {fund*1e3:.0f} mA pk -> {r['uv_per_a']:.2f} uV per A "
                  f"(+- {r['uv_per_a'] / max(r['snr'], 1e-9):.2f})", flush=True)
            dev.cmd("set current 0", "current")
            res.append(r)
    dev.cmd(f"set channel {a.home}", "channel")
    return res


def test_adc(dev, a):
    """Where the pickup enters the ADC chain: microphone unpowered, open second input, input impedance."""
    res = []
    f = a.freqs[0]
    dev.cmd(f"set gain {a.gain}", "gain")
    dev.cmd(f"set freq {f}", "freq")
    set_drive(dev, a.ma, a.duty)
    print(f"{f:.0f} Hz, {a.ma} mA x {a.duty} %, gain {a.gain} dB", flush=True)
    steps = [
        ("mic on, input 1, 2.5 k", []),
        ("mic UNPOWERED (micbias off)", [("set micbias 0", "micbias")]),
        ("mic on again", [("set micbias 1", "micbias")]),
        ("input 2 (open), mic on", [("set input 2", "input")]),
        ("input 1 again", [("set input 1", "input")]),
        ("input impedance 10 k", [("set zin 10000", "zin")]),
        ("input impedance 20 k", [("set zin 20000", "zin")]),
        ("input impedance 2.5 k", [("set zin 2500", "zin")]),
    ]
    try:
        for tag, cmds in steps:
            for c, k in cmds:
                dev.cmd(c, k)
            dev.collect(3.0)                    # bias and coupling capacitors settle
            r = measure(dev, a.on, a.off, a.cycles)
            r.update(f=f, gain=a.gain, step=tag)
            line(tag, r, a.gain)
            res.append(r)
    finally:
        for c in ("set input 1", "set micbias 1", "set zin 2500"):
            dev.send(c)
    return res


def stream(dev, seconds):
    """Raw blocks of `seconds`: [(seq, ph0, p_bclk, int16 samples)] in seq order."""
    t = time.time() + seconds
    out = {}
    while time.time() < t:
        for m in dev.pump():
            if m.get("type") == "burst":
                out[m["seq"]] = (m["seq"], m["ph0"], m["p_bclk"],
                                 np.frombuffer(base64.b64decode(m["b64"]), dtype="<i2").astype(float))
            elif m.get("type") in ("error", "log"):
                print("   ", m)
    return [out[k] for k in sorted(out)]


def harmonics(blocks, p, nmax, seg_blocks=10):
    """Complex amplitude (fraction of FS, firmware convention: angle = lag behind the LED rising
    edge) of harmonics 1..nmax, from Hann-windowed segments of consecutive blocks; and its
    standard error from the scatter of the segments."""
    n = np.arange(1, nmax + 1)[:, None]
    k = np.arange(len(blocks[0][3]))
    w = np.hanning(seg_blocks * len(k) + 2)[1:-1].reshape(seg_blocks, len(k))
    segs = []
    for i in range(0, len(blocks) - seg_blocks + 1, seg_blocks):
        part = blocks[i:i + seg_blocks]
        if part[-1][0] - part[0][0] != seg_blocks - 1:
            continue                            # a block is missing: skip the segment
        acc = np.zeros(nmax, complex)
        for j, (_, ph0, _, x) in enumerate(part):
            th = 2 * np.pi * (ph0 + k * 64.0 / p)
            acc += np.exp(1j * n * th) @ (w[j] * (x - x.mean()))
        segs.append(2 * acc / w.sum() / 32768.0)
    segs = np.array(segs)
    return segs.mean(0), segs.std(0, ddof=1) / np.sqrt(len(segs)), len(segs)


def fold(blocks, p):
    """Mean of the samples at each position of the modulation period (P a multiple of 64)."""
    spp = p // 64
    frac0 = (blocks[0][1] * spp) % 1.0
    s, c = np.zeros(spp), np.zeros(spp)
    k = np.arange(len(blocks[0][3]))
    for _, ph0, _, x in blocks:
        idx = np.round((ph0 + k / spp) * spp - frac0).astype(int) % spp
        s += np.bincount(idx, weights=x - x.mean(), minlength=spp)
        c += np.bincount(idx, minlength=spp)
    t = (np.arange(spp) + frac0) / spp          # cycles after the LED rising edge, at the ADC output
    return t, s / np.maximum(c, 1) / 32768.0


def test_fold(dev, a):
    f = a.freqs[0]
    dev.cmd(f"set gain {a.gain}", "gain")
    dev.cmd("set burst 1", "burst")
    p = dev.cmd(f"set freq {f}", "freq")["p_bclk"]
    f = BCLK / p
    set_drive(dev, a.ma, a.duty)
    d = a.duty / 100
    nmax = int(min(a.fmax, FS / 2 - 1000) // f)
    print(f"{f:.3f} Hz (P = {p}, {p / 64:g} samples per period), {a.ma} mA x {a.duty} %, gain {a.gain} dB, "
          f"{a.seconds:.0f} s on", flush=True)
    dev.cmd("light off", "light")
    off = stream(dev, a.off_seconds)[5:]
    dev.cmd("light on", "light")
    on = stream(dev, a.seconds)[5:]
    dev.cmd("light off", "light")
    dev.cmd("set current 0", "current")
    on = [b for b in on if b[2] == p]
    gaps = sum(1 for x, y in zip(on, on[1:]) if y[0] != x[0] + 1)
    z, se, nseg = harmonics(on, p, nmax)
    zoff, _, _ = harmonics(off, p, nmax)
    n = np.arange(1, nmax + 1)
    fn = n * f
    cur = 2 / (np.pi * n) * np.sin(np.pi * n * d) * np.exp(1j * np.pi * n * d) * a.ma * 1e-3   # A, same convention
    v = z * 2 * np.sqrt(2) / 10 ** (a.gain / 20)                                              # V at the ADC input
    h = v / cur
    lag = np.angle(h, deg=True) - 360 * fn * ADC_DELAY / FS + np.degrees(np.arctan(12 / fn))
    lag = (lag + 180) % 360 - 180
    snr = np.abs(z) / se
    print(f"{len(on)} blocks on ({gaps} gaps, {nseg} segments of 1 s), {len(off)} blocks off")
    print("   n     f Hz   pickup nV pk    SNR   current mA pk   |H| uV/A   lag deg (ADC delay and HPF removed)")
    for i in range(nmax):
        weak = abs(np.sin(np.pi * n[i] * d)) < 0.3
        print(f"  {n[i]:2d}  {fn[i]:7.0f}  {abs(v[i])*1e9:10.1f}  {snr[i]:6.1f}  {abs(cur[i])*1e3:10.1f}   "
              f"{abs(h[i])*1e6:8.2f}   {lag[i]:7.1f}{'   (weak current harmonic)' if weak else ''}", flush=True)
    good = (snr > 6) & (np.abs(np.sin(np.pi * n * d)) >= 0.3)
    fit = None
    if good.sum() >= 4:
        ph = np.unwrap(np.radians(lag[good]))
        wgt = snr[good]
        slope, icpt = np.polyfit(fn[good], ph, 1, w=wgt)
        resid = np.degrees(ph - (slope * fn[good] + icpt))
        tau = slope / (2 * np.pi)
        alpha = np.polyfit(np.log(fn[good]), np.log(np.abs(h[good])), 1, w=wgt)[0]
        fit = dict(delay_us=tau * 1e6, phase0_deg=float(np.degrees(icpt)), resid_deg=float(np.sqrt(np.mean(resid ** 2))),
                   mag_exponent=float(alpha), n_points=int(good.sum()))
        print(f"fit over {good.sum()} harmonics with SNR > 6: delay {tau*1e6:+.1f} us (sound would travel "
              f"{abs(tau)*343e3:.1f} mm), phase at 0 Hz {np.degrees(icpt):+.0f} deg, residual {fit['resid_deg']:.1f} deg rms; "
              f"|H| ~ f^{alpha:+.2f}")
    out = dict(f=f, p=p, ma=a.ma, duty=a.duty, gain=a.gain, n=n.tolist(), fn=fn.tolist(),
               z_re=z.real.tolist(), z_im=z.imag.tolist(), se=se.tolist(), zoff_abs=np.abs(zoff).tolist(),
               h_uv_per_a=(np.abs(h) * 1e6).tolist(), lag_deg=lag.tolist(), snr=snr.tolist(), fit=fit,
               blocks_on=len(on), gaps=gaps)
    if p % 64 == 0:
        t, wave = fold(on, p)
        _, wave_off = fold(off, p)
        out.update(fold_t_cycles=t.tolist(), fold_on=wave.tolist(), fold_off=wave_off.tolist())
    return [out]


def test_current(dev, a):
    """Pickup against the LED current at a fixed duty (--mas). Electrical coupling and the LED's
    own heat follow the current; heat in the 2 ohm sense resistor follows its square; heat in the
    channel MOSFET follows (V+ - Vf - 2 ohm x I) x I."""
    res = []
    f = a.freqs[0]
    dev.cmd(f"set gain {a.gain}", "gain")
    dev.cmd(f"set freq {f}", "freq")
    print(f"{f:.0f} Hz, {a.duty} % duty, gain {a.gain} dB", flush=True)
    for ma in a.mas:
        set_drive(dev, ma, a.duty)
        r = measure(dev, a.on, a.off, a.cycles)
        nv = referred(r["amp"], a.gain) * 1e9
        r.update(f=f, gain=a.gain, ma=ma, duty=a.duty, nv=nv, nv_per_a=nv / (ma * 1e-3) if ma else None)
        line(f"{ma} mA", r, a.gain)
        if ma:
            print(f"  {'':26s} {nv / (ma * 1e-3):.0f} nV per A of pulse current (+- {nv / (ma * 1e-3) / max(r['snr'], 1e-9):.0f})",
                  flush=True)
        res.append(r)
    dev.cmd("set current 0", "current")
    return res


TESTS = {"gain": test_gain, "channels": test_channels, "adc": test_adc, "fold": test_fold, "current": test_current}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("test", choices=sorted(TESTS))
    ap.add_argument("--freqs", type=lambda s: [float(x) for x in s.split(",")], default=[5000.0, 1000.0])
    ap.add_argument("--gains", type=lambda s: [float(x) for x in s.split(",")], default=[30, 0, 10, 20, 42, 30])
    ap.add_argument("--ma", type=int, default=1000)
    ap.add_argument("--duty", type=float, default=15)
    ap.add_argument("--gain", type=float, default=30)
    ap.add_argument("--on", type=float, default=5)
    ap.add_argument("--off", type=float, default=3)
    ap.add_argument("--cycles", type=int, default=6)
    ap.add_argument("--chan", type=lambda s: s.split(","), default=["c:1000:15", "d:300:15"])
    ap.add_argument("--home", default="c", help="channel selected again after the channels test")
    ap.add_argument("--channel", help="channel to select first (all tests but channels); stays selected")
    ap.add_argument("--mas", type=lambda s: [int(x) for x in s.split(",")], default=[1000, 500, 250, 0, 1000])
    ap.add_argument("--seconds", type=float, default=120, help="fold: light-on time")
    ap.add_argument("--off-seconds", type=float, default=20, dest="off_seconds")
    ap.add_argument("--fmax", type=float, default=20000, help="fold: highest harmonic frequency")
    ap.add_argument("--out")
    a = ap.parse_args()
    dev = Dev(a.port)
    try:
        dev.cmd("light off", "light")
        if a.channel and a.test != "channels":
            print("channel", a.channel, dev.cmd(f"set channel {a.channel}", "channel"), flush=True)
        res = TESTS[a.test](dev, a)
        if a.out:
            json.dump(dict(test=a.test, args={k: v for k, v in vars(a).items()}, results=res),
                      open(a.out, "w"), indent=1)
    finally:
        for cmd in ("light off", "set current 0", "set gain 30"):
            dev.send(cmd)
        time.sleep(0.3)
        dev.s.close()


if __name__ == "__main__":
    main()
