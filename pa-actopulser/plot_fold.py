"""Figure of a `pickup_tests.py fold` result: the pickup's transfer function against the LED
current (magnitude and delay-corrected lag per harmonic) and its waveform over one period.

usage: python plot_fold.py data/runN_fold.json out.png ["title"]
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# reference palette of the dataviz skill (light surface)
SURFACE, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, MUTED = "#257de0", "#f47230", "#b5b5b5"
FS, ADC_DELAY = 48000, 17.1

src, dst = sys.argv[1:3]
r = json.load(open(src))["results"][0]
title = sys.argv[3] if len(sys.argv) > 3 else "Pickup against LED current"
n, fn = np.array(r["n"]), np.array(r["fn"])
h, lag, snr = np.array(r["h_uv_per_a"]), np.array(r["lag_deg"]), np.array(r["snr"])
d = r["duty"] / 100
SNR_MIN = 3.5
good = (snr > SNR_MIN) & (np.abs(np.sin(np.pi * n * d)) >= 0.3)
fit = None
if good.sum() >= 4:                     # delay from the slope of the lag, weighted by SNR
    slope, icpt = np.polyfit(fn[good], np.unwrap(np.radians(lag[good])), 1, w=snr[good])
    fit = dict(delay_us=slope / (2 * np.pi) * 1e6, phase0_deg=float(np.degrees(icpt)))

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK, "axes.linewidth": 1})
has_fold = "fold_on" in r
fig, axes = plt.subplots(3 if has_fold else 2, 1, figsize=(8.4, 9.6 if has_fold else 6.6), facecolor=SURFACE)
fig.subplots_adjust(left=0.11, right=0.97, top=0.92, bottom=0.07, hspace=0.42)
fig.suptitle(title, x=0.11, ha="left", fontsize=13, fontweight="semibold")
fig.text(0.11, 0.945, "%d mA pulses, %.0f %% duty, %.1f Hz; harmonics of the pulse rate up to %.0f kHz"
         % (r["ma"], r["duty"], r["f"], fn.max() / 1e3), color=INK2, fontsize=9.5, va="top")


def style(ax, ylabel, xlabel=None):
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.set_ylabel(ylabel)
    if xlabel:
        ax.set_xlabel(xlabel)


# ---- magnitude
ax = axes[0]
style(ax, "pickup per ampere (µV/A)")
ax.plot(fn[~good] / 1e3, h[~good], "o", ms=5, color=MUTED, mec=SURFACE, mew=1.5, label="weak current harmonic or SNR < %g" % SNR_MIN)
ax.plot(fn[good] / 1e3, h[good], "o", ms=7, color=BLUE, mec=SURFACE, mew=2, label="harmonic with SNR > %g" % SNR_MIN)
ax.set_ylim(0, max(h[good].max() * 1.25, 1e-3) if good.any() else None)
ax.set_title("Size: microphone-input voltage per ampere of LED current", loc="left", fontsize=10.5, color=INK)
ax.legend(frameon=False, loc="upper right", fontsize=9, labelcolor=INK2)

# ---- lag
ax = axes[1]
style(ax, "lag behind the current (deg)", None if has_fold else "frequency (kHz)")
if good.sum() >= 2:
    ph = np.degrees(np.unwrap(np.radians(lag[good])))
    if fit:
        ff = np.linspace(0, fn.max(), 50)
        ax.plot(ff / 1e3, fit["phase0_deg"] + 360 * fit["delay_us"] * 1e-6 * ff, color=ORANGE, lw=2,
                label="straight-line fit: %.0f µs delay (sound covers %.0f mm in that time)"
                      % (fit["delay_us"], abs(fit["delay_us"]) * 0.343))
        ax.plot(ff / 1e3, fit["phase0_deg"] + 360 * 291e-6 * ff, color=MUTED, lw=1.5,
                label="what sound from 10 cm away would give (291 µs)")
    ax.plot(fn[good] / 1e3, ph, "o", ms=7, color=BLUE, mec=SURFACE, mew=2, label="measured (ADC delay removed)")
    ax.legend(frameon=False, loc="upper left", fontsize=9, labelcolor=INK2)
    ax.set_ylim(min(ph.min(), 90) - 20, max(ph.max(), 270) + 20)
    ax.set_yticks(np.arange(90, 271, 45))
ax.set_title("Timing: a signal that travels as sound lags more and more with frequency; this one does not",
             loc="left", fontsize=10.5, color=INK)
ax.set_xlabel("frequency (kHz)")

# ---- waveform over one period
if has_fold:
    ax = axes[2]
    period_ms = 1e3 / r["f"]
    t = (np.array(r["fold_t_cycles"]) * period_ms - ADC_DELAY / FS * 1e3) % period_ms
    order = np.argsort(t)
    scale = 2 * np.sqrt(2) / 10 ** (r["gain"] / 20) * 1e9          # FS fraction -> nV at the ADC input
    on, off = np.array(r["fold_on"]) * scale, np.array(r["fold_off"]) * scale
    style(ax, "microphone input (nV)", "time after the LED switches on (ms)")
    ax.axvspan(0, d * period_ms, color=ORANGE, alpha=0.10, lw=0)
    ax.plot(t[order], off[order], color=MUTED, lw=1.5, label="LED off (same averaging)")
    ax.plot(t[order], on[order], color=BLUE, lw=2, label="LED pulsing")
    ax.set_xlim(0, period_ms)
    ax.text(d * period_ms / 2, ax.get_ylim()[1], "LED on", ha="center", va="top", fontsize=9, color=INK2)
    ax.legend(frameon=False, loc="lower right", fontsize=9, labelcolor=INK2)
    ax.set_title("Shape: microphone signal averaged over the pulse period", loc="left", fontsize=10.5, color=INK)

fig.savefig(dst, dpi=140, facecolor=SURFACE)
print("saved", dst)
