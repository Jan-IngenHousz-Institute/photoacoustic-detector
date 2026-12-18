# pa-actopulser (git-ignored, kept on this machine only)

The photoacoustic-detector firmware rebuilt for the ActoPulser MCU (RP2354A), with the detector
shield wired to J2/J3 (BCLK/FSYNC/SDOUT on GP6/7/8, I2C shared with the DAC on GP16/17). The
detector's lock-in then pulses an ActoPulser LED channel directly, so light and samples share
one clock. Test build: nothing here is committed to either repo.

| File | What it is |
|---|---|
| `pa_detector-1.0.5-actopulser-test.uf2` | firmware on the board since 2026-12-17 (1.0.1 to 1.0.4 kept for reference) |
| `firmware/` | its source: photoacoustic-detector/firmware 1.0.1 plus the changes below |
| `run_gui_actopulser.bat`, `pa_gui_actopulser.py` | the detector GUI with channel, LED current and duty controls |
| `pickup_tests.py`, `pa_lockin.py`, `noise_capture.py` | command-line measurements (need numpy, pyserial) |
| `hwtest.py` | hardware check with the light off: self-test, DAC write at 0 mA, I2C line test and address scans (needs pyserial) |
| `plot_fold.py`, `compare_folds.py` | figures from `pickup_tests.py fold` results (need matplotlib) |
| `data/` | results up to 2026-12-17, one folder per day: `undefined/` (2026-12-09), `261210/`, `261211/`, `261217/` |
| `photoacoustic-data/` | where the GUI (1.2.0 and later) saves measurements and recorded sweeps: one folder per day, `<YYMMDD>/<NNN>_<name>.txt` |
| `lab-notebook.md` | what was measured each day and what it showed |
| `FINDINGS.md`, `make_figures.py`, `figures/` | the write-up of 10 and 11 December and the script that makes its figures (needs matplotlib) |

## GUI

Double-click `run_gui_actopulser.bat` (from a cmd prompt: `.\run_gui_actopulser.bat`). It runs the
stock GUI of `photoacoustic-detector/pc-gui` unchanged and adds these rows to its Excitation group:

- **Channel** a to d (PULSE pin GP19 to GP22 and the matching DAC channel). Changing it switches
  the light off and sets the current to 0 mA.
- **LED current**, 0 to 1000 mA peak. Starts at 0 mA on every connection and goes back to 0 on
  disconnect.
- **Duty**, 1 to 50 %. Current x duty is capped at 150 mA average; raising the duty lowers the
  current first.
- **Override limits: set the DAC voltage**, then **DAC voltage**, 0 to 2.500 V. The DAC runs on its
  VDD reference (3.3 V, gain x1, 0.8 mV steps) and the LED current is V / 2 ohm, up to 1250 mA.
  There is no peak or average check, so the duty can go to 50 % at any voltage. The status line
  turns red above 1000 mA peak or 150 mA average. Nothing then protects the channel MOSFET (SC-70)
  or the 2 ohm resistor from overheating. The override is off at every connection and is never
  saved. Turning it off brings the current back under the limits, lowered if needed. Needs firmware
  1.0.3.

Everything else (FFT, lock-in, time domain, sweep, Measurement, recording, self-test) is the stock
GUI. Measurements and recorded sweeps carry an `actopulser drive` header section (channel, pulse pin,
current, duty, DAC voltage and code, limits), and channel, current, duty and the override are locked
while a measurement runs. The files go to `photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt` in this
folder; `fft_lines.py` reads them like the CSV exports. The stock GUI (`pa_gui.py`) also connects to
this firmware, but it has no current control, so the LED stays dark.

Python: the GUI environment is `../pc-gui/.venv` (Python 3.15, PySide6 6.12).
`pc-gui/run_gui.bat` only looks for Python 3.10 to 3.13 and would try to install 3.13 on this
machine; start the stock GUI with `pc-gui\.venv\Scripts\python.exe pc-gui\pa_gui.py` instead.

## Firmware changes against photoacoustic-detector/firmware 1.0.1

- `board.h`: ADC I2C on GP16/GP17; PULSE a to d on GP19 to GP22 (all driven low at boot).
- `dac.c/.h` (new): MCP4728 input registers (no EEPROM write), all channels 0 at boot, LDAC GP18 low.
- `modulator.c`: duty from `set duty`; the pulse pin can change while the modulator is off.
- `protocol.c`, new commands:
  - `set channel a|b|c|d`: light off, the old channel's DAC to 0, pulse pin and DAC channel switched.
  - `set current <mA>` (0..1000, I = V_DAC / 2 ohm) and `set duty <%>` (1..50) for the active
    channel. Peak x duty above 150 mA is refused: the channel MOSFET (SiA416DJ, SC-70) then stays
    near 1 W at V+ = 9 V.
  - `set dac_mv <mV>` (0..2500, 1.0.3): the active channel's DAC voltage on the VDD reference,
    gain 1, with no peak or average check, also for a later `set duty`. `set current` or
    `set channel` puts the channel back on the internal reference and under the limits.
  - `set micbias 0|1`: microphone supply off/on.
  - `set input 1|2`: ADC channel the lock-in and the raw bursts read. 2 is the shield's open input.
  - `set zin 2500|10000|20000`: ADC channel 1 input impedance.
  - `id` adds `actopulser`, `channel`, `max_ma`, `max_avg_ma`, `max_mv`, `dac_vdd_mv`; `status` adds
    `channel`, `mod_pin`, `current_ma`, `duty`, `micbias`, `input`, `zin`, `dac_mv`, `dac_ref`.
- ADC supervision (1.0.4). The shield hangs on wires here, and the ADC keeps its set-up only
  while its own 3.3 V holds. After a reset it sleeps with MICBIAS off and reports no clock, which
  the upstream firmware never repairs. Once a second the firmware reads SLEEP_CFG and, if the ADC
  was reset, configures it again from the current settings. If the ADC stops answering, it is
  searched for again. Both cases are logged and counted (`status`: `adc_recoveries`).
- I2C bus recovery (1.0.4), at boot and while the ADC is missing: an MCU reset in the middle of a
  transfer can leave the ADC holding SDA low, which blocks the ActoPulser DAC too. Up to nine
  SCL pulses free it, then a STOP follows. `status` shows `i2c_recoveries` and `i2c_lines`.
- `adc_reset`: software reset of the ADC, to test the recovery.
- Bus recovery fixed (1.0.5). Up to 1.0.4 the recovery took SDA off the I2C function before SCL.
  The I2C peripheral read that as a START with no STOP, held the bus for busy and started no
  transfer again. With the ADC missing, the DAC was then out of reach too, from the first search
  on. Now SCL leaves first and returns last, and the peripheral is reset after each recovery.
- `i2ctest` (1.0.5, light off only): for a board on which I2C devices are silent. It reads both
  lines against the pad pull-down, pulls each low while reading the other, times the rise, scans
  0x08 to 0x77 bit-banged and from the peripheral at 400 and 100 kHz, records the lines during one
  transfer to the DAC and one to the ADC, and reads LDAC and the PULSE pins. It writes to no
  device. The scans can take 0.4 s on a hanging bus, so audio blocks are skipped.
- The self-test has a `dac_i2c_ack` entry (1.0.5). Before, it did not look at the DAC.
- The USB id is unchanged (2E8A:000A), so the GUI lists the board as `[pa-detector]`.

Found on the way, in the detector firmware itself: `set ch2 1` never delivers channel 2. The ADC
keeps ASI_CH2 at its reset value (left slot 1), which does not exist with 32-bit slots in a 64-bit
frame, so the right slot stays zero and the self-test's `adc_ch2_compare` passes on -200 dBFS.
This build writes ASI_CH2 = 0x20 (right slot 0).

## Build and flash

Toolchain in `~/.pico-sdk` (see `../../CLAUDE.md`), ninja and cmake on PATH:

    cmake -S firmware -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
      -DPICO_SDK_PATH=~/.pico-sdk/sdk/2.2.0 -DPICO_TOOLCHAIN_PATH=~/.pico-sdk/toolchain/14_2_Rel1
      -DPICO_BOARD=actopulser -DPICO_BOARD_HEADER_DIRS=<ActoPulser/firmware/boards>
      -Dpicotool_DIR=~/.pico-sdk/picotool/2.2.0-a4/picotool -Dpioasm_DIR=~/.pico-sdk/tools/2.2.0/pioasm
    cmake --build build

Flash: send `bootsel` on the serial port (GUI: Tools > Update firmware), then
`picotool load -x pa_detector-1.0.5-actopulser-test.uf2`.

Back to the ActoPulser firmware: `bootsel`, then
`picotool load -x ../../firmware-backups/actopulser-0.1.0_2026-11-24_board-8B932DD1.uf2`.

## Measurements

The board is on COM10 since its MCU was replaced on 2026-12-17 (ID 215B08EB90A44B9E). It was COM7
before, which the examples below still show.

    python hwtest.py COM10 out.json       hardware check, light off
    python pickup_tests.py COM7 gain      pickup against the ADC gain
    python pickup_tests.py COM7 adc       microphone unpowered, open input, input impedance
    python pickup_tests.py COM7 channels  --chan c:1000:15,d:300:15   (channel:mA:duty %)
    python pickup_tests.py COM7 fold      pulse waveform and transfer function from the harmonics
    python pickup_tests.py COM7 current   --channel c --mas 20,58,150,300   pickup against the set current
    python pa_lockin.py COM7 --freqs 1000,5000 --runs 1000x15,0x15
    python noise_capture.py COM7 out.npz

Every test takes `--freqs`, `--gain`, `--duty`, `--out file.json`. The scripts leave the light off and the
current at 0 mA. Close the GUI first: only one program can hold the serial port.

Results of 2026-12-09 are in `data/undefined/` and summarised in `data/undefined/RESULTS.md`.
