"""Compare `pickup_tests.py fold` results: height of the rectangular-pulse copy in the
microphone signal, and the averaged waveforms as small multiples.

usage: python compare_folds.py out.png label=file.json [label=file.json ...]

Pulse height: least-squares fit of the measured harmonics z_n to A x (harmonics of a unit
rectangular pulse of the set duty, ADC delay applied). A is the step in nV at the ADC input
when the pulse switches on (negative: the signal goes down), its angle says how well the
measured waveform lines up with the pulse (0 or 180 deg: a plain copy).
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SURFACE, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, MUTED = "#257de0", "#b5b5b5"
FS, ADC_DELAY = 48000, 17.1
F_LO, F_HI = 1500, 16000            # harmonics used: above the worst room noise, inside the ADC passband


def pulse_height(r):
    n, fn = np.array(r["n"]), np.array(r["fn"])
    z = np.array(r["z_re"]) + 1j * np.array(r["z_im"])
    se = np.array(r["se"])
    d = r["duty"] / 100
    scale = 2 * np.sqrt(2) / 10 ** (r["gain"] / 20) * 1e9                      # FS fraction -> nV
    unit = 2 / (np.pi * n) * np.sin(np.pi * n * d) * np.exp(1j * np.pi * n * d)  # unit pulse, firmware convention
    unit = unit * np.exp(1j * (2 * np.pi * fn * ADC_DELAY / FS - np.arctan(12 / fn)))   # as seen after the ADC
    use = (fn >= F_LO) & (fn <= F_HI)
    w = 1 / se[use] ** 2
    a = np.sum(w * z[use] * np.conj(unit[use])) / np.sum(w * np.abs(unit[use]) ** 2)
    sa = 1 / np.sqrt(np.sum(w * np.abs(unit[use]) ** 2))
    return a * scale, sa * scale, int(use.sum())


items = [a.split("=", 1) for a in sys.argv[2:]]
runs = [(lab, json.load(open(path))["results"][0]) for lab, path in items]

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.linewidth": 1})
fig, axes = plt.subplots(len(runs), 1, figsize=(8.4, 2.6 * len(runs) + 1.0), facecolor=SURFACE, sharex=True, sharey=True)
axes = np.atleast_1d(axes)
fig.subplots_adjust(left=0.11, right=0.97, top=1 - 0.95 / (2.6 * len(runs) + 1.0), bottom=0.6 / (2.6 * len(runs) + 1.0),
                    hspace=0.28)
fig.suptitle("Microphone signal averaged over the pulse period", x=0.11, ha="left", fontsize=13, fontweight="semibold")
fig.text(0.11, 1 - 0.52 / (2.6 * len(runs) + 1.0), "505 Hz pulses, 15 % duty, 2 minutes each; gray: LED off, same averaging",
         color=INK2, fontsize=9.5, va="top")

print("%-28s %12s %10s %8s" % ("run", "step nV", "+- nV", "angle"))
for ax, (lab, r) in zip(axes, runs):
    a, sa, nh = pulse_height(r)
    print("%-28s %12.0f %10.0f %7.0f deg   (%d harmonics, %d mA set)" % (lab, abs(a), sa, np.angle(a, deg=True), nh, r["ma"]))
    period_ms = 1e3 / r["f"]
    d = r["duty"] / 100
    t = (np.array(r["fold_t_cycles"]) * period_ms - ADC_DELAY / FS * 1e3) % period_ms
    order = np.argsort(t)
    scale = 2 * np.sqrt(2) / 10 ** (r["gain"] / 20) * 1e9
    on, off = np.array(r["fold_on"]) * scale, np.array(r["fold_off"]) * scale
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.axvspan(0, d * period_ms, color="#f47230", alpha=0.10, lw=0)
    ax.plot(t[order], off[order], color=MUTED, lw=1.5)
    ax.plot(t[order], on[order], color=BLUE, lw=2)
    ax.set_xlim(0, period_ms)
    ax.set_ylabel("nV at the mic input")
    ax.set_title("%s: step of %.0f ± %.0f nV at switch-on" % (lab, abs(a), sa), loc="left", fontsize=10.5, color=INK)
axes[0].text(d * period_ms / 2, 0.97, "pulse on", transform=axes[0].get_xaxis_transform(), ha="center", va="top",
             fontsize=9, color=INK2)
axes[-1].set_xlabel("time after the pulse switches on (ms)")
fig.savefig(sys.argv[1], dpi=140, facecolor=SURFACE)
print("saved", sys.argv[1])
