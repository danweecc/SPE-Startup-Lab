# WATCH and AUTO qualification

This page records the earlier baseline. See [AUTO Full](INTEGRATION.md) for current LCD timing, persistent EEPROM, CPU2 inputs and the expanded tests.

This is a simulator study of two replacement PIC32 applications. The 37 labels select hardware and EEPROM fixtures. They do not represent 37 different replacement binaries. We used the archived original firmware measurements as references. No vendor package, physical port, programmer or amplifier is needed.

**Current status.** AUTO can create a disposable starting image, run both foreground loops, change a setting from the panel, journal it, recover after a simulated interruption and drive a graphical LCD without asking WATCH to do that work. The simulator still supplies the boot descriptor, reset environment and external devices. Keep these programs off physical boards.

## Try the changes

Use the [root setup](../README.md#quick-start). From c-lab with the C tools installed, rebuild the guests after any source change. The graphical launcher reuses existing binaries.

~~~powershell
$env:PYTHONPATH = "../simulator;../experiments;.tools;."
$env:SPE_FAST = "native"
$env:SPE_LCD_MODULE = "LT-24064A1-603"
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,graphics=True)"
python compare_panel.py
~~~

Select a mode, choose the amplifier and click **Load / reset**. Loading a new session discards its virtual settings.

| Mode | What to try |
|---|---|
| AUTO | Read-only settings on the replacement pair. Try INPUT or change the counter frequency. |
| AUTO SET | Use SET, SET, right arrow, SET to preview the BEEP change. DISPLAY cancels. SET at the confirmation screen saves to disposable memory. Use CAT for the selected input. Wait for standby before switching inputs. |
| AUTO LCD or AUTO dark | Watch the actual simulated 240 × 64 controller raster. These modes use a separate CPU1 build and a read-only settings fixture. The first visible frame takes about 0.83 simulated seconds. |
| AUTO ATU | Use the established probe, select ANT1, assign a preset and press Tune / cancel. |
| AUTO RF | Run the tuner with separate dynamic PA and antenna detectors. As with AUTO ATU, the journal operates only on a temporary virtual device. |
| WATCH | Use the supervised pair for interactive development and comparison. The WATCH browser editor remains separate. |
| Original | Provide your own matching vendor image. The replacement menu instructions above do not apply. |

## What matched and what differed

[Matched snapshots](../hardware/auto-qualified/parity.csv) compare strict WATCH using framed SPI with AUTO at 7.100 MHz, after a move to 14.050 MHz and after pressing INPUT through the key matrix. All 17 fields matched in 111 snapshots. Fields include the two CAT words, selected route, operating mode, antenna, tuning commands, latch, inhibit outputs and both fault words. This establishes steady-state equivalence for those checkpoints only. It does not prove identical transient timing or full feature parity.

[Private accesses](../hardware/auto-qualified/private.csv) count distinct guest slots during the measured sequence after construction. WATCH CPU1 read 53 or 54 and wrote 32. Strict WATCH CPU2 read none and wrote four. Both AUTO processors had zero recorded reads or writes. The simulator also rejects AUTO access to that page. This does not exclude host setup, virtual peripheral stimulation or the host reading diagnostic state.

[Linked function inventory](../hardware/auto-qualified/functions.csv) compares symbol names and sizes in the guest ELFs. CPU1 shared 167 names, with four WATCH-only and 30 AUTO-only symbols. CPU2 shared 35 names, with one strict WATCH-only and eight AUTO-only symbols. Compiler inlining affects these totals. A common symbol name does not imply that its implementation or scheduling is identical.

| Area | WATCH | AUTO and remaining boundary |
|---|---|---|
| Execution | Supervisor dispatches foreground work | Guest timer and foreground loops schedule both processors. The simulator still models clocks, interrupts, bootstrap and board identity. |
| Configuration | A disposable WATCH program initializes settings | [Board fixture](auto_board.py) creates all 262,144 bytes independently. The test compares every byte against WATCH. A supplied restart image takes precedence. |
| EEPROM | Interactive workspace and host-assisted storage | Guest C handles sparse panel writes, page timing and rollback on provisioned virtual EEPROM. Original hardware storage suitability remains unresolved. |
| Display | Host schedules idle LCD pump calls | AUTO LCD uses a bounded guest foreground loop. Standard AUTO uses text. Rendering is still slower than desirable. |
| CAT and ATU | Browser editor, controls and host instruments | AUTO processes serial keys, CAT and tuning requests. The RF probe source, optional durable CAT record and external devices are laboratory fixtures. |
| Reset | Includes the WATCH software reset experiment | AUTO retries startup announcements and locks out on loss. Its virtual power cycle and retained state are not proof of physical reset recovery. |

## Discoveries and evidence

### A menu write exposed two integration faults

The original AUTO menu path attempted immediate readback after an EEPROM byte write and raised BUS. A journaled save then exceeded the peer watchdog interval on input 2 because the input-selection bit was mistaken for a power request. CPU1 now keeps pairing traffic active during an inhibited save with either input selected. Dependency results enter the journal through the existing field mask and a sparse staging bitmap. The operation re-reads configuration after commit or rollback.

[All 37 menu trials](../hardware/auto-qualified/menu.csv) cancelled an edit, committed BEEP and the next radio choice on each input, restarted from the completed image and recovered from a torn BEEP page. Five bytes outside the virtual journal changed per profile. The radio labels vary among KENWOOD, KENWOOD PASSIVE and KENWOOD POLL. These tests do not cover every CAT option, dependency combination or interruption point.

### CPU2 can restart with an unchanged ID

A single lost type 57 announcement used to leave a gap. CPU2 now repeats it on pairing requests and waits for type 56 before accepting ID fragments. A previously paired CPU1 latches a link fault on a restart. [111 trials](../hardware/auto-qualified/loss.csv) interrupted CPU2 during tuning with its previous ID. Dropping two notices produced a CPU1 fault within 9.5 ms. Losing the first acknowledgement produced a fault within 2.5 ms. Suppressing every notice produced a timeout within 32 ms. Both transmit inhibits stayed asserted, contacts remained open and EEPROM was unchanged. This protocol is private to the replacement pair. Rebuild both applications together.

### Hardware identity and analog response

[Board definitions](../hardware/auto-qualified/profiles.csv) join measured GPIO and expander states, ADC channels, direction masks, filter type, fan arrangement, supply selectors, detector family, CAT layout and identity. Port labels describe firmware observations. They cannot resolve physical destinations on the smaller boards. Six 2K entries sampled CPU2 AN3, AN4 and AN5 in the original traces. AUTO still scans AN0, AN1, AN2 and AN8 on CPU2. Those three additional rail inputs are a remaining integration gap.

[99 recorded identities](../hardware/auto-qualified/revision.csv) booted to inhibited standby. The two limit columns are table lookups, not new threshold injections. For 08_06_26_A.pk1, the archived WATCH comparison fixture uses 255 at 0xB3, while the corrected stock study uses 21. The board definition records both to preserve reproducibility. For identity 23 the stock study reports 500 and the replacement table retains 350, in hundredths of SWR. No threshold was relaxed. See [admission study](ADMISSION.md).

[Detector trials](../hardware/auto-qualified/analog.csv) split forward and reflected response for the PA and antenna paths. A 100 W synthetic step produced 242 counts after 0.1 ms, 500 settled and 179 after 0.5 ms of decay. The current estimate uses 60% efficiency, a 2 ms time constant and the reference shunt conversion. Current and the 220 ms peak diagnostic are standalone checks. Only the four bridge channels feed the integrated probe test. The nominal 5 W probe saved a match on all 37 profiles with no modeled contact overlap. Identical timing on that one load does not validate the detector model against physical amplifiers.

[Graphical trials](../hardware/auto-qualified/lcd.csv) used one polarity per profile, alternating by ID. The host made zero idle-pump calls and recorded no PMP overrun. The first completed frame appeared in 828.5–833.5 ms. The next changed frame after a frequency step took 350.5–359.5 ms. A changed frame does not bound convergence of every displayed field. Larger pump batches exceeded the foreground instruction budget in development. The current variant makes at most three calls per pass.

### Other qualification groups

- [Cold startup and power interruption](../hardware/auto-qualified/cold.csv), [supply ramp and discharge](../hardware/auto-qualified/supply.csv) and [shutdown resets and torn ATU pages](../hardware/auto-qualified/event.csv).
- [Both PTT inputs and protection trips](../hardware/auto-qualified/key.csv), [two Icom frequency reports without a counter](../hardware/auto-qualified/cat.csv) and [FLEX power acquisition and return](../hardware/auto-qualified/radio.csv).
- [Noisy tuning, interrupted journal recovery and recall](../hardware/auto-qualified/tune.csv). All 37 profiles completed the selected load with no rewrite on recall.

## Reproduce

Run from c-lab with the environment above. Keep assertions enabled. Use a new results directory for a changed build. The runner compiles the strict WATCH pair, ordinary WATCH, AUTO and the graphical CPU1 variant. Use a separate output path for partial runs.

~~~powershell
python check_qualification.py
python qualify.py ../results/full --workers 6
python check_qualification.py ../results/full
python qualify.py ../results/one --built --profile 5 --groups audit menu loss lcd
python -m unittest test_auto_board test_restart_store test_probe_panel
~~~

The first command checks the recorded CSVs. The full run executes virtual processors and takes substantially longer. The [workflow](../.github/workflows/auto-qualification.yml) runs on relevant pushes, pull requests and manual dispatch after publication. It uses no private firmware. Qualification covers the selected fixtures, not all fault timings or all settings. No result authorizes physical flashing, RF operation or changes to factory EEPROM.
