# Which contacts can see RF?

[RF isolation, detector loss and relay groups](ISOLATION.md)

[PTT overlap and SO2R](PTT-OVERLAP.md) · [Input selection and inhibit timing](PTT-SELECTOR.md) · [Filter writes, RA7 and cooling](BOARD-EVENTS.md)

[Analog ALC, passive RF feedthrough, fine timing and TR0003 pulsed tuning](ALC-FEEDTHROUGH.md)

[Bias recovery, ATU shunt wiring, RF returning during travel and pulsed tuning](BIAS-RECOVERY.md)

[Relay inventory](RELAYS.md) · [Interlocks and CAT](TX-INHIBIT.md) · [Analog bias](BIAS-READINESS.md) · [Stock pin samples](rf-study/rf-live.csv) · [2K contact timeline](rf-study/parts.csv) · [37-build replay](rf-study/contacts.csv)

**Removing PA bias can leave the exciter driving the bypass and tuner.** Even on the amplified path, RF can return after a relay command but before contact travel ends. The most revealing example here is capacitor placement on the June 2026 2K-FA.

These are offline observations of the original application pairs and conditional predictions from Startup Lab. No contact currents, actual relay delays, hardware protection margins or operating limits were measured. Do not use the modeled intervals for hardware sequencing. The [2011 2K-FA drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) are the reference for board designators. Each board starts its own K numbering. The 31 smaller builds have different filter control and no verified equivalent wiring.

## A worked transition

On 08_06_26_A.pk1 the counter stimulus changed from 14.060 to 7.140 MHz with PTT1 held. Times are measured from that change. KIN and K_OUT stayed asserted, CPU2's inhibit mask stayed at 1 and CPU1's ALC selection stayed at 2.

| Simulated ms | Sampled command | 2K reference path |
|---:|---|---|
| 92 | RF1 high | Bias request withdrawn. Input still connected to the divider |
| 175.5 | P0 moves from 76 to 78 | ALC reference changes |
| 201.5 | Filter code 2 → 4 | K5/K6 out, K9/K10 in |
| 234.5 | L2 set | ATU K3 |
| 245.5 | C1, C2 and C4 set | ATU K9, K10 and K12 |
| 256.5 | C_IN drops and C_OUT rises | ATU K24 and K25 change placement |
| 257 | RF1 low | Bias requested again |

The last two commands are **0.5 ms apart**. In the inserted-path replay K24 and K25 were quiet at command time. The incident power model crossed the 0.1 W reporting threshold at 257 ms, before the assumed final settling times of 260.5 and 262.5 ms. The model allows immediate gain on a renewed bias request. Actual bias ramp, suppression, shunt state and contact travel could change the result. This is a reason to model the whole transition, not evidence that an amplifier arced.

## Follow the RF through the 2K-FA

1. **Input board, p. 31.** RD7 controls /IN1_2. K2B common 4 feeds TR1. Throw 3 goes to IN1 and 5 to IN2. K1B common 4 feeds S3 SO2R with the opposite choice, 3 to IN2 and 5 to IN1. With input 1 selected, the other radio can reach the auxiliary port outside the main RF path. TR1's secondary is terminated by R1 (47 Ω) and feeds FREQ_PW_IN. The winding in the main path goes to K3B common 4.
2. **Input transfer.** RD6 drives KIN. K3B throw 3 goes to S4 BYPASS, inferred to meet J5 RF-4 on the filter board. Throw 5 feeds C3 and TR2 on the divider side. The six IN A outputs feed the PA modules. Pages 3 and 7 show the six MRF151G stages and the S20 combiner. Its inputs J1/J4/J2/J5/J3/J6 converge at J7 and feed filter J3 RF-1.
3. **Output transfer, pp. 27–30.** Amplified RF goes through the selected low-pass pair, odd relay on the input and even on the output, to RF-2. The [frequency table](RELAYS.md#filter-board) lists each pair. Expander 0x21 bits 10–12 form a binary code. Codes 0–6 select K1/K2 through K13/K14. Code 7 selects none of those pairs. K_OUT (bit 7 via ISO8 and Q1) selects K15B between RF-4 and RF-2. Its common feeds the first directional meter S22 (PD1/PR1, p. 33). This meter is downstream of both paths, so a standby reading is physically plausible. Display thresholds are a separate question.
4. **Shunt and second meter, pp. 3, 10, 33, 35.** Filter output J7 with J8 return reaches shunt S1. With both 4–5 paths closed, K1B carries S1 to S2, then the ATU feeds the second meter S23 (PD2/PR2). It returns to S3 and K2B carries S3 to S4 and the antenna bus. The second meter need not see the same reflected power as the first.
5. **Antenna board, pp. 10–11.** K18 through K23 connect individual antenna sockets to SEL_ANT or ground. In the drawing K18 has the opposite throw assignment from the other five. The settled six-bit masks 0, 3, 5, 9, 17 and 33 represent ANT1 through ANT6. A transient mask need not be a valid single selection. An antenna relay can carry bypass RF too.

### The unresolved shunt connection

On p. 35 both 4–3 paths would link S2 to S4 while isolating S1. That does not give a direct S1 to S4 route. Both diode inputs S5 and S6 also say C_OUT_B. The drawing alone cannot assign the actual bypass wiring or its control to one placement bit. The replay compares **insert** (both meters and ATU), **direct** (first meter and antenna only) and **open** (no forward path beyond the first meter). These are fixed alternatives. The simulation does not predict shunt coil timing or reflections from an open circuit.

### Which contacts are exposed?

| KIN | K_OUT | Driven branch under settled commands |
|---:|---:|---|
| 0 | 0 | K2 → K3 → bypass → filter K15 → first meter → downstream route |
| 0 | 1 | Exciter reaches the bypass throw of K15. The meter faces the filtered side, which may still have residual RF |
| 1 | 0 | Exciter reaches the PA input. Any amplified RF reaches the selected filter and the disconnected throw of K15. The meter faces bypass |
| 1 | 1 | PA route through a selected filter pair and K15, subject to gain, bias and supply |

In all four cases moving K1/K2 can affect either radio. K3 can see input drive even when K15 has no output. Contact exposure means RF is available on the branch. It does not establish current through an open throw.

On the ATU board K1–K7 bridge the series inductors. Their order is **L6, L1, L2, L3, L4, L5, L0**, with nominal values 3.2, 0.1, 0.2, 0.4, 0.8, 1.6 and 0.05 µH. A bridged coil can carry line current through its bypass contact. K8–K17 select C0–C9. K24 and K25 join the capacitor bus to the input and output respectively. The model uses the incident envelope for the whole connected bank. Actual individual capacitor currents require a network solution.

## What changed across 37 original builds?

The data cover six 2K-FA, thirteen 1.3K-FA, thirteen 1.5K-FA, four 1.5K Taurus and one 1K Taurus application pairs. The earlier 1K-FA is outside the study. We sampled every 0.5 ms with disposable settings. The stock applications saw fixed detector codes and independent frequency injection. The [replay](../c-lab/contact_replay.py) subsequently applied alternative RF sources to those same commands. Changing the replay does not change the recorded firmware decisions.

* At 7.140 MHz, 25 builds kept both transfer commands high, ten dropped and restored both, and two cycled KIN only. All six 2K builds kept both high. With the inserted model five of six showed placement overlap. The exception was 17_05_11_A.pk1, which instead flagged the filter change on the earlier 14.060 MHz stimulus.
* During the 1.55 s standby TUNE sample all 37 kept KIN and K_OUT low. This explains how tuner contacts can switch under low drive with the PA bypassed. In the inserted case all 37 flagged movement under drive. Under direct or open assumptions none did. The fixed mismatch stimulus exercises search activity, without establishing convergence.
* ANT in receive changed monitored commands in 35 builds. No command movement was observed during the 650 ms ANT key window under PTT. In eight runs a command at release remained unresolved at the observation boundary or was superseded. These are marked incomplete.
* After injected SWR and drive trips, 34 and 36 builds respectively changed monitored commands during 1.3 s. A continuously driving exciter reached transfer contacts in those cases. The link-loss window produced no such command changes. These counts alone do not describe bias or fault recognition.

| Stimulus | Zero decay, open ALC | 1.5 ms decay, connected | 5 ms decay, open ALC |
|---|---:|---:|---:|
| 14.060 MHz | 20 | 21 | 31 |
| 7.140 MHz | 25 | 25 | 30 |
| 7.160 MHz | 19 | 20 | 24 |
| Standby TUNE | 37 | 37 | 37 |

Counts are builds with any overlap in the inserted fixture. The requested 8 W (5 W for tuning) stays below the modeled ALC limiting region. Each phase uses a continuous request from the beginning of its keyed stimulus, including adverse key-down with no exciter delay. The gain fixture is 50 with a 400 W ceiling and a 0.97 filter factor. A PA power tail decays exponentially. Contact timing uses 5 ms operate, 3 ms release and 1 ms bounce. The reporting threshold is an arbitrary 0.1 W. Each filter pair moves as a group. Smaller models use all 16 raw 0x22 outputs as candidate lines, without assigning 2K part numbers. The replay does not model independent analog trips, RF0 supply dynamics, PA recovery delay, stray coupling or stored reactive energy. It follows RF1 for gain and treats trip scenarios as command traces.

### What ALC did

The [ALC circuit](CONTROL.md#digital-potentiometer-and-alc) has separate reference and channel controls. CPU1 RG0/RG1 remained at mask 2 during all three counter phases in all 37 builds. P0 changed in every build at 14.060 and 7.140 MHz and in none at 7.160 MHz. During TUNE, P0 stayed fixed and the mask was 2 on 36 builds and 3 on 17_05_11_A.pk1. A 65 W sensitivity test gave per-build minimum modeled drives of 23.194–44.505 W during the interband change with feedback and 65 W with the cable open. The slow-radio model delays initial response only. This is consistent with level control. There is no measured evidence here of independent external mute. The [earlier timing study](../c-lab/ALC-37.md) found P0 writes after routing on 15 builds.

The raw CSV uses phase-relative times. P0 is blank until observed. In the summary, vertical bars separate successive values. Commands are counted by logical group. Overlap includes RF returning during movement. A blank settlement time means that no completion was seen within the phase.

## Two radios and the SO2R checkbox

> **Correction.** The following results used ANT1 on both bands. Extended runs displayed an antenna selection error on every verified SO2R build. Changing only the 40 m slot restored handover on all 32. See the [controlled comparison](PTT-OVERLAP.md).

[Checked](rf-study/radios-on.csv) · [Unchecked](rf-study/radios-off.csv) · [Harness](../c-lab/two_radios.py)

The harness set both input profiles to Icom at 9600 baud in disposable EEPROM. It used the original SET → CONFIG screens, saved the desired SO2R state and verified the highlighted box on a fresh boot. A third boot used the saved image for traffic. Both states were verified on 32 builds. We did not find the option in the tested configuration on 31_07_18_C_15s.pk2, 14_10_15_A_15s.pk2, 17_05_11_A.pk1, 16_03_16_A_3s.pk1 or 11_10_17_C_3s.pk1. This does not rule out other hardware configurations.

Radio 1 sent 14.060 MHz and radio 2 sent 7.140 MHz every 150 ms. The PTT sequence was neither, first, both, second only, neither, INPUT key, second only. The synthetic sources requested 8 and 5 W independently. RD7 selected the input detector stimulus, with fixed forward/reflected codes for an active source. The auxiliary path was not given a second PA or modeled termination. Each edge lists elapsed ms, CPU2 inhibit mask, CPU1 ALC mask, RD7 and RF1. RD7 is sampled just before the step and the other lines just after it. The INPUT key is a toggle, so the final phase name describes the requested radio rather than a guaranteed selection.

| End of 500 ms with only PTT2 still held | SO2R off | SO2R on |
|---|---:|---:|
| RD7 selects input 2, inhibit mask 2 | 28 | 3 |
| RD7 selects input 2, mask 3 | 4 | 0 |
| RD7 stays on input 1, mask 2 | 0 | 19 |
| RD7 stays on input 1, mask 3 | 0 | 10 |

**Mask 2 alone cannot identify the active RF path.** With SO2R enabled only 13_08_20_A.pk1, 13_08_20_D.pk1 and 08_06_26_A.pk1 moved RD7 to input 2 at this point. On the other 29 builds the ALC selection also stayed on input 1. Both frequency caches matched in initial receive on 29 checked and 19 unchecked builds. Only four and five respectively still matched during second-only PTT. This compares the sampled cache fields under periodic synthetic traffic. It does not prove loss of serial reception, or establish successful control of the actual second radio.

## Replacement pair

[Guard results](rf-study/safe37.csv) · [Standby and tuning results](rf-study/bypass.csv) · [CPU1 sequencing](../c-lab/standby.c) · [SPI acknowledgement](../c-lab/safety_link.h)

The following applies to the replacement pair with supervised VirtualPA. These tests reuse 37 model and EEPROM profiles. The stock firmware does not implement this private handshake.

* **Normal keyed route change.** CPU1 withdraws release, requires an actual CPU2 report of both outputs inhibited plus an independent radio mute acknowledgement, and checks the input pickoff, output and residual envelope. A default mask of 3 is insufficient. Five simulated ms continuously quiet qualify the existing route sequencer. Loss of silence or acknowledgement during routing latches a fault. At completion PTT must be released before a new transmission.
* **Standby.** The through path may carry drive with PA gain disabled. All 37 tests passed the synthetic 8 W through with zero PA output and both digital inhibits requested. This deliberately represents a radio driving despite inhibition.
* **ATU.** The replacement uses simulated detector probes with the external inputs muted. This is not a live-carrier tuning algorithm. A new PTT during the search cancelled probing and reached HOLD on every profile. Sustained drive without cooperation then reached FAULT.
* **Shutdown and failures.** The controller withdraws release and supply demand on fault or OFF. It does not assume that this removed incoming RF or immediately discharged the supply. An unanswered request times out at 100 ms. Already moving contacts cannot be stopped by firmware.

In 37 confirmed 14.060 → 7.140 MHz trials the route reached held completion in 74–84 simulated ms, with no monitored overlap. All 185 adverse cases reached FAULT with zero route commands. These covered open ALC, missing confirmation, false confirmation while driving, lost acknowledgement and drive returning as the route was authorized. The last two arrived before the first relay command. The tests do not guarantee protection against a radio that resumes arbitrarily late during travel. SIM1008 indicates an acknowledged inhibit and SIM1012 reports normal (1), standby (2), probe (3) or shutdown (4). Guard trace states 0 through 5 are idle, request, verify, route, await release and failed.

## Reproduce offline

Use the lab's native environment and build the replacement pair first. From the repository root supply your own catalogue directory as FW. Keep the repository root on PYTHONPATH when running the c-lab scripts. Output paths below are local scratch files.

```sh
python experiments/inhibit_events.py "$FW" rf-live.csv rf
python c-lab/contact_replay.py rf-live.csv contacts.csv
python c-lab/contacts_2k.py rf-live.csv parts.csv
python c-lab/two_radios.py "$FW" radios-on.csv
python c-lab/two_radios.py "$FW" radios-off.csv off
cd c-lab
python simulator/guard_trials.py safe37.csv supervised
python bypass_trials.py bypass.csv
```

The two replay scripts can also consume the published pin CSV without the original firmware. No firmware, physical serial connection or RF source is included in these results.
