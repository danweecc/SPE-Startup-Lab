# Logic power, PA supply and bias requests

[Remote shutdown arming, ADC timing and power control](ARMING.md) · [Per-build wiring](wiring.csv)

[Hardware index](README.md) · [RF0 holds and protection](INTERLOCKS.md) · [Motherboard](../docs/MOTHERBOARD.md) · [SPI fields](../docs/SPI2.md)

**The wake circuit can keep the processors alive while the PA supply is disabled. Conversely, power can disappear while the last RF0 sample still requests supply.** Keep these states separate when implementing replacement firmware. Every test here is offline, using 37 original application pairs and synthetic storage. No physical rails, RF, relay contacts or shutdown safety margins were measured.

## Logic power and DTR

The [2K-FA schematic, sheet 20](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf#page=20) identifies U14 as an FT232RL. DTR# and RTS# drive opposite sides of the ISO2 optocoupler LED path through R77. With [normal FT232R active-low outputs](https://cdn.velleman.eu/downloads/29/infosheets/ft232r_datasheet.pdf#page=7), the following states are expected. The host values are logical assertions. FTDI EEPROM inversion could change the result.

| Host DTR | Host RTS | DTR# / RTS# | ISO2 drive |
|---|---|---|---|
| Off | Off | High / high | No |
| On | Off | Low / high | No |
| Off | On | High / low | Yes |
| On | On | Low / low | No |

Sheet 26 shows D8–D10 combining DTR_USB with ON_RTX_1 and ON_RTX_2. R64/D6 feed WAKE_UP_ALIM. Q10/U18 present the combined remote condition low on CPU2 RG15. CPU2 reports assertion as type 0x07 bit 4 high. The processor cannot tell which of these inputs holds that bus. Front ON through D21 and the CPU1 ON_ALIM latch through U9/U13/D20 are separate paths. The [1.3K manual](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.3.2.Third.Series.pdf#page=82) describes a separate DTR adapter to the CAT remote input. A direct USB cable and that adapter do not have the same logic.

The 2K wiring is a **reference model** for the smaller boards. Running 37 firmware pairs against this circuit tests application responses. It cannot establish the USB bridge, polarity, optocoupler population or pin routing on a different PCB. The earlier non-Taurus 1K is outside the collection.

### Reproducing the wake tests

In Power and faults, enable Wake circuit and use Hard cut on a disposable virtual EEPROM. Leave AC and Logic on. With USB attached and open, select KTerm to generate a brief wake. Front ON now sustains the local request across the simulated logic startup delay. The panel shows all active remote sources. External DTR is an independent adapter input, including with virtual USB disconnected. The older RS232 DTR cable option follows the virtual USB DTR control. Leave it off to test USB in isolation.

[Early release](supply-wake.csv) · [Delayed release](supply-wake-late.csv) · [Wake test](../experiments/wake_paths.py)

The harness starts cold. It applies DTR only, both, then RTS only. Next it hands the request from USB to CAT1, CAT2 and finally independent external DTR with USB detached. Consecutive sources overlap for 250 ms. All 37 retained the asserted remote report throughout the three overlaps. The KTerm pulse and local front start both ended running with remote released. A hard simulated cut separates the independent starts. Changed bytes compare the full virtual image before and after a stage, while operations include repeated writes.

**Release timing changed the outcome.** At 6.55 s from USB wake assertion, removing the last source produced shutdown on 23 builds within 5.5 s. The other 14 reported the release but stayed powered. They were the 1.3K builds from September 2022 onward, standard 1.5K from January 2024 onward, and all five Taurus builds in this collection. This set coincides with the RA7 pulse group. It does not show that RA7 causes this behaviour.

At 14.55 s, all 37 shut down. Type 0x07 bit 4 was observed low after 51 ms in this run. ON_ALIM released 2,886–3,517 ms after removal. There were 93–134 virtual EEPROM operations affecting 88–119 distinct final bytes. The June 2026 V3 1.3K still showed the CAT NONE startup notice at the earlier release time in a separate check. [The qualification trace](ARMING.md) now identifies the startup delay and four-state logic. These times are two experiments, not minimum pulse specifications. **A remote disconnect can trigger storage writes.**

### OFF versus removing the last source

[Legacy held input](supply-off37.csv) · [Released remote sense](supply-released.csv)

A 1,150 ms front OFF key in OPERATE left all 37 running in the legacy low-RG15 fixture. With schematic wake enabled and the remote bus released, all 37 had lost logic power by 5.5 seconds. All six 2K builds retained RF0 high as the last sample. The 2015 and July 2018 1.3K and July 2019 1.5K retained RF0 low. The other 28 returned RF0 to high. A stale latch after power loss cannot tell us whether a rail is energized. These are separate tests from the release-only sequence.

## CPU2 supply control

[Control matrix and writer timing](supply-control.csv) · [State model](../simulator/supply_logic.py) · [Thermal timer boundaries](rf0-hold.csv)

For each build we executed boot, OPERATE, PTT, independent ADC steps, release, standby, 16 field substitutions, a fresh alternate-mode key cycle and a drive trip. Substitutions change only the incoming type 0x23 bits 7–4 in the virtual peer queue. The sent nibble is what CPU1 originally sent. Forced columns show what the test substituted. Times in the edge column are slice-start milliseconds followed by level and hexadecimal writer offset.

1. With bit 7 clear, ordinary RF0 follows bit 6 on 2K and inverts it on all smaller units. The smaller peers kept that inverse relationship across all four power codes and both bit 7 values.
2. With bit 7 set, 2K takes a keyed path. Starting with RF0 explicitly low and selecting field 11 left it low in receive on **all six**. PTT raised it on all six. This distinguishes a fresh start from the inherited high in the [earlier experiment](INTERLOCKS.md). Bit 7 alone does not switch on the supply.
3. After unkey, 2011 drops immediately at this resolution, 2016–2020 wait about 250 ms and June 2026 uses its [temperature-dependent 30–360 second countdown](INTERLOCKS.md#june-2026-2k-release-timer). At or above 40 °C it retains the final count until cooler. Returning to field 00 took all six low during the 500 ms test, including June 2026.
4. The peer reference is a stable-state predictor tested against 777 commanded stages. It has no authority over processor output. It does not model every possible asynchronous field change, reset, lost message or invalid packet. The earlier [link-loss investigation](../docs/SPI-LOSS.md) covers missing messages.

| Type 0x23 bits 5:4 | 2K RG1:RG0 | Interpretation |
|---|---|---|
| 00 | 11 | LOW index |
| 01 | 01 | MID index |
| 10 | 00 | MAX index |
| 11 | 10 | Fourth table entry, [direct path on AZ000011](ARMING.md) |

All six 2Ks produced the same permutation even with the supply request removed. The June 2026 peer clears both bits at +458C and applies the table value at +45A4. A transient 00 between stores cannot identify a settled MAX selection. The 31 smaller units held the two bits at zero and used CPU1 P1 instead. No measured voltage is assigned to the fourth entry. The default rail model retains the previous target in that case. The optional AZ000011 model selects the direct path.

## Voltage and current feedback

[CPU1 conversion sites, raw samples and results](supply-paths.csv)

Five injected CPU2 AN1/AN2 pairs, 220/33, 480/22, 625/15, 950/7 and 0/0, reached CPU1 through SPI type 0x02 on every build. The low ten bits carry AN1 and bits 25:16 carry AN2. During the five 600 ms stages neither RF0 nor RF1 changed. This shows feedback transport and the absence of a direct response in these trials. Other fault conditions can depend on current, power, timers and state.

The CPU1 voltage calculation matched all 185 samples. Both divisions use unsigned integer truncation. V is in tenths of a volt. The gain is the value loaded by the virtual application, with 1000 representing unity when no second multiplication is present.

```c
unsigned nominal = (7820u * AN1 + 5000u) / 10000u;
unsigned V = (nominal * gain) / 1000u;
```

| Gain in this fixture | Builds | Result at AN1 = 480 |
|---:|---:|---:|
| 995 | 4 | 37.3 V |
| 1000 | 2 | 37.5 V |
| 1006 | 5 | 37.7 V |
| 1010 | 25 | 37.8 V |
| 1013 | 1 | 37.9 V |

These are calculated readouts. Do not copy gains between devices or use them as rail targets. At AN2 = 22 the five Taurus builds reported zero and the others reported 18 in the current field. This is a low-end test, insufficient for inferring a full current transfer curve. The short TUNE and OFF rows in this file are exploratory button stimuli, not proof that either action completed.

## RF1 and RA7

[Instruction inventory](supply-sites.csv) · [Closed-loop tuning traces](supply-tune-edges.csv)

In the ordinary PTT run, all 37 lowered RF1 at 2–6.5 ms and raised it at 0.5–24.5 ms following release. Fourteen pulsed RA7 low and high on both transitions. The drive-trip run raised RF1 in all 37 without a corresponding RA7 edge. One cannot infer RF1 from RA7.

On June 2026 V3 1.3K, RF1 starts high at +B074. The +16A38 helper lowers it at +16A4C and +10968 raises it at +1099C after an optional delay. +13AC0 has an argument-dependent branch sharing the +13AF0 store. The sampled normal RA7 key pair was +2F10/+2FB4, release +2DD4/+2E5C, and TUNE +2BA4/+2C70. The inventory includes possible whole-register writers that change other pins. A nearby direct jump target is only a search aid, not a verified function boundary. All observed changes matched a store candidate. Unexecuted, indirect and alternate-address paths remain open.

At 7.140 MHz with a virtual 65 + j15 Ω load and 10 W demand, all 37 reached the five-second test limit after 77–91 transitions. No RF0 edges occurred during the captured tuning sequence. Seven builds changed both RF1 and RA7, seven changed RA7 alone and 23 changed neither. These trials include keying and release. They establish neither indefinite search nor behaviour at normal completion. The off_edges column is a separate post-restore experiment with the default remote sense.

## Virtual hardware and C comparison

[Matched phase results](supply-standby-paired.csv) · [Comparator](../c-lab/supply_compare.py) · [Guest diagnostics](../c-lab/board_probe.c)

The [PA model](../simulator/pa_supply.py) keeps an independent RF0 request, RF1 bias request, RA7 observation and optional drive/forward detector samples. The existing selectable rise and decay constants are simulated. Voltage sensor gain can be varied separately from current gain. A missing detector sample yields unknown and can suppress the model's output when require_rf_sample is selected. Use observe_rf before each step. A reported quiet state never grants PA permission. Board hard cut clears the virtual supply immediately.

The separate C diagnostic is opt-in through the local guest mailbox. It samples temperature channels, exercises CPU1 SPI1 P0/P1 writes, sets CPU2 RF0 direction with standby preloaded, reads AN1/AN2 and tests the 0x21 expander latches while leaving both ports as inputs. The test words are arbitrary loopback data. It does not drive a fan, select physical expander loads, switch the PA on or implement a deployable hardware driver. Normal guest operation retains its legacy ADC contract.

Both implementations started from identical synthetic settings with the standby start bit set. We compared edge order, final polarity, packet count, payload and first matching ADC packet. All 222 phase endpoints matched the final ADC payload. The diagnostic sent 240 reports in the 600 ms feedback interval against five stock reports. The 480/22 pair appeared at 1.5 ms on all guests and 180–180.5 ms in the originals for that phase alignment. This latency is not a universal polling interval. The guest remains inhibited during OPERATE/PTT, so the mismatches in RF1 and RF0 are expected. Match flags indicate agreement on the named dimension only.

### Repeat locally

Use absolute FW and OUT paths, the native Lab runtime and guest build prerequisites. Only the first command group requires original application packages. Reports below are scratch outputs.

```sh
python experiments/supply_probe.py "$FW" "$OUT/supply.csv"
python experiments/supply_probe.py "$FW" "$OUT/paths.csv" --paths
python experiments/supply_probe.py "$FW" "$OUT/tune-edges.csv" --tune
python experiments/supply_probe.py "$FW" "$OUT/off37.csv" --off
python experiments/supply_probe.py "$FW" "$OUT/released.csv" --off --released
python experiments/supply_sites.py "$FW" "$OUT" "$OUT/sites.csv"
python experiments/wake_paths.py "$FW" "$OUT/wake.csv"
python experiments/wake_paths.py "$FW" "$OUT/wake-late.csv" --late
(cd c-lab && python simulator/supply_compare.py "$FW" "$OUT/standby-paired.csv")
python -m unittest test_supply_logic test_interlocks test_pa_supply
(cd c-lab && python -m unittest test_supply_guest test_interlocks)
```

The unit tests read the published reference tables. Regenerating scratch CSVs does not overwrite them.
