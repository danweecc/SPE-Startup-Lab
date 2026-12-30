# From the directional couplers to the LCD and PA inhibit

> **Simulation limits.** The [hardware models](README.md#how-to-interpret-the-results) have not been validated on physical amplifiers. Use the estimates to test firmware behavior. They cannot establish calibration values or safe operating limits.

[Power meter calibration, verification procedure and protection thresholds across 37 builds](POWER-CALIBRATION.md)

[Hardware index](README.md) · [Per-pin table](wiring.csv) · [Detector trials](chain.csv) · [Identity sweep](rf-ident.csv) · [Protection trials](pa-full.csv) · [Fan trials](fan-matrix.csv)

All 37 stock CPU1/CPU2 pairs ran offline at the lab's 40 m setup. This includes six 2K packages and 31 smaller builds including 1K Taurus. The earlier non-Taurus 1K is outside this study. The experiments supplied ADC counts, input levels and capture flags directly. This separates firmware decisions from the simulator's assumed RF plant. It does not measure physical shutdown speed, photo-coupler delay, detector linearity or safe operating limits. No amplifier, real EEPROM or serial device was used.

## Two RF sampling planes

The [2011 2K drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) show the filter board meter on PDF page 27, the antenna-side meter on page 10 and the ATU shunt on page 35. Pages 6, 8, 14, 15 and 18 follow the signals into CPU1. With the tuner inserted, the PA sees the transformed load while the antenna detector sees the load on the other side. A good PA match can coexist with high antenna SWR. Reusing one SWR value for both loses this distinction.

Page 33 (SCE-PE000085) shows the L-SWR pickup, two 1N34 rectifiers, 220 pF and 10 nF filtering, separate trims and unequal divider resistors (30.1 and 14.7 kΩ). At the drawing's 90 W reference the respective forward and reflected settings are 0.6 and 0.9 V. They are separate calibration points. The raw ADC ratio would therefore be misleading. The smaller boards' coupling factors and diode curves are unverified. See [analog response estimates](../simulator/detector_audit.py).

| CPU1 pad (pin) | 2K reference | Evidence from stock applications |
|---|---|---|
| RB0 / AN0 (25) | PD1 | PA forward mean and maximum, PA SWR, extra fast sampling, some Taurus antenna calculations |
| RB1 / AN1 (24) | PR1 | PA reverse mean and extra fast sampling |
| RB2 / AN2 (23) | PD2 | Normal antenna forward mean |
| RB3 / AN3 (22) | PR2 | Antenna reverse mean |
| RB4 / AN4 (21) | PW_IN_PEP | Separate mean and maximum for input drive |
| RB5 / AN5 (20) | TEMP1 | Temperature path, compensation and fan demand |
| RB8 / AN8 (32) | PD1_PEP | Analog peak channel, averaged by CPU1. Separate conversion on June V3 |
| RA14 / INT3 (66) | /PW_IN_PROT | Active-low drive fault |
| RA15 / INT4 (67) | /SWR1_PROT | Active-low PA mismatch fault |

The pin names describe available functions. They do not imply that stock firmware enables external interrupts. The analog sheet includes TLV271 stages, diode networks and 74HCT14 logic. Its “SWR >2.5” marking belongs to the hardware branch. The independent software thresholds and persistence tests are described in [protection](../docs/PROTECTION.md). The simulated pin experiments do not establish the real comparator's trip point.

## What becomes PEP?

[Acquisition offsets](acquisition-sites.csv) · [Isolated pulses](isolated.csv) · [Reverse-order hold test](split.csv) · [40 m calibration and temperature bins](../evidence/meter-37.csv)

The [scan timing](ARMING.md) gives roughly one main scan per simulated millisecond. CPU1 accumulates seven means and two maxima per 96 scans (128 in May 2011 2K). In the identity CSV slots 1–9 are max AN0, max AN4, then mean AN0, AN1, AN2, AN3, AN4, AN5 and AN8. In May 2011 the max AN4 moves to slot 6, after the first four means. The offsets below are hexadecimal from CPU1 application base 0x9D000000 in June 2026 V3 pk2.

* +39D8…+3B64 collects the samples. +3ACC/+3AD0 store the maxima. +165B8…+16664 accumulates detector means over two blocks and shifts by one. The peak and mean paths can legitimately disagree.
* +166BC…+167A4 scales mean AN8, squares it and applies a coefficient and indexed correction. It stores two values at GP−7E34 and GP−7E2A. The [follow-up](ANALOG.md) traces the gain display on the 2K and explains the limits of the evidence on smaller boards. +16808…+16894 processes mean AN0 and +168AC reads max AN0.
* For the reference fixture the squared conversion is `((N * 10000 // 310) ** 2 // 10000) * coeff // 1000`. Apply the operating RF percentage then the temperature factor in thousandths with integer truncation. See [the per-build conversion](../simulator/power_pickoff.py) for standby differences. The CSV's average_dW and peak_raw_dW are internal halfwords at the addresses historically called pa_result and standby_result. The latter also changes with the peak in OPERATE. Neither field alone is the final LCD string. Squaring a mean envelope does not yield true average RF power for arbitrary modulation.

With AN0/1/2/3/4/5/8 = 180/36/240/48/100/75/320, each stage lasted 960 ms. Alternating AN0 between 100 and 260 every 8 ms kept its mean at 180. The PA OUT row changed in **37/37**, while both SWRs and the mean-path result stayed constant. Alternating AN4 between 50 and 150 alone or changing AN8 to zero before the high peak changed that row in **0/37**. For November 2021 B V3 pk2 identity 13 the mean result stayed at 581 deciwatts, raw peak rose from 599 to 1252 and the LCD went from 58 to 121 W pep.

Order matters. With the high peak first, all 37 still showed a changed row at the end of the following 960 ms AN4-only stage even though the raw peak had fallen. Two still differed at the next endpoint (July 2018 pk2 and March 2016 pk1). The experiment brackets display persistence, without establishing an exact decay timer. Model the detector, digital maximum and LCD hold separately.

## SWR and hardware identity

[Stock tuner and LCD comparison across 38 builds](STOCK-SWR.md)

In the June V3 example, for the ordinary operating path, PA forward F = AN0 × 163 // 100 and reverse R = AN1. Antenna F = AN2 and R = AN3 × 111 // 100. Standby substitutes 165 and 108. Below the relevant forward floor the result is zero. Otherwise the ratio in hundredths is `100 * (F + R) // (F - R)` when F exceeds R, with 9999 for a nonpositive denominator before any path-specific cap. Use corrected envelopes, not watts. The [antenna implementation](../simulator/antenna_detector.py) includes a floor of 21, integer truncation and a 549 cap on the alternate path.

The [second PA sampling path](fast-sites.csv) collects 32 AN0/AN1 pairs. The branch constants are 47 calls and a scaled forward floor of 26 on 31 smaller packages, 47 and 21 on five 2K builds, 42 and 21 on May 2011 2K. These are routine calls, not elapsed milliseconds. June V3 +CC18…+CD70 writes a distinct result at RAM 0x316, separate from the main 0x344 PA and 0x342 antenna words. A replacement tuner should preserve this distinction.

[Identity experiments](rf-ident.csv) used disposable EEPROM byte 179 on pk1 and 156 elsewhere (decimal). The 117 accepted build/identity pairs matched the antenna model at the test vector in both modes. March 2025 Taurus identity 62 showed Wrong Firmware even after 10 seconds. This is a compatibility observation for this fixture only. The calibration column records loaded virtual RF, I and V fields where available. Real trims remain unit-specific.

| Family or example | OPERATE antenna F and R scaling | SWR for the test vector |
|---|---|---|
| Common smaller board | AN2 × 100%, AN3 × 111% | 1.56 |
| October 2015 and July 2018 pk2 | AN2 × 100%, AN3 × 100% | 1.50 |
| Six 2K | AN2 × 150%, AN3 × 100% | 1.30 |
| April 2025 Taurus 61 / 62 | AN0 × 163%, AN3 × 130% / AN2 × 163%, AN3 × 85% | 1.53 / 1.22 |
| June 2026 Taurus pk4 61 / 62 | AN0 × 163%, AN3 × 70% / AN2 × 100%, AN3 × 33% | 1.25 / 1.13 |
| June 2026 Taurus pk5 100 | AN2 × 100%, AN3 × 33% | 1.13 |

The 2024 and March 2025 Taurus 61 tests followed the common path. In the independent one-channel tests only April 2025 and June 2026 pk4 changed antenna SWR when varying AN0 alone. Hardware identity and operating state belong in the simulator profile alongside the package.

## PA feedback and protection decisions

[518 keyed trials](pa-full.csv) · [Supply calculations](SUPPLY.md) · [Current comparator replay](../docs/RAILS.md) · [RF0 polarity](INTERLOCKS.md)

CPU2 averages AN1 (VPA) and AN2 (IPA) over 128 samples and sends them in SPI type 02 bits 9:0 and 25:16 respectively. CPU1 calculates tenths of a volt with `((7820*N+5000)//10000)*gain//1000`. For count 480 the reported range was 373–379. The pre-display current formulas from the earlier replay predict the observed high-current endpoints on all builds. Conventional `(8064*N+5000)//10000` gives 202 at 250. Taurus `max(N-512,0)*8695//10000` gives 250 at 800. These internal current units precede the final display calibration.

Each case restored a common keyed snapshot and ran 4.5 simulated seconds. The normal vector was 180/8/180/8/100 on CPU1 AN0–4 with AN8 zero, CPU2 AN1 = 480 and AN2 = 20 or 530 for Taurus. RF1_ms is the first observed CPU1 RF1 high, sampled at step boundaries. RF0 is the **final** CPU2 bit. The first warning text sampled at 50 ms intervals is sometimes incomplete. The RF1-positive trials also showed a warning. These outcomes are specific to the stimulus, initial state and duration.

| Change | RF1 high | First observation, simulated ms |
|---|---:|---:|
| Normal, V alone at 0 or 900, high I alone with forward RF | 0/37 each | — |
| /PW_IN_PROT low | 37/37 | 81–1014.5 |
| /SWR1_PROT low | 35/37 | 30–1114 |
| AN1 reverse raised to 110 or 160 alone | 10/37 each | 177.5–1142 |
| AN1 = 160 and /SWR1_PROT low | 37/37 | 30–1140.5 |
| Both forward channels zero, normal current | 0/37 | — |
| Both zero, high current at V counts 0, 480 or 900 | 34/37 each | 3166.5–3186.5 |

* **Drive and mismatch branches.** The [earlier event replay](../docs/PROTECTION.md) associated drive with mask 02 and SWR with mask 01. July 2018 and October 2015 pk2 needed the combined stimulus here. At AN1 = 160 alone neither responded. With the pin also low RF1 rose after 1140.5 and 1127.5 ms respectively. The combined case reversed the final RF0 relative to control on every package. The 2K and smaller peers have opposite normal levels.
* **Delayed current-versus-forward branch.** The earlier replay found an internal current threshold of 120, forward below 11 and a 3000-count interval in the common path. October 2015 pk2, May 2011 pk1 and March 2016 pk1 gave no RF1 indication in this test. The same three retained the control RF0 endpoint. The different 1K Taurus result compared with the earlier [RF0 test](INTERLOCKS.md) used a different current stimulus. Do not infer a universal overcurrent or voltage cutoff.
* **Limits.** low_V and zero_V_only repeat the same input. The zero-forward cases leave drive and reverse inputs present deliberately. Longer software timers, alarm history, thermal derating, other gates and physical analog shutdown remain separate. An absence of RF1 in this window cannot establish continued RF output. Do not reproduce these fault injections on an amplifier.

## Cooling and capture feedback

[629 stages](fan-matrix.csv) · [PWM writers and group assignments](BOARDS.md) · [Supply fan candidate RG13](ROUTING.md)

CPU1 AN5 stepped from 75 through 105, 135, 160, 190 and 210 and back through 160, 120 and 75. CPU2 AN0 and AN8 stayed at 75. At the hot checkpoint each independent 4.8 s replay supplied capture flags every 10 ms, withholding just one source. This tests interrupt processing without simulating the capture waveform or rotor speed.

| Omitted source | Final SPI 07 low byte, all 37 | OC1 and OC2 change relative to control |
|---|---|---|
| None | 1F | baseline |
| CPU2 IC1 / RD8 | 1E | +36 each on nine builds |
| CPU2 IC2 / RD9 | 1D | +36 each on the same nine |
| CPU2 IC3 / RD10 | 1B | +135 each on the same nine |
| CPU2 IC4 / RD11 | 17 | +135 each on the same nine |
| CPU2 IC5 or CPU1 IC2 | 1F | unchanged |

The nine were October 2024, April and June 2026 pk2, July 2025 and June 2026 pk3, March and April 2025 and June 2026 pk4, and June 2026 pk5. Their OC1/2 register counts went from 305 to 341 or 440. The other 28 showed the same four status-bit changes without a different PWM endpoint. No warning was sampled. Bit 4 is [remote sense](ARMING.md), not fan 5. On the reference drawing FAN5_SPIN goes to CPU1 RD9. The [follow-up](ANALOG.md#cooling-and-capture) corrects IC5 dispatch and traces the 2K supply fan circuit. RG13 was high in 30 hot controls. OC counts cannot be converted to RPM without motor and driver information.

## Motherboard inspector

Open **Memory → Motherboard inspector** in the front panel with a recognized stock pair. Filter by pad, signal, CPU or expander address. Select a row for the complete fields. Compare RB0 and RB8 while changing the virtual ADC inputs. The 2011 net is a reference across models. IN is the supplied virtual digital input. LAT is the latch even if output drive is disabled. An asterisk marks live expander direction. Analog inputs show the ADC stimulus.

[Direction and writer offsets](pin-sites.csv) are a stock I/O survey covering startup, LCD, antenna, band, operate, both PTT inputs and input selection. GPIO PC entries are instructions that changed a latch while configured as an output, relative to each application base. ADC entries identify the conversion request. Blank entries include unobserved paths and expander writers. Direction without an asterisk summarizes observed TRIS settings. The history samples on a 250 ms host UI timer and timestamps with simulator time. Short pulses can be missed. Closing the window removes the observer. It never changes register contents or reads a hardware FIFO.

## Reproduction

From the project directory with the native simulator environment and a private package directory, use a separate output folder for scratch files. No package bytes are in the CSVs. The final command checks the published evidence without firmware.

```text
python experiments/rf_chain.py FIRMWARE chain.csv
python experiments/rf_chain.py FIRMWARE pa-full.csv --guards
python experiments/rf_chain.py FIRMWARE fast-sites.csv --sites
python experiments/rf_identity.py FIRMWARE rf-ident.csv
python experiments/rf_identity.py FIRMWARE isolated.csv --isolate
python experiments/rf_identity.py FIRMWARE split.csv --hold
python experiments/fan_matrix.py FIRMWARE fan-matrix.csv
python experiments/pin_sites.py FIRMWARE pin-sites.csv
python -m unittest test_rf_chain test_remote_arm test_supply_logic test_interlocks
```
