# RF0, PA switching and thermal control across 37 firmware pairs

[80 and 250 ms switching, lost ATU requests, queue capacity and 2K filter model](SWITCH-PERIOD.md)

[USB DTR/RTS, wake sources and PA supply control across 37 builds](SUPPLY.md)

[Hardware index](README.md) · [Switching timeline](ROUTING.md) · [Pin matrix](PINS.md) · [Type 0x23](../docs/SPI2.md) · [I/O comparison](io-gaps.csv)

**CPU2 RF0 tracks a request from CPU1. It is a poor indication of whether RF has actually stopped.** The strongest evidence comes from changing just two bits of the interprocessor message in the emulator, then comparing those results with unmodified switching and fault runs. RF0 here means port F bit zero on the second processor. RF1 and RA7 below are on CPU1.

All measurements used original application pairs, synthetic EEPROM and virtual peripherals. This covers the 1.3K, 1.5K, 1.5K Taurus, 1K Taurus and 2K builds in the collection. The earlier 1K is a different architecture. No physical amplifier was used. Supply discharge, analog protection, bias, RF at the contacts and the electrical destination on each board remain unverified. Do not use these delays as hardware safety limits.

## 1. What controls RF0?

[Peer experiments and CPU2 write sites](rf0-peer.csv) · [Faults and power changes](rf0-faults.csv) · [Switching and thermal traces](rf0-thermal.csv)

With the default fixture all 31 smaller applications went from RF0 high in standby to low in OPERATE. All six 2K peers did the reverse. Changing power and keying three times produced no further RF0 edges. RF0 changed back on return to standby. The isolated ADC tests leave the [PA model](../simulator/pa_supply.py) out of the feedback loop so its assumed enable polarity cannot decide the result.

In the June 2026 V3 1.3K peer, +20D0 extracts bit 6 of type 0x23. +20E8 calls +47E8 and +480C writes the inverted level. A full LATF store can also be about a different pin. The writer column records changes in bit zero. The August 2020 2K uses +1EFC/+1F00 for bits 6/7, +4508 for ordinary RF0 control, and +23BC/+2428/+2494 on the keyed path. Offsets are hexadecimal relative to the respective application base.

### Changing the control field while holding the other message bits intact

Each cell gives RF0 at the end of **receive / keyed / released** (450 / 350 / 350 ms). The test substituted the two bits at CPU2's incoming queue in order 00, 01, 11, 10, 00. The table uses the last 00. These are stateful trials. The control field is shown as bit 7 followed by bit 6.

| CPU2 group | 00 | 01 | 11 | 10 |
|---|---|---|---|---|
| Smaller, 31 | 111 | 000 | 000 | 111 |
| 2K, 2011 through 2020, 5 | 000 | 111 | 010 | 000 |
| 2K, June 2026 | 000 | 111 | 111 | 111 |

On the older 2Ks, 11 produced a fall at 0.5 ms after release in 2011 and 250.5 ms in the other four. That explains why a 2011 capture can look transmit-only. The same build also holds RF0 high in receive with 01. In June 2026, 11 followed an already high output and 10 inherited a running hold. Do not treat 10 as an unconditional enable.

### June 2026 2K release timer

[14 boundary cases](rf0-hold.csv) · [Test](../experiments/rf0_hold.py)

CPU2 +1F88/+1F8C receives the temperature field in bits 23–16. The release path +2544 through +25C4 loads RAM 0x1E8. The measured rate was 2,000 counts per simulated second.

| Reported °C | Initial count | Nominal seconds |
|---|---:|---:|
| Below 30 | 60,000 | 30 |
| 30–34 | 120,000 | 60 |
| 35–39 | 240,000 | 120 |
| 40–44 | 360,000 | 180 |
| 45–49 | 480,000 | 240 |
| 50–59 | 600,000 | 300 |
| 60 and above | 720,000 | 360 |

**At 40 °C or above the timer sticks at one.** +234C through +2378 retain that last count and +24C4 gates release. The output can consequently stay high beyond the nominal duration. At 24 °C the full run was high at 29.8 s and low at 30.2 s. For the other 13 trials we measured one second, advanced the virtual countdown to three counts and ran the actual expiration code. All eight warm cases stayed high and dropped within the subsequent 400 ms at 39 °C. Tests used a substituted temperature byte and field 11. The timer does not imply that the PA stays keyed.

### RF0 and the supply level are separate

In June 2026 V3 1.3K, keyed P1 codes were 95, 175 and 230 while RF0 stayed low. In June 2026 1.5K Taurus they were 95, 195 and 230. June 2026 2K left P1 unwritten and changed CPU2 RG1:RG0 from 01 to 00 and back with RF0 high. The [supply model](../docs/PA.md) should keep a requested level separate from enable and from measured voltage. These codes do not establish volts per step.

### Interband operation

All 13 additive builds temporarily withdrew bit 6 under sustained PTT during 14.060 → 7.140 MHz. In 0.5 ms samples it fell at 92 ms and returned at 416.5 ms. RF0 rose at 92.5 ms and fell at 417 ms, a **324.5 ms** interval. The other 24 kept RF0 steady. The separate [fine capture](route-times.csv) places the dual selection at 223.90–245.00 ms. RF1/RA7 during overlap were 1/0 in six, 0/0 in five and 0/1 in two. K_OUT stayed high and the ALC selection stayed at 2. Bit 6 can therefore change without the operator leaving OPERATE.

### Protection stimuli

Each short trial restored the same keyed snapshot and ran for 1.8 simulated seconds. The driven fixture sets CPU1 AN0–4 to 180/8/180/8/100 and CPU2 AN1 to 480 with profile-dependent AN2. The counts below are builds with an RF0 edge. A blank time in the table means no sampled edge. A warning is sampled separately every 10 ms.

| Individual input | No added drive | Driven | Driven first RF0 edge (ms) |
|---|---:|---:|---:|
| Drive trip | 37 | 37 | 203–1143.5 |
| SWR trip | 15 | 35 | 155–1242.5 |
| CPU1 AN5 = 300 | 26 | 26 | 332.5–477.5 |
| CPU2 AN0 = 300 | 6 | 6 | 415–477.5 |
| CPU2 AN8 = 300 | 4 | 4 | 1297.5–1298 |
| Control, AL high, AN1 = 400/620/1023, AN2 = 1023, link loss | 0 | 0 | — |

AN1 = 0 also gave no edge with drive. The 2015 and July 2018 1.3K peers did not change RF0 on the driven SWR test. The AN0 responders were the six 2Ks. AN8 excluded 2011 and 2016. In every responding driven drive/SWR trial RF1 rose **108.5–273 ms before RF0 changed**. Fourteen ended with RA7 high in each group. Example June 2026 V3 1.3K drive trip: RF1 at 110 ms, warning observed at 170 ms, RF0 at 235.5 ms and RA7 unchanged. These are firmware responses to synthetic inputs. They do not measure external hardware protection latency.

After 400 ms of settling, zero forward samples with elevated simulated current changed RF0 in 33 builds within 4.6 s. The final display showed LOW EFFICIENCY on 23 and POSSIBLE FILTER FAULT on six. The four without an edge were 2015 1.3K, 2011/2016 2K and 1K Taurus. A separate AN5 step to 253 changed RF0 in 22. AN1 = 950 and link loss produced no edges over 4.6 s, nor did removing drive alone over 1.1 s. Other protective paths, persistence requirements and analog feedback may still apply.

## 2. Filter selection and 60 m

[110 distinct ordered pairs, predicted](filter-pairs.csv) · [806 panel steps, observed](filter-observed.csv)

The 31 smaller builds use 0x22. The six 2Ks use a separate decoder. The model writes port A before B, suppressing repeated identical states. The gap family clears each byte before writing its target. The additive family writes the sum first when the words differ. Across the eleven active words only 40 ↔ 60 m produces a carry. The common 0x0080 bit carries into B0, normally used for 80 m.

| Direction | Additive sequence in hex |
|---|---|
| 40 → 60 m | 0080 → 0000 → 8100 → 8180 → 8080 |
| 60 → 40 m | 8080 → 8000 → 8100 → 8180 → 0080 |

All 31 × 13 × 2 BAND steps matched, including repeated selections. On 30 Sep 2020 D, 2 Dec 2020 C and 9 Mar 2021 A 1.3K, both directions included 0001 → 0000 → 0001. A model comparing endpoints alone misses that gap. The panel test validates the intermediate words given observed endpoints. It does not exercise every predicted arbitrary jump or prove contact movement.

## 3. RG13 and the fan controls

See [all threshold families](ROUTING.md#2-rg13-and-thermal-control). In June 2026 V3 1.3K, CPU1 +DFD0…+E030 sets RG13 if the force byte at 0x3AA is nonzero or if temperature is at least 45 and the qualifier at 0x4DC is zero. Otherwise it clears below 43 and retains the old level at higher temperatures. This last detail matters when the qualifier changes while already hot. Force writers include +12554, +143A0 and +14718 with a clear at +DD28. The fan menu at +152D4…+15324 can change the qualifier. Earlier code can also restrict execution by state, for example +7B7C on September 2020 1.3K.

Modes 1 and 2 pair synthetic EEPROM 0x80DC = 1/2 with byte 1 bit 5 clear/set. Both gave 12 high in warm OPERATE and one still high after cooling across 37 builds. Modes 4–9 independently cross FF/1/2 with the bit clear then set on June V3 1.3K. At 52 °C FF yielded qualifier 0 and RG13 high, while 1 and 2 yielded qualifier 1 and RG13 low. Changing just the bit changed the sampled OC1/OC2 pair from 440/440 to 255/255. Forcing the virtual RAM override high at 24 °C asserted RG13 in all six cases and clearing it released the output. The destination and meaning of the EEPROM field on other boards remain open.

## 4. Taurus power reduction

Mode 3 steps CPU1 AN5 under PTT. All four 1.5K Taurus LCDs showed MAX at 74 °C, MID at 75 and LOW at 76, remaining LOW after cooling to 24. RA6 fell at MID. March/April 2025 and June 2026 P1 went 230 → 195 → 95. May 2024 still had 230 at the end of the MID sample, 175 at LOW and 95 at 77 °C. The samples were 1.7 seconds apart. June CPU1 +171C8…+17288 handles the temperature decisions and +1708C…+17108 clears RA6 and programs P1.

An abrupt AN5 = 253 instead left RA6 high and P1 at 230 in all four, with an overheat warning, RF1 high and RF0 back at standby. RA6 alone cannot establish PA enable. In the 1K Taurus HALF run a warning appeared at the 238 sample. Starting instead at FULL (mode −3), it held P1 at 195 through 75 °C and dropped to HALF with P1 at 95 at 76 °C. RA6 stayed low. A warning was visible by the next cooling step. The LCD bottom row alone does not identify its cause.

## 5. Comparing the C replacement

[Resource counts](io-gaps.csv) · [Detailed phase comparison](io-coverage.csv) · [Collector](../c-lab/io_coverage.py)

M denotes CPU1 and P denotes CPU2. Each row counts paired builds touching a resource in both implementations or only one. The detailed file separates boot, Icom 14.050 MHz, ANT, OPERATE, PTT, drive trip and release. Both sides start from the same synthetic settings. A phase means a stimulus was applied, without assuming it was accepted. The replacement retains its simulator safety restrictions.

* All 37 stock CPU2s issue RF0 direction commands missing in the candidate. A LAT write alone does not configure an output.
* CPU1 SPI1 command 11 appears in all stock builds and 12 in 31. Both are missing in the candidate. CPU1 AN0/1/8 are stock-only and AN6/7 candidate-only. Verify channel mapping before treating measurements as equivalent.
* CPU2 I2C1, OC1 and IC1–4 appear only on the original side across 37. OC2 and IC5 appear there in 31. Compare individual expander outputs before replacing any board logic.

The collector logs peripheral offsets, named register groups, port reads, GPIO direction and latch commands, expander output levels, ADC requests, SPI1 command bytes, SPI2 tags and LCD commands. It excludes the simulator mailbox. Whole-register writes include incidental bits and PORT reads cannot identify the bit consumed. Equal tags need separate payload and timing checks. Untouched resources can still matter on other paths. This is execution coverage, not a complete wiring list or a readiness test for physical use.

## Reproduce offline

Use the normal native Lab and C guest build prerequisites, your local firmware directory and an existing scratch directory. From the repository root, with FW and OUT set in the shell:

```sh
python experiments/rf0_probe.py "$FW" "$OUT/rf0.jsonl"
python experiments/rf0_probe.py "$FW" "$OUT/rfdrive.jsonl" --drive
python experiments/interlock_probe.py "$FW" "$OUT/interlocks.jsonl"
python experiments/rf0_hold.py "$FW" hardware/rf0-hold.csv
python experiments/thermal_cases.py "$FW" "$OUT/tcases.jsonl"
python experiments/thermal_cases.py "$FW" "$OUT/factor.jsonl" --factor
python experiments/thermal_cases.py "$FW" "$OUT/taurus3.jsonl" --taurus
python experiments/route_probe.py "$FW" "$OUT/routes.jsonl" panel
python experiments/route_probe.py "$FW" "$OUT/reverse.jsonl" reverse
(cd c-lab && python io_coverage.py "$FW" "$OUT/coverage37.json" "$OUT/coverage37.csv")
python c-lab/io_coverage.py --replay "$OUT/coverage37.json" hardware/io-coverage.csv
python simulator/interlock_report.py "$OUT"
python -m unittest test_interlocks
```

Use absolute paths for FW and OUT. The probes write only local simulated state and reports. Times in edge columns are relative to stage start. Writer timestamps refer to slice start and pin samples to slice end. The operating key press precedes the operate stage. Thermal mode 0 is the counter run. Codes in the time columns are decimal values of bits 7:6. Raw dumps and vendor binaries are intentionally excluded.
