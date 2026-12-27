# CAT frequency, RF counter and exciter power

All tests ran offline. The stock results use the 37 paired PIC32 application images including the 1K Taurus, excluding the original 1K-FA. This experiment does not establish safe hot switching or physical PA operation. Never deliberately create a frequency conflict on a transmitting amplifier.

## Which frequency wins?

**Scope correction.** The 33 versus 4 split below applies to ICOM broadcast frames with the CI-V address disabled. [The CPU1 cache trace](CAT-CACHE-37.md) confirms the row comparison, the input 1 dependency and the different results with explicit CI-V addressing and Kenwood polling.

The CAT report in RAM, the selected band and the actual ATU relay command can disagree. Monitor all three in the simulator. CAT sets the initial receive route. In 33 builds the RF counter changed both the band and ATU memory during TX even when the CAT report was continuously repeated. Four builds allowed a within-band ATU change but kept the CAT-selected band.

| Original application | With ICOM CAT on input 1 | With CAT disabled |
|---|---|---|
| 1.3K 09_11_21_B_V3 and 09_11_21_C_V3 | Stayed on 20 m with 40 m RF | Changed to 40 m |
| 1.5K 28_09_21_A_V3 and 18_10_21_B_V3 | Stayed on 20 m with 40 m RF | Changed to 40 m |
| 1.3K 08_06_26_A_V3 reference | Changed to 40 m | Changed to 40 m |
| Remaining 32 | Changed to 40 m | No additional control in this test |

### Replays and observations

conflict.py boots both applications, installs synthetic L markers, sends ICOM broadcast frequency frames at 200 ms intervals and drives the virtual counter and detector samples independently. The RF test uses input 1, OPERATE and PTT. Each path entry gives CPU1 CAT RAM kHz / band index / relay marker followed by the number of 0.5 ms samples. Counts combine repeated visits to a state. Zero in the CAT RAM field can also indicate expiration. The marker is the low seven bits of the expander command, meaningful only in the seeded range. Band indices 2, 4 and 6 mean 40, 20 and 15 m.

* In conflict.csv, receive and initial TX agree at 14.060 MHz. Moving RF to 14.160 while CAT stays fixed changed the ATU command in all 37 builds. On the reference this was marker 74 to 76. The 1K Taurus reached an unseeded row in this first run. The extended marker set in retune.csv confirms the 14.160 row as 96 there.
* Moving RF to 7.140 MHz then selected 40 m in 33 builds. The reference switched to marker 60 while the CAT RAM cell still read 14060. Stopping CAT for 2.4 seconds, restoring it and changing its report to 21.270 MHz during continuous TX did not alter any final band. All 37 eventually selected 15 m with continuing 21.270 reports after release. Only the 2011 2K had done so at the 650 ms sample. All had by 2.85 seconds.
* In direct.csv the very first RF after keying was 7.140 against 14.060 CAT. The same four exceptions appeared. Removing RF for 1.45 seconds with PTT held, returning RF and then releasing PTT with unchanged CAT for 2.2 seconds preserved the chosen route.
* In retune.csv, repeating 14.060 MHz for 2.3 seconds after release and then reporting 14.061 for 1.3 seconds left all 33 on 40 m. RAM showed 14061 on every build. Reporting 14.160 for 1.3 seconds returned all 33 to 20 m. These samples are consistent with a cached CAT tuning row. They do not establish the exact comparison or a universal timeout.
* none.csv repeats the no-CAT control for the four exceptions plus the reference. All five followed 14.060, 7.140 and 7.160 to markers 74, 60 and 61.

The replacement has a simpler explicit priority. A nonzero LAB route override wins, followed by nonzero simulated counter frequency and then the selected CAT input. In replacement.csv each of 37 profiles followed CAT at 14.060, preferred the supplied 7.140 counter, retained 7.140 when CAT moved to 21.270 under PTT, followed 21.270 after clearing the counter and dropped to zero after CAT expired. The 1,245 ms freshness policy and lack of a stock post-release latch are deliberate simulation differences. Clear the virtual counter explicitly when testing CAT alone.

For remote operation, use CAT to preselect and check the reported amplifier band before keying. Do not assume a repeated CAT frame proves which tuning memory is engaged or that a counter correction protects a mismatched load.

## How stock CPU2 saves power

rx_power.py calls the original UART interrupt's byte handler once per byte with a reconstructed context, and executes the original formatter to its UART enqueue boundary. It does not seed a saved reply. It controls the timer, mode and selected input. Results do not measure actual interrupt latency, scheduling, memory initialization at reset or delivery to a physical radio.

For 08_06_26_A_V3.pk2 the two interrupt calls are at CPU2 offsets 0x37E4 and 0x397C. Both enter 0x2D30. Context offsets are 0 and 0x58. The two stores at 0x3188 and 0x3148 write separate RAM bytes 0x1B6 and 0x1B5. The PC formatters start at 0x48E0 and 0x4A98. See stock.csv for every build. FLEX appears as 0x04FF on 18 builds and 0x05FF on 19.

1. Before a query an unsolicited reply left the zeroed cell unchanged. A standby PC query arms reception. PC073 followed by PC082 saved 73 then 82 without another query.
2. Requesting 31 with the active input enabled issued PC031. The reply PC024 during override did not change 82. A second request issued PC045.
3. Returning to standby issued PC082 once. The next call queried again. Selecting the other side also triggered restoration in the outgoing formatter. A reply between restoration and the next query was ignored.
4. All 7,474 receive and restore trials from 0 to 100 matched. With no new answer the prior 73 survived into another cycle. With deliberately cleared RAM and no answer the formatter issued PC000. This does not prove a real cold boot starts at zero.
5. A short frame and an expired partial frame were ignored. PC150 stored 150 and PC1A2 stored 16. These results explain the stricter replacement validation. No EEPROM save is needed for the tested runtime path.

## Replacement profiles and closed-loop test

Follow [the virtual radio setup](EXCITER-37.md). Start in idle standby, select the matching active CAT profile in the configuration editor and choose the matching power profile under Replacement settings. Save preferences before starting the 9600 baud virtual radio. Power management and drive coupling are opt-in. FLEX remains enabled for queries by its own radio selection. Passive CAT and disabled CI-V do not initiate power management.

| Power profile | Replacement behaviour | Profiles passed on both inputs |
|---|---|---|
| FLEX-RADIO | PC, 0 through 100 | 37 |
| Kenwood TS-590SG | Active Kenwood, PC, 5 through 100 | 37 |
| Yaesu FT-991A | Active FT991/FTDX selection, PC, 5 through 100 | 37 |
| Addressed ICOM CI-V | 14 0A, two packed BCD bytes, 0 through 255 | 18 |

The other 19 lack an address editor in this catalog. The ICOM test used 0x94. A target of 32 maps to 82 and the original raw value is restored without rounding. Profiles model a subset of [Kenwood PC](https://www.kenwood.com/i/products/info/amateur/pdf/ts_590_g_pc_command_e.pdf#page=22), [Yaesu PC](https://www.yaesu.com/FileLibraryF/4CB893D7-1018-01AF-FA97E9E9AD48B50C/FT-991A_CAT_OM_ENG_1711-D.pdf#page=15) and [ICOM 14 0A](https://www.icomfrance.com/uploads/files/produit/not-IC-9700_ENG_CI-V_1-en.pdf#page=5). The simulator does not enforce modulation-specific limits, quantization or every model variant. These additions do not imply stock SPE support.

With drive coupling checked, drive equals the PA drive control times radio setting divided by full scale. Feedback can reduce this further. This linear model is a test assumption. In the profile 7 TX tests a 60 W full-scale input yielded 12 W for setting 20 and 45 W for unchanged 75. The ignored-write and missing-link tests retained 75. Disconnecting after a successful override left 20 after standby. A queued restore is not an acknowledgement. Radio power readback and physical PA protection are independent concerns.

## Bias and protection limits

RF1 high can inhibit bias in the [2K schematic interpretation](BIAS-37.md). RF1 low cannot prove transistor conduction. In inhibit.csv the two original controllers were run with CAT disabled, PTT asserted and an RF counter sequence. AN4 at 0 versus 1023 caused no sampled RF1, pot or ALC-select differences across the 37 runs. This does not demonstrate the absence of a transient or an analog effect.

Separate 50 ms active-low pulses began 520 ms into the 14.060 MHz phase. The test verifies the actual simulated RA14 and RA15 levels. Three early 1.5K builds already had RF1 high (29_07_19_A, 17_04_20_A and E). Of 34 starting low, none raised RF1 following the drive pulse within the remaining 230 ms. Five raised it after SWR. 21_09_22_A_V3.pk2 did so in 30 ms, and 30_09_20_D and 02_12_20_C on both PK2 and PK3 in 61.5 ms. A negative delay denotes no observed transition. These digital samples cannot establish the response time of the separate analog clamp. The replacement models a comparator inhibit and software trip independently. The stock biased analog PA remains unresolved.

## Editing the graphical LCD

Open the browser in a writable idle workspace. Edit record operates on the displayed assignment, ATU memory or independent CAT power row. Edit SET / CAT accesses the configuration fields. Left and Right adjust the selection, SET advances, Previous field moves back, and the ten-step buttons accelerate numeric entry. Choose STORE for a new ATU record or EMPTY to clear an existing one. DISPLAY discards the draft. Save LCD changes commits the whole draft after confirmation. Diagnostics remain read-only.

The host stages edits and CPU1 draws their labels. Configuration goes through guest validation. Configuration and ATU changes use the existing masked journal. Power overrides remain separate preferences. check_editor.py exercised discard, beep, assignment, ATU and power edits with reopen across 37 profiles. Keep a baseline and use [stock export](REVERSIBLE-37.md) for rollback.

## Reproduce in c-lab

Use a fresh results directory and the private firmware library for the stock runs. Enable Python assertions.

~~~text
python -c "from build import build; build(True)"
python rx_power.py LIB results/stock.csv
python conflict.py LIB results/conflict.csv
python conflict.py LIB results/direct.csv --direct
python conflict.py LIB results/retune.csv --retune
python no_cat_control.py LIB results/none.csv
python biased_rx.py LIB results/inhibit.csv
python check_conflict.py results/replacement.csv
python check_radios.py results/radios.csv
python check_editor.py results
python check_viewer.py results --write
python check_viewer.py results
python -m unittest test_link test_exciter
~~~
