# Pickup tests, 2026-12-09

Setup: detector shield (TLV320ADC6120 + IM73A135) on the ActoPulser MCU, test firmware
1.0.1 / 1.0.2-actopulser-test, V+ = 9 V. LED on channel c, a second LED on channel d, nothing
known on a and b. No LED pointed at the leaf.

How to read the numbers:

- Amplitudes are the lock-in result referred to the ADC input, in nV peak:
  amp x 2 x sqrt(2) / 10^(gain/20). The microphone gives 12.59 mV/Pa, so 250 nV is what 20 uPa of
  sound would give.
- Phase is the lag behind the LED rising edge, as the firmware reports it.
- One point is 25 to 30 s of light-on time and carries about +-13 nV (one standard error, from the
  light-off blocks). The room got louder during the evening, so some points are worse.
- Unless noted: channel c, 5003 Hz, 15 % duty, gain 30 dB.

## What the tests say

| Question | Answer | Evidence |
|---|---|---|
| Is it light or sound from the leaf? | No | Same with the light path blocked (run 3). No LED faces the leaf now and it is still there. |
| Is it sound at all? | No | It follows the pulse edge after 5.8 +- 1 us (2 mm of air) and is a flat, inverted copy of the pulse from 0.5 to 19 kHz (run 6). |
| Does it depend on the ADC gain? | The reading in dBFS follows the gain exactly; referred to the input it is constant | 482 to 520 nV at 0, 10, 20, 30 and 42 dB (run 4). So it enters ahead of the PGA. |
| Does it enter at the ADC input pins, the ADC supply or inside the ADC? | No | Open second input at the same gain: 1.3 nV. Input impedance 2.5 / 10 / 20 kohm: no change (run 5). |
| Does it come through the microphone? | Yes | Microphone supply off: 7.9 nV instead of 250 nV. Back on: 222 to 251 nV (run 5). |
| Is it the PULSE line or the MCU switching? | No | Pulse pin toggling with the current set to 0 mA: 10.7 nV, which is noise (run 8). |
| Is it one channel or one LED? | No | All four channels give 160 to 250 nV, including a and b (run 7). |
| Does it follow the LED current? | No | Channel c gives the same at 300 mA and at 1 A. Channel a, with no LED, gives three quarters of that from 80 mA up (runs 8, 9, 12, 13). |
| Does the second LED (channel d) behave differently? | No, it behaves like c | Flat near 100 nV from 20 to 58 mA, then rising to 224 nV at 300 mA (run 15). Its LED conducts. |
| Is it the 1.0.2 firmware? | No | 1.0.2, 1.0.1, 1.0.2 flashed in turn: 238, 230, 233 nV (run 14). |

What fits all of this: the microphone picks up the voltage step of the switched LED node and its
wiring (electric field). It is not sound and it does not follow the set LED current. A channel
without an LED is the clean case. Its node sits at V+ through the 150 ohm bleed resistor and drops by 150 ohm x I when the
MOSFET turns on, until it reaches ground at 58 mA. The pickup on channel a does exactly that:
proportional up to 58 mA, flat above (run 9).

## Open points

1. **On the LED channels the pickup rises with the set current, and on c it stops at about
   400 mA.** With a working LED the node only moves by the LED's forward voltage, whatever the
   current. Channels c and d do show that as a plateau (c 66 to 80 nV, d about 100 nV, from 20 to
   58 mA). Above it both rise by about 0.5 nV per mA. The slope is the same for two different
   LEDs, so it belongs to something they share: the 9 V sagging under the pulse, or a part of the
   pickup that follows the current. On c the rise ends near 400 mA, and from there to 1 A nothing
   changes (241, 245, 248 nV). Whether the pickup follows voltage or current, above 400 mA it no
   longer follows the set current. So the LED on c most likely never gets more than roughly
   400 mA. Possible limits: the 9 V supply (sag or current limit), resistance in the LED path, or
   the driver stage running out of gate drive. Channel a saturates at 60 to 70 mA, which puts V+
   near 9 V at small currents, so the supply is not simply low.
   Check with a DC voltmeter across R28, the 2 ohm sense resistor of channel c, at 1 A set and
   15 % duty: 0.30 V if the LED gets 1 A, 0.12 V if it stops at 400 mA. And across J6 pin 1 (+V)
   and pin 2 (LEDc): 15 % of the LED's forward voltage if all is well (about 0.2 V), more than
   1 V if the node swings far. Check +V against GND as well, light on and off.
2. **The level halved at 23:11.** From 15:49 to 23:10 the 5 kHz pickup was about 500 nV at 88 to
   103 deg. Since 23:12 it is 230 to 255 nV at 118 to 126 deg. The step coincides with the flash
   of 1.0.2, but flashing 1.0.1 back did not bring the old level back (run 14). So either
   something on the bench moved (the LED cable position would change an electric-field pickup),
   or a state that survives a firmware flash but not a power cycle. Worth noting what it reads
   after the next power-up.
3. Points between 250 and 320 mA in run 12 (174 to 198 nV) sit below the 300 mA points of
   runs 7 and 13 (237 to 244 nV). Run 12 was taken in a loud stretch; treat the shape between
   150 and 400 mA as approximate.
4. The 1 kHz half of the gain sweep is too noisy to use (SNR 2 to 6).

## Runs

### Run 3, light path blocked (firmware 1.0.1, 15:49)

Lock-in amplitude at 5 kHz, 1 A, 15 %: 5.71e-6 of full scale blocked (SNR 22) against 5.06e-6
open (run 2, SNR 5). At 1 kHz: 6.91e-6 blocked, 7.41e-6 open.

### Run 4, ADC gain (firmware 1.0.1, 23:00)

| Gain dB | Reading dBFS | At the input nV | Phase deg | SNR |
|---:|---:|---:|---:|---:|
| 0 | -135.4 | 482 | 88 | 27 |
| 10 | -125.1 | 494 | 86 | 35 |
| 20 | -114.9 | 509 | 88 | 35 |
| 30 | -105.1 | 497, 499 | 88, 86 | 39, 42 |
| 42 | -92.7 | 520 | 90 | 40 |

### Run 5, where it enters (firmware 1.0.2, 23:17)

| Step | At the input nV | SNR |
|---|---:|---:|
| Microphone on, input 1, 2.5 kohm | 250 | 18 |
| Microphone supply off | 7.9 | 4.3 |
| Microphone on again | 222 | 15 |
| Input 2 (open pins), microphone on | 1.3 | 0.4 |
| Input 1 again | 251 | 17 |
| Input impedance 10 kohm | 256 | 13 |
| Input impedance 20 kohm | 251 | 9 |
| Input impedance 2.5 kohm | 246 | 16 |

### Runs 6, 10, 11, pulse waveform (505.263 Hz, 15 %, 2 minutes each)

Harmonics of the pulse rate up to 19 kHz against the harmonics of an ideal rectangular pulse.

| Run | Channel, set current | Step when the pulse switches on | Angle |
|---|---|---:|---:|
| 6 | c, 1000 mA | 672 +- 34 nV | 180 deg (inverted) |
| 10 | c, 300 mA | 621 +- 35 nV | 180 deg |
| 11 | a, 300 mA (no LED) | 431 +- 34 nV | 180 deg |

Run 6: delay 5.8 +- 1 us, magnitude nearly flat (rising as f^0.25). Figures:
`run6_fold_c_505Hz.png`, `fold_compare_c1000_c300_a300.png`.

### Run 7, channels

| Channel | Set current mA | At the input nV | Phase deg | SNR |
|---|---:|---:|---:|---:|
| c | 1000 | 250 | 122 | 17 |
| c | 300 | 244 | 124 | 17 |
| d | 300 | 244 | 102 | 13 |
| a | 300 | 190 | 116 | 13 |
| b | 300 | 163 | 112 | 11 |

### Runs 8, 12, 13, current on channel c (LED)

| Set current mA | At the input nV | Run |
|---:|---:|---|
| 0 | 11 (noise) | 8 |
| 20 | 66 | 8 |
| 40 | 73 | 8 |
| 58 | 79, 81 | 8, 13 |
| 80 | 80 | 8 |
| 100 | 64 | 12 |
| 130 | 118 | 12 |
| 150 | 101 | 8 |
| 160 | 156 | 12 |
| 190 | 144 | 12 |
| 220 | 155 | 12 |
| 250 | 174 | 12 |
| 280 | 180 | 12 |
| 300 | 237, 243 | 13 |
| 320 | 198 | 12 |
| 400 | 241 | 12 |
| 600 | 245 | 12 |
| 1000 | 248, 240 | 8, 13 |

### Run 9, current on channel a (no LED)

| Set current mA | Node swing through 150 ohm | At the input nV |
|---:|---:|---:|
| 20 | 3 V | 54 |
| 40 | 6 V | 99 |
| 58 | 8.7 V | 148 |
| 80 | full | 179 |
| 150 | full | 178 |
| 300 | full | 174 |

### Run 15, current on channel d (second LED)

| Set current mA | At the input nV | Phase deg | SNR |
|---:|---:|---:|---:|
| 20 | 99 | 135 | 8 |
| 40 | 103 | 117 | 8 |
| 58 | 100 | 122 | 9 |
| 80 | 128 | 116 | 10 |
| 150 | 160 | 106 | 10 |
| 300 | 224 | 104 | 17 |

Channel d was not driven above 300 mA: its LED type is not known.

### Run 14, firmware A/B (1 A, 15 %, 23:55 to 00:05)

| Firmware flashed | At the input nV | Phase deg |
|---|---:|---:|
| 1.0.2 | 238 | 122 |
| 1.0.1 | 230 | 125 |
| 1.0.2 | 233 | 118 |

## GUI check

`gui-check/` holds screenshots of the stock GUI and of the ActoPulser GUI on this board, both at
5 kHz, gain 30 dB, light on. With the ActoPulser GUI at 1 A and 15 % the lock-in tab shows the same
pickup as the scripts (-111.0 dBFS, 120 deg). Self-test: 23 device tests, none failed.

## Run 16, DAC voltage on the VDD reference (firmware 1.0.3, 2026-12-10)

The same drive set two ways, 5 kHz, 15 % duty, gain 30 dB. `set current` uses the internal 2.048 V
reference, `set dac_mv` the 3.3 V supply.

| Channel | Command | At the input nV |
|---|---|---:|
| c | `set current 300` | 185 |
| c | `set dac_mv 600` | 183 |
| c | `set dac_mv 0` | 2 |
| a | `set current 40` | 70, 74 |
| a | `set dac_mv 80` | 73 |

Channel c at 300 mA reads 185 nV this morning against 237 to 244 nV last night: the level moved
again between sessions (open point 2).
