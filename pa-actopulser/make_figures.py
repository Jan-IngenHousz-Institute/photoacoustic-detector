"""make_figures.py - the figures of FINDINGS.md, made from the files in data/.

    python make_figures.py

Writes figures/fig1_*.png to figures/fig5_*.png and prints every number that FINDINGS.md quotes.
Needs numpy and matplotlib, and fft_lines.py next to it. The GUI's environment (../pc-gui/.venv) has no matplotlib.

Conventions, the same as in lab-notebook.md:
  - amplitudes in nV peak at the ADC input, full scale x 2*sqrt(2) / 10^(gain/20);
  - "per ampere" divides by the current amplitude of the pulse train at that harmonic,
    I x 2/(pi n) x |sin(pi n D)|;
  - the light-driven part is the cover-off vector minus the cover-on vector, each the mean of
    its runs weighted by 1/error^2;
  - lag is behind the light: the ADC delay (17.1 samples) and the pulse's own phase removed.
"""
import csv
import glob
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import fft_lines

HERE = os.path.dirname(os.path.abspath(__file__))
D10 = os.path.join(HERE, "data", "261210")
D11 = os.path.join(HERE, "data", "261211")
OUT = os.path.join(HERE, "figures")
FS, ADC_DELAY = 48000.0, 17.1

# Reference palette of the dataviz skill, light surface. Slots 1 to 3 pass the all-pairs
# colour-vision checks. Each colour keeps one meaning in every figure.
SURFACE, INK, INK2, GRID, AXIS, MUTED = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#b5b5b5"
OFF = "#257de0"      # light reaches the cell: cover off, LED at the cell
ON = "#f47230"       # light blocked: cover on, foil, LED wrapped or pointing away (pickup)
LIGHT = "#00b894"    # light-driven part, cover off minus cover on

plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 9.5, "text.color": INK, "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS, "axes.linewidth": 1, "xtick.color": INK2, "ytick.color": INK2,
    "legend.frameon": False, "legend.fontsize": 8.8, "savefig.facecolor": SURFACE,
})


# ---------------------------------------------------------------- helpers
def kfs(gain_db):
    return 2 * math.sqrt(2) / 10 ** (gain_db / 20) * 1e9


def cur_amp(ma, duty_pct, n=1):
    return ma / 1000 * 2 / (math.pi * n) * abs(math.sin(math.pi * n * duty_pct / 100))


def light_frame(z, f, duty_pct, n=1):
    """Turn a measured vector into the response behind the light: ADC delay and pulse phase out."""
    return z * np.exp(-1j * 2 * np.pi * f * ADC_DELAY / FS) * np.exp(-1j * math.pi * n * duty_pct / 100)


def load_fold(path, fmax=24000, snr_min=3.0):
    """A `pickup_tests.py fold` run: response per ampere at every usable harmonic of 505 Hz."""
    r = json.load(open(path))["results"][0]
    n, fn = np.array(r["n"]), np.array(r["fn"])
    h, snr = np.array(r["h_uv_per_a"]), np.array(r["snr"])
    good = (snr > snr_min) & (np.abs(np.sin(np.pi * n * r["duty"] / 100)) >= 0.3) & (fn <= fmax)
    return fn[good], h[good], h[good] / snr[good]


def runs(*patterns, freq=None):
    out = []
    for pat in patterns:
        for p in sorted(glob.glob(os.path.join(D11, pat))):
            r = json.load(open(p))
            if freq is None or abs(r["f_mod_hz"] - freq) < 20:
                out.append(r)
    return out


def vec(r, n=1):
    h = next(x for x in r["on"] if x["h"] == n)
    k = kfs(r.get("gain_db", 42.0))
    return complex(h["re_fs"], h["im_fs"]) * k, h["se_fs"] * k


def wmean(rs, n=1):
    v = [vec(r, n) for r in rs]
    w = np.array([1 / s ** 2 for _, s in v])
    z = np.array([z for z, _ in v])
    return complex((w * z).sum() / w.sum()), 1 / math.sqrt(w.sum())


def light_part(unc, cov, n=1):
    """Cover off minus cover on. Returns nV, error, uV/A, error, lag behind the light."""
    u, su = wmean(unc, n)
    c, sc = wmean(cov, n)
    r = unc[0]
    d, s = u - c, math.hypot(su, sc)
    a = cur_amp(r["ma"], r["duty"], n)
    lag = math.degrees(np.angle(light_frame(d, r["f_mod_hz"] * n, r["duty"], n))) % 360
    return dict(nv=abs(d), se=s, uva=abs(d) / a / 1e3, uva_se=s / a / 1e3, lag=lag, u=u, c=c, su=su, sc=sc)


def style(ax, xlabel=None, ylabel=None, logy=False):
    ax.set_facecolor(SURFACE)
    if logy:
        ax.set_yscale("log")
    ax.grid(True, which="major", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)


def header(fig, title, subtitle):
    h = fig.get_size_inches()[1]                # place by inches, so every figure has the same spacing
    fig.text(0.015, 1 - 0.08 / h, title, ha="left", va="top", fontsize=12.5, fontweight="semibold", color=INK)
    fig.text(0.015, 1 - 0.38 / h, subtitle, ha="left", va="top", fontsize=9.3, color=INK2)


def panel_title(ax, text):
    ax.set_title(text, loc="left", fontsize=10.2, color=INK, pad=8)


def ebar(ax, x, y, e, color, marker, label=None, ms=5.5, lw=1.4, line=True, hollow=False, **kw):
    ax.errorbar(x, y, yerr=e, fmt=marker + ("-" if line else ""), color=color, ms=ms, lw=lw,
                mfc=SURFACE if hollow else color, mec=color if hollow else SURFACE, mew=1.4 if hollow else 1.2,
                elinewidth=0.9, capsize=0, label=label, **kw)


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print("  saved figures/%s" % name)


def show(label, lp):
    print("  %-34s %4.0f +- %3.0f nV = %.2f +- %.2f uV/A, lag %3.0f deg" % (label, lp["nv"], lp["se"], lp["uva"], lp["uva_se"], lp["lag"]))


# ---------------------------------------------------------------- spectra (figures 1 and 2)
def load_fft(path):
    """FFT export of the GUI or the .csv of harmonics_run.py: 1 Hz bins, sine peak in dBFS."""
    f, db, meta = [], [], None
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            f.append(float(row["freq_hz"]))
            db.append(float(row["amp_dbfs"]))
            meta = row
    return np.array(f), np.array(db), meta


def fft_mean(paths):
    """Power average of spectra taken with the same settings."""
    ps, meta = [], None
    for p in paths:
        f, db, meta = load_fft(p)
        ps.append(10 ** (db / 10))
    return f, np.mean(ps, axis=0), meta


def fft_line(f, p, meta):
    """The line at f_mod above the noise next to it (fft_lines.py), in nV, with its 2-sigma limit."""
    amp, lim, z, _ = fft_lines.line(f, p, float(meta["f_mod_hz"]))
    g = float(meta["gain_db"])
    return fft_lines.to_nv(amp, g), fft_lines.to_nv(lim, g), z


def line_label(name, nv, lim, z):
    return "%s: %s" % (name, "%.0f nV" % nv if z >= 3 else "no line, below %.0f nV" % lim)


def fft_panel(ax, f0, span, light, blocked, title):
    """light / blocked: (f, p, meta, name). Light reaches the cell in blue, light blocked in orange."""
    style(ax, "Frequency, Hz", None)
    for (f, p, meta, name), col, lw in ((light, OFF, 2.2), (blocked, ON, 1.3)):
        m = np.abs(f - f0) <= span
        nv, lim, z = fft_line(f, p, meta)
        ax.plot(f[m], 10 * np.log10(p[m]), color=col, lw=lw, label=line_label(name, nv, lim, z))
        print("  %-36s %s" % (name, line_label("line", nv, lim, z)))
    ax.set_xlim(f0 - span, f0 + span)
    ax.legend(loc="upper left")
    panel_title(ax, title)


# ---------------------------------------------------------------- figure 1, with magnets
def fig1():
    print("Figure 1, with magnets, 10 December, spectra at 5.5 kHz")
    red_at = fft_mean([os.path.join(D10, "02_redLED_pointing_5500kHz_300mA_10percentDuty.csv")])
    red_away = fft_mean([os.path.join(D10, "01_redLED_notpointing_5500kHz_300mA_10percentDuty.csv")])
    sw_open = fft_mean([os.path.join(D10, "05_swir_pointing_newposition_closedCell_5500kHz_300mA_50percentDuty_13avg.csv")])
    sw_foil = fft_mean([os.path.join(D10, "06_swir_pointing_newposition_closedCell_aluminium_5500kHz_300mA_50percentDuty_13avg.csv")])
    f0 = float(red_at[2]["f_mod_hz"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.6), sharey=True)
    fig.subplots_adjust(left=0.07, right=0.985, top=0.78, bottom=0.12, wspace=0.06)
    header(fig, "With magnets: blocking the red LED's light removes its line, blocking the SWIR LED's light changes nothing",
           "10 December, closed cell with wet black foam, 300 mA. Spectra around the modulation line at 5.5 kHz, 1 Hz bins.")
    fft_panel(ax1, f0, 100, red_at + ("LED at the cell",), red_away + ("LED pointing away",),
              "Red LED, 10 % duty, GUI exports 02 and 01")
    fft_panel(ax2, f0, 100, sw_open + ("no cover",), sw_foil + ("aluminium foil between LED and cell",),
              "SWIR LED, 50 % duty, GUI exports 05 and 06")
    ax1.set_ylabel("Amplitude, dBFS")
    ax1.set_ylim(-130, -60)
    save(fig, "fig1_with_magnets.png")


# ---------------------------------------------------------------- figure 2, without magnets
def fig2():
    print("Figure 2, without magnets, 11 December, spectra at 2.5 kHz")
    unc = fft_mean(sorted(glob.glob(os.path.join(D11, "06_*.csv")) + glob.glob(os.path.join(D11, "06c_*.csv"))))
    cov = fft_mean(sorted(glob.glob(os.path.join(D11, p)) [0] for p in ("05_*.csv", "05c_*.csv", "07_*.csv", "07c_*.csv")))
    f0 = float(unc[2]["f_mod_hz"])
    fig, ax = plt.subplots(figsize=(10.4, 4.6))
    fig.subplots_adjust(left=0.07, right=0.985, top=0.78, bottom=0.12)
    header(fig, "Without magnets: at 2.5 kHz the SWIR line stands out with the cover off and nearly vanishes with it on",
           "11 December, closed cell with wet black foam, SWIR LED at 300 mA and 50 % duty. Each spectrum is the power mean of its 12 s runs, 1 Hz bins.")
    fft_panel(ax, f0, 100, unc + ("cover off, runs 06 and 06c",), cov + ("cover on, runs 05, 05c, 07 and 07c",),
              "SWIR LED, magnets removed")
    ax.set_ylabel("Amplitude, dBFS")
    ax.set_ylim(-130, -60)
    save(fig, "fig2_without_magnets.png")


# ---------------------------------------------------------------- numbers for section 3, the pickup without magnets
PICKUP_SETS = [  # covered runs of 11 December at 300 mA: (label, patterns)
    ("05", ("05_*.json", "05b_*.json", "05c_*.json", "05d_*.json")),
    ("07", ("07_*.json", "07b_*.json", "07c_*.json", "07d_*.json")),
    ("09", ("09_*.json", "09b_*.json", "09c_*.json", "09d_*.json")),
    ("11", ("11_*.json", "11b_*.json", "11c_*.json", "11d_*.json")),
    ("13", ("13_*.json", "13b_*.json", "13c_*.json", "13d_*.json", "13e_*.json")),
    ("15", ("15_*_300mA_*_r*.json",)),
    ("19", ("19_*_r*.json",)),
]


def pickup_table():
    print("Section 3, the pickup with the light blocked, per ampere")
    fb, hb, _ = load_fold(os.path.join(D10, "14_swir_bare_1cm_fold_chD_505Hz_300mA_15percentDuty.json"))
    pts = []                                    # (f, uV/A, set)
    for lab, pats in PICKUP_SETS:
        for base in (2500, 3498.9):
            rs = runs(*pats, freq=base)
            for n in (1, 3, 5, 7, 9):
                if not rs or rs[0]["f_mod_hz"] * n > 23000:
                    continue
                z, s = wmean(rs, n)
                pts.append((rs[0]["f_mod_hz"] * n, abs(z) / cur_amp(rs[0]["ma"], rs[0]["duty"], n) / 1e3, lab))
    for fx in (2500, 3500, 7500, 10500, 12500, 17500):
        v = [p[1] for p in pts if abs(p[0] - fx) < 60]
        i = np.argmin(np.abs(fb - fx))
        print("  %5.0f Hz: without magnets %.2f to %.2f uV/A (%d values); with magnets, run 14 at %.0f Hz: %.1f" % (
            fx, min(v), max(v), len(v), fb[i], hb[i]))


# ---------------------------------------------------------------- figure 3, cover test at 2.5 kHz
def fig3():
    print("Figure 3, cover test, runs 05 to 07")
    cov1 = runs("05_*.json", "05c_*.json", freq=2500)
    unc = runs("06_*.json", "06c_*.json", freq=2500)
    cov2 = runs("07_*.json", "07c_*.json", freq=2500)
    lp = light_part(unc, cov1 + cov2)
    show("2.5 kHz light part, wet foam", lp)
    lp35 = light_part(runs("06b_*.json", "06d_*.json"), runs("05b_*.json", "05d_*.json", "07b_*.json", "07d_*.json"))
    show("3.5 kHz light part, wet foam", lp35)
    for lab, rs in (("cover on", cov1), ("cover off", unc), ("cover on again", cov2)):
        print("  2.5 kHz %-15s %s nV" % (lab, ", ".join("%.0f +- %.0f" % (abs(vec(r)[0]), vec(r)[1]) for r in rs)))
    print("  pickup with the cover on: %.0f nV = %.2f uV/A at 2.5 kHz, %.0f nV = %.2f uV/A at 3.5 kHz" % (
        abs(lp["c"]), abs(lp["c"]) / cur_amp(300, 50) / 1e3, abs(lp35["c"]), abs(lp35["c"]) / cur_amp(300, 50) / 1e3))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.9), gridspec_kw={"width_ratios": [1.15, 1]})
    fig.subplots_adjust(left=0.07, right=0.97, top=0.79, bottom=0.12, wspace=0.25)
    header(fig, "A cover between LED and cell takes the 2.5 kHz line from about 400 nV down to about 50 nV, and back",
           "11 December, magnets off, wet black foam, SWIR LED at 300 mA and 50 % duty, 12 s per run.")
    style(ax1, None, "2.5 kHz line, nV")
    xs = {"cover on": [1, 2], "cover off": [3.4, 4.4], "cover on again": [5.8, 6.8]}
    for (lab, x), rs, col, mk in zip(xs.items(), (cov1, unc, cov2), (ON, OFF, ON), ("s", "o", "s")):
        ebar(ax1, x, [abs(vec(r)[0]) for r in rs], [vec(r)[1] for r in rs], col, mk, line=False, ms=8)
    ax1.set_xticks([np.mean(x) for x in xs.values()])
    ax1.set_xticklabels(list(xs.keys()))
    ax1.grid(False, axis="x")
    ax1.set_xlim(0.3, 7.5)
    ax1.set_ylim(0, 520)
    panel_title(ax1, "2.5 kHz, each run in time order, 10:01 to 10:10")

    # 3.5 kHz: there the pickup is half the line, so the subtraction has to be done as vectors
    cv = runs("05b_*.json", "05d_*.json", "07b_*.json", "07d_*.json")
    uv = runs("06b_*.json", "06d_*.json")
    f35 = uv[0]["f_mod_hz"]
    style(ax2, "In phase with the light, nV", "Lagging the light by 90°, nV")
    c = light_frame(lp35["c"], f35, 50)
    u = light_frame(lp35["u"], f35, 50)
    for rs, col, mk in ((cv, ON, "s"), (uv, OFF, "o")):
        for r in rs:
            z = light_frame(vec(r)[0], r["f_mod_hz"], r["duty"])
            ax2.plot(z.real, z.imag, mk, color=col, ms=5, mfc=SURFACE, mec=col, mew=1.2, zorder=3)
    arrow = dict(arrowstyle="-|>,head_length=0.7,head_width=0.35", lw=2, shrinkA=0, shrinkB=0)
    ax2.annotate("", xy=(c.real, c.imag), xytext=(0, 0), arrowprops=dict(color=ON, **arrow), zorder=4)
    ax2.annotate("", xy=(u.real, u.imag), xytext=(0, 0), arrowprops=dict(color=OFF, **arrow), zorder=4)
    ax2.annotate("", xy=(u.real, u.imag), xytext=(c.real, c.imag), arrowprops=dict(color=LIGHT, **arrow), zorder=5)
    print("  3.5 kHz in the light frame: cover on %.0f nV at %.0f deg, cover off %.0f nV at %.0f deg" % (
        abs(c), math.degrees(np.angle(c)), abs(u), math.degrees(np.angle(u))))
    R = max(abs(c), abs(u))
    ax2.text(c.real - 0.1 * R, c.imag - 0.08 * R, "cover on, %.0f nV" % abs(c), fontsize=8.8, color=INK2, va="center", ha="right")
    ax2.text(u.real + 0.1 * R, u.imag + 0.04 * R, "cover off, %.0f nV" % abs(u), fontsize=8.8, color=INK2, va="bottom")
    mid = (c + u) / 2
    ax2.text(mid.real - 0.08 * R, mid.imag, "light-driven part\n%.0f nV, %.0f°\nbehind the light" % (lp35["nv"], lp35["lag"]),
             fontsize=8.8, color=INK, va="center", ha="right")
    ax2.axhline(0, color=AXIS, lw=1)
    ax2.axvline(0, color=AXIS, lw=1)
    ax2.set_xlim(-1.3 * R, 0.45 * R)
    ax2.set_ylim(-0.3 * R, 1.0 * R)
    ax2.set_aspect("equal")
    panel_title(ax2, "3.5 kHz as vectors: the pickup is half the line")
    save(fig, "fig3_cover_test.png")
    return lp, lp35


# ---------------------------------------------------------------- figure 4, more current
def fig4():
    print("Figure 4, current scan 15 and 16, warm-up 17 (afternoon, LED moved, beads in the cell)")
    fig = plt.figure(figsize=(10.4, 7.6))
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.985, top=0.86, bottom=0.08, hspace=0.42, wspace=0.18)
    header(fig, "Four times the current gives twice the light signal, and at 600 mA the LED loses output as it warms",
           "11 December afternoon, magnets off, SWIR LED at 50 % duty with the firmware limits off. Light-driven part = cover off minus cover on.")
    out = {}
    for k, (fx, fq) in enumerate(((2500, 2500), (3500, 3498.9))):
        ax = fig.add_subplot(gs[0, k])
        style(ax, "Peak LED current, mA", "Amplitude, nV" if k == 0 else None, logy=True)
        ax.set_xscale("log")
        I, L, Ls, C, Cs = [], [], [], [], []
        for ma in (150, 300, 600):
            unc = runs("16_*_%dHz_%dmA_*_r*.json" % (fx, ma))
            cov = runs("15_*_%dHz_%dmA_*_r*.json" % (fx, ma))
            lp = light_part(unc, cov)
            c, sc = wmean(cov)
            I.append(ma); L.append(lp["nv"]); Ls.append(lp["se"]); C.append(abs(c)); Cs.append(sc)
            show("%d Hz, %d mA, light part" % (fx, ma), lp)
            print("  %d Hz, %d mA, cover on %.0f +- %.0f nV" % (fx, ma, abs(c), sc))
        I, L, Ls = np.array(I, float), np.array(L), np.array(Ls)
        (p, c0), cov = np.polyfit(np.log(I), np.log(L), 1, w=L / Ls, cov="unscaled")
        out[fx] = (p, math.sqrt(cov[0, 0]))
        print("  %d Hz: light part ~ I^%.2f +- %.2f" % (fx, p, math.sqrt(cov[0, 0])))
        xx = np.array([130, 700])
        ax.plot(xx, L[0] * xx / I[0], "-", color=MUTED, lw=1.5, zorder=1)
        ax.text(560, L[0] * 560 / I[0] * 1.12, "proportional\nto the current", fontsize=8.5, color=INK2, ha="right", va="bottom")
        ebar(ax, I, L, Ls, LIGHT, "D", "light-driven part", ms=7)
        ebar(ax, I, C, Cs, ON, "s", "pickup, cover on", ms=7)
        ax.text(I[-1] * 1.06, L[-1], r"$\propto I^{%.2f}$" % p, fontsize=9.5, color=INK, va="center")
        ax.set_xticks([150, 300, 600])
        ax.set_xticklabels(["150", "300", "600"])
        ax.minorticks_off()
        ax.set_xlim(120, 760)
        ax.set_ylim(30, 4000)
        panel_title(ax, "%.1f kHz line, four 12 s runs per point" % (fx / 1000))
        if k == 0:
            ax.legend(loc="upper left")

    ax = fig.add_subplot(gs[1, :])
    style(ax, "Seconds after the light is switched on", "3.5 kHz light-driven part, nV")
    d = json.load(open(glob.glob(os.path.join(D11, "17_*.json"))[0]))
    k = kfs(d["gain_db"])
    pk = {}
    for ma in (150, 300, 600):
        c, _ = wmean(runs("15_*_3500Hz_%dmA_*_r*.json" % ma))
        pk[ma] = c
    by = {}
    for r in d["runs"]:
        z = np.array([complex(*v) if v else np.nan for v in r["nv"]])
        by.setdefault(r["ma"], []).append(z)
    styles = {600: (LIGHT, 2.2), 300: (INK2, 1.6), 150: (MUTED, 1.6)}
    for ma in (600, 300, 150):
        Z = np.array(by[ma])
        amp = np.abs(Z)
        Zc = np.where(amp < 3 * np.nanmedian(amp), Z, np.nan) - pk[ma]
        Lt = np.abs(Zc)
        m = np.nanmean(Lt, axis=0)
        t = np.arange(Lt.shape[1]) + 0.5
        col, lw = styles[ma]
        ax.plot(t, m, "-o", color=col, lw=lw, ms=5, mec=SURFACE, mew=1.2)
        ax.text(t[-1] + 0.3, m[-1], "%d mA, %d run%s" % (ma, len(by[ma]), "s" if len(by[ma]) > 1 else ""),
                va="center", fontsize=8.8, color=INK)
        print("  warm-up %d mA: seconds 1-3 %.0f nV, seconds 11-15 %.0f nV" % (ma, np.nanmean(Lt[:, :3]), np.nanmean(Lt[:, 10:])))
    ax.set_xlim(0, 17.5)
    ax.set_ylim(0, 480)
    panel_title(ax, "Warm-up, 3.5 kHz, cover off, mean over the runs, cover-on pickup removed")
    save(fig, "fig4_current.png")
    return out


# ---------------------------------------------------------------- figure 5, sample in or out
def fig5():
    print("Figure 5, sample in and out")
    rows = []
    for fx, unc_s, cov_s, unc_e, cov_e in (
            (2500, ("06_*.json", "06c_*.json"), ("05_*.json", "05c_*.json", "07_*.json", "07c_*.json"),
             ("08_*.json", "08c_*.json"), ("09_*.json", "09c_*.json")),
            (3500, ("06b_*.json", "06d_*.json"), ("05b_*.json", "05d_*.json", "07b_*.json", "07d_*.json"),
             ("08b_*.json", "08d_*.json"), ("09b_*.json", "09d_*.json"))):
        s = light_part(runs(*unc_s), runs(*cov_s))
        e = light_part(runs(*unc_e), runs(*cov_e))
        show("%d Hz, wet foam" % fx, s)
        show("%d Hz, empty cell" % fx, e)
        r = e["uva"] / s["uva"]
        print("  %d Hz: empty over wet foam %.2f +- %.2f" % (fx, r, r * math.hypot(e["uva_se"] / e["uva"], s["uva_se"] / s["uva"])))
        rows += [("%.1f kHz, wet foam in the cell" % (fx / 1000), s), ("%.1f kHz, cell empty" % (fx / 1000), e)]

    fig, ax = plt.subplots(figsize=(10.4, 3.4))
    fig.subplots_adjust(left=0.24, right=0.94, top=0.78, bottom=0.17)
    header(fig, "The empty cell still gives more than half of the signal",
           "11 December morning, magnets off, 300 mA, 50 % duty. Light-driven part, cover off minus cover on, four to six 12 s runs each.")
    style(ax, "Light-driven part per ampere, µV/A")
    ax.grid(False, axis="y")
    y = np.array([0, 1, 2.6, 3.6])
    vals = np.array([r[1]["uva"] for r in rows])
    errs = np.array([r[1]["uva_se"] for r in rows])
    ax.barh(y, vals, height=0.42, color=LIGHT, zorder=2)
    ax.errorbar(vals, y, xerr=errs, fmt="none", ecolor=INK, elinewidth=1, capsize=0, zorder=3)
    for yi, v, e in zip(y, vals, errs):
        ax.text(v + e + 0.04, yi, "%.2f" % v, va="center", fontsize=9, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, 2.6)
    save(fig, "fig5_sample_vs_empty.png")


if __name__ == "__main__":
    fig1()
    fig2()
    pickup_table()
    fig3()
    fig4()
    fig5()
