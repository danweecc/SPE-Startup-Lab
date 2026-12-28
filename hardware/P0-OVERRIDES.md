# When CPU1 overrides P0

[Carrier loss timers and new drive policy](ATU-TIMEOUT.md) · [Normal calculation](P0.md) · [Service access](../docs/SERVICE.md) · [Stock events](p0-study/overrides.csv) · [Writer addresses and seeded checks](p0-study/seed.csv) · [Closed-loop tuning](p0-study/cycles.csv)

**TUNE can program the drive reference before the search starts.** A second, independent path bypasses cold compensation in the calibration editor. Reading the potentiometer alone cannot tell you whether the search is running, whether the service editor is active or what power is reaching the PA.

All findings below are from disposable offline pairs. The virtual panel operations are test stimuli. The real warranty marker can persist and calibration keys can write immediately. Do not use a real amplifier to reproduce these trials.

## Tuning and manual operation

The [seed experiment](../experiments/p0_seed.py) sets the virtual 40 m LOW, MID and MAX bytes to 61, 109 and 177. Separate boots test STANDBY and MANUAL TUNE at a firmware reading of 24 °C. P0 values are unsigned SPI codes. A value of 140 does not mean 140 watts.

| Stock group | Builds | STANDBY TUNE | Enter MANUAL | Press TUNE in MANUAL | MANUAL with PTT |
|---|---:|---:|---:|---:|---:|
| 1.3K except 2015, all 1.5K and Taurus | 30 | 140 | 140 | 140 | 140 |
| 14_10_15_A_15s.pk2 and 2K from 2016 onward | 6 | 177 | 166 | 177 | 166 |
| 17_05_11_A.pk1 | 1 | 109 with PTT already down | 109 | 109 | 109 |

On the six table-driven builds the direct TUNE writer loads the band's raw MAX byte. The ordinary manual-page path uses MAX with the 11-step cold correction. On the 2011 2K the test follows MID. On the 30 literal-code builds the same byte appeared even when the LOW, MID and MAX calibration bytes were all different from 140. In normal OPERATE receive the tested short TUNE press did not change the selected P0.

The [panel experiment](../experiments/p0_override.py) started with TUNE, waited 850 ms, then asserted PTT. On 36 builds the direct writer had already run at the key press. The flag at `flag_ram` rose approximately 502–503 ms after PTT. Reversing those inputs produced no such flag on these 36. The 2011 2K accepted the opposite order, with its flag set about 20 ms after TUNE while keyed. On the 2011 manual page the unkeyed TUNE stimulus instead changed virtual ATU memory at 0x104AB–0x104AD in this fixture.

The CPU1 flag address matches the existing ATU search-enable address on **37/37**. In a no-drive probe, simply releasing PTT did not reliably clear this byte. It remained high at the 4.4 s observation on all 36 tune-first builds. Another TUNE press cleared it in that sequence. This does not establish an indefinite loop.

### Closed-loop timing

[74 coupled runs](p0-study/cycles.csv) used a synthetic 50 Ω load, 7.140 MHz and 10 W. The loss variant disabled drive 40 ms after observing enable. PTT stayed asserted while the harness waited for the flag to clear. Times begin at the second action, PTT on 36 builds or TUNE on the 2011 build. These are simulated milliseconds.

| Profile | First high | Clear with drive | Clear after simulated loss, from same origin |
|---|---:|---:|---:|
| June 2026 1.3K V3 | 503 | 1,806 | 7,345 |
| 2011 2K | 20.5 | 2,641.5 | 7,952.5 |
| All 37 | 20.5–503 | 725–2,641.5 | 7,345–7,952.5 |

All 74 flags cleared within the 8 s window. Missing drive can leave a long apparent wait. The time of flag clearance includes state-machine cleanup and does not indicate continuous relay motion. A flag falling by itself does not prove that a match was saved.

The strict dashboard offers a [read-only service preview](CONTACT-FEEDBACK.md#related-replacement-changes) to compare the expected P0 setting without entering the editor.

## Service access and EEPROM

From OPERATE receive, the simulated DISPLAY+C+ chord entered the warranty or POWER_IN page. In the prompted cases the test chose YES then SAVE in the private copy. It cycled DISPLAY, changed power, returned to STANDBY and OPERATE, then re-entered the editor and changed power again.

| Group | Initial entry | EEPROM byte changed to 01 | Cold correction |
|---|---|---|---|
| 29 smaller builds excluding 2015 and July 2018 pk2 | Prompt | 0x00B1 at SAVE | Bypassed while the volatile editor gate is active |
| July 2018 pk2 | Prompt | 0x00B1 at SAVE | Retained |
| 2015 pk2, 2011 and 2016 pk1 | Direct | None observed at entry | No bypass observed |
| October 2017 pk1 | Direct | **0x00AD on entry** | Retained |
| August 2020 A and D pk1 | Prompt | 0x00AD at SAVE | Retained |
| June 2026 pk1 | Prompt | 0x00B0 at SAVE | Retained |

**The absence of a warning did not guarantee a read-only visit.** The October 2017 2K went straight to POWER_IN and changed the marker. These addresses refer to the low EEPROM region, distinct from 0x80AD and 0x80B1.

On the 29 builds, accepting the prompt set the RAM gate and triggered a fresh P0 calculation. DISPLAY advanced to a current-calibration view while keeping bypass active. Returning to STANDBY cleared the gate. Returning to OPERATE applied cold correction again. Re-entering with the marker already present set the gate without a new P0 command during the observation. The next POWER change used the raw table. The marker does not permanently disable compensation.

For 08_06_26_A_V3.pk2 the RAM offsets are 0x3B1 for ATU enable and 0x3AA for service bypass. The direct TUNE call at +18DBC selects 140. +D340 sets enable, +12558 sets bypass on acceptance, +143A0 sets it during the tested re-entry and +DD28 clears it. The observed MID command went 95 in service → 87 back in OPERATE → still 87 on re-entry → 150 after changing to MAX. The 140 route takes precedence over the editor bypass in the isolated [branch sweep](p0-study/stock.csv). That sweep does not establish simultaneous reachability.

## Reading the evidence

In overrides.csv each event is elapsed simulated milliseconds within that step, a letter and value, then a CPU1 offset in hex. F and B identify stores to the two RAM bytes. P records A0 on entry to the P0 writer and the return-address-derived caller, which may be upstream of a tail jump. The P0 column holds the last latched byte even when there was no new command. The changed column shows value changes only. Empty cells do not exclude same-value writes. The carrier case uses simple input stimuli. Use cycles.csv for closed-loop timing.

The seed table lists directly identifiable GP-relative stores and direct jump/call sites. Computed references may escape this static filter. The experiment covers these menu paths, one input and band, and specific synthetic calibration data. The replacement now has separate [manual and automatic P0 paths](ATU-TIMEOUT.md). It does not emulate warranty writes or silently enable service overrides.

## Replacement pair under interrupted switching

The [interruption harness](../c-lab/switch_interrupt.py) uses a separate strict replacement pair for each case. [259 trials](p0-study/interruptions.csv) cover seven cases on 37 profiles. A 7.140 → 7.160 MHz step while keyed selects neighboring synthetic memories. The virtual source initially acknowledges mute. The monitor follows the larger of input drive and modeled output decay while relay changes are pending. This conservative proxy cannot identify RF at an individual contact. See the [analog ALC model](ALC-FEEDTHROUGH.md).

| Injection | Result on all 37 profiles |
|---|---|
| Normal 1.5 ms decay | HOLD. Maximum proxy during pending motion rounded to 0.0001 W |
| 12 ms decay | Protection timeout at 104–109 ms. No motion recorded |
| 8 W drive returns during travel | Overlap detected and protection latched at the next 0.5 ms sample. Bias inhibition alone cannot mute a returning source |
| Pending contacts stuck | Protection fault 100.5 ms after the first pending command |
| CPU1 to CPU2 link cut | Fault 11 ms after the first pending command |
| Pair watchdog reset or brownout | Held PTT left the restarted pair inhibited in FAULT with CPU1 code 32 at the 65 ms check |

The last two reset variants model a pair restart with PTT held. The harness advances the old contact model separately and cannot measure peak RF through the reset boundary. It does not prove single-processor recovery, physical discharge timing or isolation on a real amplifier. RA7 remains unresolved. Host-generated position feedback is still a dependency.

## Reproduction

Use the [strict setup](STRICT-PEER.md) in c-lab with a separate output directory. Only the first three commands need the private firmware library. Use the native stock backend with the LCD timing option off for P0 traces.

~~~powershell
$env:PYTHONPATH += ";../experiments;."
python ../experiments/p0_override.py $firmware "$out/overrides.csv"
python ../experiments/p0_seed.py $firmware "$out/seed.csv"
python ../experiments/p0_cycle.py $firmware "$out/cycles.csv"
python strict_trials.py "$out/panel.csv" --matrix
python switch_interrupt.py "$out/interruptions.csv"
python -m unittest test_matrix_keys
~~~
