# Switching and bias audit across 37 builds

[Hardware index](README.md) · [2011/2016 timer comparison](BIAS-DIFF.md) · [RF routing](RF-ROUTING.md) · [CAT inhibition](TX-INHIBIT.md) · [Results by build](rf-study/order.csv)

**RF1 can go low before CPU1 finishes issuing network commands.** In the adjacent-memory test, seven builds released inhibition about 51 ms before the last capacitor command. Nine more issued that command before the first observed withdrawal in the transition. A separate antenna/PTT timing sweep found 28 instances on 16 builds where the antenna command followed RF1 low.

These are digital events from original applications executed offline. RF1 low means a bias request. It does not establish a powered PA, conduction, applied RF or an unsafe physical contact transition. KIN, K_OUT, supply state, external ALC, protection clamps and actual relay travel all matter. The simulator samples completed steps. It cannot exclude shorter pulses or establish ordering inside one sample. No physical equipment was used. Do not reproduce the keyed transitions on an amplifier.

## Adjacent memories under continuous PTT

The [10 µs capture](rf-study/subband.csv) starts from input 1, OPERATE, no CAT and a virtual counter at 7.140 MHz. The fixture then changes to 7.160 MHz without releasing PTT. Synthetic neighboring memories make L and C differences visible. The observation window is 600 ms from the frequency change. In [order.csv](rf-study/order.csv), signed gap is RF1 low minus the last observed L/C command. A blank gap means no pair of applicable edges. Times are in microseconds from the group origin.

| Family | Builds | RF1 restored before command | Already low, command before withdrawal | Restored after | No subsequent restore in window | No L/C change |
|---|---:|---:|---:|---:|---:|---:|
| 2K-FA pk1 | 6 | 0 | 0 | 6 | 0 | 0 |
| 1.3K-FA pk2 | 13 | 3 | 3 | 7 | 0 | 0 |
| 1.5K-FA pk3 | 13 | 1 | 6 | 3 | 3 | 0 |
| Taurus pk4 | 4 | 3 | 0 | 1 | 0 | 0 |
| Taurus pk5 | 1 | 0 | 0 | 0 | 0 | 1 |

### The additional timer call in seven builds

| Family | Versions with the early call | Comparison specimens |
|---|---|---|
| pk2 | 19_09_23_A_V3, 26_07_24_A_V3, 22_10_24_A_V3 | 15_04_26_A_V3 and 08_06_26_A_V3 restored 113.85 ms after the C command |
| pk3 | 24_01_24_A_V3 | 29_07_25_A_V3 and 08_06_26_A_V3 restored 113.85 ms after |
| pk4 | 02_05_24_A_T, 28_03_25_A_T, 29_04_25_A_T | 08_06_26_A_T restored 113.82 ms after |

All seven have four direct references to the normal RF1-clear helper. In the CPU1 timer code, offsets relative to 0x9D000000, the long branch loads 500 ticks and compares with 340 (0x154 at +2B70). At +2BE0…+2BFC the mode-2 path can call the helper early. The 240-count action follows at +2C10 and the guarded ten-count restore is still present at +2C4C. At 0.5 ms/tick, (500 − 340) × 0.5 = 80 ms. This explains the observed interval from withdrawal to restoration. The later builds in the comparison column omit this early call. Their 245 ms interval matches (500 − 10) × 0.5 ms. The traces and code agree on the timing. We have no evidence of the manufacturer's intent.

For 24_01_24_A_V3.pk3 the sequence relative to the adjacent change was

| Time | Event |
|---:|---|
| 89.50 ms | RF1 high |
| 169.50 ms | RF1 low |
| 220.26 ms | L changes 4 → 12 |
| 220.68 ms | C changes 22 → 90 |

KIN and K_OUT both stayed high in this example. The final command came **51.18 ms after** the bias request. A final delay performed by the foreground task alone cannot prevent this order.

### Other timing families

* **Command before withdrawal.** 30_09_20_D and 02_12_20_C in both pk2 and pk3, 09_03_21_A.pk2, and 09_04_21_B, 13_05_21_A, 01_07_21_A and 28_09_21_A_V3 in pk3. The first RF1-high sample followed the C command by 2.57–15.04 ms. These cases need a check at the start of the transaction as well as the end.
* **2K.** 17_05_11_A restored after 4.50 ms on the adjacent change, considerably sooner than the 28.35 ms in the earlier interband example. The other five restored after 35.77 ms here. The later 2K placement problem depends on the sequence and phase. It is not a fixed delay on every transition.
* **Unresolved.** 29_07_19_A, 17_04_20_A and 17_04_20_E pk3 did not restore after the final command within the window. The pk5 fixture changed RF1 without an L/C change. No settling margin can be calculated in those cases.

## ANT and PTT overlap

[703 trials](rf-study/ant-sweep.csv) start from a restored OPERATE receive checkpoint. A virtual ANT keypress precedes PTT by 30 through 66 ms in 2 ms increments. Each test runs another 100 ms after PTT, sampled every 10 µs. The classification uses the last change of the high six bits of 0x20. Some commands can be PTT-related routing changes. The experiment measures overlap and does not uniquely attribute each write to the key.

| Family | Builds with RF1 low preceding the antenna command | Trials with this order |
|---|---:|---:|
| pk1 | 2 of 6 | 14 |
| pk2 | 6 of 13 | 6 |
| pk3 | 3 of 13 | 3 |
| pk4 | 4 of 4 | 4 |
| pk5 | 1 of 1 | 1 |

445 trials restored after the command. 230 had no observed antenna change. All 37 builds had at least one changing case. These counts are sensitive to the chosen offsets, EEPROM setup and scheduler. They are not probabilities.

* **08_06_26_A_V3.pk2** with a 36 ms offset requested bias 810 µs before the antenna change. At 38 ms the request came 3.19 ms after. At 42 ms it came 5.68 ms after.
* **16_03_16_A_3s.pk1** with a 34 ms offset changed placement at 45.58 ms, requested bias at 46 ms, changed placement again at 78.54 ms and changed the antenna word at 100.57 ms. It withdrew at 101 ms and requested bias again at 112 ms. Thus the −54.57 ms entry in the summary describes the earlier request relative to the final antenna command. It does not describe a continuous 54.57 ms switching interval. This fixture uses a separate receive selection (0x21, 3) and a longer startup wait. Compare within that configuration.

## Other paths and coverage

The [new continuous traces](rf-study/switch-raw.csv) include initial keying, acquisition, adjacent and reverse changes, both directions between 7.140 and 14.060 MHz, a 160 ms excursion, return, unkey, manual L/C adjustments, antenna, input, power and band keys. The counter stream after initial keying and early keypress tests use 100 µs steps. Menu and initial keying samples use 500 µs. A key request does not prove that the firmware accepted a selection. All 37 reached MANUAL TUNE. RF1 stayed high in those manual trials, including the keyed adjustments.

The [command ledger](rf-study/command-gaps.csv) also checks the earlier fine interband, standby TUNE, TUNE from OPERATE, SO2R where available, handover, drive/SWR trip, link loss, recovery and pre-existing fault records. The earlier records are segmented by phase to avoid joining unrelated checkpoints. A command before the first sample of a phase cannot be timed this way. A restore row measures from the most recent change of that group since the previous restore. A “low during command” row uses zero as a marker for low samples on both sides, not a measured zero delay. KIN and K_OUT are separate. Upper 0x21 and 0x22 changes remain raw groups because their wiring differs. No universal relay time is assumed.

* Initial counter keying showed 1.5–6 ms from KIN command to RF1 low. That interval concerns transfer relays, not L or C.
* Seven builds with the early timer call also sampled RF1 low during standby TUNE. **Both KIN and K_OUT were low** on every such sample. The previously reported CAT inhibit state 1 is a separate field. Fifteen builds changed L with RF1 low during the TUNE-from-OPERATE stimulus. This does not establish that each entered automatic tuning.
* The dedicated [fault records](inhibit-study/checks.csv) contain no new sampled RF1 restoration inside the drive/SWR and link-restored phases. The two older pk2 SWR exceptions in the [inhibit study](TX-INHIBIT.md) still matter. Remaining low is different from releasing a previously asserted inhibit.
* This is a path and fixture audit. It cannot prove coverage of every input race, EEPROM combination, indirect jump, physical board variant or analog recovery path.

## RF1 writers and interrupt ordering

The [CPU1 scan](rf-study/rf1-sites.csv) classified 230 LATF store candidates using local masks and the existing [site inventory](supply-sites.csv). There were 37 boot sites, 77 other-bit operations, 77 withdrawal sites, 37 observed normal clear sites and two additional conditional clears. Each build has one observed normal clear site. Direct caller counts range from one to four. Candidate targets use nearby call boundaries and are not an exhaustive call graph.

The additional clears at +13944 on 08_06_26_A_T.pk4 and +138B8 on pk5 belong to helpers that also change RB9. All six direct calls in each build pass zero, selecting the withdrawal branch. We did not observe the other arm restoring RF1. A stored address or indirect caller is not ruled out.

At the sampled startup point, all 37 CPU1 IPC configurations read priority/subpriority 7.0 for core timer, 2.2 for UART1/2 and 0.0 for INT3/4. These are programmed fields. The emulator preserves its original stock dispatch ordering in the absence of enabled external events. The fields alone do not demonstrate actual nesting, analog comparator behavior or interrupt latency.

## Replacement pair

[CPU1 relay lock](../c-lab/relay_lock.c) intercepts changed output bytes in the shared expander routine. The virtual pending mask at SIM180 uses bits 0–4 for antenna, filter, L, C and placement. A change restarts its group's 12 ms deadline. Clearing also needs five quiet milliseconds based on the sampled contact/residual feedback, drive monitor, ADC and virtual pulse input. These windows can overlap. Unchanged writes do not restart the deadline. The simulated TX indication, supervised request and probe start all consult the lock. Existing route, supply, protection and peer checks still apply. The watch firmware keeps physical PA grants disabled. This lock covers the replacement expander map, not physical KIN/K_OUT drivers. The timing values are simulation policy.

[204 interruption trials](rf-study/relay-lock.csv) changed frequency from 7.100 to 14.060 MHz and injected PTT, another frequency, a drive protection pin or loss of peer traffic. All profiles ran at the first pending sample. Two also ran at 5, 12, 21, 24, 32, 38 and 46 ms. No trial requested simulated bias or saved a memory. A repeated frequency returned to OPERATE, idle protection produced HOLD and link loss faulted. Holding PTT without a cooperating radio hit the existing 100 ms suppression acknowledgement timeout and faulted. The separate 100 ms late-key control on 08_06_26_A_V3.pk2 reached simulated TX with no pending contacts.

The [offline byte queues](../c-lab/radio_wire.py) accept a limited CI-V and ASCII command subset for IC-7300, FTDX10 and TS-590SG, plus a lab-only Flex host syntax. They share virtual radio state with the [transaction controller](../c-lab/radio_transaction.py). Tests cover split commands, fragmented replies, serialized wire time, competing writers, ownership, malformed frames, queue cancellation and a second client's conflicting power change during preparation. The controller continues to use semantic operations for its own requests. These tests do not establish compatibility with physical radios. The earlier 222 pulse and 175 transaction cases produced identical result files after the lock change.

## Reproduce offline

Use the [native build setup](BIAS-DIFF.md#reproduction). Run from the repository root with the root on PYTHONPATH and FW pointing to the private library. OUT below is the study folder in a disposable checkout. The last two report commands read existing data from that folder.

~~~sh
OUT=hardware/rf-study
python experiments/rf1_audit.py "$FW" "$OUT/rf1-sites.csv"
python simulator/switch_audit.py "$FW" "$OUT/switch-raw.csv"
python simulator/switch_audit.py "$FW" "$OUT/subband.csv" zoom
python simulator/switch_audit.py "$FW" "$OUT/ant-sweep.csv" antenna
python simulator/switch_summary.py "$OUT/order.csv"
python simulator/switch_report.py "$OUT/command-gaps.csv"
python -m unittest test_switch_audit test_bias_diff
cd c-lab
python -c "from build import build; build(watch=True)"
python relay_trials.py ../hardware/rf-study/relay-lock.csv
python -m unittest test_radio_wire test_pa_transaction
~~~
