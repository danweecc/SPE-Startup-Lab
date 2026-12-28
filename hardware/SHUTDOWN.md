# Remote power, interrupted shutdown and recovery

[Cooperative shutdown and paired warm restart in the replacement firmware](../c-lab/COOPERATIVE-POWER.md)

[Wake wiring and Morse 73](ARMING.md#power-on-during-the-morse-farewell) · [CPU restart and inhibition](CHARGED-RESTART.md) · [Hardware index](README.md)

**An external wake source can keep CPU1 in its final loop.** USB silence alone cannot establish a clean reset. These results cover 37 dual-PIC32 application pairs in the virtual motherboard. The original 1K-FA uses a separate architecture. Do not induce brownouts or interrupt saves on real hardware.

## When the second controller matters

[74 OFF requests](p0-study/remote-refusal.csv) · [Harness](../experiments/remote_refusal.py)

With REMOTE ON active since boot or first asserted 400 ms before serial OFF (0x0A), all 37 builds kept ON_ALIM asserted and displayed POWER HELD BY REMOTE. In eight STATUS polls 36 builds returned warning R in each trial. The 2011 2K-FA displayed the refusal without a matching STATUS warning. Releasing the line 3.2 seconds after OFF resulted in virtual power loss a further 2.889–3.483 seconds later in all 74 trials. Other assertion durations may give different results.

Once OFF has been accepted, an external hold during the tones produces a different outcome. The companion SPE-dash trials drove a separate CAT input alongside the USB bridge. Whether asserted before or after the queued request, release before USB wake allowed a cold restart. If the two sources overlapped, power dropped only after the last source released and the amplifier stayed off. See SPE-dash `docs/power-sequencing.md`, `docs/held-power.csv` and `docs/remote-power.csv`.

## Separate processor resets

[222 trials](p0-study/shutdown-rails.csv) · [Experiment](../experiments/shutdown_cuts.py)

The harness takes over from the instantaneous power model after CPU1 has released its hold and REMOTE ON alone supplies logic. On external release, it assumes two decays V(t) = 3.3 exp(−t/τ). The fast rail uses τ = 20 ms and reset at 2.7 V. The slow rail uses τ = 140 ms and 2.3 V. At 0.5 ms resolution these cross at 4.5 and 51 ms. Swapping rails and restoring the external line at 8, 30 or 90 ms tests both orders. Resets remain asserted until restoration. External peripherals stay powered and recovery is instantaneous. These are sensitivity examples, **not measured thresholds or recommended off times**.

| Processors reset | Trials | CPU1 power hold and checksum-valid LCD response |
| --- | ---: | ---: |
| CPU1 only | 74 | 74 |
| CPU2 only | 74 | 0 |
| Both | 74 | 74 |

An LCD reply after 4.5 seconds plus polling cannot prove that CPU2 restarted or that the PA is ready. The model omits sub-voltage processor behaviour, actual reset circuits, watchdog expiry and rail coupling. The cal_diff column includes ordinary changes during shutdown on a sparse fixture.

## Interrupted EEPROM saves

[Sparse fixture](p0-study/shutdown-cuts.csv) · [Populated calibration](p0-study/shutdown-seed.csv) · [Changed fields](p0-study/shutdown-fields.csv) · [Field identification](../experiments/shutdown_fields.py)

From standby the harness presses front-panel OFF, captures writes and reconstructs each successive EEPROM image. Replaying the full sequence must reproduce the completed image exactly. The simulator observed 93–134 byte writes per build including unchanged values. last_ms is relative to the key press and excludes physical EEPROM programming time.

| Check | Sparse EEPROM | Populated calibration |
| --- | ---: | ---: |
| Prefixes compared including empty and complete | 4,642 | 4,642 |
| Different from both initial and completed image | 4,358 | 4,046 |
| Cold boots reaching power hold and answering LCD | 148/148 | 148/148 |
| Bytes still different from full save after a midpoint cut and reboot, per build | 47–61 | 44–53 |
| Builds with a changed mapped calibration byte after full save | 30 | 0 |

Cold boots used four cuts per fixture per build (before the first write, halfway by count, before the last write and after completion). Other prefixes were compared offline only. At every tested cut the number of differences at shutdown addresses after boot matched the count before boot. **Restart did not complete a partial save.**

Every observed calibration-map change in the sparse fixture was a LOW reduction byte going from FF to zero. The six 2K builds and 14_10_15_A_15s.pk2 did not show that change. The second fixture uses profile inspector values and a synthetic LOW reduction of one. No mapped byte differed from its pre-shutdown value across its 148 boots. The map includes initialization and hidden settings markers. Rewriting the same value still counts as write traffic.

The experiment assumes interruption between completed bytes. It cannot predict torn bits, physical page commit or collateral corruption. No factory dump was used. Keep an independent full backup and verify recovery byte-for-byte. A successful boot is insufficient to validate restored settings.

## Reproduction

From c-lab with the [native environment](CHARGED-RESTART.md), private inputs and a separate output directory run

~~~powershell
python ../experiments/remote_refusal.py $firmware "$out/remote-refusal.csv"
python ../experiments/shutdown_cuts.py $firmware "$out/shutdown-cuts.csv" cuts
python ../experiments/shutdown_cuts.py $firmware "$out/shutdown-seed.csv" seed
python ../experiments/shutdown_cuts.py $firmware "$out/shutdown-rails.csv" rails
python ../experiments/shutdown_fields.py $firmware "$out/shutdown-fields.csv"
~~~
