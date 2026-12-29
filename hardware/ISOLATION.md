# Where RF can reach the relay contacts

[Retained destinations and stale filter selection](DESTINATION.md)

[Hardware index](README.md) · [2K schematic walk-through](RF-ROUTING.md) · [No-acknowledgement policy](NO-ACK.md) · [Switching requirements](SWITCHING-QUALIFICATION.md)

**The documented CPU1 contacts provide no confirmed independent RF dump.** Switching off bias does not disconnect the radio. Moving the input transfer relay can send drive down the bypass path. Withdrawing both transfer commands can put that path through the tuner and antenna. No hardware was exercised. This analysis gives no permission to switch under RF.

## Input and output isolation

On the [2011 2K schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), page 31, RD7 selects a transceiver on K2B while K1B routes the other input toward the auxiliary port. The 47 Ω R1 loads the **secondary of the sampling transformer**. It is not a transmitter power termination. RD6 drives K3B downstream of that pickup. Its two destinations are bypass and the PA divider. Filter K15B selects the output leg on pages 27–30. The S4 to RF-4 interboard connection is inferred. See [relay inventory](RELAYS.md) and [ALC feedback](ALC-FEEDTHROUGH.md).

| KIN | KOUT | Forward path with settled contacts and only the selected exciter active |
|---:|---:|---|
| 0 | 0 | Bypass to first meter and potentially the tuner and antenna |
| 0 | 1 | Exciter drives the bypass leg up to the unselected output throw |
| 1 | 0 | Exciter drives the PA input. The filter can see PA output or feedthrough up to the unselected throw |
| 1 | 1 | PA branch to filter and output, with possible feedthrough even when bias is withdrawn |

The two mismatched positions interrupt the ideal end-to-end path. They can still energize one side of a transfer contact, present an uncertain load to the exciter and require a transfer under drive to reach that position. No independent RF-rated termination or contact feedback was established. The page 35 shunt wiring remains ambiguous. Use the union of possible paths until the physical contacts are known.

### Group-specific evidence requirements

| Group | Evidence required before considering a change |
|---|---|
| Input selector and SO2R | Both transmitters and the auxiliary path accounted for, including overlapping PTT and drive outside the main pickup |
| KIN, input K3 | Selected source held off across contact travel. The detector is upstream of K3 |
| KOUT, filter K15 | Both throws and the output common accounted for, including bypass drive and stored energy |
| Low-pass filter pairs | PA output, off-state feedthrough and possible reverse drive isolated throughout the decoder transition |
| ATU shunt | Both meter paths and the unresolved alternate contact position accounted for |
| Inductance, capacitance and placement | Forward and reflected RF, actual shunt state and stored network energy accounted for through settling |
| Antenna selection | Both bypass and amplified paths, other transmitters and RF arriving from the antenna side accounted for |

The [read-only classifier](../simulator/relay_qualification.py) follows possible forward drive, including either throw of a moving transfer relay. It cannot infer contact voltage or current, welded contacts, reverse power or whether a coil moved. No isolation state is a grant.

## What the firmware commanded

[Stock detector trials](bounds-study/stock-pickup.csv) · [Timed loss](bounds-study/pickup-cutoff.csv) · [RF1 controls](bounds-study/pickup-rf1.csv)

Each original pair was keyed at 7.140 MHz, CAT disabled. From the same checkpoint, frequency changed to 7.160 or 14.060 MHz. The first change of L, C, placement, filter or antenna was sampled every 100 µs for 450 ms. Neither the input selector nor the antenna changed in the controls. The 1K Taurus did not change L/C for the adjacent frequency. The original non-Taurus 1K is outside this library.

* There were 36 adjacent and 37 interband route changes. Holding AN4 at zero produced the same first-command time and transfer and bias commands for every matched pair.
* Removing counter pulses immediately, removing both pickup branches immediately, additionally zeroing RF detector channels, or losing both branches 30 ms after the frequency change gave zero route changes in each set of 74 trials. The power supply and current fixture remained active.
* At steady 7.140 MHz, continuous, absent and restored counter inputs gave identical RF1 transitions in each of the 37 builds. The three transitions in 29_07_19_A, 17_04_20_E and 17_04_20_A on the 1.5K occurred even in the continuous controls. All 37 ended with RF1 low. This test does not establish automatic bias withdrawal on counter loss.

### Losing the pickup later

The follow-up used all 73 changing paths. Both detector branches disappeared at the specified interval before the original first command. The other RF detector channels remained driven. There were 511 trials including intact controls. Observation ended at the first change or 100 ms after the original command time.

| Loss before expected command | Commands still observed | Of those, measured frequency already zero |
|---:|---:|---:|
| 50 ms | 32 | 32 |
| 20 ms | 51 | 51 |
| 10 ms | 73 | 63 |
| 5 ms | 73 | 57 |
| 1 ms | 73 | 0 |
| 0.1 ms | 73 | 0 |

Every surviving command appeared at its original sampled time. For example, on 09_11_21_B_V3.pk2, loss 10 ms before the adjacent L change still produced the command at 201.3 ms with zero in the frequency field. Loss 20 ms before it suppressed that change within the observation window. This is consistent with a retained target or an already scheduled sequence. The test does not locate the exact internal decision point or prove RF was present at a contact.

### Transfer state at the first command

| KIN | KOUT | Bias requested off | Cases |
|---:|---:|---:|---:|
| 0 | 0 | Yes | 6 |
| 0 | 1 | No | 18 |
| 1 | 1 | No | 14 |
| 1 | 1 | Yes | 35 |

All 12 changes on the six 2K builds used the last row. The six bypass-command cases came from both targets on 09_11_21_B_V3.pk2, 09_11_21_C_V3.pk2 and 18_10_21_B_V3.pk3. All three are smaller units. The 2K circuit interpretation for them is a hypothesis.

[Group projections](bounds-study/group-paths.csv) reuse the [synchronized timeline](bounds-study/signals.csv). The 336 individual group changes include simultaneous commands and returns. Assuming 3, 6 and 12 ms travel and allowing both transfer positions whenever travel intervals overlap, respectively 75, 75 and 22 changes had no forward path in the ideal graph. At 6 ms, the 75 comprise 30 filter, 18 L, 18 C and 9 placement changes. None of the 36 individual 2K group changes qualified for this category. The other 31 builds lack verified equivalent wiring. These numbers cannot justify shorter hardware interlocks.

## Exciter behaviour

[Transceiver model](../simulator/radio_alc.py) · [Stock timeline projections](bounds-study/radio-paths.csv) · [Supervised WATCH outcomes](bounds-study/dynamic-radio.csv)

The optional model includes ALC acquisition delay, first-order power rise and fall, turn-on overshoot, independent inhibit delay, optional acknowledgement, residual drive and ignored inhibition. Values are illustrative. The 8 W WATCH request peaked at 8.69 W. The ALC input uses the existing P0 divider model. Acknowledgement and measured power are separate observations.

Across 318 stock command timestamps, 266 sampled inhibit mask 1 and 52 sampled mask 3. Under the input 1 wiring assumption, the model still supplied 8 W at all 266 mask-1 samples. At mask 3 it supplied 0 W with the responsive fixtures, 0.02 W with residual drive and 8 W when inhibit was ignored. These are predicted transmitter outputs. They are not measurements at the relay contacts. This replay does not feed the synthetic power back into the stock application.

In 185 separate supervised WATCH trials, prompt acknowledged inhibition completed the requested changes on all 37 profiles and reached HOLD. A 75 ms response with 2 ms fall time, an effective pin-only mute without a reply, 20 mW residual drive despite a reply and an ignored inhibit each produced 37 faults with no route commands. No modeled overlap was reported. This exercises the supervised harness, separate from AUTO and original firmware.

## Interrupt timing sensitivity

[222 replays](bounds-study/irq-merge.csv) · [Optional IC1 accounting](../simulator/interrupt_budget.py)

The new model uses the 29-instruction path and instruction 18 flag clear from [the stock trace](IC1-LOAD.md). It spreads both-polarity edges across each slice and reserves other interrupt work first. Edges merge before clear and can pend one subsequent service after clear. A handler still in flight carries into the next slice. The fixture charges six entry cycles, two per redirect, two for the peripheral access and zero or three wait cycles per cold 16-byte line. A 128-cycle gap or substantial higher-priority reservation is treated as cold. These assumptions do not implement a physical flash cache or instruction-accurate preemption. Extra services consume budget without executing extra guest handlers.

| Carrier | Mean charged CPU share with 3 waits | Complete 371-byte responses in 90 ms | No first byte |
|---|---:|---:|---:|
| 1.85 MHz | 27.0% | 37/37 | 0 |
| 7.14 MHz | 86.8% | 26/37 | 0 |
| 50.5 MHz | 89.4% | 22/37 | 2 |

Both wait-state settings gave the same completion counts. At 50.5 MHz 09_03_21_A.pk2 and 09_04_21_B.pk3 did not start within the window. Compared with the [earlier saturated reservation](NO-ACK.md), allowing interrupts to merge improved the 7.14 MHz completion count from 22 to 26. These are model sensitivities, not a confirmed stock communication defect.

## Repeat offline

From c-lab with the [existing environment](RF-QUALIFICATION.md#reproduction), built WATCH guests, the existing signal timeline and a private library for stock runs:

```text
python stock_pickup.py <firmware-directory>
python pickup_cutoff.py <firmware-directory>
python pickup_rf1.py <firmware-directory>
python group_paths.py
python guard_trials.py ../hardware/bounds-study/dynamic-radio.csv dynamic
python irq_clock.py <firmware-directory> --merge
python -m unittest test_isolation test_exciter test_route_qualification
```
