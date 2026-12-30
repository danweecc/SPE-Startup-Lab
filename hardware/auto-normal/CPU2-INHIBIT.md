# Who releases the exciter on the 1.5K-FA?

**CPU1 decides when to request release. CPU2 chooses the output from its current input selection and writes the pins.** The 750 ms extension in the early CPU1 images did not migrate to CPU2. The September and December 2020 versions omit the ordinary release request in the tested path. Their CPU2 image is byte-for-byte identical to those in April 2020 E, April 2021 B and May 2021 A. All five have SHA-256 beginning 1395c4229f8e.

[Instruction sites and full CPU2 image hashes](receiver.csv) · [247 trial records](trials.csv) · [Offline replay](../../c-lab/inhibit_15.py) · [Earlier CPU1 investigation](RF1-DELAY.md)

These are stock application outputs from 13 non-Taurus 1.5K-FA images in Startup Lab. The CAT connector mapping is inferred from the [2K schematic and inhibit study](../TX-INHIBIT.md). A pin command cannot prove that a particular radio stopped or started transmitting. No physical amplifier, exciter, relay or RF path was tested.

## Sequence observed

1. CPU2 samples the local active-low PTT inputs. It updates a zero-based input selector and reports PTT1 or PTT2 to CPU1 in SPI type 0x10. All 26 ordinary key-down trials delivered that report at the first 0.5 ms sample.
2. CPU1 manages routing, its RF1 bias command and the [release timer](../../docs/RELEASE-TIMER.md). CPU1's type 0x23 status writes the CPU2 Operate flag from bit 6 and the selector from bit 0. The selector is shared with local PTT handling.
3. In the releasing builds CPU1 sends 0xC0000000, a type 0x30 word with zero payload. CPU2 uses the cached Operate flag and selector. In Operate it writes 0x4000 for selector 0 or 0x8000 for selector 1 to PORTB. The RB15:RB14 field therefore changes from 3 to 1 or 2 respectively. There is no input number in this release word.
4. CPU2 returns both inhibits to 3 when PTT ends in Operate. In Standby a separate path keeps the selected radio available for bypass. Sending the same word in Standby produced no release-handler write.

### Representative CPU2 instructions

Addresses are offsets from CPU2 application base 0x9D000000 for the five identical images. The [build map](receiver.csv) locates the corresponding routines and RAM offsets for the full set.

| Offset | Action |
|---|---|
| +1F14…+1F30 | Read SPI2BUF and isolate the upper six tag bits. |
| +1F68…+1F70 | Compare with 0xC0000000. The taken branch loads the cached selector from GP−0x7F70. |
| +1FAC…+1FD4 | Read Operate at GP−0x7F73. Skip the write outside Operate. Choose the mask and call the port writer. |
| +5824…+583C | Resolve port 1 and write PORTB at 0xBF886050. |
| +1FE4…+1FFC | Decode type 0x23 and update both bytes. |
| +2484…+24E4 | Sample PTT1 and PTT2, assign the selector and queue a PTT report. |
| +2434…+244C, +2514, +2590 | Select the standby path, inhibit idle Operate, or reassert both inhibits on key-up. |

The 2019 through 2021 builds call the port writer for type 0x30 at +1FD4. The 2024–2026 builds use +20C0. The caller is identified from the saved return address at each PORTB write.

## Normal PTT after the two-input sequence

Times are milliseconds from PTT, initially on input 1. Both PTT paths start from the same pre-key checkpoint. The fixture deliberately repeats the [recent tuning selection](RF1-DELAY.md) that extends the early timer. The first three figures are conditional. In a settled sequence those builds can request bias after about 7 ms.

| CPU1 package dates | RF1 low, PTT1 / PTT2 | Type 0x30 on wire, PTT1 / PTT2 | First released mask, PTT1 / PTT2 |
|---|---:|---:|---:|
| July 2019 and April 2020 A/E | 757 / 757 | 757 / 757 | 757.5 / 757.5 |
| September and December 2020 | 3.5 / 4.5 | Absent | Both inhibited for 1 s |
| April B and May 2021 | 2.5 / 3 | 2.5 / 3 | 3 / 3.5 |
| July and September 2021 | 6.5 / 7 | 11.5 / 12 | 12 / 12.5 |
| October 2021 B | 7 / 7.5 | 12 / 12.5 | 12.5 / 13 |
| January 2024 and June 2026 | 4 / 26 | 4 / 26 | 4.5 / 26.5 |
| July 2025 | 3.5 / 26 | 3.5 / 26 | 4 / 26.5 |

In the two late-2020 CPU1 builds the local RF1 call at +2DC8 has no corresponding priority enqueue on that path. The April 2021 B CPU1 queues release at +2DCC. In July 2021 CPU1 requests bias at countdown 10 and queues release at zero (+2DF8…+2E28), accounting for the extra 5 ms before the SPI word. Across the observed releases CPU2 wrote the output in the receive slice. The 0.5 ms difference between wire and sampled pins is the simulator observation interval, not a measured processor delay.

## Why some input changes take 26–27 ms

The initial fixture uses input 1 at 7.140 MHz and input 2 at 14.200 MHz. On the 2024, 2025 and 2026 images, PTT2 produced its report at 0.5 ms and CPU1 switched RD7 and set the arming byte by 1 ms. The delay occurred **after arming and before CPU1 loaded the release countdown**.

* CPU1 tests a busy byte at RAM offset 0x208. In June 2026, +2E68…+2E6C skips the release state machine while this byte is set. The filter routine sets it at +7E08 and clears it at +7F3C. During the long path the first write was observed in the 0.5 ms slice and the clear in the 21 ms slice.
* The [filter output bank](../BOARDS.md) at expander 0x22 changed from 0x0080 to 0x00A0 at 1 ms and to 0x0020 at 21.5 ms. The firmware calls a millisecond wait with argument 20 between the two write groups. The call sites are +7EE0 in 2024, +7EC4 in 2025 and +7EB8 in 2026. This is a command overlap. The physical contacts and RF exposure are unknown.
* The timer at RAM offset 0x226 reached 17 at 23 ms. In June 2026 +2F58…+2F98 conditionally requests RF1 and enqueues the release when the count reaches 13. RF1 and the SPI word appeared at 26 ms and the inhibit output changed at 26.5 ms. The separate gate after the arming test was never observed set in these samples.

The settled controls allow another 1.6 s of CAT traffic, selecting input 1 or 2 before keying either. On the 2024 and 2025 builds, crossing to the other input in either direction took 27 ms, with 0x00A0 present until 22 ms. Keying the preselected input took 4–4.5 ms. In the June 2026 settled controls, RD7 changed on crossover but the 0x22 transition was absent and all four releases took 4 ms. The reason that build took a different routing path after the longer wait remains open. Input number alone does not predict latency.

## Tests of the receiver

Each of the 13 packages ran 19 trials from a restored checkpoint. The original two processors executed unmodified. Controlled experiments changed the virtual SPI receive slot or simulated ADC stimulus. They do not describe a USB command.

| Test | Observed result |
|---|---|
| Suppress natural 0x30 on both inputs | All 26 stayed at mask 3 during the 1 s hold, including four trials where CPU1 already omitted the command. |
| Replay the release in an idle slot at 30 ms with PTT held | All 26 selected the requested input. A 900 ms replay on PTT1 also worked on all 13. |
| Replay at 1 ms with PTT held | All 26 wrote the selected mask while CPU1 RF1 was still high. The first sample at 1.5 ms showed release. |
| Replay with CPU2 AN1 held at zero for 200 ms before PTT | All 13 wrote mask 1. Zero feedback did not gate this command in the tested state. |
| Replay without PTT in Operate | All 13 wrote mask 1 transiently. The separate idle path wrote 3 again in the following slice. Local PTT was necessary to sustain release in these tests. |
| Deliver a status selecting input 2 before the replay while PTT1 is held | All 13 wrote and retained mask 2. An old selector can therefore release the wrong path. See [natural selector races](../PTT-SELECTOR.md). |
| Standby and standby replay | Mask 1 persisted for PTT1. No release-handler write occurred. |
| Apply synthetic CPU1 AN0…AN4 counts of 180, 8, 180, 8, 100 at 20 ms | The two late-2020 builds still emitted no release. The other eleven retained their normal PTT1 outcome. This is one detector stimulus, not a complete RF model. |

The direct receiver decision uses Operate and the live selector. We found no independent CPU2 check of RF1, filter settling or supply feedback in that branch. In the normal releasing cases both inhibits were reasserted in the first slice after PTT ended. The results support retaining AUTO's explicit checks for matching PTT ownership, confirmed routing, supply readiness and a fresh peer request. The stock word supplies no route identity or proof of RF silence.

## Reproduction and data fields

From c-lab with the [normal comparison environment](README.md#reproduce) and the corresponding local stock packages, run the following command.

~~~sh
python inhibit_15.py results/inhibit-15 --workers 6
~~~

The build map links the zero-based profile id to the original application pair. CPU2 hashes cover the decoded CPU2 application only. CPU1 guard offsets come from the [prior instruction map](../../evidence/release-paths.csv). Numeric times are simulated milliseconds relative to PTT assertion or the start of the idle trial. Empty fields mean an event was absent or the probe did not apply. The CSV uses the following conventions.

* report is the arrival of the CPU2 PTT report. armed is the first sample of the CPU1 arming byte. rf1 marks CPU1 requesting bias.
* sent records the original release before any experimental suppression. injected is the replacement idle slot. status records the selector experiment. handler and reassert use the start of the slice containing the CPU2 store. edge records the first changed end-of-slice sample. Sub-slice delays cannot be resolved.
* initial, first, written, held and final are the two-bit inhibit fields. held is sampled just before PTT release and final 50 ms afterwards. The normal, drop, late and detectors holds last 1 s. Other trials last 120 ms before release.
* busy_start and busy_end are the first filter routine writes before RF1. x22 records sampled changes as time and hexadecimal word. The timer and filter probes cover only the three latest images.
