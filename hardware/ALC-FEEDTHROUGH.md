# ALC during switching and RF through a biased-off PA

[Hardware index](README.md) · [Bias recovery](BIAS-RECOVERY.md) · [Relay map](RF-ROUTING.md) · [2K drawing set](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf)

**The 2K-FA has an analog drive regulator. The drawing shows no relay-transition input to that regulator.** Once CPU1 selects the channel and sets the reference, the circuit can reduce excess drive without another processor instruction. It needs a radio that responds to the external ALC voltage. An already low carrier can remain at full requested power while contacts move. A disconnected ALC cable leaves the radio outside the feedback loop.

All results below are offline. The original applications supplied digital commands. The circuit model supplied hypothetical voltages and RF levels. Nothing establishes the real isolation, switching margins, radio response or hardware timing of a particular unit. The smaller models lack corresponding verified drawings.

## Trace from the radio to the ALC returns

| Drawing | Path | Role |
|---|---|---|
| 31 | Selected input K2B → TR1, R1 47 Ω → FREQ_PW_IN | Samples the exciter before K3. The detector can still see drive in bypass |
| 15 | TP5 → D11 1N34A → C12 1 nF → R26 22.1 kΩ and R27 90.9 kΩ ∥ R28 33 kΩ | Rectified envelope, annotated 1.5 V at 50 W. Nominal unloaded decay about 46.3 µs |
| 15 | Same divider → U29, D10, Q4, C13 100 nF and R30 2.2 MΩ → U30, R80, D23, U35 → TP6 PW_IN_PEP | Separate peak detector with a nominal 220 ms discharge scale. **U22A takes the earlier signal** |
| 19, 15 | U12 MCP42010 P0 wiper → ALC_LEVEL, TP7, C67, U31 → R81 1.78 kΩ and R82 3.32 kΩ | CPU1 sets a reference. P1 has no connection to this loop on this sheet |
| 15 | Detector → U22A positive input. Reference through R35 180 kΩ to negative input, R37 1 MΩ feedback | Linear error amplifier until saturation. D14 and R34 1.5 kΩ pass positive errors to U22B |
| 15 | U22B → TP8. R33 1 MΩ in parallel with series R31 39 kΩ and C14 470 nF. D12 across the network | Produces a negative control voltage. D12 limits the opposite polarity |
| 18, 19, 15 | CPU1 RG0/RG1 → /CPU_ALC_ON_1 and _2 → U24B/C | Active-low [DG201A](https://www.analog.com/en/products/dg201a.html) switches connect TP8 to either output. Both share one controller and its history |
| 15, 21, 3 | D13/D15 clamps, R32/R36 180 Ω → TP9/TP10 → ALC1/2 | The external ALC connections also reach CAT1 JP5 and CAT2 JP2 pin 5. Radio input impedance and cable matter |

The U27/U28 analog trip path can pull PA bias down independently. RF1, KIN, K_OUT, the filter code and the placement bits do not appear as inputs to the TP8 controller. Bias removal, CAT inhibit and external negative ALC are separate actions. A previously charged C14 could keep a responsive radio reduced into a switching interval. This does not guarantee a quiet interval of any particular length.

## Calculations and model boundaries

[Analog model](../c-lab/alc_micro.py) · [240 step tests](rf-study/alc-loop.csv) · [Stock interband replay](rf-study/alc-routes.csv)

With ideal unloaded pots, Vref = 5 × (3320 + 10000 P0/256) / 16800 × 3320/5100. Let g = 1000000 / (180000 + (1780 ∥ 3320)). The modeled error amplifier gives (1+g) Vdet − g Vref. Using Vdet = 1.5 √(W/50) and a 0.6 V D14 approximation gives these first-conduction estimates.

| P0 | Predicted onset |
|---:|---:|
| 0 | 9.0 W |
| 76 | 28.1 W |
| 78 | 28.7 W |
| 135 | 50.1 W |

These are sensitivity estimates. A diode has no hard turn-on voltage. Detector nonlinearity, source impedance, tolerances, wiper loading and amplifier offsets are omitted. Even the lowest code is not evidence of a mute setting.

The small-signal feedback impedance of U22B with D12 off is R33 × (1+s R31 C14) / (1+s (R31+R33) C14). It has immediate proportional response through about 37.5 kΩ, a zero at a time scale of 18.33 ms and a pole at 488.33 ms. **Neither time constant is a fixed attack delay.** The approximation clips TP8 at −10 V, idealizes rectifier charging and omits finite slew and switch/cable drops. A zero first-sample time means instantaneous response in this idealization. The model preserves the capacitor state after drive disappears. The separate PEP decay is reported independently.

The radio fixture uses 10 dB reduction per negative volt, a 1 ms power response and either 0.5 or 15 ms transport delay. Opening the cable leaves TP8 active but removes its influence on drive. These arbitrary transfer functions test sensitivity. They are not specifications for any radio. The original simpler radio model remains available for reproducibility.

For the recorded 14.060 → 7.140 MHz change, [alc_routes.py](../c-lab/alc_routes.py) starts with the last 14.060 MHz sample, warms the model for 100 ms and replays 850 ms in 10 µs steps. It holds each sampled GPIO value until the next edge. All 37 traces kept an 8 W request at 8 W. On 08_06_26_A.pk1 the selector stayed at mask 2 while P0 changed from 76 to 78. With a 65 W request the fast fixture ranged from 18.83 to 28.76 W. The slower feedback fixture overcorrected and later returned above 9 W. That is a model response, not observed radio behavior. The replay does not feed altered drive back into the recorded firmware.

## RF feedthrough when RF1 inhibits gain

* **Input, p. 31.** K3 feeds C3 6.8 nF, TR8 and C5/C6/C7 (56/68/68 pF) at the common six-way feed. C4 is marked unpopulated. The drawing shows a shared transformer feed to six sockets rather than six isolated splitter outputs.
* **PA module, p. 7.** S1 → R30 18 Ω, R28/R29 294 Ω each, C6 4.7 nF, C7 18 pF and TR1. C8 150 pF bridges the secondary. C14/C15 and C12/C13 couple to the gates. R18–R21 and R14–R17 provide about 3 Ω per side through the C9–C11 bank. The MRF151G drains drive TR2 with the centre supply fed through L2. The output coupling and return capacitor banks feed S3/S4. C16 is marked unpopulated.
* **Additional passive path.** R24 and R27, each 15 Ω, run from the two ends of TR1's secondary via 0 Ω links and L3/L4 marked short circuit to TR2 pins 5/6. A coupled feedback winding can transfer RF in either direction. Its ratio, polarity, coupling and fitted links are unknown. This path can matter even if transistor reverse transfer is small.
* **Combiner, p. 13.** The six inputs with 10 pF capacitors feed TR1–TR6, a balancing resistor network and TR7 to J7. Relative phase matters. Six equal coherent branches in an ideal lossless splitter/combiner give one branch's power ratio for the whole system. Multiplying the input power by six would count it repeatedly.

[315 passive sensitivity cases](rf-study/off-path.csv) · [2K contact replay](rf-study/feedthrough.csv)

The reduced differential two-port uses effective input/output terminations, 6 Ω damping, C8, and half-device differential equivalents of the [MRF151G capacitances](https://www.communication-concepts.com/content/Data_Sheets/mrf151g.pdf). The nominal 350/220/15 pF values are specified at 50 V drain, zero gate and 1 MHz. They can differ greatly under negative gate bias, during rail discharge or under large RF drive. The signed winding ratio n refers feedback voltage to the drain side. The winding contributes a two-port admittance matrix proportional to [[1, −n], [−n, n²]] / 30 Ω. Setting n to zero removes the branch entirely. The model folds matching into the effective ports. It does not solve the full six-module network, transformer leakage, nonlinear conduction, real filter impedances or losses.

At 7.140 MHz, 8 W requested, 6/12 Ω effective ports and 15 pF Crss, the capacitance-only result was 0.065 mW. Including an assumed 0.25 winding ratio gave 31.5 mW, 0.5 gave 110.7 mW and 1 gave 283.5 mW. None is a measured isolation figure. In the 0.5 case all six 2K traces flagged eight logical contact transitions above the illustrative 0.1 W threshold, versus two on five builds and zero on the 2011 build with perfect isolation. Overlap describes incident branch power during movement, not contact current or damage. The optional off_ratio in PathModel defaults to zero. The model takes the larger of residual PA power and the passive contribution while inhibited.

## Finer timing of the original pair

[Full-window traces](rf-study/fine.csv) · [Final-window traces](rf-study/zoom.csv) · [Harness](../simulator/fine_switch.py)

The native CPU loop previously discarded the remainder when a Unicorn basic block exceeded a slice. At 10 µs a 50-instruction allowance could repeatedly stop at the same address. The native pair now carries unused foreground budget into the next fine slice, excluding deliberate waits and ISR work. The 250 and 500 µs schedules retain their original budgets. Rebuild with python fast_blocks.py. The regression uses a block longer than one fine slice on both sequential and parallel cores.

All 37 stock pairs ran the interband window at 100 µs. All six 2K pairs also ran at 500, 25 and 10 µs. Five later 2K builds showed these gaps from the last placement update to RF1 low.

| CPU interval | Observed gap |
|---|---:|
| 500 µs | 500 µs |
| 100 µs | 500 µs |
| 25 µs | 475 µs |
| 10 µs | 460 µs |
| 5 µs only after x20 reaches 22 | 460 µs |

17_05_11_A.pk1 gave **28.35 ms** at 10 µs. The earlier 28.28 ms used the subsequent P0 update. See the [timer and stage comparison](BIAS-DIFF.md) for the corrected reference, revised feedback model and new tuning trials. On that revision the zoom trigger already includes placement, so use the full window. On 17_04_20_A.pk3 the RF1 request stayed withdrawn to the end of the 850 ms observation, as in the earlier trace. The Taurus pk5 changed its filter without the same placement update. These are emulator timing comparisons. Changing the schedule also moves some absolute event times. This is not cycle-accurate physical timing or a measurement of analog gain returning.

## Pulsed matching with real sweep points

[144 load trials](rf-study/loadmatrix.csv) · [Input samples](../evidence/tr0003-bands.csv) · [Harness](../c-lab/pulse_loads.py)

The replacement pair used the tabulated TR0003 impedances, the seeded Network component model, simulated detectors and a 5 W source. Times run from the TUNE command to the end of search. Persistence was checked after a further 350 ms. The 37 profiles share the same replacement algorithm and load fixture. Agreement tests integration across layouts, not 37 independent physical tuners.

| kHz | Initial SWR | Saved SWR | Pulses | Requested RF time | Search time | Logical relay changes |
|---:|---:|---:|---:|---:|---:|---:|
| 7,148 | 2.026 | 1.029 | 5 | 340 ms | 501 ms | 22 |
| 14,050 | 1.921 | 1.064 | 5 | 340 ms | 501 ms | 20 |
| 21,010 | 2.811 | 1.061 | 19 | 1,292 ms | 1,901 ms | 77 |
| 21,126 | 3.196 | 1.096 | 14 | 952 ms | 1,401 ms | 56 |

The first two rows were repeated on all 37 profiles. The remaining 63 sweep points and seven synthetic loads used 08_06_26_A_V3.pk2. Of 65 unique TR0003 points, 18 saved a match and 47 exited without saving. Across all 144 trials, 94 saved with final SWR at most 1.0961. All 50 unsuccessful runs began above 3.5 SWR and stopped after the first pulse without a committed revision. This is a rejection boundary in this test, not evidence that those loads are physically unmatchable. The 50 Ω synthetic control ended at 1.0225 with six pulses. The existing bypass path includes parasitics and the search did not improve the bare load. No monitored probe tick coincided with unsettled contacts.

## Which radios can provide a short carrier?

The [earlier virtual source](BIAS-RECOVERY.md) could deliver power within 1 ms. That is too short for many serial commands. The optional C pulse controller now waits up to 50 control ticks for first power while checking the interlocks. Once it sees a valid sample it no longer permits a zero-power startup interval. A weak or excessive nonzero reading fails immediately. The separate drain timeout and five quiet ticks remain. The controller never grants PA drive. [Repeated 222-case source checks](rf-study/pulse.csv) and [35 latency trials](rf-study/latency.csv) used no physical radio, UART or network.

| Representative radio | Documented capability | Consequence |
|---|---|---|
| Kenwood TS-590SG | The [PC reference, TX on p. 30](https://www.kenwood.com/i/products/info/amateur/pdf/ts590_g_pc_command_en_rev3.pdf#page=30) assigns TX2 to TX Tune. The [operating manual](https://www.kenwood.com/usa/Support/pdf/B5A-0180-00.pdf#page=67) describes a stored TX Tune power with a 10 W default | Strongest serial candidate. Its separate preset might be outside the simulated 4–6 W window. Normal PC power readback alone cannot certify it |
| Icom IC-7300 | [Full manual, CI-V chapter 19](https://device.report/m/5a88f92b610fd400127f28cb3abf566c05da77ca29562e41cc5e8348b154919f) distinguishes 1C 00 RX/TX from 1C 01 tuner control and 14 0A RF power | Ordinary PTT is mode dependent. An internal tuner cycle does not promise an independently timed carrier. CI-V level is not a watt reading |
| Yaesu FTDX10 | [CAT manual, AC, PC and TX](https://public2024.yaesu.com/Files/4CB893D7-1018-01AF-FA97E9E9AD48B50C/FTDX10_CAT_OM_ENG_2308-F.pdf) distinguishes tuner control, power and CAT keying. TX readback distinguishes radio-originated TX | A CAT key request does not ensure a carrier in SSB. A local PTT owner can outlast a CAT release |
| FlexRadio FLEX-6000 | [SmartSDR guide, TX panel](https://www.flexradio.com/wp-content/uploads/assets/SmartSDR-Software-User-Guide-v1.pdf#page=169) distinguishes TUNE from MOX and internal ATU operation | Good candidate with a host controlling the native tune function. The existing serial power responder does not establish an equivalent tune command |

[Latency harness](../c-lab/radio_latency.py) models transmission time only, with 10 bits/byte, rounded-up wire time plus an assumed 8 ms processing interval. Budgets use 4/3 bytes for Kenwood, 8/8 for Icom and 4/4 for Yaesu at 9,600 and 38,400 baud. The Flex host case assumes 15 ms each way. These are timing fixtures, not implementations of four radio drivers. They assume a source already configured to provide the correct carrier. No command echo, retries, competing clients, mode changes or power restoration are timed.

At 14.050 MHz the seven nominal budgets completed in 586–661 ms. All 28 adverse trials faulted without saving (10 W, loss during acquisition, 80 ms late start, 130 ms delayed stop). The late-start fixture cancels a pending start when the request disappears. A real queue might still deliver it. A hardware-facing design would need verified ownership, cancellation, actual RF sensing and restoration of any temporary settings across disconnects. None of these results authorizes unattended physical keying.

## Reproduce offline

For the original pulse search results use revision afa6ad4. Current commands generate the [revised results](BIAS-DIFF.md). From the repository root with the native toolchain installed and the root on PYTHONPATH, set FW to the private firmware directory and OUT to an existing scratch directory. Keep both paths absolute. Build the replacement watch pair before running the pulse scripts.

~~~sh
python fast_blocks.py
python simulator/fine_switch.py "$FW" "$OUT/fine.csv"
python simulator/fine_switch.py "$FW" "$OUT/zoom.csv" zoom
cd c-lab
python alc_micro.py "$OUT"
python alc_routes.py ../hardware/rf-study/rf-live.csv "$OUT"
python pulse_loads.py "$OUT/revised.csv"
python pulse_trials.py "$OUT/revised-pulse.csv"
python radio_latency.py "$OUT/revised-radio.csv"
python -m unittest test_alc_micro
~~~

Only the fine-switch trace capture requires original applications. Use the published pin traces for the offline ALC and feedthrough calculations.
