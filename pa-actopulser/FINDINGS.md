# Photoacoustic signal from a 1900 nm LED, 10 and 11 December 2026

Can the photoacoustic detector see a sample lit by a short-wave infrared (SWIR) LED at 1900 nm,
where water absorbs strongly? These two days of tests found a light-driven signal, about a
tenth of a red LED's per ampere. About half of it comes from the cell and not from the sample.
Below are the findings, the figures behind them, and the limits of what they show. Run-by-run
detail is in [lab-notebook.md](lab-notebook.md).

## In short

1. With the magnets that held the setup on 10 December, blocking the SWIR LED's light left its
   line as it was: 320 nV without a cover, 365 nV with foil between LED and cell. The microphone
   heard a pickup that follows the LED current. The red LED's line of 3.3 µV vanished when the
   LED pointed away.
2. With the magnets removed, the SWIR line at 2.5 kHz drops from 422 nV to 46 nV with a cover
   between LED and cell, and comes back when the cover comes off. The light-driven part is
   1.99 ± 0.13 µV/A, 15 standard errors from zero, about a tenth of the red LED's.
3. Without the magnets the pickup at 2.5 kHz is 13 to 21 times lower. Above 7 kHz it is as large
   as before and changes between arrangements, so every measurement needs its own cover-on runs.
4. The light-driven signal grows with the square root of the LED current. Four times the
   current gives twice the signal. At 600 mA the LED loses a fifth of its output within 15 s
   because it has no heat path. 300 mA at 50 % duty is the best setting as the LED is mounted.
5. The empty cell still gives about half of the signal. Something other than the sample absorbs
   the light.

## Setup

| Part | What |
|---|---|
| Detector | photoacoustic-detector shield: TLV320ADC6120 ADC and IM73A135 MEMS microphone on a flex, gain 42 dB |
| Firmware | the detector firmware rebuilt for the ActoPulser MCU, 1.0.4-actopulser-test. The lock-in pulses the LED from its own clock, so light and samples share one clock |
| LED driver | ActoPulser board, channel d, 2 Ω sense resistor |
| SWIR LED | Marubeni SMBB1900D-1100-X, 1850 to 1950 nm, 27 mW typical at 1 A. Its thermal pad is not connected |
| Red LED | ActoPulser channel c, 10 December only, part number not noted |
| Cell | closed, 2 cm high, opens in two halves, microphone in the middle. Wet black foam as the sample |
| LED position | about 1 cm above the cell, not rigidly fixed |
| Holding | magnets on 10 December, removed on 11 December |

## How the numbers are made

- **Spectra.** The GUI's FFT: 1 s Hann frames, power-averaged, 1 Hz bins, in dBFS as the
  amplitude of a sine. At 42 dB gain, −100 dBFS is 225 nV at the ADC input.
- **Amplitude.** The lock-in amplitude at the modulation frequency, in nV peak at the ADC input.
  The microphone gives 12.59 mV/Pa, so 100 nV is 8 µPa of sound. The lock-in averages over the
  whole run and finds lines that the FFT shows only as noise.
- **Per ampere.** The LED runs on a pulse train. Its current at harmonic n is
  I × 2/(πn) × |sin(πnD)| for peak current I and duty D. Dividing by it, in µV/A, makes runs at
  different current and duty comparable. 300 mA at 50 % duty gives 191 mA at the fundamental.
- **Light-driven part.** The vector with the cover off minus the vector with the cover on. Each
  vector is the mean of its 12 s runs, weighted by 1/error². The cover blocks the light and
  leaves the LED, its wires and its current as they are, so what stays with the cover on is
  pickup.
- **Lag.** The phase behind the light, with the ADC's delay of 17.1 samples and the pulse's own
  phase removed.
- **Noise.** One 12 s run carries about 25 to 40 nV at 2.5 kHz and 10 to 15 nV at 3.5 kHz.

## 1. With magnets, red and SWIR LED

![Figure 1](figures/fig1_with_magnets.png)

There is no recording at 2.5 kHz from the days with magnets. The spectra of 10 December were
taken at 5.5 kHz, all at 300 mA.

- Red LED. With the LED at the cell, the line is 3307 nV. With the LED pointing away, there is
  no line, below 38 nV. No spectrum was taken with foil over the cell. A sweep with the foil put
  the red LED's pickup at 1.6 to 3.6 µV/A from 2 to 6 kHz, 3 to 9 times below its light signal.
- SWIR LED. The line is 320 nV without a cover and 365 nV with aluminium foil between LED and
  cell. The foil blocks the light and the line stays, so it is pickup. Any light signal hid
  under it.
- That pickup followed the current itself, as I^0.96 from 100 to 800 mA, and not the LED's heat
  or voltage. It arrived 165 µs after each edge and rang at 2 kHz with 17 µV/A. A force between
  the LED current and the holding magnets was the one candidate left, so the magnets came off.

## 2. Without magnets, SWIR LED

![Figure 2](figures/fig2_without_magnets.png)

- With the cover off, the line at 2.5 kHz is 428 nV, 12 dB above the noise next to it.
- With the cover on, the spectrum shows no line, which puts it below 159 nV. The lock-in over
  the same runs puts it at 46 nV (section 4).
- 2.5 kHz was chosen from two sweeps from 0.5 to 6 kHz, with the LED at the cell and pointing
  away. From 2.5 to 3 kHz the light signal was four times the pickup and the noise was low.
  Below 2 kHz the noise was 7 to 15 times higher, and above 4 kHz the pickup was larger than
  the signal.
- The 2 kHz resonance of 10 December is gone. The sweep read 2.5 and 4.0 µV/A at 1.97 and
  2.07 kHz, against 17 µV/A with the magnets.
- Figures 1 and 2 differ in frequency because no spectrum at 5.5 kHz was taken without the
  magnets. There is no red LED data without the magnets.

## 3. The pickup without magnets

Every cover-on run of 11 December at 300 mA, seven sets of runs, against the pickup with the
magnets (run 14 of 10 December), per ampere.

| Frequency | With magnets, µV/A | Without magnets, cover on, µV/A |
|---|---:|---:|
| 2.5 kHz | 4.5 | 0.21 to 0.35 |
| 3.5 kHz | 4.4 (at 3.0 kHz) | 0.46 to 0.94 |
| 7.5 kHz | 4.7 | 0.58 to 7.5 |
| 10.5 kHz | 4.5 | 1.4 to 15 |
| 12.5 kHz | 7.7 (at 12.1 kHz) | 3.2 to 9.4 |
| 17.5 kHz | 3.8 | 5.8 to 14 |

- At 2.5 kHz the pickup is 13 to 21 times lower without the magnets, at 3.5 kHz 5 to 10 times.
- Above 7 kHz it is as large as with the magnets or larger. It changes up to ten times between
  arrangements, with each opening of the cell and each move of the LED. So the magnets made the
  2 kHz resonance, and a second path, not yet found, carries the pickup at higher frequencies.
  There it grows in proportion to the current: 3.4 to 4.2 times from 150 to 600 mA.
- At 2.5 and 3.5 kHz the cover-on line hardly grows with the current: 64 to 132 nV and 93 to
  142 nV from 150 to 600 mA.
- The cover-on line at 3.5 kHz drifted upwards by 12 to 18 nV per run in two sets, over a few
  minutes. The cover-off runs in between did not drift.
- So every measurement needs its own cover-on runs, alternated with the cover-off runs. The
  harmonics above 7 kHz cannot be used for light.

## 4. Cover on and off at the working frequency

![Figure 3](figures/fig3_cover_test.png)

Runs 05 to 07 of 11 December, wet foam, 300 mA, 50 % duty: two runs per line with the cover on,
two with it off, two with it on again.

| Line | Cover on | Cover off | Light-driven part | Per ampere | Lag behind the light |
|---|---:|---:|---:|---:|---:|
| 2.5 kHz | 46 nV | 422 nV | 380 ± 25 nV | 1.99 ± 0.13 µV/A | 92° |
| 3.5 kHz | 171 nV | 302 nV | 184 ± 11 nV | 0.96 ± 0.06 µV/A | 101° |

- With the cover back on, the line returns to its first value within the noise: 51 and 40 nV,
  against 68 and 47 nV.
- The light-driven part stands 15 standard errors from zero at both lines.
- At 3.5 kHz the pickup is half the line. Subtracting amplitudes would give 131 nV, subtracting
  vectors gives 184 nV.
- It lags the light by 92 to 101°. The red LED on the same foam lagged by 69 and 84° at these
  two lines.
- Its size fits the light. Per ampere it is about a tenth of the red LED's response at 2.5 kHz,
  17.8 µV/A. The SWIR LED emits 0.027 W per ampere, a red power LED roughly 0.3 to 1 W.

## 5. More light

![Figure 4](figures/fig4_current.png)

Afternoon of 11 December, 50 % duty, firmware current limits off, four 12 s runs per point and
cover state. A voltmeter across the 2 Ω sense resistor showed that the channel delivers the set
current within about 1 % up to 1 A.

| Peak current | 2.5 kHz light-driven part | 3.5 kHz light-driven part | 2.5 kHz cover on | 3.5 kHz cover on |
|---:|---:|---:|---:|---:|
| 150 mA | 351 ± 32 nV | 145 ± 10 nV | 64 ± 25 nV | 93 ± 7 nV |
| 300 mA | 490 ± 35 nV | 247 ± 9 nV | 67 ± 30 nV | 88 ± 6 nV |
| 600 mA | 685 ± 44 nV | 316 ± 12 nV | 132 ± 39 nV | 142 ± 10 nV |

- The light-driven part grows as I^0.48 ± 0.08 at 2.5 kHz and I^0.50 ± 0.05 at 3.5 kHz.
- At 600 mA it falls from 392 nV in the first 3 s to 307 nV after 11 to 15 s, and is still
  falling. At 300 mA it stays flat, 249 and 246 nV. The LED heats up and loses output. Its
  thermal pad is not connected, and at 600 mA and 50 % it takes 0.32 W on average.
- Even in the first 3 s, 600 mA gives only 1.57 times the signal of 300 mA. The LED's
  efficiency drops at high current as well.
- 600 mA is no better than 300 mA in signal over noise. With the LED as mounted, 300 mA at 50 %
  is the setting to use. More current needs a heat path first.
- The LED had moved closer to the cell before this scan, and desiccant beads were in the cell.
  So its absolute values are higher than in sections 4 and 6. The ratios are what it shows.

## 6. Sample in and out

![Figure 5](figures/fig5_sample_vs_empty.png)

Runs 05 to 09 of 11 December. Taking the wet foam out meant opening the cell.

| Line | Wet foam | Cell empty | Empty as a fraction |
|---|---:|---:|---:|
| 2.5 kHz | 1.99 ± 0.13 µV/A at 92° | 1.04 ± 0.15 µV/A at 81° | 0.52 ± 0.08 |
| 3.5 kHz | 0.96 ± 0.06 µV/A at 101° | 0.55 ± 0.08 µV/A at 81° | 0.57 ± 0.09 |

- The empty cell gives about half of the signal with the sample in. The light also heats
  something else: the cell walls, the lid, the microphone and its flex, or water vapour in the
  air. 1900 nm sits on a strong water vapour band.
- The empty-cell part lags the light by 81°, earlier than with the foam at 92 to 101°.
- A sample measurement has to subtract this cell background as a vector, or bring it down
  first.
- Opening the cell can move the LED, so the fraction is rough.

## Next steps

1. A rigid holder for LED and cell, with the LED's thermal pad on copper. The LED moves when the
   setup is handled. Then repeat the current scan and the warm-up test at 600 mA.
2. Cover-on and cover-off runs alternated within each set.
3. A cover-on and cover-off scan from 2 to 4.5 kHz, 12 s per point, to check the choice of
   2.5 kHz with longer runs than the 1 s sweep points.
4. Find the cell background: the red LED in the empty cell, the microphone shaded from the
   light, and the room humidity noted.

## Data and figures

`make_figures.py` makes every figure from the files in `data/` and prints the numbers quoted
here. It needs numpy, matplotlib and `fft_lines.py`.

| Figure or table | Files |
|---|---|
| Figure 1 | `data/261210/`: GUI FFT exports 01, 02, 05 and 06 |
| Figure 2 | `data/261211/`: spectra of runs 05, 05c, 06, 06c, 07 and 07c |
| Section 3 table | `data/261211/`: cover-on runs of sets 05, 07, 09, 11, 13, 15 (300 mA) and 19; `data/261210/`: run 14 |
| Figure 3 | `data/261211/`: runs 05 to 07d |
| Figure 4 | `data/261211/`: sets 15, 16 and 17 |
| Figure 5 | `data/261211/`: runs 05 to 09d |
