# Charged supply, CPU restarts and warning timers

[PTT release experiments](CPU2-RESTART.md) · [Signal definitions](TX-INHIBIT.md) · [Hardware index](README.md)

**CPU2 restart can turn off the supply command without clearing CPU1's old bias and transfer requests.** After SPI2 resumes those requests can coexist with a recharged supply. These are offline application traces. They cannot establish RF output, contact positions or physical reset safety. Never induce these faults on an amplifier.

## CPU2 restarted with PTT1 initially asserted

[Charged traces](p0-study/charged.csv) · [Independent interruptions and SPI isolation](p0-study/dips.csv) · [Harness](../experiments/charged37.py)

Each of 37 original pairs ran 10 scenarios. The virtual amplifier starts in OPERATE with synthetic CAT, tuning and detector inputs. Time zero follows 4.7 s of execution. The negative sample labels the last pre-reset snapshot. The harness removes PTT and detector drive at +10 ms except in the held case. Sampling is every 0.5 ms after restart, with changes and checkpoints retained. Mask 3 means both inhibits asserted. Mask 1 is interpreted as CAT1 released and CAT2 inhibited using the [2K drawing](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). Wiring on smaller units remains provisional. A radio can ignore these signals.

| Time from CPU2 restart | All 37 builds with SPI connected |
|---|---|
| First 0.5 ms sample | RF0 requests supply off. Both inhibits asserted. CPU1 RF1 remains low and K_OUT high. |
| 10 ms | PTT1 released during CPU2 startup. |
| 752 ms | Mask changes to 1 despite released PTT. |
| 753 ms | RF0 returns to the supply-on level. |
| 753.5 ms | Mask returns to 3. Supply model applies the request on this next board step. |
| 2,500 ms | Both inhibits asserted. RF1 still low, K_OUT high and supply commanded on. |

Before reset, mask 1 was present on 33 builds and mask 3 on four. RF0 is modeled active high on 2K and active low elsewhere. X means no sampled latch value.

With SPI exchanges disabled, mask 1 still appeared at 752 ms and persisted to 2,500 ms. The supply stayed commanded off. The initial mask transition therefore occurs even without a new CPU1 message. The follow-up below isolates one message class.

### What restores both inhibits

[148 restart branches](p0-study/mask-start.csv) · [SPI filtering harness](../experiments/mask_start.py)

CPU2 reset at 4,700 ms, PTT1 released 10 ms later. Each branch resumes the same checkpoint at reset +740 ms. The harness substitutes idle words on the CPU2 receive path for the next 60 ms. This isolates message classes during resynchronization only. Earlier messages and CPU1 state are shared.

| Messages admitted | Inhibits at +800 ms | Supply commanded on, 31 smaller builds | Supply commanded on, six 2K builds |
| --- | --- | --- | --- |
| All | Both | 31 | 6 |
| Only 0x23 | Both | 31 | 6 |
| Everything except 0x23 | RB14 only (CAT2 on 2K) | 31 | 0 |
| None | RB14 only (CAT2 on 2K) | 0 | 0 |

All 37 traces first write mask 1 at +751.5 ms. With 0x23 delivered at +752.5 ms they write mask 3 at +753 ms. On 09_11_21_B_V3.pk2, the same CPU2 GPIO writer at offset 0x5B14 is called from 0x2494 and 0x255C respectively. The CSV records both call sites per image. The first write is independent of the returning 0x23 message. Other traffic can restore the supply request on smaller units while RB15 remains low. These are latch observations at half-millisecond resolution. They do not establish a physical RF transmission.

For a separate CPU1 logic-only reset the model now keeps external LCD RAM, cursor, pending arguments and the LED latch along with expanders and potentiometers. The harness checks retained state through a 10 ms reset hold on all 37 images. This models a powered panel. Cold power loss and resetting the standalone application remain separate experiments.

| Scenario | RF1 at 2.5 s | K_OUT | Supply command | Mask |
|---|---|---:|---|---:|
| Normal PTT release | High | 0 | On | 3 |
| CPU2 reset, release during startup | Low | 1 | On | 3 |
| CPU2 reset, PTT held | Low | 1 | On | 1 |
| CPU2 reset, release, SPI disabled | Low | 1 | Off | 1 |
| CPU1 reset or both reset, PTT released | High | 0 | Off | 1 |

The [generic supply](../simulator/pa_supply.py) uses 60 ms rise and 300 ms decay time constants. The 1.3K set points use the owner's 36.0/44.1/50.3 V readings. Other set points are fixtures. At 44.1 V initial charge the modeled rail reached 31.6 V at 100 ms and 3.62 V at 750 ms. These numbers depend on the assumed discharge curve.

## Independent supply interruptions

[Virtual reset controls](../simulator/lab.py) · [Auxiliary model](../simulator/aux_sequence.py) · [2K results](p0-study/analog-dips.csv)

The new hold_reset method holds one application before its first instruction while the other processor, board and supply continue advancing. Use it between execution windows. The single-running-core path runs sequentially. The logic-only fixture retains CPU1 external expander and pot state. Plain application resets use the existing fresh-device fixture. Missing RF0 is modeled as supply off. Physical floating levels remain unknown.

The dip1 and dip2 cases hold one processor for 100 ms. The dip12 and dip21 cases initially hold both, release the first named processor at 100 ms and the second at 250 ms. CPU2-only loss moved the short mask-1 interval to 852–853.5 ms and reproduced the stale bias request. Cases including CPU1 reset ended with RF1 high and supply off in all builds. The CSV records boundary snapshots during held reset.

Six further schedules per 2K build vary +12, −12 and +5 independently or in sequence. The fixture supplies nominal/zero readings on AN3–AN5 and treats loss of +5 as loss of both logic rails. The first missing rail returns at 100 ms and the remaining one at 250 ms. PTT is removed at 10 ms. At 1,750 ms RF1 was high in all 36 cases. Only the 12 involving +5 ended with supply off. Bias remains **unknown** while any of these rails is invalid, even with RF1 high.

This is a discrete model. It omits hardware brownout thresholds, boot ROM, analog backfeed, independent expander power loss and actual PA gain. Analog-only changes affect ADC readings and confidence in the bias command. The smaller units lack confirmed equivalent ADC wiring.

## Why some warnings take a second

[148 input tests](p0-study/trip-delay.csv) · [74 timer writes](p0-study/trip-timers.csv) · [Queue trace](../experiments/trip_delay37.py) · [Timer probe](../experiments/trip_timers.py)

Times here start at fault assertion. With the original CPUs running normally the probe records CPU1 event enqueue and first sampled RF1 high separately. A second replay watches the RAM halfword write at the countdown load site. All 74 writer PCs matched the expected store. The countdown precedes enqueue. Additional foreground processing follows it.

| Countdown in approximate milliseconds | SWR, event 21 decimal | Drive, event 22 decimal |
|---:|---:|---:|
| 20 | 1 | 0 |
| 50 | 7 | 0 |
| 80 | 0 | 7 |
| 100 | 21 | 22 |
| 1,000 | 8 | 8 |

* The eight long timers are all six 2K releases plus 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2. The latter two have additional checks before the SWR timer starts. Their comparisons against 51 and 101 use internal units. They cannot be applied directly to AN1.

[Independent ADC steps](p0-study/trip-fields.csv) · [Operand probe](../experiments/trip_fields.py)

In both 15s builds the active-low SWR line must be accompanied by a forward field of at least 51 and a reflected field of at least 101 on this timer path. The 2015 RAM offsets are 0x2F0 and 0x2EC respectively. The 2018 offsets are 0x304 and 0x300. At fixed AN0 of 180 the forward field remained 581 (2015) or 515 (2018) while increasing AN1 from 8 to 160 moved the reflected field from 0 to 178. At fixed AN1 of 40 the reflected field stayed 11 when halving AN0 to 90 dropped the forward field to 144 or 128. This identifies the dependencies in the fixture without assuming a physical watt calibration.
* With RA15 held low and AN1 at 8, neither early pk2 queued the SWR event in 1.8 seconds. With AN1 at 160 as well, the timer started after 100.5 and 113.5 ms respectively, then counted another 1,000 ticks. AN1 at 160 alone also failed to produce that event on these two images. These results apply to the tested operating point.
* The 20 ms SWR outlier is 21_09_22_A_V3.pk2. The 50 ms group includes July 2019 pk3, both April 2020 pk3 revisions, and the September and December 2020 pk2 and pk3 pairs.

The warning delay does not measure the independent [analog trip](BIAS-RECOVERY.md) or RF extinction.

## Replacement protocol and panel

[CPU2 sender](../c-lab/cat_peer.c) · [CPU1 checks](../c-lab/watch.c) · [Repeated frames](p0-study/repeated.csv) · [Missing frames](p0-study/drop-sequence.csv)

Strict replacement peers stamp every report cycle even when measurements stay constant. Type 2 uses bits 10–15, types 5, 6 and 16 use bits 20–25, and type 7 uses bits 14–15 alongside the existing command echo. These are private simulator fields. Rebuild both replacement processors together. Stock traffic is unchanged.

CPU1 rejects identical generation numbers before consuming their payload or refreshing the timer. For six-bit fields it also rejects backward movement outside the forward half-range. The two-bit health field only detects identical generations. Freezing one whole report class during TX latched FAULT in 12–14 ms across 185 trials. Dropping one class took 9–11 ms in another 185. All remained faulted through 40 ms of resumed traffic. A sender producing fresh generations from a stuck sensor or a loop of multiple old frames remains a separate risk.

[Column transfer measurements](p0-study/columns.csv) · [518 screen checks](p0-study/lcd-columns.csv) · [PMP scheduler](../c-lab/tiles.c)

Three packed image bytes correspond to four controller columns. CPU1 tracks those groups per row and page, trims unchanged ends of each 32-byte transfer and merges changes separately from the last draw pass. TX power changed in 46.5 ms, standby SWR in 32.5 ms and manual C in 55.5 ms. Earlier row-only times were 57, 49.5 and 75.5 ms. RX retunes took 44.5–48.5 ms, 0.5 ms longer than before. Alerts stayed at 1 ms. No visible-page writes or scheduling overruns were reported. These figures exclude LCD glass response.

## Reproduction

From c-lab with the [compiled pair](STRICT-PEER.md), a private firmware folder and a separate output directory, run the following offline tests. The timer probe consumes the queue results.

~~~powershell
$env:PYTHONPATH += ";../simulator;../experiments;."
$env:SPE_FAST = "native"
python ../experiments/charged37.py $firmware "$out/charged.csv"
python ../experiments/charged37.py $firmware "$out/dips.csv" dip1 dip2 dip12 dip21 isolated
python ../experiments/analog_dips.py $firmware "$out/analog-dips.csv"
python ../experiments/trip_delay37.py $firmware "$out/trip-delay.csv"
python ../experiments/trip_timers.py $firmware $out
$env:SPE_LCD_MODULE = "LT-24064A1-603"
python freshness.py "$out/repeated.csv" --repeat
python freshness.py "$out/drop-sequence.csv"
python meter_refresh.py "$out/columns.csv"
python check_tiles.py "$out/lcd-columns.csv"
~~~


## Paired restart in the replacement simulator

[37 profile results](p0-study/wake-pairs.csv) · [Test driver](../c-lab/wake_trials.py)

The strict supervised board's reset control from OFF invokes `standby_restart()`. While OFF the guest continues servicing the peer. The simulator rejects a restart during discharge, pending storage, asserted PTT, detected RF, protection or missing inhibit acknowledgement. A rejected request must be repeated. This control is separate from the SPE-dash USB queue. It restarts the two virtual applications together and waits up to 80 simulated ms for a fresh inhibited response with the supply off. Firmware recovery and physical wake circuitry are outside this test.

Both replacement images must be rebuilt together. Their private SPI route word 0x3B now carries the six-bit lab profile number in bits 19–14. CPU2 withholds its rail request until a matching route arrives and latches a link fault on mismatch. This is a consistency check for a paired fixture, not hardware identification. After a nonzero temperature reading, a continuous AN0 loss lasting 20 ms trips the simulated thermal guard. An initially unpopulated channel or a sensor stuck at a plausible fixed temperature cannot be diagnosed by this rule.

All profiles rejected restart at 100 ms with the rail discharging and later with PTT2 asserted. The paired restart reached HOLD, then STANDBY after a fresh 7.100 MHz counter input. A 5 ms dropout was tolerated. Sustained loss asserted both inhibits. Injecting a wrong profile in a separate run yielded a link fault on every profile. These are replacement C applications running against virtual hardware profiles, separate from the original firmware traces.

From c-lab with the environment above run

~~~powershell
python ../experiments/mask_start.py $firmware "$out/mask-start.csv"
python ../experiments/trip_fields.py $firmware "$out/trip-fields.csv"
python -c "import build; build.build(watch=True); build.build(watch=True,strict=True)"
python wake_trials.py "$out/wake-pairs.csv"
~~~
