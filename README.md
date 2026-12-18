# photoacoustic-detector

A photoacoustic detector built from a TLV320ADC6120 audio-ADC shield on a
Raspberry Pi Pico (RP2040), an IM73A135 MEMS microphone and an on/off
current source driving a LED. The Pico
switches the LED with a square wave between 200 Hz and 10 kHz, computes the
lock-in amplitude and phase of the microphone signal at that frequency and
streams the raw samples; the PC shows the FFT, the lock-in result and
frequency sweeps.

```
firmware/      Pico SDK (C) firmware, prebuilt image in firmware/release/
pc-gui/        desktop GUI (PySide6) and command-line tools
measurements/  recorded data (first recording 2026-10-30)
kicad/         shield schematic and PCB
doc/           datasheets (ADC, microphone, TI analog-input app note)
legacy/        superseded MicroPython firmware, reference only
```

## Quick start

### 1. What you need

- The assembled detector: Pico with the shield and the microphone on its
  flex, the LED current source wired to the Pico (control input on GP0,
  pin 1; ground on pin 3), a USB cable.
- A PC with Python 3.10 or newer. On Windows use the python.org interpreter
  (`py -3.13`); see the note on Anaconda below.

Safety: the LED current is set in the current-source hardware. Keep it at or
below 1 A, the LED's continuous rating; the Pico only switches it with a
50 % square wave. The firmware holds GP0 low from boot, switches the light
off when no command has arrived from the PC for 5 s, and when the serial
port is closed. Fit a ~100 kOhm pull-down on the control input so the LED
also stays off while the Pico is in reset or in the bootloader.

### 2. Plug the device in

It enumerates as **pa-detector**, a USB serial port (Windows `COMx`, Linux
`/dev/ttyACMx`, macOS `/dev/cu.usbmodem*`). No driver is needed. If a drive
called `RPI-RP2` appears instead, the Pico is in its bootloader: copy
`firmware/release/pa_detector-1.0.1.uf2` onto that drive and it restarts as
the detector (see "Updating the firmware").

### 3. Install and start the GUI

Pick one:

- **Windows, nothing to install (recommended):** download
  `PhotoacousticDetector-windows.zip` from the
  [releases page](https://github.com/Jan-IngenHousz-Institute/photoacoustic-detector/releases),
  unzip it anywhere and double-click `PhotoacousticDetector.exe`. The zip
  also contains the firmware image and this README.
- **Windows, from this repository:** double-click `pc-gui\run_gui.bat`. On
  first use it installs Python 3.13 if the PC has none (python.org build,
  per user, through winget) and creates a private environment in
  `pc-gui\.venv`; later starts take a second. Do not start the GUI from an
  Anaconda prompt: Anaconda's Python cannot load PySide6 (see
  Troubleshooting); the script skips Anaconda on purpose.
- **Linux / macOS:** `sh pc-gui/run_gui.sh` (needs `python3` 3.10 or newer
  with the venv module; on Linux add yourself to the `dialout` group to open
  the serial port).

Manual alternative with any python.org Python 3.10+:
`pip install -r pc-gui/requirements.txt`, then `python pc-gui/pa_gui.py`.
`python pc-gui/pa_gui.py --check` builds the window off-screen and reports
the versions, useful to verify an installation.

**Without the detector:** start the GUI with `--sim`
(`PhotoacousticDetector.exe --sim`, `pc-gui\run_gui.bat --sim` or
`python pc-gui/pa_gui.py --sim`). The port list then offers
`SIM  simulated detector (no hardware)`: a simulated board that speaks the
firmware's protocol and answers like a cell with a resonance at 3 kHz. Use it
to learn the GUI or to try a recorded sweep.

### 4. First measurement

1. Choose the port marked `[pa-detector]` and press **Connect**. The console
   reports `firmware pa-detector 1.0.1` and a status line; the indicators
   for Pico, firmware, ADC, clock and modulator turn green.
2. Press **Self-test...** and **Run device self-test**. Every entry should
   pass; `mic_noise_floor` reads about -80 to -85 dBFS at 12 dB gain in a
   quiet room. **Run light on/off check (2 s)** flashes the LED and reports
   the signal difference at the modulation frequency.
3. In **Excitation (LED current source on GP0)** set the modulation
   frequency (200 Hz to 10 kHz; it snaps to 3.072 MHz / P and the actual
   value is shown next to it). In **ADC (TLV320ADC6120)** set the gain
   (0 to 42 dB); **Auto-range gain** picks it so that the peak sits at
   -12 dBFS.
4. Press **Modulation ON**. The **FFT** tab shows the spectrum of the
   gap-free sample stream with a marker at f_mod and its harmonics, the
   noise floor next to the peak and the SNR; choose 0.1 to 5 s frames and
   the number of averages, **Zoom around f_mod**, **Log frequency**,
   **Export CSV**. The **Lock-in** tab shows amplitude and phase of every
   100 ms block and their running average; **Take dark** with the light
   off stores a dark reference that **Subtract** removes. The **Time
   domain** tab shows the raw block and the synchronous average over one
   modulation period (phase 0 = LED rising edge).
5. The red **LIGHT OFF** button stops the modulation at any time, as does
   closing the GUI or unplugging the USB cable.
6. **Measurement (recorded FFT)**: type a **Name**, choose the **FFT
   length** (blocks of 100 ms per frame: 10 blocks = 1 s frames = 1 Hz
   bins) and the number of **Averages** (frames, Hann window, 50 % overlap,
   power-averaged), and press **Run**. The line below the settings says how
   long the measurement takes and how large the file gets; 25 frames of
   1 s take 13 s. The progress bar counts the frames, the **FFT** tab shows
   the spectrum as it builds up and keeps it when the measurement ends
   (**Back to live** returns to the live spectrum). The measurement runs at
   the settings shown, with the light as it is: for a light-off reference,
   run a second measurement with the modulation off. Frequency, gain and
   the modulation button are locked while it runs; **Abort** and **LIGHT
   OFF** end it early, and what was measured is saved with an `aborted`
   status. **Note** (optional) goes into the file's header. Everything is
   saved in one file, `photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt` (see
   "Recorded measurements" below).
7. **Sweep** tab, **Frequency sweep (find cell resonance)**: from/to
   frequency, number of points, log spacing, settle and average blocks,
   **Run sweep**, **Export sweep CSV**. **Record sweep...** asks for a name
   (it offers the Measurement name), runs the sweep and saves everything in
   one file in the same numbering as the measurements. Switch **Modulation
   ON** first; otherwise the GUI asks whether you mean a dark sweep. At
   each frequency the sweep waits until the board reports the new
   frequency, lets the cell settle for the given number of blocks and then
   averages.
8. **Data and logging**: the data folder is `photoacoustic-data`, created
   where the GUI is started: next to `PhotoacousticDetector.exe`, next to
   `run_gui.bat` when started with it, or in the current folder when run
   from source (in Documents when that folder is read-only). It holds one
   folder per day (`261217`), and in it the measurements and recorded
   sweeps numbered `001_`, `002_`, ... in the order they were taken.
   **Open** shows the data folder. **Start logging** writes one CSV row per
   block with the full settings context. **Save config** / **Load config**
   keep the GUI settings.
9. **Display**: the running average of the Lock-in tab, the units, dBFS
   (sine peak relative to the ADC full scale) or mPa using the
   **Calibration** fields (microphone -38 dBV/Pa, ADC 2 Vrms full scale at
   0 dB gain), and the dark reference.

### 5. Command line instead of the GUI

```
py pc-gui/pa_smoke.py COM9            # self-test, 30 blocks, timing and protocol checks
py pc-gui/pa_smoke.py COM9 --light    # the same plus 2 s of modulation at 1 kHz
py pc-gui/pa_measure.py COM9 --freqs 500,1000,2000,3332 --off 3 --on 5 --cycles 3 --gain 12
```

`pa_measure.py` records, per frequency, light-off and light-on blocks and
writes `results.csv` (lock-in amplitude and phase with the light on, lock-in
level with the light off, FFT peak against the noise floor in 0.2 Hz bins,
odd harmonics, phase spread between light cycles), the spectra, and a
`summary.png` when matplotlib is installed.

## Reading the numbers

- **dBFS**: 0 dBFS is a full-scale sine, 2 Vrms differential at the ADC
  input at 0 dB gain. With the microphone's -38 dBV/Pa, 94 dB SPL reads
  about -44 dBFS at 0 dB gain. The noise floor is about -84 dBFS RMS at
  12 dB gain; the microphone's own noise (21 dB(A) SPL) sets the floor from
  about 20 dB gain upward.
- **Phase**: the lag of the microphone signal behind the LED rising edge,
  as seen at the ADC output. It repeats between light cycles and sessions
  to about a degree. For the physical response subtract the ADC group
  delay, 360 * f_mod * 17.1 / 48000 degrees, and the high-pass filter's
  lead, atan(12 Hz / f_mod).
- **First recording** (`measurements/2026-10-30_led-on-mic/`, the LED
  pointed at the microphone, 12 dB gain): -97 dBFS at 500 Hz falling to
  -112 dBFS at 3.3 kHz, 28 to 35 dB above the noise in 0.2 Hz bins, phase
  repeatable within 0.6 to 2.7 degrees over three light cycles.

## Recorded measurements

**Run** (Measurement) and **Record sweep...** each save one tab-separated
text file, `photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt`. NNN is one more
than the highest number that starts a file name in that day's folder, so
the same name can be used again; the day is the day the measurement
started. The header carries the settings, so the name does not need them.

| Part | Content |
|---|---|
| `# key: value` header | the record (name, number, note, start, end, `status: complete` or `aborted: <why>`, counts), the result (measurement: peak at f_mod, noise floor next to it, SNR, harmonics, lock-in amplitude and phase with their standard errors; sweep: the maximum), the FFT or sweep settings, software, device (port and every field the firmware reports about itself), measurement settings, calibration, definitions, the device status at the start and at the end, all GUI settings, and the meaning of every column |
| `[spectrum]` | measurement: the averaged spectrum, one row per FFT bin, `freq_hz` and `amp_dbfs` (sine peak relative to full scale) |
| `[analysed]` | sweep: one row per frequency, amplitude of the vector average (fraction of full scale, dBFS, dB relative to the sweep's maximum, mPa peak) and its phase, their standard errors, gain, light, overloads |
| `[blocks]` | every 100 ms block: the firmware's lock-in values, level and flags, and the lock-in reference phase of its first sample; for a measurement, whether the block is in an averaged frame |
| `[samples]` | the raw microphone samples of each of those blocks, 4800 int16 values per row (divide by 32768 for a fraction of full scale) |

A measurement starts at the second block measured at the settings shown
when **Run** was pressed (the block before may straddle a setting changed
just before), and stops with an `aborted` status if the light, the
frequency or the gain changes, or the modulator restarts. Frames never
straddle a gap in the sample stream: if a block's samples are lost on the
USB link, the frame being collected is dropped and the measurement runs on
until it has all its frames; the header counts such gaps. A measurement of
25 frames of 1 s is about 4 MB, the default sweep (50 frequencies x 10
blocks) about 7 MB. The blocks seen while a sweep frequency settles are
not in the file. If the window is closed or the cable pulled during a
measurement or a recorded sweep, what was measured is saved with an
`aborted` status; a block whose raw samples were lost on the USB link is
marked in `[blocks]` and counted in the header.

A spreadsheet opens the tables after you delete the other sections. In
Python:

```
import sys; sys.path.insert(0, "pc-gui")
import pa_record
r = pa_record.read_record("photoacoustic-data/261217/001_leaf A.txt")
f, db = r["spectrum"]["freq_hz"], r["spectrum"]["amp_dbfs"]      # a measurement
print(r["meta"]["result.peak_dbfs"], r["meta"]["result.snr_db"])
r = pa_record.read_record("photoacoustic-data/261217/002_leaf A sweep.txt")
f, amp, ph = r["analysed"]["f_hz"], r["analysed"]["amp_fs"], r["analysed"]["phase_deg"]   # a sweep
x = r["samples"][r["blocks"]["seq"][0]] / 32768      # raw samples of the first block
```

`pc-gui/test_measurement.py` and `pc-gui/test_record.py` check both kinds
against the simulated detector (`py pa_gui.py --sim`), no hardware needed.

## Updating the firmware

The tested image is `firmware/release/pa_detector-1.0.1.uf2` (also inside
the standalone zip).

1. Get the Pico into its bootloader: with the GUI connected press
   **Update firmware...** in the Tools group (it sends the `bootsel` command
   and disconnects), or hold the BOOTSEL button on the Pico while plugging
   the USB cable in.
2. Copy the UF2 onto the `RPI-RP2` drive that appears (the GUI's status bar
   points it out). The Pico restarts as pa-detector within a few seconds;
   the port number may change, press **Refresh** and connect again.

Building from source, the serial protocol, the clock scheme and the safety
design are documented in `firmware/README.md`.

## Troubleshooting

| Symptom | What to do |
|---|---|
| No serial port, no `RPI-RP2` drive | Try another cable or USB port (data cable, not charge-only). |
| `RPI-RP2` drive, no port | The Pico has no firmware: copy the UF2 from `firmware/release/` onto the drive. |
| Port is shown as `[Pico, MicroPython: old firmware]` | The board still runs the legacy firmware: `mpremote exec "import machine; machine.bootloader()"`, then copy the UF2. |
| "no firmware answer" after Connect | Another program holds the port (close it), or the board is not running the detector firmware. |
| `DLL load failed while importing QtCore` | The GUI was started with Anaconda's Python, whose MSVC runtime is too old for PySide6. Use `run_gui.bat` or the standalone build. Inside conda it works from a dedicated environment: `conda create -n pa -c conda-forge python=3.12 pyside6 pyqtgraph pyserial numpy`, then `conda activate pa`. |
| `adc_*` self-test entries fail | ADC or I2C problem on the shield; `dump` prints the registers. |
| `mic_noise_floor` fails as silent | Microphone unpowered or flex not seated; check MICBIAS (2.75 V) at the connector. |
| Full-scale noise on the microphone channel | The ADC's AREG regulator is oscillating: C5 must be 10 uF (see Hardware notes). |
| Light never comes on | Check the GP0 wiring and the current source; the firmware switches the light off 5 s after the last command, so keep the GUI (or a `ping` every second) running. |

## Measurement principle

The Pico generates the I2S clocks itself from a 76.8 MHz system clock with
integer dividers, so the ADC samples at exactly 48000.000 Hz. A PIO state
machine counts I2S bit clocks (64 per sample), so the modulation period is a
whole number P of bit clocks and f_mod = 3.072 MHz / P exactly (P = 308 to
15360). The modulator is started on a known sample frame and the lock-in
reference on the Pico runs at the same ratio with phase 0 on the LED rising
edge, so the reference never drifts against the light, successive 100 ms
blocks average coherently, and the phase is reproducible. Each block gives
the amplitude and phase of the photoacoustic response, which the PC
averages, plots and logs; the raw samples of every block go to the PC for
the FFT. The lock-in uses the ADC's 24-bit samples; the streamed samples are
16-bit.

## Hardware notes

| Function                   | Pico pin        | Notes                                                        |
|----------------------------|-----------------|--------------------------------------------------------------|
| ADC I2C SDA / SCL          | GP4 / GP5       | on the shield, 2k2 pull-ups to 3V3                           |
| ADC BCLK / FSYNC / SDOUT   | GP6 / GP7 / GP8 | Pico is I2S master: 3.072 MHz, 48 kHz, 24-bit in 32-bit slots |
| ADC GPIO1 ("EXT")          | GP9             | unused (ADC interrupt output)                                 |
| LED current source control | GP0 (pin 1)     | 3.3 V = LED on, 0 V = off; fit a ~100 kOhm pull-down          |
| GND                        | GND (pin 3)     | common ground with the current source                        |

The ADC's internal AREG regulator needs 10 uF + 100 nF (datasheet). The
first PCB has C5 = 1 uF, which made AREG oscillate (2.1 V average, full-scale
noise on the microphone channel); fit a 10 uF 6.3 V X5R there. The KiCad
project in `kicad/` still shows 1 uF.

## Making a release (maintainers)

Before a release, run the GUI test, which needs no hardware: it drives the
real GUI off-screen against the simulated detector, records sweeps and checks
the files (exit code 0 = pass, about 10 s):

```
pc-gui\.venv\Scripts\python.exe pc-gui\test_record.py
```

The GUI version is `GUI_VERSION` in `pc-gui/pa_gui.py`, the firmware version
`FW_VERSION` in `firmware/src/board.h`. `pc-gui\build_exe.bat` builds the
standalone Windows GUI with PyInstaller into
`pc-gui\dist\PhotoacousticDetector\` and zips it as
`pc-gui\dist\PhotoacousticDetector-windows.zip` (firmware image and README
included). Publish it together with the firmware image:

```
gh release create v1.1.0 pc-gui/dist/PhotoacousticDetector-windows.zip firmware/release/pa_detector-1.0.1.uf2
```

## Legacy

`legacy/firmware-micropython/` is the first, MicroPython firmware. It is no
longer used by the GUI or the tools; see `legacy/README.md`.
