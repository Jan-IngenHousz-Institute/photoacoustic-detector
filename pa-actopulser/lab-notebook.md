# Lab notebook, photoacoustic detector on the ActoPulser board

One section per day, newest at the bottom. The pickup tests of 2026-12-09 are in
[data/undefined/RESULTS.md](data/undefined/RESULTS.md). Build, firmware and GUI notes are in [README.md](README.md).

## 2026-12-10, SWIR LED at 1900 nm

Written by Claude at the end of the session. Files 01 to 09 were recorded by hand from the GUI.
Files 10 to 15 were recorded by script, with the GUI disconnected.

### In short

1. The SWIR LED conducts, emits and has the right polarity.
2. No photoacoustic signal from it has been found. Everything the microphone shows while it runs
   is pickup. It survives aluminium foil in front of the cell, and tape plus foil around the LED.
3. This pickup is not yesterday's. Yesterday's was a copy of the current pulse, 6 µs after the
   edge. Today's has resonances at 2.0, 13.1 and 16.2 kHz, rings at 2 kHz and comes about 165 µs
   after the edge. Something turns the LED current into sound or vibration.
4. Moving the LED from 2.5 cm to 1 cm above the cell doubles the pickup and leaves the delay
   unchanged. So the sound does not start at the LED.
5. From 100 to 800 mA every line grows in proportion to the current, at a fixed phase. A
   photoacoustic signal would do the same, so more current cannot separate the two. The noise is
   about 10 nV in 10 s. The pickup is 150 to 1300 nV.
6. The red LED gives a clean photoacoustic signal in the same cell, 0.52 µV at 5 to 6 kHz with
   100 mA. Its best range is 3 to 5 kHz.

The best guess for the cause is that the LED current pulls on the magnets that hold the setup,
the way a voice coil does. The evidence is by elimination. The pickup follows the current and not
the LED's heat or voltage, it is not light, it needs the LED and its wires near the cell, and it
arrives late and resonant. The direct test is still to do. It is to turn the magnets over or to
take them away.

### Setup

| Item | Today |
|---|---|
| Board | ActoPulser 8B932DD1D4A8AC74 on COM7, firmware 1.0.4-actopulser-test, flashed this morning |
| Supply | USB-C PD 100 W, V+ about 9 V, the same supply as yesterday |
| Detector | TLV320ADC6120 shield with the IM73A135 microphone on its flex, gain 42 dB |
| SWIR LED | Marubeni SMBB1900D-1100-X on channel d, connector J7, sense resistor R31 = 2 Ω |
| Red LED | on channel c for the sweeps, part number not noted |
| Cell | closed, 2 cm high, opens in two halves, microphone in the middle, wet black foam as the sample |
| LED position | about 1 cm above the top of the cell and not touching it, unless a run says otherwise |

SMBB1900D-1100-X, from the datasheet:

- The cut corner marks the anode. The middle pad is the heat sink and is tied to the anode inside
  the package.
- Forward voltage 1.2 V typical at 1 A, about 0.9 V at 300 mA and 0.75 V at 100 mA. Reverse
  voltage 2 V at most.
- Output 27 mW typical at 1 A, 18 mW minimum, roughly linear in the current. That is about 8 mW at
  300 mA and 2.7 mW at 100 mA.
- Limits: 1 A DC, 2 A pulsed at 1 % duty and 10 µs, 1.6 W, junction 120 °C, 10 K/W from junction
  to solder point.
- Peak wavelength 1850 to 1950 nm, half angle ±64°, rise 90 ns, fall 30 ns.

On J7, pin 1 is +V and goes to the pad at the cut corner. Pin 2 is LEDd, the MOSFET drain, and
goes to the pad at the other end. The middle pad is not connected. That is correct
electrically, but it leaves the LED without a heat path.

### How to read the numbers

- Amplitudes are nV peak at the ADC input: fraction of full scale × 2√2 / 10^(gain/20). The
  microphone gives 12.59 mV/Pa, so 100 nV is 8 µPa of sound.
- Phase is the lag behind the LED rising edge.
- A line in a 10 to 12 s run carries about ±10 nV. A value with "<" is a 2σ limit where nothing
  was found.
- "Pickup" is a signal at the modulation frequency that does not come from light absorbed in the
  cell.
- A pulse train with peak current I and duty D has a current amplitude of I × 2/(πn) × sin(πnD)
  at harmonic n. The table gives that factor. "µV/A" is a line amplitude divided by this current.

| Duty | f | 2f | 3f | 4f | 5f |
|---|---:|---:|---:|---:|---:|
| 50 % | 0.637 | 0 | 0.212 | 0 | 0.127 |
| 15 % | 0.289 | 0.258 | 0.210 | 0.151 | 0.090 |
| 10 % | 0.197 | 0.187 | 0.172 | 0.151 | 0.127 |

### Measurements

#### 1. The LED conducts

At 300 mA and 50 % duty a DC voltmeter reads 0.45 V across the LED and 0.30 V across R31. During
the pulse that is 0.9 V and 300 mA, which matches the datasheet.

#### 2. The LED emits

A second SWIR LED used as a photodiode showed nothing on the scope across 5 Ω. A few ohms is too
small a load for the photocurrent of an LED. With a larger load the scope shows the modulation.
The suggestion was 1 kΩ.

#### 3. Red against SWIR, FFT exports 01 to 04, 13:09 to 13:19

5495.5 Hz, 300 mA, 10 % duty. Values in nV.

| File | LED | f, 5.5 kHz | 2f, 11 kHz | 3f, 16.5 kHz |
|---|---|---:|---:|---:|
| 01 | red, pointing away | <38 | 54 | <35 |
| 02 | red, at the cell | 3307 | 1680 | 1447 |
| 03 | SWIR, pointing away | 48 | <35 | <37 |
| 04 | SWIR, at the cell | <35 | 203 | 187 |

The red LED gives 3.3 µV at f and nothing when it points away. The SWIR LED gives nothing at f
and about 200 nV at 2f and 3f, and only when it sits at the cell. Figure:
[lines_red_vs_swir_5495Hz.png](data/261210/lines_red_vs_swir_5495Hz.png).

Files 01 and 03 matter later. With either LED pointing away the pickup is nearly gone. The only
lines above the noise are 54 nV at 2f for the red LED and 48 nV at f for the SWIR LED, both
around 4σ. The same drive with the LED at the cell and the light blocked gives 120 to 380 nV on
each line, see section 7. So the pickup needs the LED near the cell, and the board and its supply
are not what the microphone hears.

#### 4. Foil in front of the cell, exports 05 and 06, 13:38

SWIR LED at the cell in a new position, 300 mA, 50 % duty, 13 averages. Values in nV.

| File | | f | 3f |
|---|---|---:|---:|
| 05 | no foil | 320 | 1080 |
| 06 | aluminium foil between LED and cell | 365 | 949 |

The foil does not remove the lines. They are not light.

#### 5. Red LED sweeps, records 07 to 09, 16:04 to 16:09

Channel c, 100 mA, 50 % duty, 50 steps. The name stored inside each record still says 300 mA. The
drive section of the record and the file name say 100 mA.

- 08, LED close to the cell: 3.3 µV at 0.5 to 0.8 kHz, falling to 0.52 µV at 5 to 6 kHz. The
  amplitude follows f^-0.78.
- 07, LED further away: 0.23 times record 08, at the same phase.
- 09, as 08 with foil over the cell: 113 ± 25 nV from 3 to 6 kHz, at another phase. That is the
  size of yesterday's board pickup.
- All three show a bump near 1.8 to 2.0 kHz, the foil one included.

Record 09 is the red LED's own pickup. Per ampere of current amplitude it is 1.8 µV/A from 3 to
6 kHz and 10 to 14 µV/A at the 2 kHz bump. The SWIR LED gives 1 to 2 µV/A and 17 µV/A at the same
places, see section 8. So both LEDs have about the same pickup per ampere. The red numbers are
rough, because the sweep has 1 s per point. The red LED's photoacoustic signal is 4 to 5 times its
pickup at 5.5 kHz and hides it.

For this cell the signal to noise per point is best at 3 to 5 kHz.

#### 6. A visible LED on the SWIR wiring, runs 10, 16:36

A visible LED packed in foil sat in the place of the SWIR LED, on the same wires and channel d.
300 mA, 5495.5 Hz. With 0 mA set the line reads 15 ± 11 nV, which is noise. Results are in the
table of the next section.

#### 7. SWIR LED bare and wrapped, runs 11 and 12, 16:43 to 16:47

SWIR LED back in place, as close to the earlier spot as could be judged. 300 mA, 5495.5 Hz.
Wrapped means tape and aluminium foil around the LED. Two values in a cell are a run and its
repeat. Values in nV.

| LED | 50 % duty, f | 50 %, 3f | 10 % duty, f | 10 %, 2f | 10 %, 3f | 10 %, 4f |
|---|---:|---:|---:|---:|---:|---:|
| Visible, packed in foil | 541 | 170 | 170 | 301 | 125 | 277 |
| SWIR, bare | 308, 324 | 608, 599 | 89 | 255 | 480 | 85 |
| SWIR, wrapped | 418, 409 | 496, 500 | 123 | 289 | 378 | 108 |

The same lines per ampere of current harmonic, in µV/A:

| LED | 5.5 kHz | 11 kHz | 16.5 kHz | 22 kHz |
|---|---:|---:|---:|---:|
| Visible, packed in foil | 2.8 | 5.4 | 2.4 to 2.7 | 6.1 |
| SWIR, bare | 1.5 to 1.7 | 4.5 | 9.3 to 9.5 | 1.9 |
| SWIR, wrapped | 2.1 to 2.2 | 5.2 | 7.3 to 7.9 | 2.4 |

- Wrapping the LED raises the lines at 5.5, 11 and 22 kHz by 13 to 38 % and lowers the 16.5 kHz
  line by about 20 %. Blocked light could only take signal away. Wrapping also meant handling the
  LED, so the change says nothing about light. As vectors the change is 100 nV at f and 160 nV at
  3f. If the handling left the pickup alone, the light-driven part is at most that, which is
  0.5 µV/A at 5.5 kHz.
- 50 % and 10 % duty give the same µV/A. The pickup is linear in the current harmonic.
- The visible LED matches the SWIR LED at 5.5 and 11 kHz within a factor of two. It is almost
  four times weaker at 16.5 kHz and three times stronger at 22 kHz. Same wires, same current. The
  reason is open.

#### 8. Waveform runs 12e, 13 and 14, 16:53 to 17:21

`pickup_tests.py fold` at 505.263 Hz, 300 mA, 15 % duty, 100 s of light. The script averages the
microphone signal over one pulse period and gives the response at every harmonic up to 19 kHz.
The delay is the slope of lag against frequency from 6 to 18 kHz, with the ADC delay removed.

| Run | LED | Delay | 2.0 kHz line | 2.0 kHz | 13.1 kHz | 16.2 kHz | Waveform peak to peak |
|---|---|---:|---:|---:|---:|---:|---:|
| 12e | wrapped, 1 cm | 165 ± 7 µs | 797 nV | 17.6 µV/A | 14.1 µV/A | 8.0 µV/A | 3.2 µV |
| 13 | bare, about 2.5 cm | 161 ± 7 µs | 430 nV | 9.5 µV/A | 6.1 µV/A | 4.1 µV/A | 2.3 µV |
| 14 | bare, back at 1 cm | 166 ± 7 µs | 768 nV | 16.9 µV/A | 9.8 µV/A | 8.2 µV/A | 4.5 µV |

- The waveform rings at 2 kHz after each edge. Figure:
  [12e_swir_wrapped_fold.png](data/261210/12e_swir_wrapped_fold.png).
- Between the resonances the response is 1 to 5 µV/A. It is lowest at 4.0 to 4.5 kHz, about
  1 µV/A.
- The delay holds in separate bands: 165 to 173 µs from 6 to 12.5 kHz and 144 to 159 µs from
  13.5 to 18 kHz. So it is a delay and not the phase swing of one resonance. Below 6 kHz the
  2 kHz resonance sets the phase and the slope means nothing.
- 165 µs is 57 mm of sound path in air. The cell is 2 cm high, so the path is not a straight line
  inside the cell.
- At 2.5 cm the amplitude is about half and the delay is the same. Sound that started at the LED
  would take 44 µs longer over the extra 1.5 cm.
- Yesterday's board pickup for comparison: nearly flat at 1 to 3 µV/A, delay 6 µs.

Runs 13b and 14b are 5495.5 Hz at 50 % duty in the same two positions.

| Run | LED | f | 3f |
|---|---|---:|---:|
| 13b | bare, about 2.5 cm | 76 nV | 300 nV |
| 14b | bare, back at 1 cm | 147 nV | 527 nV |

The 3f line at 1 cm agrees with run 11 from an hour earlier, 527 against 600 nV. The f line does
not. It reads 147 against 310 nV and its lag moved by 47°. Small changes in placement matter at
some frequencies.

#### 9. Current scan, runs 15, 17:22

Bare LED at 1 cm, 4497.8 Hz, 15 % duty, 10 s per step, firmware limits on. 800 mA is 80 % of the
1 A DC rating. Values in nV, each ±8 to 15 nV.

| Peak current | 4.5 kHz | 9.0 kHz | 13.5 kHz | 18.0 kHz | 22.5 kHz |
|---:|---:|---:|---:|---:|---:|
| 100 mA | 19 | 40 | 170 | 52 | 28 |
| 200 mA | 37 | 71 | 327 | 121 | 20 |
| 300 mA | 61 | 130 | 502 | 168 | 30 |
| 400 mA | 60 | 177 | 661 | 215 | 49 |
| 600 mA | 126 | 263 | 981 | 306 | 55 |
| 800 mA | 154 | 338 | 1278 | 426 | 83 |
| Slope, nV/mA | 0.190 | 0.426 | 1.625 | 0.530 | 0.104 |
| Exponent of the current | 1.01 | 1.06 | 0.98 | 0.98 | too weak |
| µV/A | 0.66 | 1.7 | 7.8 | 3.5 | 1.2 |

- Every line is a straight line through zero. The phases stay within a few degrees over the
  whole scan. No new component appears at high current.
- A photoacoustic signal would also be proportional to the current, so the scan cannot tell it
  from the pickup. The signal is not buried in noise. It is under a pickup that grows with it.
- The LED's heat would grow faster than the current, because the forward voltage rises from
  0.75 V towards 1.2 V over this range. The LED's voltage step grows much slower than the current.
  The pickup follows the current itself. That argues against heat and against the electric field
  of the LED node. A magnetic force would behave this way.
- The straight line suggests that channel d delivers the set current up to 800 mA. Yesterday
  channel c looked as if it stopped near 400 mA, open point 1 in RESULTS.md. Neither is measured
  directly yet.
- The duty stayed at 15 % because the firmware allows 150 mA average and the LED has no heat
  path. 800 mA at 15 % gives 231 mA of current amplitude at f. 300 mA at 50 % gives 191 mA. So
  the highest setting has only 20 % more modulated light than the usual one.

#### 10. Which quantity the pickup follows, from the scan of section 9

With on and off drive the current, the LED voltage, the heat and the light all have the same
waveform. Only the scaling with the peak current tells them apart. Each law below gets one free
complex factor per line and is fitted to the six currents of the scan, four lines together.

| The line amplitude follows | χ² for 40 degrees of freedom |
|---|---:|
| the current, I | 38 |
| the LED's heat, I × V | 351 |
| the LED's voltage, V | 5010 |
| the current squared | 3327 |

V is the datasheet's typical curve, 0.75 V at 100 mA and 1.13 V at 800 mA. The strongest line,
13.5 kHz, goes as I^0.963 ± 0.015. Heat would go as I^1.19 and the voltage as I^0.19.

- The pickup is proportional to the current. Heat and the voltage of the LED node are out.
- The current squared is out as well. That is the law for the pull between a current and plain
  steel, and for heating of the wires.
- A force proportional to the current needs a constant magnetic field to act against. The
  magnets give one. The earth's field is a hundred to a thousand times weaker than a holding
  magnet's at a few centimetres.
- The exponent sits 2.5σ below 1. The current may fall a few percent short of the set value at
  800 mA. The R31 check will tell.

#### 11. Duty series, runs 16, 22:49

LED at the cell, 4571.43 Hz, 300 mA, 12 s per run, duty 50, 33.3, 25, 16.7, 12.5 and 5 %. One
fixed complex response per line is fitted to the six runs. The prediction for a run is that
response times the harmonic of the current pulse, in size and in phase.

| Line | Response | χ² for 10 degrees of freedom |
|---|---:|---:|
| 4.57 kHz | 0.58 ± 0.03 µV/A | 16.2 |
| 9.14 kHz | 1.32 ± 0.06 µV/A | 5.0 |
| 13.71 kHz | 5.34 ± 0.08 µV/A | 3.2 |
| 18.29 kHz | 2.06 ± 0.14 µV/A | 7.1 |

The 13.71 kHz line, run by run:

| Duty | Current amplitude | Measured | Predicted | Lag measured | Lag predicted |
|---:|---:|---:|---:|---:|---:|
| 50 % | 63.7 mA | 333 ± 10 nV | 340 nV | -76° | -76° |
| 33.3 % | 0 | 11 ± 10 nV | 0 | | |
| 25 % | 45.0 mA | 246 ± 8 nV | 240 nV | -31° | -31° |
| 16.7 % | 63.7 mA | 345 ± 11 nV | 340 nV | -75° | -76° |
| 12.5 % | 58.8 mA | 310 ± 11 nV | 314 nV | -98° | -98° |
| 5 % | 29.2 mA | 159 ± 12 nV | 156 nV | -136° | -139° |

- The pickup is there in this arrangement, at about the level of the afternoon.
- A line vanishes where the pulse has no current at that frequency. That is 2f and 4f at 50 %,
  3f at 33.3 % and 4f at 25 %. They read 7 to 11 nV, which is noise.
- The microphone signal is the current pulse passed through one fixed linear filter. The average
  current changes tenfold over the series and the response does not move.
- This is what a force that follows the current does. Heat or light would pass the same test,
  so the duty cannot name the magnets. Section 10 does that part.

### How large should the SWIR signal be

Per ampere of current amplitude the red LED gives 8 µV/A at 5.5 kHz, from record 08. The wrap
test puts the SWIR LED's light-driven part at 0.5 µV/A or less, so at least 16 times weaker. That
holds if wrapping the LED did not change the pickup.

That is not a surprise. The SWIR LED emits 0.027 W per ampere. A red power LED emits roughly 0.3
to 1 W per ampere, 10 to 40 times more. If the foam absorbs both alike, the SWIR signal would be
0.2 to 0.8 µV/A, or 40 to 150 nV at 300 mA and 50 % duty. That is above the 10 nV noise and at or
below the pickup. This is an estimate. It needs the red LED's part number and the size of the
cell window to become a number.

### Open questions

1. What turns the LED current into sound at the cell. Magnets hold the setup, and sections 10 and
   11 leave a force on them as the only candidate found so far. Not tested directly yet.
2. Why the visible LED on the same wires is almost four times weaker at 16.5 kHz.
3. Why the delay is 165 µs, 57 mm of air, in a cell 2 cm high.
4. Whether channel d really delivers 800 mA.
5. The red LED's part number and the size of the cell window.
6. How well the cell seals. The 2 kHz bump appears in the red sweeps and in the pickup, so it
   belongs to the cell or the microphone mount.

### Next steps

1. Turn the magnets over so that north and south swap, change nothing else, and repeat the 50 %
   run of section 11. A force on the magnets keeps its size and turns its phase by 180°. The
   13.71 kHz line is the marker, 333 nV at a lag of -76° now. Nothing else in the setup depends on
   which way the magnets point. Magnets that hold each other both turn.
2. Or take the magnets away, hold the setup with tape or another non-magnetic fixing, and repeat
   run 14. The 2.0 kHz line is the marker, 768 nV now. Steel screws or a clamp near the cell count
   as well.
3. Card test for light. LED fixed at 1 cm, 4.5 kHz, 800 mA at 15 % or 300 mA at 50 %. Slide a
   thick card between LED and cell and take it out again, four times each way, 30 s per run. The
   difference of the two averages, taken as vectors, is the light-driven part. It resolves about
   5 nV and does not need the pickup to be gone, only to stay the same.
4. Voltmeter across R31 at 800 mA and 15 % duty. 0.24 V DC means the LED gets 800 mA.
5. More light only after the pickup is down, because moving the LED closer raises both. Options
   then: LED closer to the window, the middle pad soldered to copper so the average current can
   go up, longer averaging.
6. Stay at 4.0 to 4.5 kHz with 50 % duty for the search. The red LED has good signal to noise
   there, the pickup per ampere is lowest, and 50 % duty has no even harmonics. Avoid 2.0, 13.1
   and 16.2 kHz.
7. The open-air arrangement stays on hold. It gives about 20 times less signal than a closed
   1 cm³ cell at 3 kHz, with more room noise and more pickup.

### Tools and files

All data of this day is in [data/261210/](data/261210/), moved there on 2026-12-11. The number
at the start of a file name
follows the order of the day.

| Files | What |
|---|---|
| 01 to 06 | FFT exports from the GUI |
| 07 to 09 | red LED sweeps recorded from the GUI |
| 10, 10b, 10c | visible LED in foil on the SWIR wiring |
| 11, 11b, 11c | SWIR LED bare |
| 12, 12b, 12c | SWIR LED wrapped |
| 12e, 13, 14 | waveform runs. 12d is a first try at 505 Hz that saved no waveform |
| 13b, 14b | 5.5 kHz runs at 2.5 cm and 1 cm |
| 15 | current scan, one file pair per current |
| 16 | duty series, one file pair per duty |

Two scripts are new today.

```
python fft_lines.py data/261210/*.csv
python harmonics_run.py COM7 --channel d --ma 300 --duty 50 --freq 5495.53 --seconds 12 --name data/261210/NAME
python pickup_tests.py COM7 fold --channel d --freqs 505.263 --ma 300 --duty 15 --gain 42 --seconds 100 --off-seconds 12 --out FILE.json
```

- `fft_lines.py` prints the line amplitudes at f and its harmonics for GUI FFT exports.
- `harmonics_run.py` records one fixed-frequency run with the light off and on. It writes a
  `.json` with the complex amplitude of each harmonic and a `.csv` spectrum in the GUI's export
  format.
- The waveform run needs a pulse period that is a multiple of 64 bit clocks. 505.263 Hz works,
  505 Hz does not.
- Run the scripts with `..\pc-gui\.venv\Scripts\python.exe` and keep the
  GUI disconnected, since both use COM7. That environment has no matplotlib, so `plot_fold.py`
  and `fft_lines.py --plot` need another Python.

The board was left on channel d with the light off and 0 mA set.

## 2026-12-11, magnets removed

Yesterday's files are in `data/261210/`. Today's are in `data/261211/`, numbered again from 01.

### Records 01 and 02, 09:31 and 09:34

Two sweeps recorded from the GUI with the magnets taken off the setup. 500 to 6000 Hz, 50 points,
1 s per point, 300 mA, 15 % duty. Record 01 has the SWIR LED pointing at the closed cell, record
02 has it pointing away.

Two settings differ from what the file names and yesterday's runs suggest.

- The drive went to channel c. The drive section of both records and the device status at the
  start and the end say channel c on pulse pin 21. The file names say chD. `firmware.channel: d`
  in the record is the state at connect, before the GUI applied its own channel setting. If the
  SWIR LED is still on J7, it carried no current in either sweep.
- The ADC gain was 12 dB, against 42 dB yesterday. That did no harm. The noise per point is 50 to
  65 nV from 3 to 6 kHz, lower than in yesterday's sweeps.

Values in nV at the ADC input, converted with 12 dB.

| | 01, pointing | 02, pointing away |
|---|---:|---:|
| Amplitude per point, 3 to 6 kHz | 43, with a standard error of 62 | 43, with a standard error of 54 |
| Vector mean over 3 to 6 kHz | 11 ± 14 | 2 ± 14 |
| Vector mean over 1.7 to 2.2 kHz | 247 ± 202 | 327 ± 238 |
| Largest point, 873 Hz | 7600 ± 13000 | 4200 ± 13000 |

- Neither sweep has a point above the noise. The two records do not differ.
- The peak at 873 Hz that the GUI marks as the maximum is a noise burst. That point was the
  noisiest one in yesterday's sweeps as well.
- Whatever sits on channel c gave no photoacoustic signal and no pickup. Channel c at 300 mA and
  15 % read 185 to 244 nV of board pickup on 2026-12-09 and on the morning of 2026-12-10, see
  RESULTS.md. Today it is below 40 nV. What is connected to J6 today, and where it lies, is not
  noted.
- These records do not test the magnets. That needs the SWIR LED driven on channel d at the cell.

### Records 03 and 04, 09:44 and 09:47

The same two sweeps again, now on channel d at 42 dB gain. The drive section and the device
status of both records say channel d on pulse pin 22, 300 mA, 15 % duty. The name stored inside
record 03 still says NotPointing. The file name says Pointing and is taken as right, since it
was recorded first, as on the earlier pair. Records 01 and 02 now carry LEDOFF in their names.

To compare with the red LED, every point is turned into a response per ampere of current
amplitude, with the ADC delay and the pulse's own phase taken out. A photoacoustic signal from
either LED should then follow the same curve, since the cell and the sample are the same. The
red curve is record 08 of 10 December. The table gives each SWIR sweep as a multiple of it.

| Band | 03, pointing | 04, pointing away |
|---|---:|---:|
| 2.0 to 3.0 kHz | 0.125 ± 0.019, lagging the red LED by 30° | 0.032 ± 0.020 |
| 3.0 to 4.1 kHz | 0.091 ± 0.021, lagging by 27° | 0.010 ± 0.025 |
| 2.0 to 4.1 kHz | 0.110 ± 0.014, lagging by 29 ± 7° | 0.019 ± 0.016 |

Figure: [03_04_swir_pointing_vs_away_per_ampere.png](data/261211/03_04_swir_pointing_vs_away_per_ampere.png).

- The 2 kHz resonance of yesterday is gone. With magnets it was 17 µV/A at 2.02 kHz. Now the
  pointing sweep reads 2.5 ± 3.0 µV/A at 1.97 kHz and 4.0 ± 1.2 µV/A at 2.07 kHz. That supports
  the magnets as its cause. The resonances at 13.1 and 16.2 kHz lie outside the sweep and are
  not checked yet.
- From 2 to 4 kHz there is a signal with the LED pointing at the cell and none with it pointing
  away. It is 8 standard errors from zero. It has the frequency shape of the red LED's
  photoacoustic response at 11 % of its size per ampere, about 2 µV/A at 2.5 kHz and 170 to
  250 nV in this sweep. Its lag is flat and sits 29° behind the red LED's.
- The size fits the light. The SWIR LED emits 0.027 W per ampere, 3 to 9 % of a red power LED.
- Above 4.2 kHz both sweeps show the same 1 to 3 µV/A, with a peak at 4.43 kHz and a lag that
  runs away from the red LED's. This part does not care where the LED points, so it is pickup.
  It is larger than yesterday's 0.6 µV/A at 4.5 kHz.
- Two points of the pointing sweep, 1.69 and 1.78 kHz, read 29 ± 9 and 24 ± 7 µV/A. That is
  either the old resonance moved down or two noise bursts. The noise is high and uneven there.
- The wrap test of 10 December fits. Bare minus wrapped at 5.5 kHz was 0.57 ± 0.08 µV/A at a lag
  of 129°, 0.50 ± 0.09 at 103° and 0.59 ± 0.29 at 142° in the three pairs. Today's signal carried
  to 5.5 kHz is 0.6 to 1.0 µV/A at 110 to 130°. It also explains why the line grew when the LED
  was wrapped. The pickup sat at 310°, nearly opposite, so the light took away from it. This is
  not proof, because a pickup that grew by 30 % from the handling would look the same.
- This is the first sign of a photoacoustic signal from the SWIR LED. It is not proven yet.
  Pointing the LED away also moves the LED and its wires, so a pickup that depends on position
  would vanish the same way.

### Cover test, runs 05 and 06, 10:01 to 10:04

SWIR LED pointing at the cell, magnets off, channel d, 300 mA, 50 % duty, 12 s per run,
`harmonics_run.py`. Runs 05, 05b, 05c and 05d have a cover between LED and cell. Runs 06 to 06d
have it removed, with the LED and its wires left in place. Two runs at 2499.6 Hz and two at
3498.9 Hz each way. The current amplitude at the modulation frequency is 191 mA.

| Line | Covered | Uncovered | Uncovered minus covered, as vectors | Per ampere | Lag behind the light |
|---|---:|---:|---:|---:|---:|
| 2.50 kHz | 68, 47 nV | 440, 378 nV | 351 ± 31 nV | 1.84 ± 0.16 µV/A | 90° |
| 3.50 kHz | 183, 160 nV | 279, 320 nV | 187 ± 16 nV | 0.98 ± 0.09 µV/A | 100° |

Against the red LED's response in record 08 of 10 December:

| Line | Red LED | SWIR as a fraction of it | SWIR lags the red by | Predicted from sweep 03 |
|---|---:|---:|---:|---:|
| 2.50 kHz | 17.8 µV/A at 69° | 0.103 ± 0.009 | 22° | 1.96 µV/A at 98° |
| 3.50 kHz | 13.8 µV/A at 84° | 0.071 ± 0.006 | 16° | 1.3 to 1.5 µV/A at 113° |

- Taking the cover away adds a signal 11 standard errors from zero at both frequencies. Nothing
  else changed, so this part is driven by the LED's light.
- It has the size and the phase that sweep 03 and the red LED's response predicted. At 2.5 kHz
  the line goes from 58 to 409 nV.
- What stays with the cover on is the pickup, 0.30 µV/A at 2.5 kHz and 0.90 µV/A at 3.5 kHz.
- The SWIR signal falls faster with frequency than the red one, from 10 % of it at 2.5 kHz to
  7 % at 3.5 kHz, and it lags it by about 20°. Light that is absorbed below the surface would do
  both. Water takes up 1900 nm over about 0.1 mm, and heat only reaches the gas from the top few
  micrometres at these frequencies. This is a reading of two points, not a result.

The odd harmonics of the same runs change with the cover as well.

| Line | Covered | Uncovered | Difference as vectors | Per ampere | Lag behind the light |
|---|---:|---:|---:|---:|---:|
| 7.50 kHz | 486 nV | 411 nV | 74 ± 11 nV | 1.2 ± 0.2 µV/A | 158° |
| 10.50 kHz | 953 nV | 869 nV | 271 ± 12 nV | 4.3 ± 0.2 µV/A | 93° |
| 12.50 kHz | 289 nV | 423 nV | 139 ± 15 nV | 3.6 ± 0.4 µV/A | 315° |
| 17.50 kHz, from 2.5 kHz | 313 nV | 262 nV | 63 ± 13 nV | 2.3 ± 0.5 µV/A | 93° |
| 17.49 kHz, from 3.5 kHz | 531 nV | 448 nV | 94 ± 13 nV | 2.5 ± 0.3 µV/A | 84° |
| 22.50 kHz | 362 nV | 425 nV | 118 ± 28 nV | 5.6 ± 1.3 µV/A | 348° |

- These lines are mostly pickup, 260 to 950 nV, and the cover moves them by 15 to 50 %.
- The two readings of the 17.5 kHz line come from different runs and agree per ampere.
- The differences are larger per ampere than at 2.5 and 3.5 kHz. Either the cell has acoustic
  resonances up there, which a 2 cm cell would have from about 8 kHz, or the cover also changes
  the pickup. The red LED's response above 6 kHz has not been measured, so this stays open.

Cover back on, runs 07 to 07d, 10:08. The LED moved slightly when the cover went back.

| Line | Covered | Uncovered | Covered again | Covered again minus covered | Light-driven part |
|---|---:|---:|---:|---:|---:|
| 2.50 kHz | 58 ± 20 nV | 409 ± 24 nV | 40 ± 17 nV | 24 ± 26 nV | 1.90 ± 0.14 µV/A at 91° |
| 3.50 kHz | 171 ± 13 nV | 299 ± 9 nV | 163 ± 9 nV | 10 ± 16 nV | 0.97 ± 0.06 µV/A at 102° |
| 7.50 kHz | 486 ± 8 nV | 411 ± 8 nV | 469 ± 8 nV | 17 ± 11 nV | 1.04 ± 0.16 µV/A at 158° |
| 10.50 kHz | 953 ± 9 nV | 869 ± 7 nV | 842 ± 8 nV | 138 ± 12 nV | not separable |
| 12.50 kHz | 289 ± 11 nV | 423 ± 10 nV | 358 ± 10 nV | 76 ± 15 nV | not separable |
| 17.50 kHz | 313 ± 9 nV | 262 ± 9 nV | 254 ± 8 nV | 60 ± 12 nV | not separable |
| 22.50 kHz | 362 ± 22 nV | 425 ± 17 nV | 438 ± 15 nV | 82 ± 26 nV | not separable |

The light-driven part is the uncovered vector minus the mean of the two covered ones.

- At 2.5 and 3.5 kHz the covered value comes back within the noise, in size and in phase. The
  light-driven signal is confirmed at 13 and 15 standard errors.
- At 7.5 kHz it comes back too, and the light-driven part is 66 nV both ways.
- From 10 kHz up the covered value does not come back. The pickup there moved with the LED by
  as much as the cover changes it. So the changes of these lines in the first comparison cannot
  be put down to light.

Not settled by this test:

- What the light heats. It can be the wet foam, the cell wall or the microphone itself. MEMS
  microphones respond to light directly. A run with the sample taken out, and one with a dry
  sample, would tell.
- What the cover is made of. A metal cover could also shield a pickup.

### Sample out, runs 08 and 09, 10:34 to 10:37

The wet foam was taken out of the cell, which meant opening it. Runs 08 to 08d have the cover
off, runs 09 to 09d have it on. Same drive as the cover test. The light-driven part is uncovered
minus covered, as vectors.

| Line | With sample | No sample | No sample as a fraction |
|---|---:|---:|---:|
| 2.50 kHz | 362 ± 27 nV, 1.90 ± 0.14 µV/A at 91° | 201 ± 31 nV, 1.05 ± 0.16 µV/A at 79° | 0.55 ± 0.09 |
| 3.50 kHz | 186 ± 12 nV, 0.97 ± 0.06 µV/A at 102° | 108 ± 19 nV, 0.57 ± 0.10 µV/A at 85° | 0.59 ± 0.11 |

- The empty cell still gives a light-driven signal, 6 standard errors from zero at both
  frequencies. It is a little more than half of the signal with the sample in.
- So the wet foam is not the only thing the light heats. The rest is the cell or the microphone.
- The fraction is rough. The cell was opened in between, so the LED may sit differently, and
  with the sample in place the light does not reach what lies under it.
- The empty-cell part lags the light by 79 to 85°, like the red LED on the black foam at 69 to
  84°. With the sample the lag is 91 to 102°. Taking the empty-cell part away as a vector leaves
  0.90 µV/A at 105° and 0.46 µV/A at 123° for the sample. A later lag is what absorption below
  the surface gives, as in water. The subtraction rests on the caveat above, so this is a hint.
- The pickup changed when the cell was opened. The 10.5 kHz line fell from about 850 nV to about
  85 nV. The harmonics are left out of the comparison for that reason.

### Foil in place of the sample, runs 10 and 11, 10:42 to 10:44

A piece of aluminium foil lies where the sample sat. Runs 10 to 10d have the cover off, runs 11
to 11d have it on. Same drive. The table gives the light-driven part per ampere for the three
arrangements of today.

| Line | Wet foam | Empty cell | Foil where the sample sat |
|---|---:|---:|---:|
| 2.50 kHz | 1.90 ± 0.14 µV/A at 91° | 1.05 ± 0.16 µV/A at 79° | 0.96 ± 0.26 µV/A at 94° |
| 3.50 kHz | 0.97 ± 0.06 µV/A at 102° | 0.57 ± 0.10 µV/A at 85° | 0.41 ± 0.07 µV/A at 95° |

- With the foil the signal is 78 ± 15 % of the empty-cell signal, both lines taken together. It
  did not go away.
- So the floor under the sample is not the main source of the empty-cell signal. The foil sends
  the light on to the walls, the lid and the microphone with its flex, which sit in the middle
  of the cell. One of those absorbs it.
- The covered runs at 2.5 kHz were noisier this time, ±50 to 60 nV against ±20 to 30 nV before,
  so the 2.5 kHz value with foil is only 3.7 standard errors from zero.
- The cell background is about 1 µV/A at 2.5 kHz, as large as what the wet foam adds. Any
  measurement of a sample has to subtract it as a vector, or it has to be brought down first.

### Air moisture as the source, an estimate

Water vapour has a strong absorption band at 1.87 µm, and the LED's spectrum sits on it. So the
air inside the cell absorbs the light directly. An estimate, good to a factor of three:

| Humidity in the cell at 22 °C | Light absorbed in 2 cm of air | Signal per mW of modulated light, 2.5 kHz |
|---|---:|---:|
| 30 % | 0.05 % | 80 nV |
| 50 % | 0.08 % | 130 nV |
| 100 % | 0.16 % | 260 nV |

Assumed: band strength 8e-19 cm per molecule, quoted from memory and not checked against
HITRAN, LED width 150 nm, cell volume 2 cm³, pressure = 0.4 × absorbed power / (2πf × volume).

- The LED gives 5.1 mW of modulated light at 300 mA and 50 % duty. The empty-cell signal of
  201 nV needs 1.5 mW of it inside the cell at 50 % humidity. That is possible at 1 cm.
- The absorbed fraction is small, but all of it heats the air. A solid surface passes only 0.3
  to 1.4 % of the heat it absorbs to the air, the rest goes into the solid. So 0.1 % absorbed in
  the air counts as much as a surface that absorbs 5 to 30 % of the light.
- Heating the air directly gives a lag of 90° behind the light. The three arrangements read 79
  to 102°.
- A wet sample in a closed cell saturates the air. If vapour were the whole signal, wet against
  empty would be 100 % against room humidity. The measured ratio of 1.90 to 1.05 would then mean
  55 % in the room. A hygrometer reading checks that.
- If this holds, the SWIR signal measures the humidity of the air in the cell, more than the
  water in the sample.

### Desiccant beads in the empty cell, runs 12 to 14, 10:54 to 11:55

Desiccant beads went into the empty cell, which meant opening it. Same drive as before. Three
sets:

- 12, cover off. 46 runs at 2.5 kHz in 11.9 minutes from 10:54:50, kept as a text log.
- 13 to 13e, cover on, 11:49 to 11:51. Three runs at 2.5 kHz, two at 3.5 kHz.
- 14 to 14k, cover off, 11:52 to 11:55. Six runs at 2.5 kHz (14, 14c, 14e, 14f, 14h, 14j), five
  at 3.5 kHz (14b, 14d, 14g, 14i, 14k).

Noise bursts hit runs 14, 14b, 14c and 14f, with errors of ±93 to ±163 nV against ±11 to ±34 nV
for the rest. This section therefore weights each run by 1/error². The same weighting gives
1.04 ± 0.15 and 0.55 ± 0.08 µV/A for the empty cell and 1.99 ± 0.13 and 0.96 ± 0.06 µV/A for the
wet foam, within 0.1 µV/A of the plain means above.

Light-driven part after about 1 h with beads, runs 14 minus runs 13:

| Line | Empty cell | Beads, about 1 h | Beads as a fraction |
|---|---:|---:|---:|
| 2.50 kHz | 198 ± 29 nV, 1.04 ± 0.15 µV/A at 81° | 143 ± 24 nV, 0.75 ± 0.12 µV/A at 86° | 0.72 ± 0.16 |
| 3.50 kHz | 106 ± 15 nV, 0.55 ± 0.08 µV/A at 81° | 56 ± 11 nV, 0.30 ± 0.06 µV/A at 107° | 0.53 ± 0.13 |

The 2.5 kHz line against time. The light-driven part uses the covered runs 13 as the baseline,
64 ± 17 nV at 126°, taken 42 minutes after the series ended.

| Time after 10:54:50 | Line, cover off | Light-driven part |
|---|---:|---:|
| 0 to 2 min | 222 ± 19 nV | 0.83 ± 0.13 µV/A |
| 2 to 4 min | 207 ± 17 nV | 0.75 ± 0.13 µV/A |
| 4 to 6 min | 181 ± 13 nV | 0.62 ± 0.11 µV/A |
| 6 to 8 min | 173 ± 13 nV | 0.58 ± 0.11 µV/A |
| 8 to 10 min | 165 ± 15 nV | 0.53 ± 0.12 µV/A |
| 10 to 12 min | 184 ± 13 nV | 0.63 ± 0.11 µV/A |
| 57 to 60 min, runs 14 | 207 ± 17 nV | 0.75 ± 0.12 µV/A |

- With beads the light-driven part is lower than in the empty cell at both lines. Together they
  give 0.61 ± 0.10 of the empty-cell value, about 3 standard errors below 1.
- The 3.5 kHz line carries that result. Its covered baseline is the same in both arrangements,
  134 nV at −12° empty and 129 nV at −15° with beads, and the uncovered vector moved from 174 nV
  at −49° to 165 nV at −32°. At 2.5 kHz the uncovered amplitude did not change, 210 against
  207 nV. The difference there comes from the covered baselines, 42 ± 23 nV at −148° and
  64 ± 17 nV at 126°, which are each only 2 to 4 standard errors from zero.
- There is no trend with time. The line fell by 20 % in the first 12 minutes and stood at its
  early value again after 1 h. The pickup line at 7.5 kHz drifted from 199 to 132 nV during the
  series and read 152 to 180 nV at 1 h, so the fall inside the series is no larger than what the
  pickup does on its own.
- A time series could not have shown the drying anyway. Vapour crosses 1 cm of air in about 4 s
  (diffusion constant 0.25 cm²/s), and 2 cm³ of air at 50 % humidity holds only 20 µg of water.
  Active beads dry the closed cell before the first run starts.
- The signal did not go away. If vapour made the whole empty-cell signal, dry air would leave
  little. So at least 60 % of the empty-cell signal comes from light on solid parts, if the
  beads are active and the cell closes well.
- The 40 % that went missing has two readings. Vapour made that share of the empty-cell signal,
  about 0.3 µV/A at both lines. Or the beads changed what the light hits, because they shade a
  surface or because the LED sits differently after the cell was opened. One change of
  arrangement cannot tell these apart, and there is only one empty-cell measurement to compare
  with.
- All three arrangements fall faster with frequency than 1/f. From 2.5 to 3.5 kHz the
  light-driven part drops to 0.48 ± 0.04 with wet foam, 0.53 ± 0.11 in the empty cell and
  0.39 ± 0.10 with beads. Heat put straight into the air, and heat from a thick surface
  absorber, both give 0.71. Absorption below the surface gives 0.60. The wet-foam value is more
  than 5 standard errors from 0.71. That speaks against vapour as the main source, unless the
  cell itself rolls off between the two lines. The red LED fell to 0.78 in record 08 of
  10 December, but that record has the magnets' pickup in it.

### Which frequency to use

From the sweeps of records 03 and 04 (wet foam, 15 % duty, 1 s per point). The light signal is
pointing minus away as a vector, the pickup is the away sweep, the noise is the median error of
one point. Each band holds 3 to 4 points, so the values are good to 20 to 40 %.

| Band | Light signal | Pickup | Noise of a 1 s point |
|---|---:|---:|---:|
| below 1.9 kHz | not resolved | not resolved | 560 to 1170 nV |
| 2.0 to 2.5 kHz | 3.6 µV/A | 2.0 µV/A | 119 nV |
| 2.5 to 3.0 kHz | 2.1 µV/A | 0.5 µV/A | 81 nV |
| 3.0 to 3.5 kHz | 1.1 µV/A | 0.9 µV/A | 74 nV |
| 3.5 to 4.1 kHz | 1.2 µV/A | 0.4 µV/A | 65 nV |
| 4.1 to 6.0 kHz | 0.8 µV/A at most | 1.4 to 1.8 µV/A | 45 to 49 nV |

- 2.5 to 3.0 kHz is the best band. The signal is four times the pickup and the noise is low.
  The cover pairs at 2.5 kHz agree, with 2.0 µV/A of signal and 0.2 to 0.3 µV/A of pickup.
- Below 1.9 kHz the noise is 5 to 10 times higher and hides the signal, although the signal
  itself grows towards low frequency.
- 2.0 to 2.5 kHz has the largest signal, but the pickup there is half of it.
- Above 4.1 kHz the pickup is larger than the signal, and it moves with the LED position.
- 3.5 kHz, the second line of the cover pairs, sits where the pickup is as large as the signal,
  0.6 to 0.9 µV/A covered. A covered scan in 100 Hz steps from 2 to 4.2 kHz would show whether
  3.0 or 3.8 kHz is cleaner. The sweep points are too noisy to tell.

### More current with the limits off, R31 check and covered scan 15, 13:08 to 13:15

The 150 mA average limit of the test firmware is my own choice, made for the heat in the channel
MOSFET. The override sets the DAC voltage with no check, and the current is that voltage over
2 Ω. `harmonics_run.py` has a new option `--dac-mv` for it.

R31 readings with a DC meter and the override in the GUI. The board was at 15 % duty, the GUI's
saved value (184 of 1229 clock periods, 14.97 %), read back from the board afterwards.

| DAC voltage | Set peak current | R31 reads | Expected at 14.97 % | Delivered peak current |
|---:|---:|---:|---:|---:|
| 0.300 V | 150 mA | 0.045 V | 0.0449 V | 150 mA |
| 0.600 V | 300 mA | 0.089 V | 0.0898 V | 297 mA |
| 0.800 V | 400 mA | 0.120 V | 0.1198 V | 401 mA |
| 1.200 V | 600 mA | 0.178 V | 0.1797 V | 594 mA |
| 2.000 V | 1000 mA | 0.296 V | 0.2994 V | 989 mA |

- Channel d delivers the set current up to 1 A, within about 1 %. That closes open question 4 of
  10 December.
- Average heat at 50 % duty and 9 V, calculated: 600 mA gives 0.36 W in R31, 2.0 W in the MOSFET
  and 0.32 W in the LED. 1 A gives 1.0 W, 2.9 W and 0.60 W. R31 is an RMCF1210 rated 0.33 to
  0.5 W. The LED is rated 1 A DC and has no heat path.
- At 50 % duty the current amplitude at f is 0.637 × the peak, so 600 mA doubles the modulated
  light of the usual 300 mA and 1 A gives 3.3 times.

Covered scan, set 15. Cover on, beads still in the cell as far as I know, 50 % duty, limits off
for all three currents, four runs of 12 s per point taken in four rounds. Noise-weighted means.

| Line | 150 mA | 300 mA | 600 mA | 600 mA over 150 mA |
|---|---:|---:|---:|---:|
| 2.50 kHz | 64 ± 25 nV at −171° | 67 ± 30 nV at 144° | 132 ± 39 nV at 115° | 2.1 ± 1.0 |
| 3.50 kHz | 93 ± 7 nV at −30° | 88 ± 6 nV at −18° | 142 ± 10 nV at −49° | 1.53 ± 0.16 |
| 7.50 kHz | 109 ± 7 nV at 94° | 53 ± 8 nV at −57° | 169 ± 13 nV at −9° | 1.55 ± 0.16 |
| 10.50 kHz | 228 ± 5 nV at 106° | 504 ± 6 nV at 108° | 959 ± 8 nV at 106° | 4.20 ± 0.10 |
| 12.50 kHz | 204 ± 8 nV at 144° | 308 ± 7 nV at 145° | 688 ± 9 nV at 148° | 3.37 ± 0.14 |
| 17.49 kHz | 243 ± 7 nV at 45° | 546 ± 7 nV at 42° | 995 ± 5 nV at 39° | 4.10 ± 0.11 |

A pickup that follows the current gives 4.00 in the last column. One that follows the LED's
forward voltage gives 1.31.

- Above 10 kHz the pickup still follows the current, with a constant phase. Removing the magnets
  did not change that law.
- At 3.5 kHz it does not. Four times the current gives 1.5 times the pickup, and the phase moves.
  Neither law fits alone (χ² 94 for the current, 41 for the voltage, 4 degrees of freedom). A
  part that stays near 90 nV plus a part that grows with the current describes it roughly: 105 nV
  per volt of forward voltage at −5° and 136 nV/A at −103°.
- The constant part matches the plateau of about 100 nV found on channel d on 9 December, which
  was put down to the voltage step of the LED node.
- 7.5 kHz shows the same mix more strongly. The two parts nearly cancel at 300 mA.
- 2.5 kHz is too noisy to tell, ±25 to ±39 nV for four runs. The noise there was four times
  that at 3.5 kHz during this scan.
- So at the lines used for the light signal, more current improves the signal against the
  pickup. From 300 to 600 mA the light should double and the 3.5 kHz pickup grows 1.6 times.
- The pickup above 10 kHz is five times larger than this morning, 504 nV at 10.5 kHz against
  188 nV. The meter leads on R31 probably moved a wire. The fundamentals did not change much,
  88 nV at −18° against 129 nV at −15° at 3.5 kHz.

### Cover-off scan 16 and warm-up test 17, 13:45 to 13:59

The same scan as set 15 with the cover off. The light-driven part is set 16 minus set 15 as
vectors, at each current.

| | 150 mA | 300 mA | 600 mA |
|---|---:|---:|---:|
| 2.50 kHz, light part | 351 ± 32 nV, 3.68 µV/A at 92° | 490 ± 35 nV, 2.56 µV/A at 97° | 685 ± 44 nV, 1.79 µV/A at 105° |
| 3.50 kHz, light part | 145 ± 10 nV, 1.52 µV/A at 98° | 247 ± 9 nV, 1.29 µV/A at 102° | 316 ± 12 nV, 0.83 µV/A at 107° |
| 2.50 kHz, light over pickup | 5.4 | 7.3 | 5.2 |
| 3.50 kHz, light over pickup | 1.6 | 2.8 | 2.2 |
| 2.50 kHz, light over the noise of one 12 s run | 9.1 | 13.8 | 12.6 |
| 3.50 kHz, light over the noise of one 12 s run | 10.0 | 19.7 | 21.5 |

- The light-driven part grows as I^0.48 ± 0.08 at 2.5 kHz and I^0.50 ± 0.05 at 3.5 kHz. Twice
  the current gives 1.3 to 1.7 times the signal, not 2.
- Its lag grows with the current, by 13° at 2.5 kHz and 9° at 3.5 kHz.
- 600 mA is no better than 300 mA. The light over the pickup falls, and the light over the
  noise stays within 10 %.
- At 300 mA the light-driven part is 3.4 times (2.5 kHz) and 4.3 times (3.5 kHz) what runs 14
  minus 13 gave this morning, 0.75 and 0.30 µV/A. The covered pickup hardly changed. So the
  arrangement changed between 11:55 and 13:08, and I do not know how. Values from before and
  after must not be compared until that is known.

Warm-up test 17. 3.5 kHz, cover off, 50 % duty, light on for 15 s after 20 to 30 s of dark, the
fundamental taken second by second, the covered pickup of set 15 removed.

| Current | Runs | Seconds 1 to 3 | Seconds 11 to 15 | Slope |
|---:|---:|---:|---:|---:|
| 150 mA | 2 | 158 ± 21 nV | 205 ± 24 nV | +3.0 ± 2.7 nV/s |
| 300 mA | 1 | 249 ± 9 nV | 246 ± 13 nV | +1.7 ± 2.2 nV/s |
| 600 mA | 3 | 392 ± 23 nV | 307 ± 7 nV | −8.0 ± 1.6 nV/s |

- At 600 mA the light-driven part falls by 30 % in 15 s, 5 standard errors, and is still falling
  at the end. At 300 mA it is flat within the error.
- That is the LED warming up. Its thermal pad is not connected and it takes 0.32 W on average
  at 600 mA and 50 %.
- Even in the first 3 seconds 600 mA gives only 1.57 times the signal of 300 mA. The rest is a
  loss of efficiency at high current, or heating faster than a second.
- The scan's exponent of 0.5 belongs to its run pattern as much as to the LED. A 150 mA run came
  right after a 600 mA run, so the currents did not start at the same temperature.
- With the LED mounted as it is, 300 mA at 50 % is the best setting. More current needs a heat
  path first.

### Foil cone on the LED, sets 18 and 19, 14:12 to 15:26

A cone of aluminium foil between the LED and the cell, grounded. Its size and its distance to
the window are not noted. 300 mA at 50 % duty, limits off, five runs of 12 s per line. Set 18
with the cover off, 14:12 to 14:15. Set 19 with the cover between the cone and the cell, 15:23
to 15:26, 68 minutes later, cone and LED not moved. The column without the cone is sets 16 and
15 at 300 mA.

| | Without the cone | With the cone | Ratio |
|---|---:|---:|---:|
| 2.50 kHz, cover off | 557 ± 18 nV | 630 ± 14 nV | 1.13 ± 0.04 |
| 3.50 kHz, cover off | 299 ± 6 nV | 348 ± 6 nV | 1.16 ± 0.03 |
| 2.50 kHz, covered | 67 ± 30 nV | 41 ± 16 nV | |
| 3.50 kHz, covered | 88 ± 6 nV | 114 ± 6 nV | |
| 2.50 kHz, light part | 490 ± 35 nV, 2.56 µV/A at 97° | 600 ± 21 nV, 3.14 µV/A at 97° | 1.22 ± 0.10 |
| 3.50 kHz, light part | 247 ± 9 nV, 1.29 µV/A at 102° | 273 ± 9 nV, 1.43 µV/A at 103° | 1.11 ± 0.05 |
| 2.50 kHz, light over pickup | 7.3 | 14.6 | |
| 3.50 kHz, light over pickup | 2.8 | 2.4 | |
| 2.50 kHz, light over the noise of one 12 s run | 13.8 | 17.8 | |
| 3.50 kHz, light over the noise of one 12 s run | 19.7 | 21.0 | |

- The cone raises the light-driven part by 1.13 ± 0.05, both lines together. The lag does not
  change. I had estimated 3 to 8 times, on the assumption that most of the light missed the
  cell. It does not.
- The grounded cone does not lower the pickup. Covered, 3.5 kHz reads 114 against 88 nV,
  7.5 kHz 38 ± 5 against 53 ± 8, 10.5 kHz 454 ± 5 against 504 ± 6, 12.5 kHz 309 against 308 and
  17.5 kHz 544 against 546.
- The covered pickup at 3.5 kHz creeps up from run to run. Set 19 reads 97, 105, 123, 127 and
  145 nV, a slope of 12.1 ± 4.2 nV per run. The 300 mA runs of set 15 read 64, 96, 109 and
  86 nV, 18.5 ± 6.7 nV per run. The cover-off runs of set 18 show no trend, −0.6 ± 4.6 nV per
  run. Cause unknown. The cover is the one thing that differs, and it takes the light and warms.
- That drift puts about 5 % on the 3.5 kHz light part beyond its error. With the first two
  covered runs it is 282 nV, with the last two 256 nV. At 2.5 kHz the pickup is 7 % of the
  signal and matters less.
- What changed between 11:55 and 13:08 is the LED's position, very likely. The setup is not
  firmly attached and the LED moves when the cell or the leads are handled. That move raised
  the light-driven part 3.4 to 4.3 times. The cone adds little because after the move most of
  the light already entered the cell.
- Against runs 14 minus 13 of this morning the light-driven part is now 4.2 times (2.5 kHz) and
  4.9 times (3.5 kHz) larger at the same current.

### Wet paper in the cell, set 20, 15:45 to 16:39

A piece of wet paper went into the cell, which meant opening it. Whether the foil cone stayed in
place is not noted. Cover off, 2.5 kHz, 300 mA, 50 % duty, limits off, 12 s runs back to back
with 2 s dark before each. 194 runs, t000 to t193, plus the log
`20_swirPointing_wetPaper_timeseries_chD_2500Hz_300mA_50percentDuty.log`. The series was meant to
run for an hour and was stopped at 16:39. Light off and 0 mA were set by hand afterwards.

Figure: [20_wetPaper_timeseries_2500Hz.png](data/261211/20_wetPaper_timeseries_2500Hz.png),
4-minute means weighted by 1/error².

| | 2.5 kHz line, cover off | Lag behind the light |
|---|---:|---:|
| Before the paper, set 18, 14:12 | 630 ± 14 nV | 99° |
| First 10 minutes with the paper | 529 ± 12 nV | 75° |
| Last 10 minutes | 475 ± 14 nV | 74° |

- With the paper the line is 16 % lower than before it, and its lag is 24° earlier.
- Over the 55 minutes the line falls by 1.0 ± 0.4 nV per minute, 2.9 standard errors. The lag
  holds within ±3°.
- The noise is 83 nV per run, against about 30 nV in sets 18 and 19.
- No cover-on runs were taken, so the light-driven part is not known. The pickup at 2.5 kHz
  was 41 nV in set 19, before the cell was opened. Opening the cell may also have moved the LED,
  so the drop against set 18 cannot be put down to the paper alone.

### Next

1. Fix the LED, the cone and the cell to one rigid holder. The LED's position changed the signal
   3.4 to 4.3 times, more than any other step today. Until it is fixed, only pairs taken
   without touching the setup compare.
2. Give the LED a heat path, its thermal pad on copper, then repeat the warm-up test at 600 mA.
   The holder of item 1 can be that copper.
3. Alternate cover-on and cover-off runs within one set. The covered pickup at 3.5 kHz drifts
   by 12 to 18 nV per run, and whole sets taken an hour apart do not cancel it. One covered run
   of 60 s, second by second, shows whether the cover warming is the cause.
4. Take the beads out and repeat the empty-cell pair. It shows whether 1.04 and 0.55 µV/A come
   back, and how much two nominally equal arrangements differ.
5. Vapour test, up. Empty cell with a wet piece of tissue hidden from the light, closed for a
   minute. If vapour matters the signal rises towards the wet-foam value of 2.0 µV/A at 2.5 kHz
   with no wet surface in the beam. The desiccant result predicts a rise of about 0.3 µV/A at
   most.
6. Note the room humidity, where the beads sat and whether they were fresh.
7. Five runs per frequency and cover state from now on. The covered baseline at 2.5 kHz limits
   the comparison. The 3.5 kHz line has half the error.
8. The red LED through the same cover pairs at 2.5 and 3.5 kHz, with and without the sample. Red
   light is not absorbed by vapour, so its empty-cell signal shows what the cell surfaces alone
   give, and its drop from 2.5 to 3.5 kHz gives the cell's own frequency response.
9. Shade the microphone and its flex from the light with a small piece of foil that leaves the
   sound port free, cell empty. At least 60 % of the empty-cell signal comes from solid parts,
   and this tests the nearest one.
10. Check the old resonances without magnets with the waveform run. The marker with magnets is
    768 nV at 2.0 kHz, section 8 of 10 December.
11. Keep 2.5 kHz as the main line. Run a covered scan from 2 to 4.2 kHz in 100 Hz steps, 12 s per
    point, to pick the second line where the pickup is lowest.
12. Each arrangement needs its own pair of cover-off and cover-on runs, because opening the cell
    changes the pickup.

## 2026-12-17, short circuit, repair and hardware test

Written by Claude. No measurement today. The light stayed off throughout.

### What happened

- While a channel was pulsing, channel c's V+ touched the microphone shield, on its ground or on
  its supply. Which of the two is not known.
- Windows lost the board (ID 8B932DD1D4A8AC74, COM7) at 11:21:18 and again at 11:37:12, both
  times as "missing on the bus". At 11:44 no device answered on that port at all, not even as a
  failed one. The PC's USB controllers and its built-in devices were fine.
- After the repair the board answers on COM10 with a new ID, 215B08EB90A44B9E, first seen at
  13:51:31. The ID belongs to the MCU, so this is a new MCU. It ran 1.0.4-actopulser-test.

### Hardware test, 14:13 to 14:28

Records are in `data/261217/`. `python hwtest.py COM10 out.json` repeats the test.

| Part | Result | How |
|---|---|---|
| USB, MCU, firmware | works | answers `id` and `status` |
| System clock and I2S clocks | pass | 76.8 MHz, BCLK and FSYNC toggle, 64 bit clocks per frame, 100000 µs per block |
| I2C lines, SDA on GP16 and SCL on GP17 | pass | both read high against the pad's own pull-down, each pin pulls its line low without moving the other, and both rise within one read of the pin |
| DAC (MCP4728, 0x60) | answers | found by all three scans, and code 0 written and read back |
| LDAC and PULSE a to d | low | read only |
| ADC on the shield (TLV320ADC6120, 0x4E) | silent | no answer at any address from 0x08 to 0x77, bit-banged at 80 kHz and from the I2C peripheral at 100 and 400 kHz |
| Microphone | not testable | it needs the ADC |
| LED channels, DAC output, sense resistors | not tested | nothing was switched on |

The line record of one transfer to 0x4E shows the address going out and nobody pulling SDA low
for the acknowledge bit. So the bus works up to the ActoPulser's connector and the ADC is not on
it. The ADC is dead, has no supply, or its SDA, SCL, 3.3 V or ground wire is open. Software
cannot tell these apart. Both boards carry their own pull-ups (R42 and R43 on the ActoPulser, R1
and R2 at 2.2 k on the shield), so high lines do not show that the shield is connected.

The self-test entries `adc_register_test`, `adc_clock_detect`, `adc_active_mode` and
`mic_noise_floor` fail because of the missing ADC and say nothing more.

A guess about the damage. The MCU had to be replaced, and a supply shorted to ground does not
kill an MCU. So V+ most likely reached the 3.3 V rail or one of the signal wires. The ADC and the
microphone sit on that rail.

### A firmware bug that made the DAC look dead, fixed in 1.0.5

The first test, on 1.0.4, showed the DAC silent as well. That was my firmware and not the board.

- While the ADC is missing, 1.0.4 runs its bus recovery once a second. The recovery takes the
  pins off the I2C function to pulse them by hand, SDA first. A pin that is off the function
  reads as low to the I2C peripheral. With SCL still high, the peripheral took that for a START.
  No STOP followed, so it held the bus for busy and never started a transfer again.
- The sign was a timeout on every address with both lines idle and not a single edge on them,
  the command still waiting in the peripheral's queue.
- The check. A START and STOP put on the lines by the IO override freed the peripheral, and the
  DAC answered. Three seconds later, after the next recovery, the DAC write failed again.
- The fix. SCL now leaves the function first and returns last, and the peripheral is reset after
  each recovery. With the ADC still missing, the DAC write worked about 9, 13 and 17 s after boot.
- The bug never showed before today because the ADC was always there at boot, so the recovery
  ran once, from pins that were not on the function yet.

1.0.5 also adds `i2ctest` (the line test, three address scans and a record of the lines during
one transfer) and a `dac_i2c_ack` entry in the self-test, which until now did not look at the
DAC at all.

### Next

1. Put the shield back on its own Pico with the stock firmware and run `pa_smoke.py`. That shows
   in a minute whether the ADC and the microphone survived, without the ActoPulser's wires.
2. If the ADC is alive there, check the four wires to the ActoPulser: 3.3 V, ground, SDA to J3
   pin 14 and SCL to J3 pin 13.
3. Before trusting an LED current, look at a sense resistor with the scope at a low setting.
   100 mA must give 200 mV across 2 ohm. The DAC answers, but its output and the channel drivers
   have not been exercised since the short.
4. Once the ADC answers, run `hwtest.py` again, then a covered and an uncovered run at 2.5 kHz
   to compare with 11 December.

Later that afternoon the setup worked again after a fix on the bench. What was wrong was not written
down.

The PC GUI went to 1.2.0 the same day: a Measurement box (name, FFT length, averages, Run with a
progress bar) that saves each measurement in one file, `photoacoustic-data/<YYMMDD>/<NNN>_<name>.txt`,
next to the launcher. Recorded sweeps use the same numbering. `fft_lines.py` reads these files.

Checked on the board (COM10, LED on channel d, 2499.6 Hz, 30 dB gain, 1 s frames): four runs, all
with 0 gaps and 0 lost samples, controls locked during each run, LIGHT OFF ending the last one.

| Run | Frames | Peak at f_mod | Noise per bin | Lock-in |
|---|---|---|---|---|
| light off, 0 mA | 5 | -115.9 dBFS | -118.7 dBFS | -130.9 dBFS |
| light on, 0 mA | 5 | -121.8 dBFS | -119.1 dBFS | -123.3 dBFS |
| 300 mA, 15 % duty | 11 | -111.7 dBFS | -115.2 dBFS | -118.0 dBFS |
| 300 mA, 15 %, stopped by LIGHT OFF | 3 of 40 | -109.9 dBFS | -114.2 dBFS | -116.4 dBFS |

At these settings the 2.5 kHz line is only 3 to 4 dB above the noise. The 4th harmonic (10 kHz)
reads -105 dBFS with 300 mA and -122 dBFS at 0 mA. The peak column is the largest of the three bins
nearest f_mod, so on noise alone it reads a few dB above the noise floor (first row).
