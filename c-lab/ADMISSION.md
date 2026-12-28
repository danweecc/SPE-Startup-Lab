# When does the ATU start searching?

[Follow-up on single-processor reset recovery, stored band indices and the full detector sweep](RECOVERY.md). The reset results below describe the earlier implementation.

CPU1 applies a strict comparison to the corrected antenna SWR. The two thresholds are **below 3.50** and **below 5.00**. Hardware identity and firmware revision select the threshold. Detector coefficients separately determine which side of it an ADC sample falls on. This is the initial TUNE decision, distinct from the PA trip, a successful match or permission to transmit.

These are isolated simulator experiments. No amplifier was flashed or keyed. The results establish firmware behaviour under the stated conditions. They cannot establish SPE's design rationale, component ratings, tolerances or the safe operating envelope of a physical unit. Leave factory identity and calibration untouched.

## Model and version differences

The [identity matrix](../hardware/admission-study/identities.csv) gives the exact filenames, RAM locations and flash offsets for all 37 builds. Of 99 distinct boot fixtures, 55 selected 350 and 44 selected 500. The normal lab defaults split 20 and 17. Synthetic identities include erased bytes and alternate values on builds that do not consume them. These are test inputs, not a list of compatible upgrades. Numbers in the table are decimal.

| Application | Below 3.50 | Below 5.00 |
|---|---|---|
| 1.3K-FA 2015 and 2018 | All tested | None observed |
| 1.3K-FA 2020–21 | 13 | 23 and, where tested, 33 |
| 1.3K-FA from September 2022 | 41 | 43, 45 |
| 1.5K-FA 2019–21 | 15 | 25 and, where tested, 35 |
| 1.5K-FA 2024–26 V3 | 42 | 44, 46 |
| 1.5K-FA Taurus May 2024 | 61 | None observed |
| 1.5K-FA Taurus March 2025 | — | 61 |
| 1.5K-FA Taurus April 2025 and June 2026 | — | 61, 62 |
| 1K Taurus PK5 June 2026 | — | 100 |
| 2K-FA 2011–20 | All tested | None observed |
| 2K-FA June 2026 | 21, 22 | 23 |

PK5 is separate from the legacy 1K-FA. For PK1 the series fixture belongs at EEPROM **0xB3**, correcting the earlier study that changed 0x9C on every model. In the June 2026 PK1 the read at CPU1 offset 0x9374 maps 21, 22 and 23 to 1, 2 and 3 in RAM at 0x342. Only 3 selects 500. Earlier PK1 comparisons use an immediate 350. A 255 in the matrix denotes a retained erased fixture byte.

The [detector replay](../hardware/admission-study/series.csv) isolates the state-zero gate with the tuner enabled. The four acceptance bits in the identity matrix correspond to 349, 350, 499 and 500. For selectable gates we varied the first selector byte through 0–255 in isolated RAM at SWR code 350. The gate_500 column lists accepting values. Older programs can compare an identity directly. Several V3 programs instead test whether the decoded series is 2 or 3. The May 2024 Taurus uses that test with series 1. March 2025 expands it to 1 through 3 while keeping the same detector gains. This isolates a deliberate difference in the comparison logic. Unobserved selector values are not evidence that a matching board exists.

## Detector calibration and quantization

For stable readings the stock routine scales forward and reverse envelope counts separately by the tabulated percentages and truncates each to an integer. The normal inputs are AN2 and AN3. With scaled counts F and R, F below 21 returns zero. Otherwise F greater than R yields floor(100 × (F + R) / (F − R)). R at least F produces 9999. The alternate AN0 forward path in OPERATE saturates at 549. The forward floor and other interlocks still matter even though a zero by itself passes an unsigned less-than test.

| TUNE detector path | Forward % | Reverse % | First rejected AN3 with AN2 at 155 |
|---|---:|---:|---:|
| Standard | 100 | 108 | 81 or 97 |
| Early unity gain | 100 | 100 | 87 |
| 2K fixed | 150 | 100 | 129 |
| 2K dual gain | 135 | 100 | 117 or 140 |
| April 2025 Taurus 61 / 62 | 163 / 165 | 170 / 90 | 99 / 189 |
| June 2026 Taurus 61 / 62 | 165 / 100 | 70 / 33 | 243 / 316 |

Where two limits apply to one gain pair, the first raw boundary is for 350. Each replay checks both adjacent raw codes against the original comparison. The operate=1 rows exercise the other detector path in isolation. For example the standard reverse gain becomes 111%. The series field is the detector model argument, zero where the gain function ignores series. The gate_byte field records the actual admission selector. P1 values describe boot context. They do not establish detector calibration in volts or watts.

The [15 paired runs](../hardware/admission-study/live.csv) use TR0003 at 3.552 MHz, 5 W and bare SWR 3.8535. Every 350 case exited in state 12 with no relay changes. All 500 cases made 97 transitions and three virtual writes, exited in state 9 and finished at the original 3.8535. **Starting the search did not improve this load.**

Reconstructing the 5 W counts from the [earlier sweep](../hardware/tr0003-study/comparison.csv) predicted the completed versus rejected classification for all 3,348 rows. The [15 boundary cases](../hardware/admission-study/exceptions.csv) explain why comparing bare SWR alone fails. At 14.398 MHz, 14 profiles see 3.48 from a 3.5252 load. At 3.784 MHz April 2025 Taurus sees 5.06 from 4.9344. This checks the consistency of a shared software model. It provides no independent calibration of a physical coupler.

At the same forward power, the ideal reflected fraction ((SWR − 1)/(SWR + 1))² rises from 30.9% to 44.4% at the two boundaries. Voltage, current and component stress also depend on impedance phase and network state. AUTO retains its conservative input guard and separate synthetic probe scaling.

## Replacement CPU1 and recovery

[Conditional refinement](../hardware/admission-study/trim.csv) applies only to autonomous pulsed searches. A candidate with measured reflection magnitude above 0.023 and at most 0.0476 can try C+1, C+2 and C−1 at fixed L and placement. It requires an improvement greater than 0.004 and keeps the 40-reading budget with verification and return slots. An already matched preflight remains untouched.

| MHz | Previous SWR | Refined and stock SWR | AUTO time before → after | Stock time | AUTO transitions before → after |
|---|---:|---:|---:|---:|---:|
| 14.282 | 1.0707 | 1.0237 | 798.5 → 994.5 ms | 4,416–5,046.5 ms | 14 → 18 |
| 21.126 | 1.0893 | 1.0585 | 994.5 → 1,288.5 ms | 7,190.5–12,643 ms | 18 → 24 |

All 74 target trials matched the archived stock results. The 194 total replays include the other previously saved points on profiles 0, 3, 4, 6 and 25. 94 improved, 100 tied the previous AUTO values and 104 took longer. Small stock advantages remain at 7.148, 14.340 and 21.184 MHz. This is a targeted rerun. The original and AUTO use different drive schedules and clock origins as described in [TR0003](TR0003.md).

[Repeatability](../hardware/admission-study/confidence.csv) compares reflection magnitude at repeated identical L, C and placement commands against their first reading. A spread over 0.05 aborts without saving. This provisional threshold caught five abrupt load changes. The five seeded noisy trials peaked at 0.0012. The intermittent L3 test produced no divergent repeated sample. A stuck C1 still allowed five saves. A consistent response cannot certify contact position or identify a faulty relay.

[Reset during a verified FLEX-style power override](../hardware/admission-study/restart.csv) covers 37 profiles × two independent resets. At reset K_OUT was commanded, KIN open and PTT held. Both inhibit indications persisted through 100 ms held and 250 ms released. With CPU1 reset K_OUT remained commanded even after release. With CPU2 reset it was clear by the held sample. These are command observations under this timing, not mechanical feedback. A fresh virtual pair including reset expanders and retained EEPROM returned inhibited with open transfer commands and no faults in all 74 cases. This requires simulated external power removal. Neither a warm recovery nor automatic radio power restoration is proven. No post-reset power-setting command was observed without a reply. CPU2 reset loses the RAM session. Retain an independent record of the original setting and verify the radio and current level before any future restoration.

## 2K-FA frequency report versus routing

[All 37 applications](../hardware/admission-study/window.csv) received a direct 5.118 MHz CI-V request. The 31 smaller applications selected band 10. The 2011 2K fixture also failed the 5.350 MHz control and is excluded from the cache conclusion. On the remaining five PK1 builds every [1 kHz point from 5100 through 5124](../hardware/admission-study/dense.csv) retained startup band 2 despite three correct frequency reports. Both 5099 and 5125 selected band 10. [Waiting](../hardware/admission-study/timing.csv) up to 900 ms before the request did not help. Negative preload denotes an idle delay in milliseconds. A [prior 40 m update](../hardware/admission-study/ordinal.csv) or [5.350 MHz selection](../hardware/admission-study/routes.csv) cleared the symptom.

In [45 RAM-only controls](../hardware/admission-study/cache.csv), incrementing the cached value at band + 2 from 57 to 58 moved the failure from 5118 to 5130 kHz on all five. Incrementing the separate value at band + 8 from 260 to 261 did not. This implicates a cached selection collision at startup. Require independent confirmation of band, route and bypass before tuning. A matching frequency alone is insufficient.

## Reproduce offline

Use the [C lab prerequisites](NATIVE.md) and the environment in [TR0003](TR0003.md). Run from c-lab with local firmware and sweep paths in a disposable checkout. The commands replace the study CSV files. The checker uses the study directory and the archived comparison. Keep assertions enabled.

~~~powershell
$out = "../hardware/admission-study"
python -c "from build import build; build(watch=True,autonomous=True)"
python ../experiments/admission37.py $fw "$out/identities.csv"
python admission_matrix.py $fw "$out/series.csv" "$out/identities.csv"
python gate_live.py $fw $sweep "$out/live.csv"
python trim_matrix.py $sweep "$out/trim.csv"
python contact_faults.py "$out/confidence.csv"
python reset_session.py "$out/restart.csv"
python route_edges.py $fw "$out/routes.csv"
foreach ($mode in "timing","window","dense","ordinal") {
    python route_edges.py $fw "$out/$mode.csv" "--$mode"
}
python route_cache.py $fw "$out/cache.csv"
python check_admission.py
~~~
