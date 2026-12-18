"""Wet paper in the cell, 2.5 kHz line with the cover off, run by run and in 4-minute bins."""
import glob, json, math, os, sys, datetime as dt
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
D = sys.argv[1]; OUT = sys.argv[2]
K = 2 * math.sqrt(2) / 10 ** (42 / 20) * 1e9
SURFACE, INK, INK2, GRID, AXIS, MUTED, OFF = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#b5b5b5", "#257de0"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 9.5, "axes.labelcolor": INK2, "axes.edgecolor": AXIS,
                     "xtick.color": INK2, "ytick.color": INK2, "legend.frameon": False})
fs = sorted(glob.glob(os.path.join(D, "20_*_t*.json")))
R = [json.load(open(f)) for f in fs]
t0 = dt.datetime.fromisoformat(R[0]["started"])
t = np.array([(dt.datetime.fromisoformat(r["started"]) - t0).total_seconds() / 60 for r in R])
z = np.array([complex(r["on"][0]["re_fs"], r["on"][0]["im_fs"]) * K for r in R])
s = np.array([r["on"][0]["se_fs"] * K for r in R])
f, D_ = R[0]["f_mod_hz"], R[0]["duty"]
rot = np.exp(-1j * 2 * np.pi * f * 17.1 / 48000) * np.exp(-1j * math.pi * D_ / 100)
# reference: cover off before the paper went in (set 18, 2.5 kHz), and the cover-on pickup of set 19
def wm(pat):
    rr = [json.load(open(p)) for p in glob.glob(os.path.join(D, pat))]
    zz = np.array([complex(r["on"][0]["re_fs"], r["on"][0]["im_fs"]) * K for r in rr]); ss = np.array([r["on"][0]["se_fs"] * K for r in rr])
    w = 1 / ss ** 2; return (w * zz).sum() / w.sum(), 1 / math.sqrt(w.sum())
z18, s18 = wm("18_*_2500Hz_*_r*.json"); z19, s19 = wm("19_*_2500Hz_*_r*.json")
B = 4.0
edges = np.arange(0, t.max() + B, B)
bt, bz, bs = [], [], []
for a, b in zip(edges[:-1], edges[1:]):
    m = (t >= a) & (t < b)
    if m.sum() < 3: continue
    w = 1 / s[m] ** 2
    bz.append((w * z[m]).sum() / w.sum()); bs.append(1 / math.sqrt(w.sum())); bt.append((w * t[m]).sum() / w.sum())
bt, bz, bs = np.array(bt), np.array(bz), np.array(bs)
amp = np.abs(bz)
lag = np.degrees(np.angle(bz * rot)) % 360
lag_e = np.degrees(bs / amp)
(p1, p0), cov = np.polyfit(bt, amp, 1, w=1 / bs, cov="unscaled")
print("runs %d, %s to %s" % (len(R), R[0]["started"], R[-1]["started"]))
print("median error per run %.0f nV (before the paper, set 18: about 30 nV)" % np.median(s))
print("before the paper, set 18: %.0f +- %.0f nV, lag %.0f deg; cover on, set 19: %.0f +- %.0f nV" % (
    abs(z18), s18, math.degrees(np.angle(z18 * rot)) % 360, abs(z19), s19))
for a, b, c, d, e in zip(bt, amp, bs, lag, lag_e):
    print("  %5.1f min  %4.0f +- %3.0f nV  lag %4.0f +- %2.0f deg" % (a, b, c, d, e))
print("trend %.1f +- %.1f nV per minute (%.1f sigma), %.0f nV at the start, %.0f nV at the end" % (
    p1, math.sqrt(cov[0, 0]), p1 / math.sqrt(cov[0, 0]), p0, p0 + p1 * t.max()))
first, last = t < 10, t > t.max() - 10
for lab, m in (("first 10 min", first), ("last 10 min", last)):
    w = 1 / s[m] ** 2; zz = (w * z[m]).sum() / w.sum()
    print("  %s: %.0f +- %.0f nV, lag %.0f deg" % (lab, abs(zz), 1 / math.sqrt(w.sum()), math.degrees(np.angle(zz * rot)) % 360))

fig, (a1, a2) = plt.subplots(2, 1, figsize=(10.4, 6.6), sharex=True, gridspec_kw={"height_ratios": [2.2, 1], "hspace": 0.12})
fig.subplots_adjust(left=0.08, right=0.84, top=0.86, bottom=0.09)
fig.text(0.015, 1 - 0.08 / 6.6, "Wet paper in the cell: the 2.5 kHz line over 55 minutes, cover off", ha="left", va="top",
         fontsize=12.5, fontweight="semibold", color=INK)
fig.text(0.015, 1 - 0.38 / 6.6, "11 December, %s to %s. SWIR LED at 300 mA, 50 %% duty, 12 s runs back to back. The cover-on pickup here is about 40 nV." % (
    R[0]["started"][11:16], R[-1]["started"][11:16]), ha="left", va="top", fontsize=9.3, color=INK2)
for ax in (a1, a2):
    ax.grid(True, color=GRID, lw=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
a1.plot(t, np.abs(z), "o", ms=3.5, color=OFF, alpha=0.35, mec="none", label="each 12 s run")
a1.errorbar(bt, amp, yerr=bs, fmt="o-", color=OFF, ms=7, lw=2, mec=SURFACE, mew=1.5, elinewidth=1.2, capsize=0, label="4-minute mean, weighted")
a1.axhline(abs(z18), color=MUTED, lw=2, zorder=0)
a1.text(t.max() + 1.2, abs(z18), "before the paper\n(set 18, 14:12)\n%.0f nV" % abs(z18), va="center", fontsize=8.8, color=INK2)
a1.text(t.max() + 1.2, amp[-1] - 40, "last 4 min\n%.0f nV" % amp[-1], va="top", fontsize=8.8, color=INK)
a1.set_ylim(0, 1100); a1.set_ylabel("2.5 kHz line, nV")
a1.legend(loc="upper right", ncol=2)
a2.errorbar(bt, lag, yerr=lag_e, fmt="o-", color=OFF, ms=6, lw=2, mec=SURFACE, mew=1.5, elinewidth=1.2, capsize=0)
a2.axhline(math.degrees(np.angle(z18 * rot)) % 360, color=MUTED, lw=2, zorder=0)
a2.set_ylabel("Lag behind the light, °"); a2.set_xlabel("Minutes after the first run")
a2.set_ylim(60, 140); a2.set_xlim(-1, t.max() + 1)
fig.savefig(OUT, dpi=150, facecolor=SURFACE)
print("saved", OUT)
