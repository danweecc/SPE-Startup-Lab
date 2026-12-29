# What changed between 80 and 250 ms?

**[Manual ATU SAVE persisted stale L/C values on 13 builds](STALE-SAVE.md).** Correctly seeding the 1K Taurus record adds one case to the earlier 12. Cold boots confirmed the overwrite. The matched automatic search produced the same result in both timing cases.

[Hardware reference](README.md) · [Instruction trace](FILTER-REQUEST.md) · [Supply command](INTERLOCKS.md) · [Contact exposure](CONTACT-EXPOSURE.md) · [Stock issues](STOCK-FIRMWARE-ISSUES.md)

**Most of the additional time precedes the relay commands.** The newer sequence requests PA supply shutdown through CPU2, waits, overlaps the old and new filter selections and changes the tuner. This fits an attempt to unload the PA before switching. The firmware does not tell us which problem motivated SPE, or whether a hardware revision required the change. In particular we have no evidence of a confirmed field failure, a measured discharge threshold, or an SPE statement of intent.

All tests ran offline with synthetic EEPROM. Times are observed simulation times at 100 µs resolution. GPIO levels represent commands. The actual RF, coil positions and stored energy on a real board remain unknown. Do not try these keyed changes on an amplifier.

## 1. Is the extra 170 ms a longer relay settling delay?

The [185 original-pair replays](bounds-study/switch-period.csv) start keyed on 7.140 MHz in OPERATE with CAT off. The interband destination is 14.060 MHz. The table uses the first request as time zero, 89.5 ms after the stimulus in each of these three pk2 builds. The raw CSV instead uses stimulus time. The first step is always the same for this comparison.

| Signal | 21_09_22_A_V3 | 19_09_23_A_V3 | 08_06_26_A_V3 |
|---|---:|---:|---:|
| Request duration | 80 ms | 250 ms | 250 ms |
| RF0 supply-off interval | No change | 0.6–275.6 ms | 0.6–275.6 ms |
| RF1 bias inhibit | 5–75 ms | 0–80 ms | 0–245 ms |
| RA7 low | 0–80 ms | 0–250 ms | 0–250 ms |
| First filter output change | 10 ms | 152 ms | 152 ms |
| Final filter selection | 10 ms | 172.5 ms | 172.5 ms |
| Last C change | 11.1 ms | 173.6 ms | 173.6 ms |
| Last C change to request clear | 68.9 ms | 76.4 ms | 76.4 ms |

Of the additional 170 ms, **142 ms comes before the first filter change**, 20.5 ms is the new dual selection interval and 7.5 ms is added after the final C command. The last interval measures software timing, not a mechanical contact delay.

The [CPU1 trace](bounds-study/filter-sites.csv) shows that the 160-count interval on 21_09_22_A_V3.pk2 ends before the second request. The 500-count path queues event 3 with 240 ticks left, 130 ms after the first request. All 13 long sequences changed RF0. None of the other 24 did on this step. The two-bit [SPI experiments](INTERLOCKS.md) independently associate the smaller boards' RF0 transition with withdrawing the supply request. The 2K has different polarity. The [reverse direction](INTERLOCKS.md) produced about 324.5 ms of RF0 activity. That measures a different interval from the CPU1 timer.

The June 2026 V3 code waits until ten counts remain before the RF1 restoration path. Earlier long sequences can call the helper with 340 counts left. See [the separate helper and timer trace](CONTACT-EXPOSURE.md). Of the 13 long builds, seven released RF1 at 80 ms, **72 ms before the first filter change**, while six released it at 245 ms. RA7 returned at 80 ms on two March/April 2025 Taurus builds, at 245 ms on the two June 2026 Taurus builds and at 250 ms on nine others. A shared timer length therefore does not imply the same bias sequence.

### Feedback controls

* Held control used the keyed ADC fixture. In separate replays CPU2 AN1 became zero at 95 ms or ramped from 500 counts to zero over 200 ms starting then. Across all 37 the filter and RF1 timing stayed the same. These interventions probe the later part of the sequence. They cannot rule out an earlier admission check or another fault path.
* The quiet-detector replay zeroed CPU1 AN0–4 and AN8 and returned CPU2 AN2 to its idle offset at 95 ms. The counter continued. RF1 timing stayed identical. One 09_11_21_C_V3.pk2 filter observation shifted by one 100 µs sample.
* A step to 7.160 MHz left the filter unchanged on the 13 long builds. All 13 still produced the same RF0 interval and 12 changed L and C. The 1K Taurus fixture had no distinct adjacent output. The delay applies to more than filter changes.

The measured 1.3K standby decay takes seconds. RF0 high for 275 ms cannot establish that the drains are discharged. A model that directly equates RF0 with absence of RF would hide the very behaviour under investigation.

## 2. A same-band ATU mismatch

[72 original replays](bounds-study/atu-request.csv) used the 36 builds with distinct 7.140 and 7.160 outputs. Return to 7.140 either 10 ms before the expected first command or 160 ms after it. Compare L, C, placement, filter and antenna after 1.6 seconds.

| Return | RAM back at original row | Outputs back at original route |
|---|---:|---:|
| Early | 36/36 | 24/36 |
| Later | 36/36 | 36/36 |

The 12 early mismatches are the five pk2, three pk3 and four pk4 in the [affected list](DESTINATION.md). They showed row 80 but kept L=12, C=90 from row 81 instead of L=4, C=22. These are fixture relay codes. This test provides no evidence of ATU EEPROM corruption.

In 08_06_26_A_V3.pk2 the row comparison at +0x17360 precedes two band comparisons. When the condition at +0x17368 permits, the equal-band branch at +0x17378 also reaches the request store at +0x173A0. That is how a changed row on the same band can use request 2. The first store was at 89.5 ms, event 3 at 219.5 ms, a second store of 2 at 301 ms and a clear at 339.5 ms. The later control instead wrote the second request at 472 ms and queued a second event at 602 ms.

### Scope of the flag inventory

The [byte-store index](bounds-study/byte-index.csv) scans the two application images of every package for aligned MIPS SB encodings. Entries give the base register, signed displacement and store PC offsets. A value following an equals sign indicates the zero register or an immediate loaded in the preceding word. It is a candidate value, since control flow can skip a preceding instruction.

* 45,932 candidate stores include 30,510 using GP and 15,422 using other base registers. Code-like data can produce false positives. A shared register and displacement do not identify a shared object for pointer accesses.
* The [GP index](bounds-study/flag-sites.csv) contains 10,495 build/processor/address combinations. Of these, 4,403 have a byte read, an explicit zero-store and a separate store from another register. The non-GP count is per processor image, repeated on each row.
* [Four replays per build](bounds-study/flag-observed.csv) sampled those candidate bytes every 0.5 ms during a double frequency change, two POWER or ANT presses after release, and increased reflected detector codes. 1,032 distinct candidates changed. The double stimulus here uses a fixed 241.6 ms offset. It does not normalize older builds to their first output.
* These counts include counters and mode values. Sampling cannot see identical repeated stores, sub-tick pulses or dormant service paths. The separate targeted instruction hooks in the ATU and filter studies capture repeated writes. A full semantic classification of pointer-based flags and rarely exercised paths remains open. No additional lost POWER, ANT or protection request is established by the inventory.

## 3. Event queue capacity and priority

The [444 isolated tests](bounds-study/event-capacity.csv) executed the original halfword enqueue and dequeue routines from **all 74 applications** in disposable CPU memory. Each run used an empty queue and a known token sequence. Producer +0x1818 and consumer +0x1884 use six-bit indices. The store at +0x1850 executes in the branch delay slot. When the new tail equals the head, +0x1854 through +0x1868 advance the head. The consumer returns the oldest remaining halfword.

| Enqueues without service | Retained | First event 3 present |
|---:|---:|---|
| 1, 62, 63 | All | Yes |
| 64 | 63 | No |
| 65 | 63 | No |
| 129 | 63 | No |

No insertion priority was observed. Repeating with sentinel values 1, 3, 21, 22, 0x10A, 255 and 65535 gave the same result. In CPU1 these include [alarm codes](CHARGED-RESTART.md) and [remote OFF](ARMING.md). The enqueue return stayed zero even on eviction. This says nothing about independent hardware trips, interrupt actions, flag reassertion or downstream handling. The word-wide SPI queue is separate.

[Direct queue-store observation](bounds-study/atu-request.csv) saw a maximum of seven pending entries immediately before an enqueue and no full condition in the 72 same-band runs. The broader sweep sampled up to eight entries. **The missing ATU event was never enqueued.** The capacity test shows what saturation would do, without claiming saturation occurred in normal use.

## 4. 2K schematic filter model

[Filter model](../simulator/filter_2k.py) · [Harmonic sweep](bounds-study/filter-harmonics.csv) · [Detector integration](../simulator/analog_rf.py)

The reference is [2K schematic SCE-PE000080 M1, PDF page 30, sheet 4](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). The model cascades series and shunt networks, including the capacitors bridging individual inductors. Parallel shunt values are summed, and series capacitor pairs use their equivalent capacitance. S11 and S21 reference 50 Ω. This is the nominal 2011 drawing applied to six 2K profiles. Smaller models keep the illustrative response.

| Frequency | Code | Fundamental loss | Additional 2nd harmonic rejection | Additional 3rd harmonic rejection |
|---|---:|---:|---:|---:|
| 1.850 MHz | 6 | 0.20 dB | 21.81 dB | 36.93 dB |
| 3.600 MHz | 5 | 0.08 dB | 23.48 dB | 54.74 dB |
| 7.140 MHz | 4 | 0.10 dB | 72.94 dB | 69.45 dB |
| 14.060 MHz | 2 | 0.28 dB | 22.64 dB | 52.51 dB |
| 28.500 MHz | 1 | 0.26 dB | 33.40 dB | 57.50 dB |
| 50.500 MHz | 0 | 1.79 dB | 25.79 dB | 43.85 dB |

These are calculated ratios for an ideal lossless network. Deep notches are sensitive to component tolerances and parasitics. Winding resistance, self-resonance, enclosure coupling, PCB layout and actual load impedance are absent. They are not emission measurements. The 65 rows exclude the unsupported 5.350 MHz selection on the 2011 fixture. The optional FilterRF harness uses S21 power and the reflected fraction to drive the matched detector model.

## 5. Replacement firmware arbitration

AUTO now carries the level in its 60-byte route plan. A power request waits while a band change is moving. The foreground checks the existing plan, mute, activity, pending antenna work and GPIO readback before committing a level. A power-only change reuses the settled coils. CPU2 supply qualification is still needed for bias. Manual L/C adjustments stage their own generation. Automatic tuning takes exclusive ownership of a settled plan and checks its identity throughout the search. On an unchanged match the guest rechecks the outputs. A changed match or cancellation invalidates the old route.

* [37 combined runs](bounds-study/managed-level.csv) changed the CAT frequency to 14.060 MHz, requested a power change during movement, cycled ANT1 to ANT2, added one L step and discarded it. Every initial level held during movement. Each ANT change modified one selection byte outside the journal. No additional EEPROM bytes changed during the manual adjustment and undo.
* [37 automatic searches](bounds-study/managed-search.csv) reached a match, exercised interrupted-save recovery and checked unchanged recall. [259 aborts](bounds-study/managed-abort.csv) covered drive, PTT, carrier loss, excess power, comparator assertion, retune and cancellation. No abort programmed EEPROM.
* See [output verification](FILTER-REQUEST.md) for the separate key-up fault injections. No mechanical position feedback or hardware qualification is implied.

### Reproduction

From c-lab, use the existing simulator Python environment and matching build order. The private firmware directory is the single argument for switch_period.py, byte_index.py, flag_sites.py, event_capacity.py, atu_request.py and filter_response.py. The ATU replay also consumes the destination and filter-site tables. After building AUTO and AUTO graphics, run the following offline.

~~~text
python filter_harmonics.py
python managed_level.py
python auto_probe.py ../hardware/bounds-study/managed-search.csv
python auto_abort.py ../hardware/bounds-study/managed-abort.csv
python -m unittest test_switch_period test_destination
~~~
