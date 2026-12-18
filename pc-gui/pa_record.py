"""
pa_record.py - recorded measurements of the photoacoustic detector: FFT measurements and frequency sweeps.

Every record is one tab-separated text file in a folder per day of the data folder,

    photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt

where NNN counts up within the day's folder (001, 002, ...; existing files that start with a number count
too). A file holds:

    # key: value lines         metadata: record, result, software, device, settings, calibration, column meanings
    [spectrum]                 FFT measurement: the power-averaged spectrum, one row per frequency bin
    [analysed]                 sweep: one row per frequency, amplitude (the sweep's gain curve) and phase
    [blocks]                   one row per 100 ms block: the firmware's lock-in values
    [samples]                  one row per block: its raw microphone samples (int16, full scale 32768)

read_record(path) reads either kind back (numpy arrays per column); see README.md, "Recorded measurements".

The data folder is "photoacoustic-data" in the folder the program is launched from: the folder of
PhotoacousticDetector.exe for the standalone build, the current folder when run from source. When that
folder cannot be written (for example under Program Files) it falls back to Documents.
"""

import math
import os
import re
import sys
import tempfile
import time

import numpy as np

import pa_limits

FORMAT = "pa-sweep-record 1"
FFT_FORMAT = "pa-fft-record 1"
DATA_DIR_NAME = "photoacoustic-data"
DAY_FORMAT = "%y%m%d"                   # day folders: 261217
SECTIONS = ("spectrum", "analysed", "blocks", "samples")
HARMONICS = 7                           # harmonics of f_mod reported with a spectrum

_BAD_CHARS = '<>:"/\\|?*'
_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {"COM%d" % i for i in range(1, 10)} | {"LPT%d" % i for i in range(1, 10)}
_NUMBERED = re.compile(r"^(\d+)_")

ANALYSED_COLUMNS = [
    ("step", "frequency step, 1 = first"),
    ("f_set_hz", "frequency requested by the sweep plan"),
    ("f_hz", "modulation frequency the firmware made: 3.072 MHz / p_bclk"),
    ("p_bclk", "modulation period in I2S bit clocks"),
    ("n_blocks", "100 ms blocks averaged"),
    ("amp_fs", "amplitude of the vector average of the blocks, sine peak as a fraction of the ADC full scale"),
    ("amp_dbfs", "amp_fs in dBFS"),
    ("amp_rel_db", "amp_dbfs relative to the largest amplitude of this sweep (0 dB at the maximum)"),
    ("amp_mpa_peak", "amp_fs converted to sound pressure, mPa peak, with the calibration above and adc_gain_db"),
    ("phase_deg", "phase of the vector average: lag of the microphone signal behind the LED rising edge"),
    ("amp_sem_fs", "standard error of the vector average (spread of the blocks / sqrt(n)), fraction of full scale"),
    ("phase_sem_deg", "phase uncertainty from amp_sem_fs: degrees(amp_sem_fs / amp_fs)"),
    ("re_fs", "real part of the vector average, fraction of full scale"),
    ("im_fs", "imaginary part of the vector average (amplitude * exp(i * phase))"),
    ("adc_gain_db", "ADC analog gain during the step"),
    ("light", "1 if the modulation was on in every averaged block, 0 if off in every block, -1 if mixed"),
    ("overloads", "averaged blocks flagged as overloaded (|sample| >= 98 % of full scale)"),
    ("freq_mismatch", "averaged blocks whose firmware frequency differs from f_hz (should be 0)"),
]

_BLOCK_COMMON = [
    ("seq", "block number from the firmware (100 ms each); pairs the block with its row in [samples]"),
    ("t_ms", "Pico time of the block, ms since the firmware started"),
    ("pc_t_s", "PC time the block arrived, s after the record started"),
    ("fw_freq_hz", "modulation frequency the firmware reported with the block"),
    ("light", "1 = modulation on during the block"),
    ("adc_gain_db", "ADC analog gain the firmware reported with the block"),
    ("i", "lock-in in-phase sum as sent by the firmware (raw units)"),
    ("q", "lock-in quadrature sum as sent by the firmware (raw units)"),
    ("amp_fs", "lock-in amplitude of the block, sine peak as a fraction of full scale (24-bit samples)"),
    ("amp_dbfs", "amp_fs in dBFS"),
    ("phase_deg", "lock-in phase of the block: lag behind the LED rising edge"),
    ("rms_fs", "RMS of the block, fraction of full scale"),
    ("rms_dbfs", "rms_fs in dBFS"),
    ("dc_fs", "mean of the block, fraction of full scale"),
    ("peak", "largest |sample| of the block, int16 units"),
    ("overload", "1 = |sample| >= 98 % of full scale in the block"),
    ("clock_ok", "1 = the ADC reported a valid clock"),
    ("mod_seq", "modulator restart counter from the firmware"),
    ("ph0_cycles", "lock-in reference phase at the first sample of the block, cycles (from the raw-sample message)"),
    ("p_bclk", "modulation period of the block in I2S bit clocks (from the raw-sample message): the reference "
               "advances 64 / p_bclk cycles per sample"),
    ("samples", "1 = the block's raw samples are in [samples], 0 = they were dropped on the USB link"),
]
BLOCK_COLUMNS = [("step", "frequency step the block belongs to")] + _BLOCK_COMMON
FFT_BLOCK_COLUMNS = _BLOCK_COMMON + [
    ("in_fft", "1 = the block's samples are in at least one averaged FFT frame; 0 = they are not (a frame cut "
               "short by a gap in the sample stream, or by the end of an aborted measurement)"),
]
SPECTRUM_COLUMNS = [
    ("freq_hz", "centre frequency of the FFT bin"),
    ("amp_dbfs", "sine peak amplitude of the bin relative to the ADC full scale, from the power average of "
                 "the frames: 20 log10(2 sqrt(mean |X|^2) / sum(window))"),
]


# ---------------------------------------------------------------- folder and file names
def launch_folder():
    """Folder the program runs from: the .exe's folder for the standalone build, else the current folder."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.getcwd()


def _writable(folder):
    try:
        os.makedirs(folder, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass
        return True
    except OSError:
        return False


def data_folder(base=None):
    """photoacoustic-data in `base` (default: the launch folder), created if needed. Falls back to
    Documents/photoacoustic-data, then to the user's home folder, when the folder cannot be written.
    Returns (path, fell_back)."""
    first = os.path.join(base or launch_folder(), DATA_DIR_NAME)
    if _writable(first):
        return os.path.realpath(first), False
    home = os.path.expanduser("~")
    for alt in (os.path.join(home, "Documents", DATA_DIR_NAME), os.path.join(home, DATA_DIR_NAME)):
        if _writable(alt):
            return os.path.realpath(alt), True
    return first, True


def clean_name(name):
    """A file name from what the user typed: characters Windows forbids become '_', no trailing dots or
    spaces, no '.txt' typed twice, no reserved device names. '' if nothing usable is left."""
    s = "".join("_" if (c in _BAD_CHARS or ord(c) < 32) else c for c in (name or "").strip())
    if s.lower().endswith(".txt"):
        s = s[:-4]
    s = s.strip().rstrip(" .")
    if s and s.split(".")[0].upper() in _RESERVED:
        s = "_" + s
    return s[:120]


def day_folder(data_dir, t=None):
    """The data folder's folder for the day of time t (default now): <data_dir>/<YYMMDD>."""
    return os.path.join(data_dir, time.strftime(DAY_FORMAT, time.localtime(t)))


def next_number(folder):
    """One more than the largest number that starts a name in `folder` followed by '_' ('004_leaf.txt' and
    '12_old.csv' count; 'notes.txt' does not). 1 for an empty or missing folder."""
    try:
        names = os.listdir(folder)
    except OSError:
        return 1
    return 1 + max([int(m.group(1)) for m in map(_NUMBERED.match, names) if m] or [0])


def numbered_path(data_dir, name, t=None):
    """(number, path) for a new record called `name` (already cleaned): <data_dir>/<YYMMDD>/<NNN>_<name>.txt."""
    folder = day_folder(data_dir, t)
    k = next_number(folder)
    return k, os.path.join(folder, "%03d_%s.txt" % (k, name))


def free_path(path):
    """(number, path): `path` with the next free number of its folder when a file of that name exists
    already, else (None, path)."""
    if not os.path.exists(path):
        return None, path
    folder, base = os.path.split(path)
    m = _NUMBERED.match(base)
    k = next_number(folder)
    return k, os.path.join(folder, "%03d_%s" % (k, base[m.end():] if m else base))


def spectrum_metrics(f, db, f_mod, span_hz=300.0, harmonics=HARMONICS):
    """What the FFT tab reports about a spectrum (dBFS, sine peak): the peak at f_mod (the largest of the three
    bins nearest to it: f_mod falls between bins in general), the noise floor next to it (median of the bins
    within span_hz, leaving out 2.5 bins around every harmonic) and the peaks of harmonics 1..`harmonics`
    below the Nyquist frequency. Values that cannot be computed are None."""
    out = {"bin_hz": None, "peak_dbfs": None, "noise_dbfs": None, "snr_db": None, "harmonics_dbfs": []}
    if f is None or len(f) < 4 or not f_mod:
        return out
    df = float(f[1] - f[0])
    out["bin_hz"] = df

    def peak(fh):
        i = int(round(fh / df))
        return float(db[max(0, i - 1):i + 2].max()) if i < len(db) - 1 else None

    sel = (np.abs(f - f_mod) <= span_hz) & (f > 20)
    for h in range(1, harmonics + 1):
        sel &= np.abs(f - f_mod * h) > 2.5 * df
    out["peak_dbfs"] = peak(f_mod)
    if sel.any():
        out["noise_dbfs"] = float(np.median(db[sel]))
    if out["peak_dbfs"] is not None and out["noise_dbfs"] is not None:
        out["snr_db"] = out["peak_dbfs"] - out["noise_dbfs"]
    out["harmonics_dbfs"] = [p for p in (peak(f_mod * h) for h in range(1, harmonics + 1)) if p is not None]
    return out


# ---------------------------------------------------------------- the record
def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return "" if math.isnan(v) else "%.10g" % v
    if isinstance(v, (list, tuple)):
        return ", ".join(_fmt(x) for x in v)
    return str(v).replace("\r", " ").replace("\n", " ")


def _flatten(d, prefix=""):
    out = []
    for k, v in d.items():
        if isinstance(v, dict):
            out += _flatten(v, prefix + str(k) + ".")
        else:
            out.append((prefix + str(k), v))
    return out


def _sections(sections):
    """Header lines of (title, dict or list of (key, value)) sections."""
    out = []
    for title, items in sections:
        out.append("#")
        out.append("# [%s]" % title)
        pairs = items.items() if isinstance(items, dict) else items
        out += ["# %s: %s" % (k, _fmt(v)) for k, v in pairs]
    return out


def _block_fields(b, bu):
    """The _BLOCK_COMMON fields of data message b; bu = (samples, burst message) or None."""
    return [
        str(b["seq"]), str(b.get("t", "")), "%.3f" % b.get("_pc_t", 0.0),
        "%.4f" % b.get("freq", 0.0), _fmt(bool(b.get("light"))), "%.1f" % b.get("gain", 0.0),
        _fmt(b.get("i")), _fmt(b.get("q")), "%.7g" % b["amp"], "%.3f" % pa_limits.dbfs(b["amp"]),
        "%.3f" % b["ph"], _fmt(b.get("rms")), _fmt(b.get("rms_db")), _fmt(b.get("dc")),
        _fmt(b.get("peak")), _fmt(bool(b.get("ovl"))), _fmt(bool(b.get("clk"))),
        _fmt(b.get("mod_seq")), ("%.6f" % bu[1]["ph0"]) if bu and "ph0" in bu[1] else "",
        _fmt(bu[1].get("p_bclk")) if bu else "", "1" if bu else "0",
    ]


def _atomic_write(path, write_body):
    """Call write_body(file) on a temporary file next to `path` and rename it at the end, so a failed write
    leaves no partial file."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".record-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            write_body(fh)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _vector_mean(blocks):
    """(mean, standard error) of the blocks' lock-in vectors amp * exp(i * phase); sem NaN for one block."""
    z = np.array([b["amp"] * np.exp(1j * math.radians(b["ph"])) for b in blocks])
    zm = complex(z.mean())
    n = len(z)
    sem = float(np.sqrt(np.sum(np.abs(z - zm) ** 2) / (n * (n - 1)))) if n > 1 else float("nan")
    return zm, sem


class SweepRecord:
    """Everything of one recorded sweep: the plan, the averaged blocks of every step and their raw samples.

    meta: list of (section title, dict or list of (key, value)) written into the header as given.
    """

    def __init__(self, name, path, meta, cal, number=None):
        self.name = name
        self.path = path
        self.number = number            # NNN of NNN_<name>.txt
        self.note = ""
        self.meta = list(meta)
        self.cal = cal
        self.t0 = time.time()
        self.started = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.finished = None
        self.status = "running"
        self.steps = []                 # {"f_set", "f_hz", "p_bclk", "blocks": [data messages]}
        self.bursts = {}                # seq -> (int16 samples, burst message without the samples)
        self.status_msgs = []           # device status messages received while recording
        self.written = None             # path once written

    # ---- collecting
    def new_step(self, f_set, f_hz, p_bclk):
        self.steps.append({"f_set": f_set, "f_hz": f_hz, "p_bclk": p_bclk, "blocks": []})

    def begin_average(self):
        """Blocks seen while the step settled do not count; their raw samples are dropped."""
        if self.steps:
            self.steps[-1]["blocks"] = []
        keep = self.wanted_seqs()
        self.bursts = {s: v for s, v in self.bursts.items() if s in keep}

    def add_block(self, msg):
        if self.finished or not self.steps:
            return
        m = dict(msg)
        m["_pc_t"] = time.time() - self.t0
        self.steps[-1]["blocks"].append(m)

    def add_burst(self, samples, meta):
        seq = meta.get("seq")
        if seq is None:
            return
        if self.finished and (seq not in self.wanted_seqs() or seq in self.bursts):
            return
        self.bursts[seq] = (np.array(samples, dtype=np.int16), {k: v for k, v in meta.items() if k != "b64"})

    def finish(self, status):
        if not self.finished:
            self.finished = time.strftime("%Y-%m-%dT%H:%M:%S")
            self.t_end = time.time()
            self.status = status

    # ---- views
    def blocks(self):
        """(step number, data message) of every averaged block, in order."""
        return [(k, b) for k, st in enumerate(self.steps, 1) for b in st["blocks"]]

    def wanted_seqs(self):
        return {b["seq"] for _, b in self.blocks()}

    def missing_samples(self):
        return sorted(s for s in self.wanted_seqs() if s not in self.bursts)

    def analyse(self):
        """One dict per step with averaged blocks, in ANALYSED_COLUMNS order."""
        rows = []
        for k, st in enumerate(self.steps, 1):
            bl = st["blocks"]
            if not bl:
                continue
            zm, sem = _vector_mean(bl)
            n = len(bl)
            amp = abs(zm)
            gain = float(np.mean([b.get("gain", 0.0) for b in bl]))
            lights = {bool(b.get("light")) for b in bl}
            rows.append({
                "step": k, "f_set_hz": st["f_set"], "f_hz": st["f_hz"], "p_bclk": st["p_bclk"], "n_blocks": n,
                "amp_fs": amp, "amp_dbfs": pa_limits.dbfs(amp), "amp_rel_db": None,
                "amp_mpa_peak": self.cal.amp_fs_to_pa(amp, gain) * 1e3,
                "phase_deg": math.degrees(math.atan2(zm.imag, zm.real)),
                "amp_sem_fs": sem, "phase_sem_deg": math.degrees(sem / amp) if amp > 0 and n > 1 else float("nan"),
                "re_fs": zm.real, "im_fs": zm.imag,
                "adc_gain_db": gain,
                "light": (1 if lights == {True} else 0 if lights == {False} else -1),
                "overloads": sum(1 for b in bl if b.get("ovl")),
                "freq_mismatch": sum(1 for b in bl if abs(b.get("freq", st["f_hz"]) - st["f_hz"]) > 1e-3),
            })
        if rows:
            top = max(r["amp_dbfs"] for r in rows)
            for r in rows:
                r["amp_rel_db"] = r["amp_dbfs"] - top
        return rows

    def samples_per_block(self):
        return len(next(iter(self.bursts.values()))[0]) if self.bursts else 0

    # ---- writing
    def header_lines(self, rows):
        blocks = self.blocks()
        missing = self.missing_samples()
        nsamp = self.samples_per_block()
        dur = (getattr(self, "t_end", time.time()) - self.t0)
        rec = [
            ("format", FORMAT),
            ("name", self.name),
            ("number", self.number),
            ("file", os.path.basename(self.path)),
            ("note", self.note),
            ("started", self.started),
            ("finished", self.finished or ""),
            ("duration_s", round(dur, 1)),
            ("status", self.status),
            ("steps_measured", len(rows)),
            ("blocks_averaged", len(blocks)),
            ("blocks_with_samples", len(blocks) - len(missing)),
            ("blocks_without_samples", len(missing)),
            ("samples_per_block", nsamp or ""),
            ("overloaded_blocks", sum(1 for _, b in blocks if b.get("ovl"))),
        ]
        if rows:
            best = max(rows, key=lambda r: r["amp_fs"])
            rec += [("max_amp_dbfs", round(best["amp_dbfs"], 3)), ("max_at_hz", round(best["f_hz"], 4))]
        out = ["# Photoacoustic detector: recorded frequency sweep", "#", "# [record]"]
        out += ["# %s: %s" % (k, _fmt(v)) for k, v in rec]
        sections = list(self.meta)
        if self.status_msgs:
            sections.append(("device status at start", _flatten(self.status_msgs[0])))
            if len(self.status_msgs) > 1:
                sections.append(("device status at end", _flatten(self.status_msgs[-1])))
        sections.append(("columns of [analysed]", ANALYSED_COLUMNS))
        sections.append(("columns of [blocks]", BLOCK_COLUMNS))
        sections.append(("columns of [samples]", [
            ("step", "frequency step"), ("seq", "block number, as in [blocks]"),
            ("s0000 .. s%04d" % (max(nsamp, 1) - 1),
             "raw microphone samples of the block at the ADC rate (firmware.fs), int16: divide by 32768 for a "
             "fraction of full scale; the top 16 bits of the ADC's 24-bit samples, so a block's lock-in "
             "recomputed from them differs slightly from amp_fs in [blocks]")]))
        out += _sections(sections)
        out.append("#")
        return out

    def write(self, path=None):
        """Write the record; a temporary file is renamed at the end, so a failed write leaves no partial file.
        Returns the path."""
        path = path or self.path
        rows = self.analyse()
        lines = self.header_lines(rows)

        def body(fh):
            fh.write("\n".join(lines) + "\n")
            fh.write("[analysed]\n")
            fh.write("\t".join(c for c, _ in ANALYSED_COLUMNS) + "\n")
            for r in rows:
                fh.write("\t".join((
                    str(r["step"]), "%.4f" % r["f_set_hz"], "%.4f" % r["f_hz"], str(r["p_bclk"]),
                    str(r["n_blocks"]), "%.7g" % r["amp_fs"], "%.3f" % r["amp_dbfs"], "%.3f" % r["amp_rel_db"],
                    "%.6g" % r["amp_mpa_peak"], "%.3f" % r["phase_deg"],
                    "" if math.isnan(r["amp_sem_fs"]) else "%.4g" % r["amp_sem_fs"],
                    "" if math.isnan(r["phase_sem_deg"]) else "%.4g" % r["phase_sem_deg"],
                    "%.7g" % r["re_fs"], "%.7g" % r["im_fs"],
                    "%.1f" % r["adc_gain_db"], str(r["light"]), str(r["overloads"]), str(r["freq_mismatch"]),
                )) + "\n")
            fh.write("[blocks]\n")
            fh.write("\t".join(c for c, _ in BLOCK_COLUMNS) + "\n")
            for k, b in self.blocks():
                fh.write("\t".join([str(k)] + _block_fields(b, self.bursts.get(b["seq"]))) + "\n")
            fh.write("[samples]\n")
            fh.write("\t".join(["step", "seq"] + ["s%04d" % i for i in range(self.samples_per_block())]) + "\n")
            for k, b in self.blocks():
                bu = self.bursts.get(b["seq"])
                if bu is not None:
                    fh.write("%d\t%d\t" % (k, b["seq"]) + "\t".join(map(str, bu[0].tolist())) + "\n")

        _atomic_write(path, body)
        self.written = path
        return path


class FftRecord:
    """One FFT measurement at fixed settings: the power average of `frames` Hann frames of `frame_blocks`
    100 ms blocks each, 50 % overlap, cut from the gap-free stream of raw samples, together with every block's
    lock-in values and raw samples.

    Feed it every data message (add_block) and raw-sample message (add_burst) from the device. It starts at
    the second of two consecutive blocks measured at the settings in `expect` (light, freq, gain) with the
    same modulator start (mod_seq): the block before may straddle a setting changed just before the start,
    or the modulator's start. A later block at other settings, or with the modulator restarted, makes
    add_block return why the measurement cannot go on. add_burst
    returns True once all frames are in. A gap in the sample stream (raw samples lost on the USB link) drops
    the frame being collected; the measurement then runs on until it has all its frames.

    meta: list of (section title, dict or list of (key, value)) written into the header as given.
    """

    WAIT_BLOCKS = 30            # blocks to wait for the device to report the expected settings

    def __init__(self, name, path, meta, cal, frame_blocks, frames, number=None, expect=None):
        self.name = name
        self.path = path
        self.number = number
        self.note = ""
        self.meta = list(meta)
        self.cal = cal
        self.frame_blocks = int(frame_blocks)
        self.frames_planned = int(frames)
        self.expect = dict(expect or {})
        self.prev = None                # the block before the start
        self.t0 = time.time()
        self.started = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.finished = None
        self.status = "running"
        self.blocks = []                # accepted data messages, in order
        self.seqs = set()               # their block numbers
        self.bursts = {}                # seq -> (int16 samples, burst message without the samples)
        self.status_msgs = []           # device status messages received while recording
        self.written = None
        self.first_seq = None
        self.waited = 0                 # blocks seen before the device reported the expected settings
        # spectrum
        self.n = None                   # samples per frame
        self.fs = None
        self.win = None
        self.power = None               # sum of |X|^2 over the frames
        self.frames_done = 0
        self.gaps = 0                   # frames dropped because of a gap in the sample stream
        self.buf = np.zeros(0)          # samples of the current gap-free stretch not yet used up
        self.buf_pos = 0                # index of buf[0] within that stretch
        self.buf_blocks = []            # (seq, first, end) sample indices of the blocks in buf
        self.last_seq = None
        self.in_fft = set()             # seqs whose samples are in an averaged frame
        self.p_bclk = None

    # ---- collecting
    @staticmethod
    def _state(m):
        return bool(m.get("light")), float(m.get("freq", 0.0)), float(m.get("gain", 0.0))

    def _differs(self, m, ref):
        """Why block m was measured at other settings than ref (data message or expect dict), or None."""
        light, freq, gain = self._state(m)
        if light != bool(ref.get("light")):
            return "the light switched %s" % ("on" if light else "off")
        if ref.get("freq") is not None and abs(freq - float(ref["freq"])) > 1e-3:
            return "the modulation frequency changed to %.3f Hz" % freq
        if ref.get("gain") is not None and abs(gain - float(ref["gain"])) > 0.01:
            return "the ADC gain changed to %.1f dB" % gain
        if "mod_seq" in ref and m.get("mod_seq") != ref.get("mod_seq"):
            return "the modulation restarted"
        return None

    def add_block(self, msg):
        """Take a data message. Returns None, or why the measurement cannot go on."""
        if self.finished:
            return None
        if self.first_seq is None:
            why = self._differs(msg, self.expect) if self.expect else None
            prev, self.prev = self.prev, (None if why else msg)
            if why or prev is None or prev["seq"] != msg["seq"] - 1 or prev.get("mod_seq") != msg.get("mod_seq"):
                self.waited += 1
                if self.waited >= self.WAIT_BLOCKS:
                    return "the device does not report the settings shown (%s)" % (why or "the modulator restarts")
                return None
            self.first_seq = msg["seq"]
        elif msg["seq"] < self.first_seq:
            return None
        else:
            why = self._differs(msg, self.blocks[0])
            if why:
                return why
        m = dict(msg)
        m["_pc_t"] = time.time() - self.t0
        self.blocks.append(m)
        self.seqs.add(m["seq"])
        return None

    def add_burst(self, samples, meta):
        """Take a raw-sample message. Returns True when all frames are in."""
        seq = meta.get("seq")
        if seq is None or self.first_seq is None or seq < self.first_seq:
            return False
        if self.finished:               # the last block's samples arrive after its data line
            if seq in self.seqs and seq not in self.bursts:
                self.bursts[seq] = (np.array(samples, dtype=np.int16), {k: v for k, v in meta.items() if k != "b64"})
            return self.done()
        if seq not in self.seqs:          # its data line was lost or not accepted
            return self.done()
        x16 = np.array(samples, dtype=np.int16)
        self.bursts[seq] = (x16, {k: v for k, v in meta.items() if k != "b64"})
        if self.done():
            return True
        if self.n is None:
            self.fs = meta.get("fs", pa_limits.FS)
            self.n = self.frame_blocks * len(x16)
            self.win = np.hanning(self.n)
            self.power = np.zeros(self.n // 2 + 1)
            self.p_bclk = meta.get("p_bclk")
        if self.last_seq is not None and seq != self.last_seq + 1 and len(self.buf):
            self.gaps += 1              # the frame being collected would straddle the gap
            self.buf, self.buf_pos, self.buf_blocks = np.zeros(0), 0, []
        self.last_seq = seq
        first = self.buf_pos + len(self.buf)
        self.buf_blocks.append((seq, first, first + len(x16)))
        self.buf = np.concatenate((self.buf, x16 / 32768.0))
        hop = self.n // 2
        while len(self.buf) >= self.n and not self.done():
            spec = np.fft.rfft(self.buf[:self.n] * self.win)
            self.power += spec.real ** 2 + spec.imag ** 2
            self.frames_done += 1
            lo, hi = self.buf_pos, self.buf_pos + self.n
            self.in_fft.update(s for s, a, b in self.buf_blocks if a < hi and b > lo)
            self.buf = self.buf[hop:]
            self.buf_pos += hop
            self.buf_blocks = [blk for blk in self.buf_blocks if blk[2] > self.buf_pos]
        return self.done()

    def finish(self, status):
        if not self.finished:
            self.finished = time.strftime("%Y-%m-%dT%H:%M:%S")
            self.t_end = time.time()
            self.status = status

    # ---- views
    def done(self):
        return self.frames_done >= self.frames_planned

    def missing_samples(self):
        return sorted(s for s in self.seqs if s not in self.bursts)

    def samples_per_block(self):
        return len(next(iter(self.bursts.values()))[0]) if self.bursts else 0

    def progress(self):
        """(fraction done, seconds left at real time). Frames overlap by half: N frames take (N + 1) half frames."""
        if self.n is None:
            return 0.0, self.frames_planned and (self.frames_planned + 1) * self.frame_blocks * 0.05
        hop = self.n // 2
        total = (self.frames_planned + 1) * hop
        have = min(total, self.frames_done * hop + len(self.buf))
        return have / total, (total - have) / self.fs

    def f_mod(self):
        """Modulation frequency the firmware made: 3.072 MHz / p_bclk."""
        if self.p_bclk:
            return pa_limits.BCLK_PER_FRAME * (self.fs or pa_limits.FS) / self.p_bclk
        return float(self.blocks[0].get("freq", 0.0)) if self.blocks else None

    def spectrum(self):
        """(frequencies, amplitudes in dBFS, sine peak) of the frames averaged so far, or (None, None)."""
        if not self.frames_done:
            return None, None
        mag = 2.0 * np.sqrt(self.power / self.frames_done) / self.win.sum()
        return np.fft.rfftfreq(self.n, 1.0 / self.fs), 20 * np.log10(np.maximum(mag, 1e-12))

    def analyse(self, f=None, db=None):
        """The [result] section: the spectrum at f_mod and the vector average of the lock-in values."""
        if f is None:
            f, db = self.spectrum()
        fm = self.f_mod()
        sm = spectrum_metrics(f, db, fm)
        res = [("f_mod_hz", round(fm, 4) if fm else None), ("p_bclk", self.p_bclk), ("bin_hz", sm["bin_hz"]),
               ("frames_averaged", self.frames_done),
               ("peak_dbfs", sm["peak_dbfs"] and round(sm["peak_dbfs"], 3)),
               ("noise_dbfs_per_bin", sm["noise_dbfs"] and round(sm["noise_dbfs"], 3)),
               ("snr_db", sm["snr_db"] and round(sm["snr_db"], 3)),
               ("harmonics_dbfs", [round(v, 3) for v in sm["harmonics_dbfs"]])]
        if self.blocks:
            zm, sem = _vector_mean(self.blocks)
            amp = abs(zm)
            gain = float(np.mean([b.get("gain", 0.0) for b in self.blocks]))
            res += [("lockin_blocks", len(self.blocks)), ("lockin_amp_fs", amp),
                    ("lockin_amp_dbfs", round(pa_limits.dbfs(amp), 3)),
                    ("lockin_amp_mpa_peak", self.cal.amp_fs_to_pa(amp, gain) * 1e3),
                    ("lockin_phase_deg", round(math.degrees(math.atan2(zm.imag, zm.real)), 3)),
                    ("lockin_amp_sem_fs", sem),
                    ("lockin_phase_sem_deg", math.degrees(sem / amp) if amp > 0 and len(self.blocks) > 1
                     else float("nan"))]
        return res

    # ---- writing
    def header_lines(self, result):
        missing = self.missing_samples()
        nsamp = self.samples_per_block()
        lights = {bool(b.get("light")) for b in self.blocks}
        dur = getattr(self, "t_end", time.time()) - self.t0
        frame_s = self.frame_blocks * pa_limits.BLOCK / pa_limits.FS
        rec = [
            ("format", FFT_FORMAT),
            ("name", self.name),
            ("number", self.number),
            ("file", os.path.basename(self.path)),
            ("note", self.note),
            ("started", self.started),
            ("finished", self.finished or ""),
            ("duration_s", round(dur, 1)),
            ("status", self.status),
            ("frames_planned", self.frames_planned),
            ("frames_averaged", self.frames_done),
            ("frames_dropped_at_gaps", self.gaps),
            ("blocks", len(self.blocks)),
            ("blocks_in_fft", len(self.in_fft)),
            ("blocks_without_samples", len(missing)),
            ("samples_per_block", nsamp or ""),
            ("overloaded_blocks", sum(1 for b in self.blocks if b.get("ovl"))),
            ("light", 1 if lights == {True} else 0 if lights == {False} else ""),
        ]
        out = ["# Photoacoustic detector: recorded FFT measurement", "#", "# [record]"]
        out += ["# %s: %s" % (k, _fmt(v)) for k, v in rec]
        sections = [("result", result), ("fft", [
            ("frame_blocks", self.frame_blocks), ("frame_s", frame_s), ("bin_hz", 1.0 / frame_s),
            ("frames_requested", self.frames_planned), ("window", "Hann"), ("overlap", 0.5),
            ("averaging", "power: mean of |X|^2 over the frames"),
            ("scaling", "sine peak relative to the ADC full scale: 2 sqrt(mean |X|^2) / sum(window); a line "
                        "between two bins reads up to 1.4 dB low (Hann scalloping), the lock-in values do not"),
            ("input", "the raw samples in [samples] / 32768, frames never straddle a gap in the stream"),
            ("start", "the second of two consecutive blocks measured at the settings shown in the GUI when Run "
                      "was pressed, with the same modulator start (mod_seq)"),
        ])]
        sections += list(self.meta)
        if self.status_msgs:
            sections.append(("device status at start", _flatten(self.status_msgs[0])))
            if len(self.status_msgs) > 1:
                sections.append(("device status at end", _flatten(self.status_msgs[-1])))
        sections.append(("columns of [spectrum]", SPECTRUM_COLUMNS))
        sections.append(("columns of [blocks]", FFT_BLOCK_COLUMNS))
        sections.append(("columns of [samples]", [
            ("seq", "block number, as in [blocks]"),
            ("s0000 .. s%04d" % (max(nsamp, 1) - 1),
             "raw microphone samples of the block at the ADC rate (firmware.fs), int16: divide by 32768 for a "
             "fraction of full scale; the top 16 bits of the ADC's 24-bit samples")]))
        out += _sections(sections)
        out.append("#")
        return out

    def write(self, path=None):
        """Write the record (atomically, see SweepRecord.write). Returns the path."""
        path = path or self.path
        f, db = self.spectrum()
        lines = self.header_lines(self.analyse(f, db))

        def body(fh):
            fh.write("\n".join(lines) + "\n")
            fh.write("[spectrum]\n")
            fh.write("\t".join(c for c, _ in SPECTRUM_COLUMNS) + "\n")
            if f is not None:
                fh.write("".join("%.4f\t%.3f\n" % fd for fd in zip(f.tolist(), db.tolist())))
            fh.write("[blocks]\n")
            fh.write("\t".join(c for c, _ in FFT_BLOCK_COLUMNS) + "\n")
            for b in self.blocks:
                fh.write("\t".join(_block_fields(b, self.bursts.get(b["seq"]))
                                   + ["1" if b["seq"] in self.in_fft else "0"]) + "\n")
            fh.write("[samples]\n")
            fh.write("\t".join(["seq"] + ["s%04d" % i for i in range(self.samples_per_block())]) + "\n")
            for b in self.blocks:
                bu = self.bursts.get(b["seq"])
                if bu is not None:
                    fh.write("%d\t" % b["seq"] + "\t".join(map(str, bu[0].tolist())) + "\n")

        _atomic_write(path, body)
        self.written = path
        return path


# ---------------------------------------------------------------- reading
def _num(s):
    if s == "":
        return float("nan")
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return s


def read_record(path):
    """Read a record back, an FFT measurement or a sweep. Returns a dict:
        meta      {"section.key": "value"} from the header (section titles as written); meta["record.format"]
                  is FFT_FORMAT or FORMAT
        spectrum  {column: numpy array}: freq_hz, amp_dbfs (FFT measurement; empty for a sweep)
        analysed  {column: numpy array} (sweep; empty for an FFT measurement)
        blocks    {column: numpy array}
        samples   {seq: numpy int16 array}
        sample_step {seq: step} (sweep)
    """
    meta, tables, samples, sample_step = {}, {}, {}, {}
    section, head, cols = "", None, None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if head is None and line.startswith("#"):
                t = line[1:].strip()
                if t.startswith("[") and t.endswith("]"):
                    section = t[1:-1]
                elif ": " in t:
                    k, v = t.split(": ", 1)
                    meta["%s.%s" % (section, k)] = v
                continue
            if line.startswith("[") and line.endswith("]") and line[1:-1] in SECTIONS:
                head, cols = line[1:-1], None
                continue
            if not line or head is None:
                continue
            parts = line.split("\t")
            if cols is None:
                cols = parts
                if head != "samples":
                    tables[head] = {c: [] for c in cols}
                continue
            if head == "samples":
                if cols[0] == "step":
                    seq = int(parts[1])
                    sample_step[seq] = int(parts[0])
                    samples[seq] = np.array(parts[2:], dtype=np.int16)
                else:
                    samples[int(parts[0])] = np.array(parts[1:], dtype=np.int16)
            elif head == "spectrum":
                for c, v in zip(cols, parts):
                    tables[head][c].append(float(v))
            else:
                for c, v in zip(cols, parts):
                    tables[head][c].append(_num(v))
    out = {"meta": meta, "samples": samples, "sample_step": sample_step}
    for name in ("spectrum", "analysed", "blocks"):
        out[name] = {c: np.array(v) for c, v in tables.get(name, {}).items()}
    return out


def lockin_from_samples(x, ph0, p_bclk, bclk_per_frame=pa_limits.BCLK_PER_FRAME):
    """Recompute a block's lock-in from its raw samples (fraction of full scale) the way the firmware does:
    reference phase ph0 + n * 64 / P cycles, DC removed. Returns (amp_fs, phase_deg = lag)."""
    x = np.asarray(x, dtype=np.float64)
    n = np.arange(len(x))
    th = 2 * np.pi * (ph0 + n * bclk_per_frame / p_bclk)
    c, s = np.cos(th), np.sin(th)
    i = np.dot(x, c) - x.mean() * c.sum()
    q = np.dot(x, s) - x.mean() * s.sum()
    return 2 * math.hypot(i, q) / len(x), math.degrees(math.atan2(q, i))
