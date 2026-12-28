# EEPROM, recovery and standby metering across 37 SPE builds

[Later hardware, timing and calibration findings](PHYSICAL-37.md) supersede the preliminary component identification and single-page timings below.

**Keep the undo journal separate.** The largest current layout needs 7,552 bytes. No tested application establishes that this much spare EEPROM exists on a production board. Startup Lab uses an independent virtual device. Never pass the simulator's auxiliary address to an amplifier driver. It wraps to address zero.

This study covers six PK1, thirteen PK2, thirteen PK3, four PK4 and one PK5 package labels. These are not necessarily 37 distinct binaries or boards. It excludes the older 1K-FA. All work was offline. No amplifier, programmer or external serial port participated.

## Original CPU1 EEPROM driver

The audit executes the original MIPS buffer preparation up to the first helper call. All 1,320 header and payload checks passed across byte reads, byte writes and the available page-fill implementations. The control byte for the address phase is 0xA0 OR ((address >> 14) AND 14). The next two bytes are bits 14..8 and 7..0. This gives eight 32 KiB windows, with seven-bit I2C addresses 0x50 through 0x57. The read path starts with the same address phase. Address bit 18 is discarded. At 0x40000 the header is A0 00 00, identical to 0x00000.

| Logical range | Evidence | Recovery decision |
|---|---|---|
| 0x00000-0x07FFF | Factory data, identity, calibration and some controls. Profile-dependent identity at 156 or 179 decimal. | Preserve |
| 0x08000-0x0FFFF | CAT, SET, antenna selections, other records and reset targets. Assignment grid starts at 0x8001 on profile 24 and 0x8100 elsewhere. | Preserve |
| 0x10000-0x17FFF | First ATU scope | Preserve entire window |
| 0x18000-0x1FFFF | Second ATU scope | Preserve entire window |
| 0x20000-0x3FFFF | Driver can encode these windows. No access observed during the sampled startup and standby workload. | Physical presence, aliasing and ownership unknown |

Scopes are inputs on 2K-FA and banks on the smaller profiles. The table lists examples, not an exhaustive allocation map. CPU2 had no matching packing routine and made no observed EEPROM transfers during the paired standby runs. This does not rule out a different driver or other storage. The highest observed address during that workload was 0x1280E. All eight simulated windows exist by construction. They tell us nothing about ACKs from unpopulated physical addresses.

In 36 builds the original reset loops issued 512 calls per bank, each for 64 bytes of FF. The trace intercepts the fill function at entry and separately verifies its payload generation. It measures requested writes, not electrical completion. On 08_06_26_A_V3.pk2 the writer, fill and reader are at +3E88, +3F84 and +40A0 relative to 0x9D000000. The two calls are at +19200 and +1922C. Even addresses between tuning records are reset targets.

On 17_05_11_A.pk1 the corresponding block at +EBF8 through +ED40 instead issued 59 byte writes of FF, including 0x8001-0x8028. The raw address list is in map.csv. No equivalent 64-byte fill routine was found there. This does not establish that every other reset path preserves tuning data.

## Replacement firmware and timed writes

The journal reserves two 64-byte pages for the header and commit marker plus one backup per distinct page of the compiled editable map. The smallest layout has 89 pages, requiring 5,824 bytes. The reference 1.3K-FA build has 104, requiring 6,784 bytes. The PK5 fixture has 116, requiring 7,552 bytes. An 8 KiB store would fit the current map with 640 bytes remaining. The compiled ceiling of 128 target groups would instead need 8,320 bytes. The current simulated auxiliary device is 32 KiB. Repeated marker writes would require an endurance assessment before any real design.

The continuous replacement pair now uses the same asynchronous CPU1 journal for automatic and manual matches, persistent antenna selections, front-panel settings, scoped restores, dashboard edits and LAB3. The bridge collects a candidate from the existing editors or guest scratch image, restores the base view and proposes a bounded logical span. CPU1 applies masks, saves dirty originals, arms the marker, writes and verifies targets, then clears the marker. Only a complete transaction publishes the new workspace generation. The lab editor waits for completion while both processors advance. Ordinary ANT switching remains volatile. No change means no program cycle. Standalone editors and the original vendor I2C model retain their own timing.

The model uses 400 kHz, 64-byte pages, 5 ms programming, ACK polling and readback. The [24LC256 reference](https://www.microchip.com/en-us/product/24LC256) is a timing example. The installed part number is unknown. Each tested one-page change took 56 simulated ms including journal work, excluding search, menu navigation, serial transfer and subsequent display settling. Multi-page saves cost more. The manual save path accepts the already keyed condition where the profile requires it. It does not authorize keying a transmitter.

## Startup and interlocks

1. If pending physical pages exist, a separate early CPU1 instance checks the marker and validates the recovery record before loading the normal pair. CPU2 is absent in this early phase. An RF sample, held PTT supplied by a brownout or watchdog reset, or protection fault inhibits recovery. Retain the workspace and reopen with a quiet simulated input. No physical input is sampled.
2. The regular pair validates the profile identity against the measured fixture table, audits settings and configures CPU2. Two peer health reports, healthy protection inputs and a valid settled route are required before operation. An accepted erased identity such as 255 on some fixtures is a simulator convention, never proof of a real hardware series.
3. The lab status field selftest is a bit mask. 1 indicates unknown identity, 2 settings or serial configuration unavailable, 4 waiting for the peer, 8 fault or protection input and 16 interrupted early recovery. Check mode and route readiness separately. A zero mask alone does not permit RF.
4. Unified CPU2 expires a missing CAT frequency after 1,245 ms without a valid decode. A separate valid counter or explicit override can still supply frequency. This uniform timeout is replacement policy. Original applications vary.

The 37-profile checks key a 25 W standby stimulus, request an antenna change and move from 14.050 to 7.100 MHz. They check that antenna and matching contacts stay put while keyed, PA power and bias stay off and routing resumes after release. Separate cases exercise CAT-only loss, duplicate antenna assignments, unknown identity, automated and manual tuning, front-panel CAT save, persistent selection, RF arriving during recovery and a brownout with RF already present. Each profile also tests a torn serial target page and loss of the final acknowledgement. A torn target recovers the previous image. An already cleared marker retains the new image. These are selected fault points, not every brownout waveform or instruction boundary.

## Original standby RF path

The [SPE 1.3K-FA third-series manual, page 13](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.3.0.Third.Series.pdf) describes exciter-only standby transmission with tuner and antenna functions active. The paired tests used original CPU1 and CPU2 with OPERATE clear, PTT asserted and controlled ADC inputs. All 37 showed RTX power. The reference 1.3K-FA LCD gave the following readings with AN1=22 and AN3=43.

| AN0 | AN2 | RTX W PEP | Radio-side SWR | Antenna SWR |
|---:|---:|---:|---:|---:|
| 111 | 155 | 23.0 | 1.27 | 1.84 |
| 160 | 155 | 47.8 | 1.18 | 1.84 |
| 160 | 225 | 47.8 | 1.18 | 1.51 |

All 37 showed increased watts with the AN0 step and unchanged watts with the AN2 step. At AN0=111 the displayed values ranged from 21.4 to 42.2 W. A separate rising staircase with AN2=40 and both reverse inputs zero first displayed nonzero watts at AN0=7 for all six PK1 labels, 11 for profiles 9, 11 and 20, and 8 for the other 28. These are counts in synthetic boot fixtures, not sensitivity in physical watts. The staircase holds each value for 365 simulated ms. LCD refresh, calibration and detector noise can affect the observed transition.

The isolated conversion replay covers 68 fixtures in both OPERATE states. For antenna SWR, average two samples per envelope, multiply by the corresponding percentage and truncate after dividing by 100. Below 21 compensated forward counts the result is unavailable. Otherwise compute 100 times the sum divided by the difference, rounded down. A nonpositive difference produces 9999 before any alternate-path clamp. The raw forward threshold is 13-21 counts depending on gain. A zero reading below the floor must never be shown as a perfect match.

| Profiles or series | Standby F/R percent | Operate F/R percent |
|---|---|---|
| 9, 11 | 100/100 | 100/100 |
| 24, 26 | 150/100 | 150/100 |
| 4, 5, 10, 27 | 135/100 | 150/100 |
| 29_04_25_A_T.pk4 series 1 | 163/170 | 163/130 with AN0 |
| 29_04_25_A_T.pk4 series 2 | 165/90 | 163/85 |
| June PK4 series 1 | 165/70 | 163/70 with AN0 |
| June PK4 series 2 and tested PK5 | 100/33 | 100/33 |
| Remaining fixtures including March 2025 Taurus | 100/108 | 100/111 |

Forward normally uses AN2 and reverse uses AN3. The two AN0 substitutions clamp at 549 hundredths. The April Taurus correction is implemented in the original-firmware stimulus model. The replacement virtual PA remains a simplified plant. Individual calibration, analog noise, clipping and board wiring have not been measured. No PEP calibration from these fixtures should be applied to an amplifier.

## Reproduction and data

From tools/startup-lab with the normal dependencies and the sibling menu-lab directory on PYTHONPATH, substitute a local private package directory for LIBRARY. Use an empty temporary directory for RAM. Keep the generated RAM and vendor files private.

```text
python experiments/standby_probe.py LIBRARY standby.csv
python simulator/detector_fixtures.py LIBRARY - - - - RAM
python experiments/antenna_audit.py LIBRARY - - - - RAM detector.csv
cd c-lab
python storage_audit.py LIBRARY map.csv
python -c "from build import build; build(True)"
python check_storage.py
python check_cuts.py
```

Use absolute paths. The last two commands emit one JSON record per profile. map.csv includes relative routine offsets and journal budgets. standby.csv contains LCD text and cumulative counts of distinct observed addresses by window. detector.csv records the isolated conversion results including P1 fixture values. For PK1 the historical fixture filename column uses byte 156, not the device identity at byte 179. See JOURNAL.md for the transaction format and limits.
