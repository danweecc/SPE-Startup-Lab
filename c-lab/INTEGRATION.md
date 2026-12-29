# AUTO Full and CPU2 integration

[80 and 250 ms switching, lost ATU requests, queue capacity and 2K filter model](../hardware/SWITCH-PERIOD.md)

[CPU1 lost band request, filter response and replacement readback](../hardware/FILTER-REQUEST.md)

[Retained destinations and stale filter selection](../hardware/DESTINATION.md)

[RF pickup mode, expired requests and the limits of silence detection](../hardware/NO-ACK.md)

[IC1 interrupt load, burst timing and the RF diagnostics panel](../hardware/IC1-LOAD.md)

For the subsequent scheduling changes, current LCD measurements and remaining hardware gaps, see the [peripheral audit](PERIPHERAL-INIT.md).

**Simulator only.** This is replacement code for two simulated PIC32s. The 37 profiles cover 13 1.3K-FA, 13 1.5K-FA, four 1.5K Taurus, one 1K Taurus and six 2K-FA applications. The early non-Taurus 1K-FA is outside this set. Profile names identify the archived builds used as references. These tests execute our compiled pair with different board data. No original firmware image is required.

## Run the combined panel

After [installing the lab tools](../README.md#quick-start), run these commands in c-lab. Rebuild whenever changing guest sources.

~~~powershell
$env:PYTHONPATH="../simulator;../experiments;.tools;."
$env:SPE_FAST="native"
$env:SPE_LCD_MODULE="LT-24064A1-603"
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,graphics=True)"
python compare_panel.py --full --profile 4 --workspace ./private/bench
~~~

* Select **AUTO Full** and a profile, then **Load / reset**. The panel combines the graphical LCD, serial keys, LAB2 bridge, CPU2 CAT, editable menus, dynamic probe detectors, antenna loads and virtual journal. Add `--dark` for inverted pixels. Use **Toggle SPE-dash LAB** for the optional loopback connection.
* Try SET, SET, right arrow, SET. Check the proposed BEEP change. DISPLAY cancels or SET confirms. Allow the save to complete. Reload the same profile and check the result.
* Set 14050 kHz, leave PTT released and AN4 at zero, and apply. Assign the complex preset to ANT1 and choose **Tune / cancel**. Watch the pulses and commits. Reload, set 14050 kHz again and check the recalled network. Reassign external loads after reload.
* Without `--workspace`, EEPROM is temporary. The directory stores one SQLite file per profile. Each checkpoint captures the virtual medium after completed writes. A pending page may still be absent. The next session runs the guest recovery procedure. The profile label and digest must match. Use a separate folder for independent tests. Avoid simultaneous writers. Only virtual EEPROM persists. No live amplifier, stock backup or flash programmer belongs in this workflow.

## CPU2 acquisition and cooling

[Per-profile results](../hardware/auto-integrated/cpu2.csv) · [Board data](../hardware/auto-integrated/profiles.csv) · [Supply evidence](../hardware/SUPPLY-FAULTS.md)

| Profile group | CPU2 ADC scan | PWM outputs | PR3 |
|---|---|---|---|
| Six 2K-FA | AN0–5, AN8 | OC1 | 1439 |
| 14_10_15_A_15s.pk2 | AN0–2, AN8 | OC2 | 899 |
| 31_07_18_C_15s.pk2 and 29_07_19_A.pk3 | AN0–2, AN8 | OC1 and OC2 | 899 |
| Remaining 28 | AN0–2, AN8 | OC1 and OC2 | 449 |

The replacement ADC interrupt reads each completed scan bank in order. CPU1 sends a two-bit cooling request in bits 4–5 of the replacement type 60 command. CPU2 uses the higher of local AN0 and remote AN5 demand. The simulated duties are 25, 45, 70 and 100 percent at raw boundaries 100, 135 and 180. These are development choices. The output observations alone cannot establish which fans each wire drives. Four simulated capture channels expect edges within 250 ms. The matrix removes one channel per profile in rotation.

On the 2K fixture AN3–5 start at nominal divider estimates. Zero or saturation on any of the three for 20 ms latches a supply fault. Tests restore each channel after an 8 ms dropout, then force a sustained endpoint. AN8 full scale trips all six, including two older profiles without the ordinary 160-count rule. These checks detect extremes only. Actual auxiliary rail identities, voltage limits and thermal curves need calibration.

CPU2 RA14 high models the 2K supply alarm. The replacement reacts even in standby. This assumption needs verification against supply sequencing and the installed harness. CPU2 RA15 is unassigned. On smaller profiles both pins are ignored pending wiring evidence. CPU1 uses its own protection inputs independently.

### With PTT held

[Keyed alarm measurements](../hardware/auto-integrated/keyed_alarm.csv) use a stable virtual OPERATE state, PTT1 down and no applied exciter drive. Times are first observations at 0.5 ms resolution. The two rows use different stimuli.

| Injected condition | Both inhibit outputs asserted | RF1 withdrawn from transmit | KIN opens after PTT release | K_OUT opens after PTT release |
|---|---:|---:|---:|---:|
| 2K RA14 high, 6 profiles | 0.5 ms | 3 ms | 32.5 ms | 46.5 ms |
| Smaller boards, all tach edges stop, 31 profiles | 243 ms | 247 ms | 32.5 ms | 46.5 ms |

The first two delays start at fault injection. During the full 350 ms keyed observation both transfer commands remain asserted (mask 3). The final two delays start at PTT release. The [park handshake](RECOVERY.md) requires fresh idle notices and 30 ms of quiet. KIN opens first (mask 1), then K_OUT after another 14 ms (mask 0). The test verifies that both inhibit outputs and RF1 remain asserted throughout release, both faults remain latched and CPU1 records no EEPROM changes.

Qualification runs 9 and 10 used an older test that expected KIN to open while keyed. The quiet gate in v0.21.0 no longer permits that transition in this trial. The updated test measures the two phases separately. Tach timing includes the age of the last edge. These are simulated commands. Physical bias decay, contact movement and RF suppression remain unmeasured.

## LCD and protection under load

The foreground service schedules one queue at a time and tries at most three transfers per pass during the first 32 ms, then eight. Each attempt still checks PMP and controller readiness. A permanently busy bus must reach the timeout. A twelve-attempt prototype exceeded the guest execution budget. Display work stays outside the interrupt handler. DMA remains untested because a plain burst would skip the controller status and command transitions.

| Simulated milestone | [Earlier run](../hardware/auto-qualified/lcd.csv) | [Current run](../hardware/auto-integrated/lcd.csv) |
|---|---:|---:|
| First visible frame | 828.5–833.5 ms | 343.5–348.5 ms |
| Next changed frame following a frequency change | 350.5–359.5 ms | 177.5–195 ms |

[Combined test](../hardware/auto-integrated/full.csv) saves a setting, reopens the virtual EEPROM, feeds ICOM 14.050 MHz, subscribes to telemetry, changes temperature and bridge samples, and asserts CPU1 protection. A newer frame with different pixels appeared within 80 ms at 20 ms sampling. A fault was visible by 0.5 ms with contacts already open. There were no PMP overruns. This measures the next changed frame, without identifying each changed pixel or timing physical glass.

## Configuration and recovery scope

* [Host C sweep](../hardware/auto-integrated/fields.csv) runs the menu, lookup and dependency code against a memory adapter. It exercises both inputs, all profile radio rows, all applicable rate indices and every advertised CI-V address including disabled. 65,780 selections round-tripped and 1,988 invalid rate requests were rejected. This verifies configuration encoding. [Serial power tests](../hardware/auto-integrated/radio.csv) use FLEX-RADIO on both inputs. Other radios still need individual live-protocol qualification in simulation.
* Across 481 combinations of bank modes, 296,214 individual SET selections passed and 48,672 conflicts matched independent duplicate-slot or ineligible-selection checks. This varies one field at a time around those fixtures. Arbitrary sequences of interacting edits remain a separate problem.
* [Journal fault injection](../hardware/auto-integrated/prefix.csv) tests all 65 prefix lengths at every programmed page of one full-image transaction per profile. All 506,155 cases passed, including 3,838 repeated interruptions. Noncontiguous corruption and physical write behaviour remain unproven. [Dual-processor menu](../hardware/auto-integrated/menu.csv) and [ATU recovery](../hardware/auto-integrated/tune.csv) sample actual guest saves. [Combined ATU](../hardware/auto-integrated/full_tune.csv) checks a persistent graphical session with one load at 14.050 MHz.

## Physical startup boundary

[111 dirty-RAM starts](../hardware/auto-integrated/entry.csv) fill both 32 KiB RAMs with 55, AA or FF hex before reset. Each pair reached standby with watchdog progress and no EEPROM writes. The [startup assembly](startup.S) preloads RF1 and the two inhibit latches, establishes the stack and clears working memory. The [linker map](lab.ld) separates retained handoff and watchdog records. [Reset handling](mx_reset.h) checks the cause and programs the simulated peripheral divider. The fixture supplies the oscillator, reset trampoline at 0xBFC00000, identity records, initial sessions and peripheral behaviour. The application starts at 0x9D001000 with vectors in application flash.

Real boot ROM ownership, configuration words, clock and PLL lock, exception vector routing, watchdog postscale, retained RAM across the real loader, external latch states before GPIO initialization and recovery after a bad image remain unresolved. No physical deployment or rollback procedure has been validated.

## Reproduce the evidence

Use a fresh output directory. The host sweeps are separate from the simulated guest run.

~~~powershell
python qualify.py ./private/run --workers 6
python field_sweep.py ./private/run/fields.csv
python -c "from build import command; command('cc','-O2','journal_sweep.c','-o','build/journal_sweep.exe')"
python -c "import subprocess,pathlib; pathlib.Path('private/run/prefix.csv').write_bytes(subprocess.check_output(['build/journal_sweep.exe']))"
python check_qualification.py ./private/run
python -m unittest test_auto_workspace test_auto_board
~~~
