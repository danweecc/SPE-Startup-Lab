# Counter stability, restart recall and exciter recovery

The [follow-up qualification](QUALIFICATION.md) tests repeated restart notices and lost acknowledgements. This page records the original one-shot announcement.

These tests exercise our replacement CPU1 and CPU2 in Startup Lab with the 37 board and firmware profiles. They do not change the original applications. No real amplifier, exciter or physical EEPROM was connected. The [earlier recovery study](RECOVERY.md) describes the baseline.

## Why 106 searches disappeared at −50 ppm

The gate counts whole edges. At some frequencies a steady source falls between two counts. For example, a simulated 21.126 MHz source could produce 21,126 and 21,124 kHz. The application formerly treated a one-count step as a retune. This could invalidate the route before the search or cancel a search already in progress.

CPU1 now qualifies completed gates after applying counter trim. It keeps the raw value for calibration. The 8 ms gate permits a one-count deviation of 1 kHz and the 4 ms gate permits 2 kHz. The reference stays fixed during isolated deviations. Three consecutive gates at the same displaced value move it. An intervening return to the reference clears the streak. Zero, another band, an invalid band or a larger jump passes through on the first completed gate. The counter needs two compatible gates before a counter-based tune begins. This logic does not smooth CAT data or raise an SWR limit.

The [baseline](../hardware/stability-study/before.csv) reproduces 59 cases without a search and 47 cancellations across 36 profiles. All 106 now agree with their [zero-offset controls](../hardware/recovery-study/control.csv) in every recorded field except ppm. There were 87 saves and 19 protection stops.

The [expanded run](../hardware/stability-study/final.csv) applies all 12 frequencies to every profile, including profile 23. Each profile/frequency uses its archived noise assignment. The initial run preceded the restart protocol changes. We repeated the matrix on the final binaries.

| Outcome at −50 ppm | Runs |
| --- | ---: |
| Saved | 370 |
| SWR protection, no writes, 21.300 and 21.474 MHz | 74 |
| Cancelled or failed to start | 0 |

In the [change tests](../hardware/stability-study/events.csv) a 14.050 MHz tune stopped within 8.5 ms after a step to 7.100 MHz or loss of counter input. A sustained change to 14.051 MHz took 17.5–26.5 ms. No writes followed. These are observations at one injection phase with 0.5 ms sampling. A real one-count change is deliberately delayed. A source which never stays at the new value for three gates can remain on its original reference. The sweep covers these 12 frequencies, not every possible gate phase or the full TR0003 sweep.

## Optional restart checkpoint

The simulator can associate a private [checkpoint](restart_store.py) with one virtual amplifier and radio pair. Pass a fresh RestartStore(path, profile, rig_id) as the store argument of autonomous.Pair. Use the same persistent path and unique rig ID on the next launch, and load the matching virtual EEPROM via journal=True and restart=image. Keep one writer per path. The artifact holds settings and is local to the operator. It must stay outside source control.

The fixture checks the record digest and profile/rig identity and replaces the file atomically after flushing the new contents. It injects the words into the replacement processor's virtual boot descriptor. There is no extra amplifier EEPROM allocation. The host file is a lab assumption. It cannot certify hardware power-loss durability, detect rollback of an old valid file or identify a swapped physical radio.

### ATU boundary at 14.050 MHz

After a completed tune the fixture explicitly calls store.remember(pair) for the last saved ATU address, frequency, selector and input. At restart CPU1 checks the route, address spacing, adjacent selector, same band, original hold interval and a maximum difference of 2 kHz. It requires an erased nominal entry and a counter-derived frequency. A populated nominal entry has priority. The borrowed setting does not redirect the nominal address. While borrowed, automatic tuning and manual saves are inhibited. Change to an unambiguous route or restart without the hint before intentionally retuning.

All [111 restarts](../hardware/stability-study/edge.csv) recalled the same modeled network with no writes. Seven profiles (0, 3, 15, 21, 22, 23 and 31) saved selector 73 at 14.049 MHz. At 0 and +50 ppm they used the saved match without sending a new probe. In these 14 rows the two tune fields are zero because no tune was opened. The other 97 cases used their normal match. The observation window after pressing TUNE was 115 ms.

### CAT power

The SPI observer saves the override receipt before CPU2 can accept it and retires it on a return or conflict notice. On startup a pending record latches link lockout. CPU1 checks its current CAT configuration and protocol mode before handing the value back to CPU2. The normal quiet interval, open contacts, idle peer and fresh power query still apply. CPU2 restores only when the radio reports our expected override. An independent edit suppresses the set command. A return is verified by another read. No step clears the fault or grants transmit.

| [FLEX protocol experiment](../hardware/stability-study/cat.csv) | Cases | Result |
| --- | ---: | --- |
| Both processors independently reset, external devices retained | 37 | 73 restored and verified |
| Fresh pair and virtual devices, EEPROM and host record retained | 37 | 73 restored and verified |
| Fresh pair, second input independently edited to 59 | 37 | Edit retained, no set issued |

The [single-reset radio tests](../hardware/stability-study/radios.csv) additionally cover FLEX, Kenwood, Yaesu and Icom on both inputs of one profile. The [negative cases](../hardware/stability-study/negative.csv) cover a changed or already restored value, silence, re-keying, lost communication and RF. The full blackout matrix uses FLEX only.

## Reset timing

One seeded single-processor reset per phase per profile exercised supply ramp, transfer, keyed operation, ATU and shutdown. Another 37 trials tore the target EEPROM page at seeded byte offsets and checked rollback outside the existing journal. Together with 111 frequency changes there are 333 rows. The offset column is in half-millisecond steps except for the torn byte count.

On profile 22, a CPU2 reset 145 ms into tuning previously allowed the probe to continue for the entire 120 ms observation. The provisioned CPU ID could stay the same across resets. A fresh CPU2 now announces its first pairing request with private type 57. An already paired CPU1 latches LINK. The last active sample in that replay was 2.5 ms. A dropped announcement remains a limitation, particularly if the same ID is reused. This is a simulation protocol, not a hardware interlock.

The timing column records the last sample with a probe request or either inhibit missing for reset rows. Zero means none observed. Maxima were 8.5 ms for tuning and 4.5 ms for keyed operation. The final commanded contacts during switching and keyed resets retained K_OUT alone while PTT was held. A command bit does not establish the mechanical contact position or absence of RF. Two shutdown samples (27 and 36) ended with no latched faults and both contacts open. This is phase sampling, not exhaustive fault coverage.

## Difficult load at 3.552 MHz

The [original traces](../hardware/recovery-study/stock.csv) used an initially empty match. The TR0003 load has a bare SWR of 3.8535. Our normal AUTO limit remains 3.50. No automatic probe is authorized by this experiment.

An [offline comparison](scalar_rescue.py) feeds three synthetic scalar measurements into the portable integer C estimator and searches a shrinking neighborhood using only measured reflection. It evaluates final SWR against the simulated complex load. The test uses the ideal component network, 90 ms per state and averages the final 60 ms. It excludes physical relay time, component tolerances and radio response. The [111 trials](../hardware/stability-study/rescue.csv) are 37 detector seeds per noise condition, independent of processor profiles. The worst final SWR was 1.11748. Quiet quantization gave 1.0242. Nominal and stressed median SWR was 1.00558. These results show a match is available under the model. They do not justify relaxing protection.

## Reproduction

Use the [TR0003 setup](TR0003.md) in c-lab. Supply the original sweep locally as $sweep. Use an empty output directory for a fresh run because the sweep runner resumes by profile and frequency. The archived before.csv used the original counter logic from aecf507 with the replay options of the new runner, omitting --cross.

~~~powershell
$out = "../hardware/stability-study"
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,page_test=True)"
python recovery_sweep.py $sweep "$out/final.csv" ../hardware/recovery-study/sweep.csv -50 --cross
python stability_trials.py "$out/events.csv"
python restart_trials.py edge "$out/edge.csv" $sweep
python restart_trials.py cat "$out/cat.csv"
python reset_session.py "$out/negative.csv" --negative
python reset_session.py "$out/radios.csv" --radios
python scalar_rescue.py $sweep "$out/rescue.csv"
python -m unittest test_restart_store
python check_stability.py
~~~

The checker reads only the CSV files. Keep Python assertions enabled.
