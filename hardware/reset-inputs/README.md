# What CPU2 can observe during CPU1 reset

**No independent CPU1 reset indication or input RF detector was identified on CPU2.** The 2011 2K-FA circuit and 45 stock application traces support treating missing fresh commands as a reason to inhibit both exciters. They do not establish that drive has stopped. These are offline findings. Hardware thresholds, timing and contact state remain unqualified.

## The two processors see different signals

The reference is the [36-page 2K-FA schematic exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) with the [recorded fingerprint](../reset-retention/README.md). Page numbers refer to that PDF. Identical pin names on separate processors do not imply a shared net.

| Question | 2K-FA evidence | Implication |
|---|---|---|
| Can CPU2 read CPU1 reset? | Sheets 14, 18, 21 and 26 show separate local MCLR pull-ups, CPU1 JP6.3 and CPU2 JP4.3. CPU2 JP1 carries SPI data, clock, select and grounds. No dedicated CPU1 reset indication is shown. | [Reset wiring](../PIC32-WARM-RESET.md) cannot distinguish CPU1 restarting from a stalled foreground or lost link. |
| Does an SPI interrupt prove CPU1 is running? | CPU2 supplies SPI2 clocks. The master can complete exchanges while the slave is unavailable. | Check advancing intent sequences. Neither clock activity nor a static data level proves liveness. |
| Where does input RF go? | Sheets 31, 15, 17 and 18 take the TR1 sample before K3 to the CPU1 input peak detector AN4, the drive comparator RA14 and the counter chain. | [Detector and counter](../INPUT-SENSING.md) share a pickup. Neither produces fresh CPU1 evidence for CPU2 during reset. |
| Does CPU2 have its own detector? | Sheets 21, 23 and 26 show U17 AN0 TMP2, AN1 VPA, AN2 IPA, AN3 +12 V, AN4 −12 V, AN5 +5 V and AN8 TMP3. RA14 is AL_3KW. | PA current can disappear when bias is removed even if RF is incident on K3. Supply alarms, PTT and temperature cannot certify silence. |
| Can CPU2 force ALC? | Sheets 15, 18, 19 and 21 show CPU1 P0 setting the reference and RG0/RG1 selecting the returns. The CPU2 board routes the analog connections to the radio sockets. | No CPU2-controlled ALC override or readback was identified. Its two inhibit outputs are separate. |

## Stock results

[Register snapshot](config.csv) · [Samples by phase](inputs.csv) · [Decoded sites](pins.csv) · [Raw PORT loads](sites.csv)

| Model | Labels | Observed CPU2 ADC channels |
|---|---:|---|
| 2K-FA | 13 | 0, 1, 2, 3, 4, 5, 8 |
| 1.3K-FA | 13 | 0, 1, 2, 8 |
| 1.5K-FA | 14 | 0, 1, 2, 8 |
| 1.5K Taurus | 4 | 0, 1, 2, 8 |
| 1K Taurus | 1 | 0, 1, 2, 8 |

All 45 showed CPU1 SPI2CON 0xc0008a00 and CPU2 SPI2CON 0x80008a20. CPU2 AD1PCFG was 0xfec0 throughout the keyed snapshot, even where AN3–5 had no conversions. CPU1 sampled AN4 on every label. The 32 smaller packages lack equivalent verified circuit drawings. Unused inputs or alternate board wiring cannot be excluded. The older non-Taurus 1K is outside this catalog.

The [probe](../../simulator/reset_inputs.py) starts the stock pair with the 7.140 MHz input 1 fixture. After startup it observes 30 ms keyed, holds CPU1 in simulated reset for 100 ms and continues for 200 ms after release. Mask sets are sampled every 0.1 ms in those three windows. The start row gives the final mask at the end of startup. During reset CPU2 continued servicing vectors 0 and 31 (timer and SPI2) and sampling AN0 100 times per build. RB15:RB14 remained 01 throughout the three windows in 41 builds. IDs 12, 13, 32 and 33 already had 11 and retained it. This measures output commands. It cannot establish physical mute, pulse absence between samples or contact position.

The direct-load and indexed-call scan identified 629 CPU2 PORT sites across labels. They decode to RF12 and RD14 (PTT), RG15 (remote sense), RE0–7 (parallel band data) and RD12 (capture-related). This workload reached 347 sites. All captured PORT loads matched the scan. Unexecuted sites are retained with zero hits. Indirect accesses beyond the decoder, internal peripheral signals and undocumented hardware are outside this result.

## ALC and relay retention

[ALC replay](alc.csv) applies the [analog loop](../ALC-FEEDTHROUGH.md) to a radio ignoring digital inhibition. Each fixture runs for 100 ms before reset and samples drive at the nominal first K3 edge 7.865 ms later. The three cases keep ALC connected, disconnect it at reset, or leave it absent. They bracket selector behaviour while CPU1 floats. The P0 code is held constant.

All 36 combinations retained drive. With P0=0 the connected 10 W request produced about 8.96 W at the edge. Opening ALC at reset allowed about 10 W. A 5 W request stayed at 5 W, even with ALC connected. These are model outputs for selected conditions. Analog feedback can regulate independently while powered and selected, but cannot be credited as a guaranteed mute.

K3 depends on RD6 through an always-enabled buffer. The [coil transient](../coil-study/README.md) can delay movement but has no silence input. K15's powered expander retains its own command and has no identified path to K3. Delaying the first GPIO write cannot hold an undriven RD6 at a known level. No firmware-only means of retaining both contacts across arbitrary CPU1 reset was found. The [independent latch study](../release-expiry/README.md) is hypothetical. It also failed if RF returned during travel or the independent detector falsely reported quiet.

## Replacement startup

[Store order](boot.csv) · [Reset regression](recheck.csv) · [Startup assembly](../../c-lab/startup.S)

The previous HAL already wrote the desired latch levels before setting directions. AUTO now also preloads LATDCLR 0xc0 (KIN and input select) and LATGSET 3 (both ALC paths inactive) immediately after asserting RF1 and before clearing SRAM. It retains the HAL writes and leaves the relay and selector directions unchanged until normal initialization. This narrows the interval with unknown latch contents. It does not shorten physical reset, drive a floating input, retain a previous antenna selection or keep ALC active.

All 111 cold boots (AUTO, graphics and page-test across 37 replacement profiles) showed RF1 high, RD6 and RD7 low, and RG0 and RG1 high by the 4.5 ms observation point. In 37 keyed immediate resets, [CPU2 permission expiry](../release-expiry/README.md) asserted both inhibits in 2–2.5 ms and EEPROM was unchanged. These tests start from the synthetic reset vector. They exclude the vendor bootloader and physical power sequencing.

For the simulator keep fresh sequenced permission, latched link failure, and separate RF observations. A responsive exciter can still have a decay tail. An unresponsive exciter can continue driving indefinitely. No fixed software delay establishes safe contact movement.

## Reproduction

Use the project Python environment with simulator, experiments and c-lab on PYTHONPATH. Use a scratch output directory. Stock replay needs local packages and the native trace backend. The final test command checks committed evidence without firmware.

~~~text
python simulator/reset_inputs.py results --library PATH_TO_LIBRARY
cd c-lab
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,graphics=True); build(watch=True,autonomous=True,page_test=True)"
python reset_preload.py ../results
python ../tests/qualify_fidelity.py
~~~
