# SPI2 scheduling and stale control decisions

[Hardware index](README.md) · [Signal confidence](SIGNAL-CONFIDENCE.md) · [Protocol](../docs/SPI2.md) · [Replacement pair](../c-lab/SAFETY-LINK.md)

**CPU2 can accept PTT2 and later release the input 1 inhibit.** An older operating report can change the selector between these decisions. Withholding the old selection in a controlled replay corrected all 124 previously observed mismatches. This is an offline result for the application images. There is no measurement of either radio, RF output or physical contact state here.

## From enqueue to use

[All 489 direct caller records](rf-study/queue2.csv) · [Trace code](../simulator/spi_arbitration.py)

Across 37 pairs, all 74 applications share the same queue routine instructions after masking RAM offsets. Offsets are hexadecimal relative to each application base. Both CPUs have two independent outgoing rings of 64 words each. Each ring holds **63 pending words**. The writer increments its index modulo 64 and advances the reader too if they meet, discarding the oldest entry. The reader returns zero on empty. There is no per-entry age or cancellation when a new value for the same field arrives.

1. Normal traffic enters at +18CC. Priority traffic enters at +1970. The scheduler calls +19CC first. A nonzero return skips +1928, the normal poll. A zero result allows one normal word. No traffic produces an idle zero.
2. CPU2 drives the exchange from its timer. CPU1 decodes the received word and preloads its response for a later exchange. In June 2026 V3 pk2 the CPU2 polls are +275C/+276C and CPU1 polls are +22A4/+22B4. A priority word cannot recall a word already loaded.
3. CPU2 can make a local PTT decision while an older CPU1 status is already in flight. The two transmit queues have no common ordering. No observed release payload identifies a radio or refers to a specific status generation.

| Sender and queue | Observed types in hex | Decisions exposed to delay |
|---|---|---|
| CPU1 normal | 23, 21, 22, 32 | Input, route, power, operate and temperature share 23. CAT profiles and per-radio power tables follow separately. |
| CPU1 priority | 30 | Release uses CPU2's current selector. The separate service caller was identified statically and never exercised. |
| CPU2 normal | 07, 02, 05, 06 across the collection, also 01, 03, 04 on some builds | Fan and remote feedback, PA measurements, frequency and model-specific telemetry. See [type 04](PORTS.md#spi-message-04). |
| CPU2 priority | 10 | PTT1, PTT2 and release. These can arrive before older periodic feedback. |

The harness recorded 20,381 nonzero exchanges counted by direction, matching producer, queue removal and transferred word. It replayed startup, 40 m operation, release, PTT2, both, PTT1 and release. Times are sampled at scheduler boundaries. The longest observed enqueue-to-exchange intervals were 32 ms for CPU1 normal, 0.6 ms for CPU1 priority, 3.5 ms for CPU2 normal and 0.5 ms for CPU2 priority. Zero queue time means the same sample. No priority word overtook a strictly earlier queued normal word in this workload.

Reconstructing the rings required **701 discarded CPU1 normal entries on 14 builds**. Last discards occurred at simulated 7646–7646.5 ms during startup. Counts were 208 status, 109 CAT1, 193 CAT2 and 191 power-table words. The repeated startup burst can discard redundant reports. This does not imply 701 changed settings or explain the subsequent PTT race. Counts depend on simulated clock service and application timing. No direct hardware FIFO overrun was measured.

## Separating selector timing from queue overflow

[Original sweep](PTT-SELECTOR.md) · [Instrumented runs](rf-study/stages.csv) · [Withholding old status](rf-study/drop.csv) · [Harness](../c-lab/ptt_modes.py)

The 190 paired runs include every mismatch from the previous 3,774 trials plus offset zero for each build and both CAT profiles, deduplicated. Times are relative to PTT2 assertion. CPU2 enqueued the PTT request in sample zero. Of 124 mismatches, 44 had the old CPU1 status removed from the queue 0.5 ms **before** assertion, 12 in the same sample, and 68 later. In 30 of the 68 the old selection was still being produced in sample zero. A queue flush alone cannot fix a report already preloaded or awaiting processing.

For 80 ms the paired control replaced pending type 23 words selecting input 1 with idle at CPU2 reception. This includes a word pending at time zero. The logged wire words are unchanged. All 124 mask-1 cases became mask 2, all 58 correct releases stayed correct and all eight mask-3 cases stayed inhibited. The experiment removes the whole report, including other fields. It is a diagnostic intervention, unsuitable as a discarding policy for real equipment.

## Four missing release senders

September 30 D and December 2 C of 2020 on both pk2 and pk3 have just one direct CPU1 priority enqueue caller at +CCF4 and +CDA4 respectively. It constructs a service message. No direct jump or literal application pointer to either enqueue routine was found in those four images. The four ordinary callers sent 23/21/22/32. See [timer comparison](TX-INHIBIT.md).

With PTT1 held, supplying one simulated release in an idle slot changed all four from mask 3 to 1 within the next 0.5 ms sample. CPU2 understands release. Also, withdrawing OPERATE in the status word changed the inhibit state through the standby path. That is a different function from granting transmit permission in OPERATE. No alternate keyed release sender emerged in these tests. Computed calls and untested modes remain possible.

## Which other controls can change?

[Single-word trials](rf-study/replay.csv) · [Stimulus](../experiments/spi_replay.py)

Each test starts from the same keyed checkpoint or the same subsequent standby checkpoint. We inserted one word in an idle receive slot, then watched for 80 ms. The unchanged control remained stable in every run. Except for the recorded prior report, flipped fields are synthetic sensitivity tests. They establish what a delayed field can influence. They do not establish that every such delay happens naturally.

| Change | Observed response |
|---|---|
| Replay the captured keyed status after standby | RF0 changed on all 37, with opposite levels on the six 2K builds. Inhibit moved from mask 1 to 3. CPU1 RF1 stayed high. All returned to the standby RF0 and mask by 80 ms. |
| Toggle bit 6 during keyed operation | RF0 changed on 37. The four missing-release builds also changed inhibit. |
| Toggle bit 0 | The CPU2 auxiliary expander changed on all 37. In standby all 37 also changed the inhibit selection. |
| Toggle bit 1 | The auxiliary expander changed on all 37. |
| Toggle bit 4 | RG0/RG1 changed on the six 2K builds. No corresponding transition was recorded on the other models. |

In November 2021 B pk2 the prior status changed RF0 at 0.5 ms and inhibit at 1 ms. The respective outputs returned at 27 and 27.5 ms. CPU1 bias withdrawal remained in force. An RF0 command by itself gives no evidence of actual supply voltage or RF at relay contacts. The CAT profile, exciter power, thermal hold and frequency paths deserve separate latency tests before making claims about their physical effects.

## CPU2 AN8 and the module warning

[Sensor sweep](rf-study/peer_heat.csv) · [Receive substitution](rf-study/relay.csv) · [Harness](../simulator/peer_thermal.py)

All six 2K builds send CPU2 AN0 in bits 9–0 and AN8 in bits 25–16 of type 01. The other 31 did not send this report here. The 2017, both August 2020 and June 2026 2K builds showed **IN1: POSSIBLE MODULE FAULT** at AN8 code 160, with RF1 high by the 1110 ms sample. Codes 155 through 159 did not trigger this in two seconds. Raising AN0 alone to 160 changed OC1 without this warning. The 2011 and 2016 builds did not show the same response even at AN8 code 220 in the tested window.

Replacing only the received type 01 value with AN0=75, AN8=160 while the simulated inputs remained at 75 reproduced the warning on those four and moved RF1 withdrawal to the 150 ms sample. Holding delivered AN8 at 75 while the ADC was 160 prevented it. This localizes the tested decision to CPU1's received measurement path. The delay difference includes sampling and processing. It does not establish a one-second debounce. The reference net is TMP3. The stimulus is an ADC code, with no validated conversion to module temperature. CPU1 AN8 is a separate RF detector.

## Reproduce offline

Use the normal native Lab environment with the [experiment paths](../experiments/README.md) on PYTHONPATH. FW is the private library directory. Outputs are new CSVs in the working directory. The final two commands need the replacement watch guests built.

~~~text
python simulator/spi_arbitration.py FW queue2.csv
python experiments/spi_replay.py FW replay.csv
python simulator/peer_thermal.py FW peer_heat.csv
python simulator/peer_thermal.py FW relay.csv --pk1 --relay
python c-lab/ptt_modes.py FW stages.csv --stages
python c-lab/ptt_modes.py FW drop.csv --stages --drop
python c-lab/dual_trials.py dual.csv
python c-lab/link_trials.py link-check.csv
~~~

[Regression checks](../tests/test_arbitration.py) use the recorded summaries without firmware.
