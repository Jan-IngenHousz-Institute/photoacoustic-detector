"""One fixed-frequency run on the pa-detector test build: harmonics of f_mod with phase.

    python harmonics_run.py COM7 --channel d --ma 300 --duty 50 --freq 5495.53 --seconds 12 \
        --name data/261211/10_what_it_is

Records the raw samples with the modulation off (noise) and on, then
  - prints the complex amplitude of harmonics 1..n: nV peak at the ADC input, standard error
    from the scatter of 1 s segments, phase as lag behind the LED rising edge;
  - writes <name>.json with those vectors and the settings (for vector differences between runs);
  - writes <name>.csv, the spectrum of the light-on part in the format of the GUI's FFT export,
    so fft_lines.py reads it like a GUI file.
The GUI must be disconnected. The light is switched off and the current set to 0 at the end.

--dac-mv <mV> in place of --ma sets the DAC voltage with the firmware limits off (`set dac_mv`,
current = mV / 2 ohm, up to 2500 mV). Nothing then guards the MOSFET, the sense resistor or the LED.
"""
import argparse
import json
import time

import numpy as np

from pa_lockin import Dev
from pickup_tests import BCLK, FS, harmonics, set_drive, stream

DROP = 5                    # blocks dropped after a light switch


def nv(amp_fs, gain):
    return amp_fs * 2 * np.sqrt(2) / 10 ** (gain / 20) * 1e9


def spectrum(blocks):
    """Power average of Hann frames of 1 s, 50 % overlap, over the longest gap-free stretch."""
    runs, cur = [], [blocks[0]]
    for a, b in zip(blocks, blocks[1:]):
        if b[0] == a[0] + 1:
            cur.append(b)
        else:
            runs.append(cur)
            cur = [b]
    runs.append(cur)
    x = np.concatenate([b[3] for b in max(runs, key=len)]) / 32768.0
    win = np.hanning(FS)
    frames = [np.abs(np.fft.rfft(x[i:i + FS] * win)) ** 2 for i in range(0, len(x) - FS + 1, FS // 2)]
    mag = 2 * np.sqrt(np.mean(frames, axis=0)) / win.sum()
    return np.fft.rfftfreq(FS, 1 / FS), 20 * np.log10(np.maximum(mag, 1e-12)), len(frames)


def table(tag, f, h, se, gain):
    print("  %s" % tag)
    for i, (c, s) in enumerate(zip(h, se), start=1):
        print("    %df %8.1f Hz   %8.1f nV  +- %5.1f   lag %7.1f deg" % (
            i, f * i, nv(abs(c), gain), nv(s, gain), np.angle(c, deg=True)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--channel", required=True)
    ap.add_argument("--ma", type=int)
    ap.add_argument("--dac-mv", type=int, help="DAC voltage in mV, firmware limits off; current = mV / 2 ohm")
    ap.add_argument("--duty", type=float, required=True)
    ap.add_argument("--freq", type=float, required=True)
    ap.add_argument("--gain", type=float, default=42)
    ap.add_argument("--seconds", type=float, default=12)
    ap.add_argument("--off-seconds", type=float, default=6)
    ap.add_argument("--name")
    a = ap.parse_args()
    if (a.ma is None) == (a.dac_mv is None):
        ap.error("give --ma or --dac-mv, not both")
    dev = Dev(a.port)
    try:
        dev.cmd("light off", "light")
        dev.cmd("set channel " + a.channel, "channel")
        dev.cmd("set gain %g" % a.gain, "gain")
        dev.cmd("set burst 1", "burst")
        p = dev.cmd("set freq %g" % a.freq, "freq")["p_bclk"]
        f = BCLK / p
        nmax = int((FS / 2 - 1500) // f)
        if a.dac_mv is None:
            set_drive(dev, a.ma, a.duty)
        else:                                       # limits off: the duty first, at 0 mA
            dev.cmd("set current 0", "current")
            dev.cmd("set duty %g" % a.duty, "duty")
            a.ma = int(dev.cmd("set dac_mv %d" % a.dac_mv, "dac_mv")["ma"])
            print("LIMITS OFF: DAC %d mV" % a.dac_mv)
        print("channel %s, %d mA, %g %% duty, f_mod %.4f Hz (p_bclk %d), gain %g dB" % (
            a.channel, a.ma, a.duty, f, p, a.gain))
        off = stream(dev, a.off_seconds)[DROP:]
        h0, se0, n0 = harmonics(off, p, nmax)
        table("modulation off, %d s (noise)" % n0, f, h0, se0, a.gain)
        dev.cmd("light on", "light")
        on = stream(dev, a.seconds + DROP * 0.1)[DROP:]
        dev.cmd("light off", "light")
        h1, se1, n1 = harmonics(on, p, nmax)
        table("modulation on, %d s" % n1, f, h1, se1, a.gain)
        if a.name:
            json.dump(dict(channel=a.channel, ma=a.ma, dac_mv=a.dac_mv, duty=a.duty, f_mod_hz=f, p_bclk=p, gain_db=a.gain,
                           started=time.strftime("%Y-%m-%dT%H:%M:%S"), seconds_on=n1, seconds_off=n0,
                           on=[dict(h=i + 1, re_fs=c.real, im_fs=c.imag, se_fs=s, nv=nv(abs(c), a.gain))
                               for i, (c, s) in enumerate(zip(h1, se1))],
                           off=[dict(h=i + 1, re_fs=c.real, im_fs=c.imag, se_fs=s, nv=nv(abs(c), a.gain))
                                for i, (c, s) in enumerate(zip(h0, se0))]),
                      open(a.name + ".json", "w"), indent=1)
            fr, db, k = spectrum(on)
            with open(a.name + ".csv", "w", newline="") as fh:
                fh.write("freq_hz,amp_dbfs,f_mod_hz,light,gain_db,fft_len_s,frames_averaged\n")
                for x, y in zip(fr, db):
                    fh.write("%.4f,%.2f,%.4f,1,%.1f,1.0,%d\n" % (x, y, f, a.gain, k))
            print("  saved %s.json and %s.csv" % (a.name, a.name))
    finally:
        for line in ("light off", "set current 0"):
            dev.send(line)
        time.sleep(0.3)
        dev.s.close()


if __name__ == "__main__":
    main()
