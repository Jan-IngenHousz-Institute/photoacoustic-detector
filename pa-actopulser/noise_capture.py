"""Record raw microphone blocks from the pa-detector firmware and report the ambient noise.

usage: python noise_capture.py COM7 out.npz
Light stays off. Calibration from photoacoustic-detector/README.md:
mic -38 dBV/Pa; 0 dBFS (full-scale sine) = 2 Vrms at the ADC input at 0 dB gain.
"""
import base64
import json
import sys
import time

import numpy as np
import serial

FS = 48000
MIC_V_PER_PA = 10 ** (-38 / 20)          # 12.6 mV/Pa
FS_PEAK_V = 2.0 * np.sqrt(2)             # full-scale sine peak at 0 dB gain
P_REF = 20e-6


def record(ser, gain, seconds, settle_s=1.5):
    ser.write(f"set gain {gain}\n".encode())
    t_end_settle = time.time() + settle_s
    blocks, datas, last_ping, seen = {}, [], 0.0, None
    t_stop = None
    buf = b""
    while True:
        now = time.time()
        if now - last_ping > 1.0:
            ser.write(b"ping\n")
            last_ping = now
        buf += ser.read(ser.in_waiting or 1)
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("type") == "ack" and m.get("key") == "gain":
                print(f"  gain ack: {m}")
            if now < t_end_settle:
                continue
            if t_stop is None:
                t_stop = now + seconds
            if m.get("type") == "burst":
                blocks[m["seq"]] = np.frombuffer(base64.b64decode(m["b64"]), "<i2").astype(np.float64) / 32768
            elif m.get("type") == "data":
                datas.append(m)
        if t_stop is not None and now > t_stop:
            break
    seqs = sorted(blocks)
    gaps = sum(1 for a, b in zip(seqs, seqs[1:]) if b != a + 1)
    # longest gap-free run
    runs, cur = [], [seqs[0]]
    for a, b in zip(seqs, seqs[1:]):
        if b == a + 1:
            cur.append(b)
        else:
            runs.append(cur)
            cur = [b]
    runs.append(cur)
    run = max(runs, key=len)
    x = np.concatenate([blocks[s] for s in run])
    return x, len(seqs), gaps, datas


def a_weight_db(f):
    f2 = np.asarray(f, float) ** 2
    ra = (12194.0 ** 2 * f2 ** 2) / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2))
    with np.errstate(divide="ignore"):
        return 20 * np.log10(ra) + 2.0


def welch(x, nseg=FS):
    win = np.hanning(nseg)
    step = nseg // 2
    segs = [x[i:i + nseg] for i in range(0, len(x) - nseg + 1, step)]
    acc = np.zeros(nseg // 2 + 1)
    for s in segs:
        acc += np.abs(np.fft.rfft((s - s.mean()) * win)) ** 2
    psd = acc / len(segs) / (FS * np.sum(win ** 2))   # one-sided below
    psd[1:-1] *= 2
    return np.fft.rfftfreq(nseg, 1 / FS), psd, len(segs)   # (fraction FS)^2 / Hz


def to_pa(frac, gain_db):
    """rms fraction of full scale -> Pa rms at the microphone."""
    return frac * FS_PEAK_V / 10 ** (gain_db / 20) / MIC_V_PER_PA


def spl(pa):
    return 20 * np.log10(pa / P_REF)


def report(x, gain, nblocks, gaps, datas):
    f, psd, nav = welch(x)
    df = f[1] - f[0]
    band = (f >= 12) & (f <= 20000)
    rms_frac = np.sqrt(np.sum(psd[band]) * df)
    rms_a = np.sqrt(np.sum(psd[band] * 10 ** (a_weight_db(f[band]) / 10)) * df)
    print(f"\n=== gain {gain} dB: {len(x)/FS:.1f} s gap-free ({nblocks} blocks, {gaps} gaps), Welch 1 Hz, {nav} averages")
    td_rms = np.sqrt(np.mean((x - x.mean()) ** 2))
    print(f"  broadband rms (time domain)  {20*np.log10(td_rms):7.1f} dBFS   peak {np.max(np.abs(x))*32768:.0f}/32767")
    print(f"  12 Hz - 20 kHz, unweighted   {20*np.log10(rms_frac):7.1f} dBFS = {spl(to_pa(rms_frac, gain)):5.1f} dB SPL")
    print(f"  12 Hz - 20 kHz, A-weighted   {20*np.log10(rms_a):7.1f} dBFS = {spl(to_pa(rms_a, gain)):5.1f} dB(A) SPL")
    if datas:
        r = np.array([d.get("rms", np.nan) for d in datas], float)
        r = r[np.isfinite(r) & (r > 0)]
        if len(r):
            print(f"  firmware per-block rms (24-bit): median {20*np.log10(np.median(r)):.1f} dBFS, "
                  f"min {20*np.log10(r.min()):.1f}, max {20*np.log10(r.max()):.1f}")
    print("  octave bands (dB SPL, unweighted):")
    for fc in [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]:
        sel = (f >= fc / np.sqrt(2)) & (f < fc * np.sqrt(2)) & (f >= 12)
        p = to_pa(np.sqrt(np.sum(psd[sel]) * df), gain)
        print(f"    {fc:>7g} Hz  {spl(p):5.1f}")
    print("  noise floor at candidate f_mod (median of +-25 Hz, excluding tones), per 1 Hz lock-in bandwidth:")
    for fm in [200, 500, 1000, 2000, 3000, 5000, 10000]:
        sel = (np.abs(f - fm) <= 25)
        dens = np.median(psd[sel])                         # (fraction)^2/Hz
        a = np.sqrt(dens)                                  # rms fraction in 1 Hz
        print(f"    {fm:>6} Hz  {20*np.log10(a):7.1f} dBFS/rtHz   {to_pa(a, gain)*1e6:8.2f} uPa/rtHz   "
              f"({spl(to_pa(a, gain)):5.1f} dB SPL in 1 Hz)")
    # tones: bins > 12 dB above the local median (+-50 Hz)
    db = 10 * np.log10(psd + 1e-30)
    tones = []
    for i in range(int(20 / df), len(f) - int(50 / df)):
        lo, hi = i - int(50 / df), i + int(50 / df)
        if db[i] == db[max(i - 2, 0):i + 3].max():
            loc = np.median(db[lo:hi])
            if db[i] - loc > 12:
                tone_frac = np.sqrt(np.sum(psd[i - 2:i + 3]) * df)   # Hann main lobe
                tones.append((db[i] - loc, f[i], tone_frac))
    tones.sort(reverse=True)
    print(f"  tones > 12 dB above the local floor: {len(tones)}" + ("" if tones else " (none)"))
    for exc, ft, fr in tones[:15]:
        print(f"    {ft:8.1f} Hz  +{exc:4.1f} dB over floor  {20*np.log10(fr):7.1f} dBFS rms  {spl(to_pa(fr, gain)):5.1f} dB SPL")
    return f, psd


def main():
    port, out = sys.argv[1], sys.argv[2]
    ser = serial.Serial(port, timeout=0.05)
    ser.dtr = True
    time.sleep(0.3)
    ser.reset_input_buffer()
    ser.write(b"light off\nset burst 1\nstart\n")
    results = {}
    for gain, secs in [(12, 12), (30, 20)]:
        x, nb, gaps, datas = record(ser, gain, secs)
        f, psd = report(x, gain, nb, gaps, datas)
        results[f"x_g{gain}"] = x
        results[f"psd_g{gain}"] = psd
        results["f"] = f
    ser.write(b"set gain 12\nlight off\n")
    time.sleep(0.2)
    ser.close()
    np.savez_compressed(out, fs=FS, **results)
    print(f"\nraw samples and spectra saved to {out}")


if __name__ == "__main__":
    main()
