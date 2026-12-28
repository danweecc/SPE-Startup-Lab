# Can recovery share the amplifier EEPROM?

Follow-up results for the 299 computed writes, persistent journal and stock handoff are in [Reversible U3 journal](REVERSIBLE-37.md).

**It fits in the simulated address space. Physical ownership remains unverified.** Keep the normal journal separate. No stock application was patched and no amplifier was accessed. This is an offline experiment, not an address assignment for hardware.

The [2K drawing, page 18](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) and [24LC256 specifications](https://www.microchip.com/en-us/product/24LC256) support four 32 KiB parts with 64-byte pages. See [board evidence](PHYSICAL-37.md) for wiring and population limitations. U2/U3 here are logical labels carried across compatible drivers. Later boards and other models may differ. The corpus contains 13 PK2, 13 PK3, six PK1, four PK4 and one PK5 packages. The original 1K-FA is outside the PIC32 corpus.

## Original firmware

Ten paired runs per build. We traced the byte-read, byte-write and available page-fill driver entries, recording the address argument and return PC minus eight. Counts include repeated reads and same-value writes. The per-run totals match the emulator's EEPROM bus counters including upper windows and 64-byte fills. No CPU2 EEPROM traffic appeared. This check covers the modeled bus. It cannot find an unmodeled controller, manufacturing tool or absent bootloader.

| Logical part | Range | Reads | Writes | Largest unclassified interval | Whole pages in interval |
|---|---|---:|---:|---|---:|
| U2 | 0000-7FFF | 74,320 | 19,795 | 00F5-7FFE | 507, 0100-7FBF |
| U3 | 8000-FFFF | 87,700 | 12,109 | 8248-FFFF | 502, 8280-FFFF |

All addresses are hexadecimal. Upper windows accounted for another 2,360,949 byte operations. U4/U5 are excluded from placement because of tuning memories and reset activity. Across models, 557 distinct lower addresses have evidence from the runs, immediate arguments, existing settings masks, calibration and prior maintenance maps. That union deliberately over-reserves entries even where a specific build differs.

### What touches the edges

* In 08_06_26_A_V3.pk2 the display editor writes active backlight at 7FFF and contrast at 8000. Both boundary pages must be excluded. See [long presses](../docs/LONG-PRESSES.md) for saved defaults. The 2011 2K antenna table instead starts at 8001. Later assignment tables start at 8100.
* On the same June build the alarm-page maintenance chord reaches the indexed 004C, 0050 ... 0070 writer at CPU1 offset 7A1C and calibration at 805F. The mere presence of an alarm screen does not make its actions safe. Ordinary history clear and maintenance are separate traces. Hidden acceptance may set a persistent flag. Use disposable images only.
* The boot loop at 95CC reads triples from 8200 with per-byte range checks and RAM defaults 20, 40 and 60. The loop bound comes from RAM. The local shutdown trace writes a subset starting at 8200, including the first byte of each triple at EA78. REMOTE ON can block normal OFF. The separate local shutdown fixture releases the simulated remote line. A startup-only trace would miss the writes.
* Normal includes ANT, POWER, both inputs, CAT, DISPLAY, SET and an OFF attempt. Other fixtures cover reset, two standby maintenance attempts, fault injection, alarm-page clear and maintenance, LCD adjustment, local shutdown and hidden entry. A scenario name identifies the stimulus. Some builds reject or ignore individual actions. Lower-address traffic appeared during the reset and local-off phases on 37 builds each, bulk on 33, clear and LCD on 35 each and hidden on 34. The two standby maintenance attempts produced no separate lower traffic after boot.

### Limits of the census

Of 10,274 direct jump/call instructions targeting the known drivers, 8,978 matched return sites in the runs including upper windows. This includes 3,486 of 3,561 reads, 5,420 of 6,641 byte writes and all 72 fill sites. The remaining 75 reads and 922 writes have candidate immediate arguments from a short local instruction scan. This scan is a hint, without control-flow proof. **299 further byte-write sites have no observed or simple constant address.** There are also 30 observed return sites without a direct matching jump, consistent with wrappers or tail calls. Return PCs alone cannot uniquely identify a tail jump.

For example June PK2 has eight unresolved sites. BB88, BBAC and C044 require tracing indexed memory paths. E33C uses 0030 plus a selected byte. 13C90, 13F98 and 1416C reload computed stack arguments. 14638 follows a selection including 80A4/80A5. Nearby constants in unresolved.csv are for review only. The hardest cases by count are 31_07_18_C_15s.pk2 and 11_10_17_C_3s.pk1. Even a previously seen site may compute another address on other inputs. No completeness claim extends to unused modes, invalid indices, all board series or future releases.

## Candidate placement and recovery

The test-only shadow128.py translates CPU1 page requests into a single disposable 131,072-byte array. It rejects out-of-range and overlapping target accesses. The guest uses its existing logical port. The test mirrors only application pages into the host snapshot and reconstructs pending pages on recovery. It does not model retention of stale scratch after a clean host publish. The selected start C000 is page aligned and leaves considerable distance from known activity. No row of cells.csv intersects either placement.

| Layout | Candidate | Pages | Cut cases | Additional interruptions during recovery |
|---|---|---:|---:|---:|
| Emergency | C000-C07F | 2 | 888 | 518 |
| Full and rotating short format | C000-E8FF | 164 | 1,665 | 888 |

All 2,553 cases passed exact logical image comparisons across 37 profiles. Every page program was interrupted at zero, a seeded partial prefix and full length. A complete final clear commits. Earlier cuts must recover the prior image. Tests use a CAT baud change and a selected three-byte ATU change, plus a combined rollback for the full format. They do not exhaust all byte patterns, ATU locations or full-size restores. Prefix tears cannot represent every brownout failure. The separate auxiliary emergency run repeats the same 888 cases and is excluded from the combined total.

Emergency mode requires one mapped target page and up to 40 changed bytes. CPU1 rejects larger requests before programming. A three-byte ATU entry straddling a page may require full mode. The two pages hold a CRC-protected undo record with bitmap and a separate marker. A single fixed marker wears faster than rotation. This mode is for experiments. Do not use it as a substitute for full backup. The production question still requires independent board-specific dumps, service/update-path evidence, backing-store identity and alias checks, power-failure characterization and a tested way to restore the original state.

## Detector and LCD

Plant(calibrated=True) selects the inverse reference pickoff. It uses the measured 40 m fixture for the CPU1 hash and a nearest-count search with saturation. It leaves live guest trims independent. Reference curves are fixed at the captured LOW or MID setting. They are not measurements on other bands, on another board or at arbitrary power settings. Temperature uses sampled bins. Reverse voltage retains the previous ratio model. Do not combine with a custom detector.

For ADC count a, compute q = floor(a * 10000 / 310), then b = floor(q squared / 10000). Forward tenths of a watt are floor(b * K / 1000), K = 250 for PK1 and 178 otherwise. PA applies RF percent then temperature per mille with integer truncation. Standby uses a separate gain. The 2011 PK1 renderer uses successive 110 and 120 percent factors in this fixture and subtracts reflected power upstream. The inverse is for forward power into a matched load.

Original CPU1 arithmetic replay at 5, 25, 50 and 100 W, using standby at 24 C and PA at 24, 36 and 48 C, recovered the predicted quantized values with at most 0.5 W difference from demand. In paired standby runs 25 W produced 24.9-25.3 W on the actual guest LCD. AN4 at 0, 84 and 160 counts left all 37 standby readings unchanged.

The 2K drawing distinguishes PW_IN_PEP from PD1_PEP. Tagged RAM samples distinguish AN4 peak and mean from AN0. All six PK1 applications also compute floor(b * 280 / 10000) from AN4 peak, verified by executing the conversion at five inputs. The result is at 02EA on four, 0286 on 2011 and 02D2 on 2016. No direct GP-relative halfword read of that result was found. All builds read the mean. The other 31 lack a direct peak halfword reader in this scan. Indirect use remains possible. Do not infer calibrated exciter watts from the constant alone. The replacement panel uses the separate synthetic RadioALC voltage law at virtual register 151. Its input indication is a model, independent of PA output.

CPU1 paints SET, CAT, edit, confirmation and manual trim in foreground scan lines. SET advances, arrows select, DISPLAY backs out. Manual L/C keys display unsaved values and available SWRs. In the replacement simulation DISPLAY while idle discards a trim. TUNE requests save subject to the existing interlocks and profile-specific PTT rule. See the PNGs in the results archive. These are replacement interface images.

## Reproduce

From tools/startup-lab/c-lab with the normal project environment and a fresh output folder. Keep full raw traces and memory snapshots private. Use the same catalog order.

~~~text
python -c "from build import build; build(True)"
python access37.py PRIVATE_LIBRARY trace.jsonl
python access_map.py PRIVATE_LIBRARY OUT trace.jsonl
python powercuts.py --emergency
python shadow128.py
python panel_samples.py OUT
python unified.py disposable.sqlite --new 7 --emergency --write --graphics
~~~

From tools/startup-lab run meter_fixture.py with PRIVATE_LIBRARY and a private RAM directory, then meter37.py with those two arguments and an output CSV. Run check_pickoff.py with PRIVATE_LIBRARY and another output CSV.

Results include access-summary.csv per build, access.csv by phase and return site, cells.csv by byte, windows.csv by evidence, sites.csv for the driver census and unresolved.csv for follow-up. No row means no evidence in the listed tests. The pickoff and lcd-meter tables separate arithmetic replay from screen readings. cuts.jsonl is auxiliary mode. shadow.jsonl lists emergency and full results in order. No firmware, raw memory or unit backup is included.
