"""Line amplitudes at f_mod and its harmonics, from FFT exports of the GUI (FFT tab, Export) and from
the GUI's recorded measurements (GUI 1.2.0, photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt).

    python fft_lines.py data/261210/*.csv photoacoustic-data/261217/*.txt [--plot out.png]

The export is a power average of Hann-windowed frames; amp_dbfs is the sine peak re full scale.
f_mod falls between bins, so a line spreads over the main lobe. The sum of mag^2 over the lobe
is A^2 x 1.5 (the Hann noise bandwidth in bins). The noise in those bins is taken from the same
sum at 480 positions next to the line, so "line" is what stands above the noise.

Columns: line in dBFS and in nV peak at the ADC input (2 Vrms full scale, PGA gain removed),
"limit" = 2 sigma of the noise in the same units, z = excess over the noise in sigma.
A line below the limit is not detected.

--plot draws +-15 Hz around each harmonic. Files named <row>_<series>_... share a panel row
per <row> (for example redLED_pointing_..., redLED_notpointing_...).
"""
import csv
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-gui"))

FS_VPEAK = 2 * math.sqrt(2)     # V peak at full scale
HALF = 3                        # bins on each side of the line
NEAR = 250                      # bins on each side used for the noise
COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]


def load(path):
    if path.lower().endswith(".txt"):           # a recorded measurement of the GUI
        import pa_record
        r = pa_record.read_record(path)
        m = r["meta"]
        if m.get("record.format") != pa_record.FFT_FORMAT:
            sys.exit("%s is not a recorded FFT measurement" % path)
        meta = {"f_mod_hz": m["result.f_mod_hz"], "gain_db": m["measurement.adc_gain_db"],
                "frames_averaged": m["record.frames_averaged"], "fft_len_s": m["fft.frame_s"]}
        return r["spectrum"]["freq_hz"], r["spectrum"]["amp_dbfs"], meta
    f, db, meta = [], [], None
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            f.append(float(row["freq_hz"]))
            db.append(float(row["amp_dbfs"]))
            meta = row
    return np.array(f), np.array(db), meta


def line(f, p, f_line):
    """p = mag^2 per bin. Returns (amplitude FS, 2-sigma limit FS, z, noise per bin dBFS)."""
    k = int(round(f_line / (f[1] - f[0])))
    s = p[k - HALF:k + HALF + 1].sum()
    off = np.array([p[j - HALF:j + HALF + 1].sum() for j in range(k - NEAR, k + NEAR + 1)
                    if abs(j - k) > 3 * HALF + 2])
    med, lo, hi = np.percentile(off, [50, 16, 84])
    sd = (hi - lo) / 2
    exc = s - med
    idx = np.arange(k - NEAR, k + NEAR + 1)
    noise = np.median(p[idx[np.abs(idx - k) > 3 * HALF + 2]])
    return (math.sqrt(max(exc, 0.0) / 1.5), math.sqrt(2 * sd / 1.5), exc / sd,
            10 * math.log10(noise))


def to_nv(amp_fs, gain_db):
    return amp_fs * FS_VPEAK / 10 ** (gain_db / 20) * 1e9


def main():
    args = sys.argv[1:]
    plot = None
    if "--plot" in args:
        i = args.index("--plot")
        plot = args[i + 1]
        del args[i:i + 2]
    if not args:
        sys.exit(__doc__)
    data = []
    for path in args:
        f, db, meta = load(path)
        fmod, gain = float(meta["f_mod_hz"]), float(meta["gain_db"])
        name = os.path.splitext(os.path.basename(path))[0]
        nh = int((f[-1] - NEAR) // fmod)
        res = []
        print("\n%s\n  f_mod %.4f Hz, gain %.0f dB, %s frames of %s s" % (
            name, fmod, gain, meta["frames_averaged"], meta["fft_len_s"]))
        print("  harm     f Hz   line dBFS   line nV   limit nV       z   noise/bin dBFS")
        p = 10 ** (db / 10)
        for h in range(1, nh + 1):
            amp, lim, z, nb = line(f, p, fmod * h)
            res.append((to_nv(amp, gain), to_nv(lim, gain)))
            print("  %4d %8.1f   %9s  %8.1f   %8.1f  %6.1f   %8.1f" % (
                h, fmod * h, "%.1f" % (20 * math.log10(amp)) if amp > 0 else "-",
                to_nv(amp, gain), to_nv(lim, gain), z, nb))
        data.append((name, f, db, fmod, res))
    if plot:
        draw(data, plot)


def draw(data, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = {}
    for d in data:
        rows.setdefault(d[0].split("_")[0], []).append(d)
    ncol = min(3, min(len(d[4]) for d in data))
    fig, axes = plt.subplots(len(rows), ncol, figsize=(3.4 * ncol, 2.9 * len(rows)),
                             sharey=True, squeeze=False)
    for r, (rname, items) in enumerate(rows.items()):
        for c in range(ncol):
            ax = axes[r][c]
            for i, (name, f, db, fmod, res) in enumerate(items):
                k = int(round(fmod * (c + 1)))
                x = f[k - 15:k + 16] - fmod * (c + 1)
                series = name.split("_")[1] if "_" in name else name
                ax.plot(x, db[k - 15:k + 16], color=COLORS[i % len(COLORS)], lw=2, label=series)
                nv, lim = res[c]
                txt = "%s: %.0f nV" % (series, nv) if nv > lim else "%s: below %.0f nV" % (series, lim)
                ax.text(0.03, 0.95 - 0.09 * i, txt, transform=ax.transAxes, va="top",
                        fontsize=8, color="#191919")
            ax.set_title("%s, %s = %.0f Hz" % (rname, "f" if c == 0 else "%df" % (c + 1),
                                               items[0][3] * (c + 1)), fontsize=9, color="#191919")
            ax.grid(color="#e6e6e6", lw=0.6)
            ax.tick_params(labelsize=8, colors="#666666")
            for s in ax.spines.values():
                s.set_color("#cccccc")
            if c == 0:
                ax.set_ylabel("dBFS", fontsize=8, color="#666666")
            if r == len(rows) - 1:
                ax.set_xlabel("offset from the line, Hz", fontsize=8, color="#666666")
        axes[r][ncol - 1].legend(fontsize=8, frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    print("\nplot: " + out)


if __name__ == "__main__":
    main()
