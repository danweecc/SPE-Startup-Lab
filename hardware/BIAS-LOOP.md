# Can protection cycle while drive stays on?

**Yes, in the reflected-power model.** The simulated input-overdrive comparator behaves differently. It continues to see the exciter even after the PA loses gain. The difference comes from where the two detectors sample RF.

This is a sensitivity study. The circuit topology comes from the [2011 2K-FA bias drawings](BIAS-READINESS.md). The smaller amplifiers, time constants, detector floor and comparator filters have no matching physical measurements. The calculated periods and ADC levels are unsuitable for setting real equipment limits. Do not reproduce these overloads on hardware.

[Stock results](response-study/loop.csv) · [AUTO before](response-study/auto-loop-before.csv) · [AUTO after](response-study/auto-loop.csv) · [Recovery and counters](response-study/auto-trips.csv) · [Update recovery](../docs/APPLICATION-RECOVERY.md)

## What changed in the simulator

The optional [BiasLoop](../simulator/bias_loop.py) tracks an upstream input detector, gain recovery, the PA forward and reflected bridge, a decaying detector envelope, a bias hold and two filtered digital outputs.

~~~text
Exciter ──┬── PA gain ── forward / reflected bridge ── load
          │      ↑                   │
          U28    │                  U27
          │      └── bias inhibit ───┤
          └───────┬──────────────────┘
                  ↓
           separate pin filters → RA14 / RA15 → CPU1 RF1
~~~

* U28 sees the drive before the PA. Removing bias alone cannot clear steady input overdrive.
* U27 observes reflection only above a modeled forward floor. When PA output collapses, the detector discharges. Bias can recover while the load is still mismatched, leading to a new trip.
* RF1 high prevents gain recovery. A cut by the analog path and a command from CPU1 are different events. Digital reports are latched for one simulation slice if the raw trip survives the selected filter time.

For an existing virtual Rig with a Plant and drive source, enable the experiment while paused.

~~~python
from bias_loop import BiasLoop

rig.board.analog = True
rig.plant.bias_loop = BiasLoop(hold_ms=0.5, pin_ms=0.25)
# Inspect after stepping the rig.
loop = rig.plant.bias_loop
print(loop.trips, loop.returns, loop.crossings, loop.pins)
~~~

The default Plant retains its previous behavior. With the loop enabled in OPERATE, this model supplies comparator decisions in place of the usual front-end protection calculation. It feeds averaged output into the existing ADC and thermal paths. Supply dynamics and bias substeps run at different rates. Use the dedicated fixture for reproducible results.

## Stock CPU1 and CPU2 experiments

The [runner](../simulator/loop_study.py) uses the [keyed checkpoint](DRIVE-RESPONSE.md) and holds the supply and exciter stimulus fixed. It feeds the loop's RF output back through both synthetic bridges and drives the two comparator pins separately. Each case ends on RF1 high or after 1.3 simulated seconds. Nine cases on 38 package labels give 342 trials. Three labels share binaries with other labels.

The bridge scale is 50 counts times the square root of synthetic watts. A nominal 12.96 W reproduces 180 forward counts before the mismatch. Both bridges receive the same normalized ratio, without independent calibration, noise, ALC or ATU movement. A 3:1 load gives a reflected voltage fraction of 0.5. The example uses 5 W drive, or 90 W for the separate overdrive case. No real power is applied.

| Stimulus | Pin filter | Bias hold | Stock profiles commanding RF1 high |
|---|---:|---:|---:|
| Matched | 0 | 0.5 ms | 0/38 |
| Steady input overdrive | 0 | 0.5 ms | 38/38 |
| 3:1 mismatch, established output | 0 | 0.5 ms | 36/38 |
| 3:1 mismatch, rising gain | 0 | 0.5 ms | 36/38 |
| 3:1 mismatch, established output | 0 | 20 ms | 6/38 |
| 3:1 mismatch, established output | 0.25 ms | 0.5, 5 or 20 ms | 0/38 for each |
| 3:1 mismatch, rising gain | 0.25 ms | 0.5 ms | 0/38 |

The two exceptions in the 36/38 rows were October 2015 and July 2018 1.3K-FA. Only the six 2K-FA profiles tripped with 20 ms hold and no filter. This stimulus did not establish a failed protection circuit in any amplifier. The detector model had already limited output. With the 0.25 ms filter, the pulses never reached the digital inputs.

For 08_06_26_A_V3.pk2 the unfiltered mismatch produced 167 modeled cuts before RF1 went high at 110 ms. The filtered mismatch gave 1,970 cuts over 1.3 s with no RF1 transition. A 5 ms hold reduced this to 252 and a 20 ms hold to 65. The simulated system can sustain this cycle without an externally pulsed exciter.

### Numerical limits

The experiment uses a 10 µs integration step, 25 µs gain decay, 450 µs recovery, 50 µs detector discharge and a 1 W forward floor. These are selected inputs, not measured propagation times. Varying the integration step through 10, 5, 2.5 and 1 µs produced 303, 306, 308 and 309 cuts respectively in a separate 200 ms continuous-permit test. The precise count depends on resolution. The cycling and loss of filtered pin reports persisted.

The CSV distinguishes comparator cuts, releases, upward crossings of the synthetic floor, and crossings visible in 0.5 ms average power. A brief peak can cross the floor repeatedly while the averages remain below it. The analog stage timing remains unresolved as explained in [the component analysis](DRIVE-BURSTS.md).

## Replacement CPU1

AUTO supports 37 profiles. February 2019 pk3 remains stock-only. The [AUTO fixture](../c-lab/auto_loop_trials.py) uses the same normalized signals for 130 ms after reaching keyed TX. Rising gain starts at zero in an already keyed rig. It does not model the whole PTT startup sequence.

**The initial condition exposed a missed fault.** With output established, the ADC path reported a bridge fault at the first 0.5 ms sample even with no digital trip. Starting with zero gain left the averaged forward readings below the existing 26-count check. All 37 profiles then cycled for the full observation with no RF1 withdrawal. The [baseline CSV](response-study/auto-loop-before.csv) records those results before the additional check.

[supervisor.h](../c-lab/supervisor.h) now includes an experimental secondary test. During driven TX outside tuning, both forward readings must be 12–25 counts and both reflected readings at least 40% of their respective forward values. Four qualifying samples at distinct millisecond timestamps within an eight-millisecond window raise BRIDGE_SWR. These choices are specific to the normalized experiment. Matching errors or correlated noise could produce false alarms. The existing fast checks and ATU probe limits remain in place.

All 37 AUTO profiles withdrew RF1 at 3 ms in the filtered rising-gain test. In that case both forward readings peaked at 19 counts. The simulated substeps showed five comparator cuts before the ADC fallback intervened. No digital comparator event was counted. With the pin report present, the same rising-gain test withdrew RF1 at the first 0.5 ms sample. Established overdrive and established mismatch also withdrew RF1 at 0.5 ms. None of the four controls tripped during the 130 ms window (matched input, a single disagreeing bridge, a lower reflected fraction on both bridges, and a two-millisecond excursion). These values are simulator observations at 0.5 ms resolution. Do not infer a hardware response guarantee.

### Persistent counters and return to Standby

The ISR still withdraws permission immediately and queues events. Foreground C code counts recorded drive events, SWR events and repeat records within one second of the preceding record. Simultaneous drive and SWR can count as two records and one repeat. These saturating counters cannot count analog cycles that never reach the digital pins, or reconstruct events lost to overflow. The existing RAM ring and overflow lock remain separate.

Use an optional [RestartStore](../c-lab/restart_store.py) for a persistent virtual rig. The host atomically replaces the local checkpoint after completed advance calls and before a CPU1 reset. An abrupt process exit can lose events since the last checkpoint. No new EEPROM addresses are used. Existing eight-word checkpoints are accepted. Keep a copy before opening a populated checkpoint with older tools, which only understand the shorter format.

~~~python
from autonomous import Pair
from restart_store import RestartStore

store = RestartStore("test-rig.json", 7, "bench-01")
pair = Pair(7, cold=True, store=store)
pair.advance(320)
print(pair.comparator_counts())  # drive, SWR, repeats
~~~

In the [restart trials](../c-lab/trip_trials.py), all 37 profiles returned to Standby 51 ms after release for one drive pulse and 251 ms after three. The chosen quiet intervals are 50 and 250 ms plus scheduling. The existing clean-input, relay and peer checks still apply. Recovery clears the warning without restoring OPERATE. Combined hardware faults remained locked. The totals survived CPU1 reset and checkpoint reopening with no stock EEPROM writes.

## What the stock timer changes establish

[Instruction offsets](response-study/constants.csv) · [Recovery windows](response-study/boundary.csv) · [Static cross-check](../simulator/drive_constants.py)

On 17_04_20_A.pk3 the normal branch loads 80 at +0x2DF0 and 40 at +0x2DF4. Revision E loads 80 at +0x2DF4 and 2 at +0x2DF8. The recovery halfword is stored after the input clears. The state machine tests reassertion during recovery and again at expiry. The 200/50 alternate pair is present in both revisions. On 08_06_26_A_V3.pk2 the normal path instead loads 100 and 10 at +0x3064 and +0x3068.

The April change specifically affects intermittent faults. It separates pulses after a much shorter clear interval without changing the 80 ms sustained timer. The later increase to 10 ms groups more interruptions together. This demonstrates the effect of the revisions. No manufacturer explanation establishes the intended cause.

## Reproduce

Use the native simulator setup from [the protection study](DRIVE-RESPONSE.md). Supply the library including 13_02_19_B.pk3. The following commands write fresh results to the working directory.

~~~powershell
$env:PYTHONPATH = "simulator"
python simulator/drive_constants.py constants.csv --library PATH_TO_LIBRARY
python simulator/loop_study.py loop.csv --library PATH_TO_LIBRARY
python simulator/update_trials.py full-update.csv --library PATH_TO_LIBRARY
python tests/test_loop_study.py
~~~

For AUTO, use the existing C lab toolchain and dependencies. From the repository root in PowerShell:

~~~powershell
$env:PYTHONPATH = (Resolve-Path simulator).Path
Set-Location c-lab
python -c "from build import build; build(watch=True, autonomous=True)"
python auto_loop_trials.py auto-loop.csv
python trip_trials.py auto-trips.csv
~~~
