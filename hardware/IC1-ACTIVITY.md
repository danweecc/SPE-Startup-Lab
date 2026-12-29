# IC1 activity and Timer4 frequency qualification

[Replacement first-edge capture and 37-build validation](FIRST-EDGE.md)

[IC1 interrupt load, burst timing and the RF diagnostics panel](IC1-LOAD.md)

[Hardware reference](README.md) · [Input circuit](INPUT-SENSING.md) · [Clock and divider interpretation](../docs/RF-COUNTER.md)

**IC1 indicates recent transitions. Timer4 supplies the count used for frequency.** On the stock applications tested here, counting alone did not yield a correct frequency when IC1 events were withheld. Both inputs share the divided FREQ wire in the 2011 2K drawing. The IC1 path cannot detect a common upstream loss.

## What CPU1 executes

[Per-package register and RAM map](bounds-study/ic1.csv) · [Interrupt vectors](port-study/vectors.csv) · [Replay](../c-lab/ic1_capture.py)

All 37 stock CPU1 applications configured IC1CON as 0x80E1 and T4CON as 0x800A. The [Microchip input capture manual](https://ww1.microchip.com/downloads/en/DeviceDoc/61122B.pdf#page=20) describes mode 001 as detection on both edges. The activity path uses vector 5. Its short handler clears the interrupt flag and stores a halfword countdown. It does not read the capture FIFO to calculate frequency. The reload store is at application offset 0x1EB8 on 36 builds and 0x1D34 on 17_05_11_A.pk1.

The core timer also reloads the countdown and rearms a validity byte at the measurement boundary. Its half-millisecond processing decrements the countdown and clears validity on expiry. Consequently the validity byte alone can reassert during silence. It is a qualification step for a measurement window, not a continuous RF-present output. The stored counter result is distinct from a retained operating frequency or band.

Example for 08_06_26_A_V3.pk2 (CPU1 offsets from 0x9D000000)

| Location | Observed action |
|---|---|
| 0x1EB0 / 0x1EB8 | Clear IC1 interrupt and refresh countdown to 2 |
| 0x2A80–0x2A88 | Test the qualification byte and zero the measurement on the invalid path |
| 0x2A90–0x2A98 | Read Timer4, double and store the kHz result |
| 0x2AC0–0x2AC8 | Clear Timer4, reload countdown and set validity |
| 0x2ACC–0x2AE8 | Decrement the countdown and clear expired validity |

## Acquisition and loss

[7,920 phase trials](bounds-study/bursts.csv). Both original applications ran with CAT disabled, PTT held and downstream detector stimuli fixed. The virtual 7.140 MHz carrier was gated independently of ADCs. At each duration, the replay shifted the onset in 100 µs steps over one nominal gate period (45 or 90 offsets per build). The 24 ms carriers yielded 1,980 observations. Values below are observed ranges in milliseconds.

| Event | 30 builds, 4 ms gate, reload 2 | 7 builds, 8 ms gate, reload 5 |
|---|---:|---:|
| First IC1 service after onset | 0.1–0.6 | 0.1–1.1 |
| First visible nonzero Timer4 count | 0.1–0.7 | 0.1–1.1 |
| First nonzero kHz result | 4.6–9.0 | 7.1–16.0 |
| First exact 7,140 kHz result | 4.6–9.0 | 8.5–17.4 |
| First countdown expiry after loss | 0.5–1.5 | 1.5–4.5 |
| First zero kHz result after loss | 1.1–5.5 | 2.6–11.5 |

The first interrupt and first nonzero count appeared in the same slice on 1,950 trials. The remaining 30 showed IC1 earlier. A software read after a timer clear can miss an earlier count. In 98 long-gate trials a nonzero result preceded the exact one. The first nonzero sample is insufficient for assigning a frequency. The seven long-gate packages are listed by countdown value 5 in the map above.

**Resolution limits.** Each time column in bursts.csv is in 100 µs steps. A blank indicates no event during the stated interval. The first_* columns cover the on interval. The *_any columns include the following 27.1 ms. The divider model coalesces events and approximates interrupt ordering and uses the effective ÷8 setting. An observation in the first slice does not establish 100 µs hardware latency. Shorter pulses, FIFO behavior and actual interrupt load need hardware evidence. No relay completion or LCD delay was measured here.

### Short bursts and interrupted drive

| Carrier length | At least one IC1 service | Nonzero kHz result |
|---|---:|---:|
| 0.2 ms | 1,797 / 1,980 | 0 |
| 1 ms | 1,973 / 1,980 | 0 |
| 3 ms | 1,980 / 1,980 | 0 |
| 24 ms | 1,980 / 1,980 | 1,980 |

The external divider is periodically held in reset. IC1 cannot guarantee detection during that interval. These counts describe a uniform phase sweep, not probabilities for speech.

The [interrupted carrier trials](bounds-study/gaps.csv) used eight bursts of 40, 13, 8, 2, 22, 55, 25 and 35 ms with respective pauses of 1, 2, 5, 9, 15, 40, 100 and 300 ms. This is an envelope stress pattern, not a recorded SSB waveform. During the 1 and 2 ms pauses, the short-gate group saw the validity byte clear on every build. The long-gate group retained it in both pauses. All builds saw it clear in the 5 ms pause.

A matched simulator control withheld the IC1 interrupt stimulus without changing the application image, RD0 or Timer4. Both runs recorded 65,191 on-period samples with a nonzero running counter. Every normal build obtained 7,140 kHz in the first 40 ms burst. No control run produced the correct result in any segment. The simulator suppresses interrupt injection, not individual physical pins.

### AN4 and counter disagreement

The [gap replay](../c-lab/ic1_gaps.py) supplied a synthetic 1 W peak through the optional D11 model and the 220 ms peak hold. After 40, 100 and 300 ms gaps AN4 still read 38, 29 and 12 counts respectively, even though the pulse train had stopped. The observer must allow for envelope decay. An isolated high AN4 reading cannot diagnose a counter failure.

## Sensitivity scenarios

[Calculation](../c-lab/pickup_sensitivity.py) · [36 scenarios](bounds-study/pickup.csv)

The 2K drawing shows an [NE592](https://www.onsemi.com/download/data-sheet/pdf/ne592-d.pdf), coupling capacitors, bias network and HC4040. The installed gain, pickup transfer, parasitic capacitance and switching thresholds are unknown. A small-signal sensitivity exercise uses the loaded pickup voltage inferred from the 50 W D11 fit, R44/C22 feeding R48 with hypothetical capacitance, a one-pole amplifier, then C23 and the bias divider. The AC peak must reach an assumed margin. The numbers below illustrate sensitivity to those assumptions. They are not device ratings, measured detection limits, a calibrated error range or switching thresholds.

| Case | Gain / pole / capacitance / margin | 7.14 MHz crossing | 50.5 MHz crossing |
|---|---|---:|---:|
| A | 5 / 40 MHz / 20 pF / 0.6 V | 154 mW | 2,376 mW |
| B | 10 / 60 MHz / 10 pF / 0.4 V | 15.5 mW | 62.5 mW |
| C | 20 / 90 MHz / 5 pF / 0.2 V | 0.94 mW | 1.67 mW |

Case C can produce a modeled edge before the modeled AN4 reaches one count. Case A can produce the opposite discrepancy. The model excludes clipping, clamp conduction, harmonic distortion, clock pulse width and noise. It does not change the simulator's default pulse injection.

## Replacement CPU1 diagnostic history

[Guest code](../c-lab/telemetry.c) · [Host decoder](../c-lab/sensor_report.py) · [370 reports](bounds-study/health.csv)

AUTO CPU1 samples completed Timer4 gates and AN4 in foreground. This does not enable a replacement high-rate IC1 interrupt. There is no path from these diagnostics to RF permission, routing or calibration. States are 0 ambiguous, 1 counts only, 2 envelope only and 3 both. A discrepancy must last three observed gates. Only one event of each kind counts per episode. Two empty gates separate episodes. A falling envelope after both inputs were seen is excluded from the envelope-only count. Three qualifying episodes of the same kind set a sticky advisory bit. These are diagnostic heuristics, not proven failures.

Counts saturate at 65,535 in CPU1 RAM. A CPU reset clears the guest counters. For cross-session history, pass a filename to the host query. It appends CRC-validated reports without writing the amplifier EEPROM. An unpolled session cannot be recovered after reset. The decoder expects an idle simulated UART with subscriptions off.

```python
from autonomous import Pair
from sensor_report import query

pair = Pair(7, graphics=True, journal=True)
pair.frequency_khz = 0
pair.advance(480)
print(query(pair, 'sensor-history.jsonl'))
```

The replacement-only query is 55 55 55 01 AD AD. Do not send it to stock equipment. The 36-byte little-endian reply uses SP version 1, type 0x21, length 16, session, completed-gate sequence and CPU time. The payload has four unsigned 16-bit totals (episodes, counter-only, envelope-only, paired), four bytes (current state, streak, flags, fresh) and the last gate time as a 32-bit millisecond value. The final CRC covers header and payload. Bit 0 flags recurring counts only and bit 1 recurring envelope only. Bit 2 records an IC1 versus Timer4 disagreement. Ignore stale readings. Fresh does not certify detector health.

All 37 profiles flagged the corresponding mismatch on its third episode. Three short bursts and a separate paired input followed by a falling peak produced no flags. Each scenario started from a fresh pair. A preliminary repeated paired-input sequence tripped the existing 100 ms route guard. That guard was left unchanged. This study does not qualify continued paired operation under that stimulus.

## Reproduce offline

Use the [existing lab setup](RF-QUALIFICATION.md#reproduction). Rebuild both AUTO variants. Only the first two commands require stock packages. Tests regenerate CSVs in hardware/bounds-study.

```text
python ic1_capture.py FIRMWARE_DIRECTORY
python ic1_gaps.py FIRMWARE_DIRECTORY
python pickup_sensitivity.py
python sensor_trials.py
python -m unittest test_ic1
```

The standalone stress and collision checks use [the updated timing traces](bounds-study/health-timing.csv) and [coincident interrupt results](bounds-study/health-collisions.csv).
