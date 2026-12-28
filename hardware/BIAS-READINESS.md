# Can the 2K-FA apply gate bias before the drain supply settles?

[Bias recovery, ATU shunt wiring, RF returning during travel and pulsed tuning](BIAS-RECOVERY.md)

[TX inhibit across 37 builds, CAT cables and the replacement SPI handshake](TX-INHIBIT.md)

[Hardware index](README.md) · [Earlier PTT experiment](EARLY-PTT.md) · [Power supervision](RAIL-SUPERVISION.md) · [Schematic source, 2011 2K-FA](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf)

**There is no VPA-ready comparison in the illustrated gate-bias path.** With healthy auxiliary rails, a positive bias command appears possible while the drain supply is still off or rising. Gate voltage, drain current and RF gain are three different quantities. The evidence cannot establish a particular gate voltage, the supply module's internal behaviour or the physical sequence on a later board. All timings below are simulated. Do not use them to sequence equipment.

## Follow the signal on the drawing

Page numbers refer to the 36-page exhibit. Component designators are local to each board.

~~~text
CPU1 RF1 -> U13 -> /ON_BIAS -> D9, R24 ------+
                                              |
SWR detector -> U27 -> D6 --+                 v
                            +-> U22C -> R19 -> U22D -> Q2/Q3 -> TP11 BIAS
Drive limit  -> U28 -> D7 --+                  ^                   |
                                               +--- feedback ------+
                                                               to S5
                                             local LM723 + trim -> gates
CPU2 RF0 -> PSU enable -> drain supply -----------------------> S7 -> drains
VPA/IPA sensing -> CPU2 AN1/AN2 -> SPI reports to CPU1
~~~

1. **Processor command, pp. 18–19.** CPU1 RF1 pin 88 drives /BIAS. The enabled 74HCT244 U13 buffers it without inversion to /ON_BIAS. On p. 15 a high level injects current through D9 and R24 (1 kΩ) into U22D's inverting input. Low releases that inhibit.
2. **Independent limits, p. 15.** PD1/PR1 feed the forward and reflected detector circuit. U25, Q1 and U26 condition the forward reference. U27 compares the reflected signal against the derived reference. TP17 is annotated SWR > 2.5. U28 compares input drive with the TP15 network annotated 85 W, 1.95 V. U27 and U28 can drive D6 and D7 respectively. Those paths reach the bias circuit before the separate filtered Schmitt-trigger reports /SWR1_PROT and /PW_IN_PROT. The annotations are drawing values, not measured trip thresholds.
3. **Bias controller, p. 15.** D6/D7 feed R22/C9 (1 kΩ and 10 nF, nominal 10 µs RC), buffered by U22C. R19 feeds the U22D summing junction. R9 (2.2 kΩ) and parallel R12/R13 (1.27 kΩ and 3.3 kΩ) set TP16 to about 1.47 V from +5 V. C6 filters it. This is a local reference, not VPA feedback. Either comparator can oppose a positive output even when RF1 is low. U22D drives complementary Q2/Q3 from ±12 V. R25 returns TP11 to the summing node, with D8 and R23/C10 providing asymmetric feedback. The exhibit gives no numeric values for R23/C10. The 10 µs calculation alone cannot establish shutdown latency. ISO1 and U24A condition the TX indicator from the bias node, not a drain-voltage acknowledgement.
4. **Distribution, pp. 3, 8, 14, 21.** BIAS runs through the motherboard JP7 pin 3 to JP6 pin 3 and CPU2 board JP8 pin 3. JP9 distributes the same net on 1/3/5 with ground on 2/4/6 toward the lower amplifier boards. On p. 3 the JP9 harness branches to S5/S6 on all six modules, while their S7/S8 power pairs run separately. The p. 21 label mentions lower amplifiers only, so the exact harness split merits verification. No CPU2 voltage-controlled series switch is drawn in this distribution path.
5. **330 W module, p. 7.** S5 is ON–OFF AMP (+12/−12 V). L1/C1 filter the input. D1 supplies the local LM723 U1 on the positive command. Its reference and feedback network includes R1–R3 and temperature compensation. JP2/JP3, D2/D3, R6/R7, trims R8/R12, R10/R11 and R9/R13 form two gate paths for Q1 (MRF151G). The diodes provide the negative-command path. S7 separately feeds the output transformer centre tap through L2 and local decoupling. No S7 sense return to the regulator enable or TP16 appears here. The amplifier module still needs drain power to produce normal output.
6. **Separate supervision, pp. 4, 21, 23, 26, 34.** CPU2 RF0 commands ON_3KW, RG0/RG1 select supply programming, and AN1/AN2 monitor voltage and current. AL_3KW is a separate digital alarm. These signals do not directly gate U22D on p. 15. A missing external harness condition, later board change or PSU internal protection cannot be excluded from this exhibit.

### Logical model

| RF1 low | Either analog trip | VPA | Expected TP11 command | Interpretation |
|---|---|---|---|---|
| No | Either | Any | Inhibit | Processor withdraws bias |
| Yes | Yes | Any | Inhibit | Analog override |
| Yes | No | Zero | Positive possible | No drain power |
| Yes | No | Rising | Positive possible | Operating point unknown |
| Yes | No | Settled | Positive possible | Other routing and protection still apply |

[Model](../simulator/bias_path.py) assumes intact auxiliary supplies and populated module settings. It predicts a command polarity only. No SPICE solution or transistor transfer curve is implied. The stock panel now shows the request and predicted gate command separately. The stock current model retains its existing conservative supply and protection conditions. The replacement dashboard also separates the simulated bias after its timing checks. Extending this 2K hypothesis to smaller profiles is for comparison only.

## Why the SPI supply command can arrive late

[296 paired runs](rail-study/supply-schedule.csv) · [Tracer](../experiments/supply_schedule.py)

For each of 37 original application pairs, four key phases were repeated with and without PTT1 at ALC selection. AN1 remained zero. Times use 0.5 ms samples. The tracer locates the CPU1 type 0x23 construction and enqueue sites, observes execution and checks the argument against the message type. Addresses are CPU1 application offsets. The uninstrumented runs produced the same exchange timings.

* In 148 keyed cases CPU2 sent PTT type 0x10 after 0.5 ms. CPU1 reached the supply message builder **0–154 ms** after ALC selection. The preceding 0x23 could still describe standby.
* Across all 296 runs the builder and enqueue fell in the same sample 286 times, one sample apart ten times. The enabled 0x23 reached the wire exactly 1 ms after the observed enqueue call. CPU2 changed RF0 another 0.5 ms later. These are emulator scheduling intervals.
* Before the enable message 20,492 of 20,585 intervening CPU1 transmit slots were zero in keyed runs. The bus had opportunities to carry data. The main wait was for message generation. Compared with the same phase without PTT, 77 keyed trials had identical delay and the remaining 71 were later by up to 66.5 ms.
* In June 2026 V3 pk2 the keyed caller was +19BC0, builder marker +C650 and enqueue call +CA5C to +18CC. The baseline builder ran 97.5 ms after ALC selection. This identifies where time accumulated. It does not attribute each scheduling delay to a particular foreground operation.
* The same burst carried 0x21 and 0x22 (CAT configuration) and 0x32 (level/band data). In 147 keyed runs the four consecutive types were 23/21/22/32 in hex. In 09_04_21_B.pk3 at offset 67, 0x30 intervened before 0x32. A late burst can delay refreshing these values. It does not mean every field changed.

## ALC and CAT transmit inhibit are separate

Pages 15 and 19 show the RF input detector D11/C12 and R26–R28 (50 W annotated 1.5 V) feeding U22A. U12 P0 provides ALC_LEVEL through U31 and the R81/R82 divider. R35/R37 set feedback. D14/R34 drive U22B with D12, R31, C14 and R33 shaping the negative response. U24B/C route the result through R32/R36 and clamps D13/D15 to ALC1/2. The selected CAT connector also exposes ALC on pin 5. No voltage-ready signal enters that error amplifier. Reducing excess drive depends on the radio and cable. See the [radio feedback fixture](../simulator/radio_alc.py).

Pages 21, 25 and 26 show an additional **crossed inhibit path**. CPU2 RB14 pin 43 (INH_1) drives Q5/Q4 toward CAT2. RB15 pin 44 (INH_2) drives Q9/Q8 toward CAT1. The DB15s label pin 2 /TX_INH and pin 12 TX_INH. A high MCU output drives the corresponding NPN, pulling the active-low output down and turning on the positive-side PNP. These are schematic logic inferences. The cable, radio configuration and actual pin voltages were not measured.

[Two-input trials](rail-study/inhibit-pair.csv) · [Harness](../experiments/inhibit_pair.py)

* Each input was selected separately. PTT arrived 550 ms after OPERATE. AN1 remained zero until 800 ms, then stepped to code 500. The table records RB15:RB14 as a decimal two-bit number. In receive both were high (3). CPU1 selected ALC with RG1:RG0 = 2 for input 1 or 1 for input 2.
* On 33 builds CPU1 sent 0x30 on each input. In all 66 cases the selected radio's inhibit cleared one sample later, 3.5–12.5 ms after PTT, while AN1 was still zero. RF1 went low in the same sample as the message or 5 ms earlier. The other radio remained inhibited. Replacing only incoming 0x30 with an idle word in the simulator left both inhibit outputs high in all 66 repeats despite RF1 going low.
* **30_09_20_D and 02_12_20_C, both pk2 and pk3**, did not send 0x30 in these trials. Both outputs stayed high while keyed, even after voltage feedback rose. The four builds' connector implementation is unverified.
* Timing matters. In the earlier PTT-at-ALC trials the two-bit output remained 1 throughout the observed keyed window in all 148 cases. Thus the selected input need not see a new inhibit pulse when PTT arrives during the transition out of standby. Neither ALC nor 0x30 guarantees a muted exciter or acknowledges actual RF extinction.

## Replacement behaviour and reproduction

With **CPU2 supply supervision** enabled, CPU2 reports the qualified level over the [replacement SPI handshake](../c-lab/SAFETY-LINK.md). A stable state alone cannot qualify a different level. An out-of-window sample withdraws qualification during the running fault debounce. CPU1 combines this with route validity, settled simulated contacts, protection and peer status. Early PTT latches HOLD until release. A fresh press is required after readiness returns. STANDBY bypass remains separate. The qualification handoff is private to the replacement simulator pair.

[Replacement runs](rail-study/ready-check.csv) cover 37 profiles. For each, PTT during startup and level change gave no TX request or RF throughout the wait. Both re-key tests succeeded. A 5 ms synthetic dip to 10 V followed by an immediate voltage restoration suppressed output and required re-keying. A simulated 95 W input activated the comparator and suppressed output. Both physical permit fields stayed zero. The existing 99 rail trials reproduced their prior CSV values.

~~~sh
python experiments/supply_schedule.py PATH_TO_COLLECTION schedule.csv
python experiments/inhibit_pair.py PATH_TO_COLLECTION inhibit.csv
python -m unittest test_bias_path
cd c-lab
python ready_trials.py ready.csv
~~~

Use the native offline setup and rebuild the replacement pair after C changes. The consistency tests read committed tables. No original firmware is included.
