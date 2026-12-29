# RF switching evidence and qualification requirements

[RF isolation, detector loss and relay groups](ISOLATION.md)

[RF pickup mode, expired requests and the limits of silence detection](NO-ACK.md)

[Shared input pickup and 37-build counter study](INPUT-SENSING.md)

[Hardware index](README.md) · [Earlier deadline and radio matrix](RF-QUALIFICATION.md) · [Raw signal timeline](bounds-study/signals.csv) · [Per-build alignment](bounds-study/alignment.csv)

**Status — simulator research only.** No physical switching clearance. The software observer has a reproducible false-quiet case. It has no authority over the transmitter or relay commands. No switching permission changed in this study.

## What the original applications commanded

Each processor pair started keyed on 7.140 MHz, input 1, CAT off. A shared checkpoint provided two 700 ms trials, with frequency changed at zero. The [capture](../c-lab/route_signals.py) sampled every 100 µs and stored transitions plus endpoints. Each of the 725 rows contains all signals at that instant. Times are in microseconds. Multiple names in an event mean the changes occurred within the same sample interval. Shorter pulses may be missed.

The 36 first L changes at 7.160 MHz and 37 first filter changes at 14.060 MHz matched the [sustained detector replay](bounds-study/stock-route.csv). The 1K Taurus fixture had no adjacent L change. The earlier non-Taurus 1K is outside the collection. RF1 low requests bias. KIN and KOUT are commands. RF0 has model-dependent meaning. RA7 is an observed pin without a confirmed destination on the smaller boards.

| KIN | KOUT | RF1 | RF0 | RA7 | First L | First filter |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 | 3 | 3 |
| 0 | 1 | 0 | 0 | 0 | 9 | 9 |
| 1 | 1 | 0 | 1 | 0 | 5 | 5 |
| 1 | 1 | 0 | 1 | 1 | 2 | 2 |
| 1 | 1 | 1 | 0 | 0 | 6 | 6 |
| 1 | 1 | 1 | 1 | 0 | 11 | 12 |

For example, 09_11_21_B_V3.pk2 withdrew KIN at 187 ms, requested bias off at 191 ms and withdrew KOUT at 196 ms. On the 20 m branch the first filter command was at 200.6 ms, L at 201.3 ms, side at 201.6 ms, C at 201.7 ms and P0 at 202 ms. KOUT returned at 263 ms, KIN at 265 ms and the bias request at 268 ms. This sequence is specific to that replay.

Across both branches RG1:RG0 remained 2 and CPU2 RB15:RB14 remained 1 on 33 builds and 3 on four. P0 never changed within the sub-band trial. All 37 interband trials changed P0 once. It preceded the first filter command in 13 and followed it in 24, with signed offsets from −28.4 to +66 ms. The pattern is inconsistent with a universal pre-switch P0 mute.

## Can the analog circuit suppress RF independently?

The [2K drawing analysis](ALC-FEEDTHROUGH.md) places the exciter pickup upstream of the transfer relay. The fast envelope and the P0 reference feed the U22 error amplifier. The selected radio must respond to its negative ALC output. This can reduce excess input without software intervention. The separate peak detector holds its indication longer. The drawing does not show a general relay-motion mute input to the regulator.

[Bias withdrawal](BIAS-RECOVERY.md) can suppress active gain without removing input drive. The [RF path](RF-ROUTING.md) may also carry bypass or passive coupled power. Neither the drawing nor a CPU port trace measures actual isolation or contact current. Smaller-board equivalence remains unverified.

The [sensitivity replay](../c-lab/route_alignment.py) applied each P0 and channel history to the existing 2K-inspired loop with 10 µs steps, 500 µs response delay, 1 ms radio response constant and 50 ms preconditioning. From the first observed change through 10 ms past the last change, modeled drive remained 8 W in all 73 applicable 8 W cases. With 40 W requested, the individual minima ranged from 12.04 to 39.51 W. This is exciter drive, not power at contacts. No model inputs were fed back into the original firmware.

## Low-level detection and independent failures

[Detector sweep](bounds-study/floor.csv) · [333 observer trials](bounds-study/blind.csv) · [Analog model](../simulator/analog_rf.py) · [Trial code](../c-lab/detector_limits.py)

The optional analog fixture uses a 10-bit 3.3 V ADC (about 3.23 mV per count). Each point starts with a fresh detector. After 10 ms settling, 200 samples at 0.5 ms intervals were tested. The table gives the first **tested** level consistently above zero, not an exact threshold. PA and input levels were independently set to the same numerical power for comparison. The input model uses a square-root relation that is especially uncertain near zero.

| Synthetic condition | PA forward AN0 | Input AN4 |
|---|---:|---:|
| Nominal | 50 mW | 60 µW |
| Half gain | 100 mW | 250 µW |
| −1 count offset | 100 mW | 1 mW |
| Uniform ±1 count noise | 100 mW | 1 mW |

With +1 count offset, every zero-power sample was positive. With seeded noise at zero power, 57 of 200 AN0 and 56 of 200 AN4 samples were positive. The two planes cannot share a universal detector floor. No simulated value here is a hardware switching threshold.

For an offline plant with the analog detector selected, configure individual ADC inputs as follows. Each call replaces that channel's settings. A disconnected input models loss of signal with optional offset and noise, not an electrically characterized floating pin. Gain and offset apply before rounding. A stuck code overrides the analog input.

```python
from analog_rf import AnalogRF
detector = AnalogRF()
detector.channel(4, stuck=0)
detector.channel(0, disconnected=True)
detector.channel(2, gain=0.5, offset=-1, noise=1, seed=22)
# Assign to the simulated plant only.
rig.plant.detector = detector
```

Each profile received nine separate 30 ms observer windows with virtual PTT released. The trial independently injected 10 mW input, 100 mW downstream or zero downstream, and counter activity. These intentionally inconsistent combinations test observability, not a power transfer curve.

* With downstream signals present, loss of AN4 alone, disconnected PA channels alone or very low antenna-channel gain alone produced no quiet evidence.
* With only input RF present and no counter pulses, AN4 stuck at zero produced false quiet in **37/37** profiles. With all three sensing paths blind, the same occurred on **37/37**. Fresh conversions do not establish detector integrity.
* Counter activity at 14.050 MHz prevented quiet in the combined failure. Explicitly declaring the ADC unavailable also prevented quiet. Contacts stayed open and inhibition remained asserted throughout. The observer receives synthetic fixture inputs. This does not demonstrate an actual CPU1 release under fault.

## Proposed switching qualification specification

These are review and test requirements. They describe intended behavior and outstanding gaps, not a claim of deployment readiness.

| ID | Requirement | Acceptance evidence and current status |
|---|---|---|
| Q1 | A request must keep the PA inhibited while evidence is missing, contradictory or stale. Peer acknowledgement must apply to the current request. | [Peer logic](../c-lab/safety_link.h) and [timeout traces](bounds-study/deadline.csv). Recheck after any reset or link interruption. |
| Q2 | For a cooperative radio require independent current mute confirmation and local quiet. CAT frequency, power readback and ALC voltage alone cannot count as a mute reply. | [Supervised matrix](bounds-study/exciter-matrix.csv). Synthetic cooperation only. No verified physical mute protocol. |
| Q3 | For ordinary CAT, ALC-only and unconnected radios, a keyed route request without confirmation must remain inhibited. Do not substitute the stock timing or infer permission from elapsed time. | Missing, disconnected and ALC-only controls faulted. Non-cooperative keyed tracking remains unresolved. |
| Q4 | Require continuous valid evidence for the modeled 5 ms verification period. Loss must restart verification without extending the original 100 ms deadline. Timeout must fault without issuing the requested command. | [Deadline comparison](RF-QUALIFICATION.md). All 37 met 100 CPU ms with the foreground running. No guarantee for a hung processor. |
| Q5 | Invalid counter windows, failed scans, untrusted calibration and an unavailable sensing plane must not qualify as proof of silence. Report unknown when the evidence cannot discriminate silence from sensor failure. | **Open.** Stalled scans and reported failures are detected. An unreported stuck-low detector remains indistinguishable in the input-only test. |
| Q6 | After a command, maintain inhibition through movement and settling. On renewed RF or lost acknowledgement, latch a fault and issue no more commands. | [Return trials](bounds-study/return-rf.csv). No later commands, but 74 modeled overlaps. **Open** for independent holdoff and real contact timing. |
| Q7 | Release requires confirmed route completion, valid feedback and no faults. A simulation pass must never grant hardware clearance. | Cooperative harness release tested. Physical contact feedback, analog suppression and model-specific isolation remain unverified. |

A complete acceptance review needs evidence for every applicable row. In particular, the expected false-quiet regression cases document a limitation. Passing those tests does not satisfy Q5.

## Reproduce offline

Use the build and environment in [RF qualification](RF-QUALIFICATION.md). From c-lab, the first command needs the private firmware library. The other studies use the saved timeline or replacement programs. The analysis scripts refresh the corresponding study CSVs.

```text
python route_signals.py FIRMWARE_DIRECTORY ../hardware/bounds-study/signals.csv
python route_alignment.py
python detector_limits.py
python -m unittest test_switching_evidence test_route_qualification test_bounds_study test_alc_micro
python -m unittest discover -s ../tests -p test_analog_rf.py
```
