# LAB3 page writes, cold recovery and standby RF

See [the physical EEPROM and compact journal update](PHYSICAL-37.md) for revised single-page timings and the current marker format. See [the 37-build storage and standby study](STORAGE-37.md) for the current write paths, timing, startup interlocks and detector results.

This revision is for the replacement firmware in Startup Lab only. Run the server and simulated pair as in [Serial configuration](SERIAL-CONFIG.md). The measurements below supersede the original immediate-write estimates. No vendor firmware is modified.

## Standby transmit

The [SPE Expert 1.3K-FA third-series manual](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.3.0.Third.Series.pdf) describes standby transmission from the exciter, with antenna, band and tuner functions retained. It describes the power measurement at the tuner input. This supports modeling a through path. It does not establish detector accuracy at low levels, the exact display during standby TX or identical wiring across models.

With a valid settled route in STANDBY, enable the virtual PA model, select a nonzero drive and hold the simulated PTT for the active input. The LCD shows STBY, TX, RADIO TX / PA BYPASS, forward power on a 100 W scale and both SWRs. The PA is bypassed, the tuner may still be active. The displayed watts represent modeled forward power before tuner loss. PA watts, bias, heat and current are separate. SWR ATU is measured on the radio side of the matching network. SWR ANT uses the load. The same readings can coincide. Unkey to return to receive. With no valid forward sample, a zero SWR is not a match indication.

Binary mode 9 means standby TX. The legacy adapter maps this to S and T. HOLD is still used for a blocked or unsettled route. The simulated RF source requires PTT and the virtual model. This is not a claim that all original SPE models meter an unkeyed carrier.

## Direct control and settings

Open lab3.html on the local SPE-dash server. The operating controls issue volatile requests. For an advanced client, serial_config.Link.control accepts frequency in integer kHz, input 1 or 2, an assigned and eligible antenna number, or power index 0, 1 or 2 where supported. The UART operation is 6 at logical offset zero with five data bytes. The first byte selects frequency (1), input (2), antenna (3) or power (4). The remaining four carry an unsigned little-endian value. No button emulation or settings writes are involved. Zero frequency releases the override. CPU1 follows its existing guard and switching process. Acknowledgement means accepted, so observe the resulting route before relying on it. Active TX, PTT, protection, pending settings operations and busy routes inhibit changes. These requests do not key RF or enable the PA.

The settings page adds nominal frequency lookup, active slot and antenna assignment controls for each scope, and mode selectors where available. The existing dependency editor checks changes and produces a preview. Review changes to other pages before applying, particularly RX settings. The displayed nominal slot can differ from a live held slot near a range boundary.

## EEPROM model and recovery

The reference is the [Microchip 24LC256](https://www.microchip.com/en-us/product/24LC256), which supports a 64-byte page, 400 kHz and a maximum 5 ms programming cycle. This is a modeling choice. Neither the part number nor additional free space has been established on the amplifier.

* page_bus.py implements a simulated page controller and storage. The CPU1 HAL uses a 64-byte DMA buffer and a command/status interface. A read costs 68 bus octets, a write 67 and a readiness probe one. Nine clocks per octet include ACK. Progress is quantized to the 0.5 ms simulator service interval. Programming starts after the bus transfer. Busy probes NACK. The driver polls and reads back each completed page. The page buffer wraps within its boundary. CPU1 always submits aligned pages.
* The timed path covers LAB3, Unified configuration commits and recovery, automatic and manual tuning saves, and persistent antenna edits. Legacy byte-at-a-time reads and standalone editing retain their earlier timing. Start and stop edges, analog brownout physics and EEPROM aging are not modeled. Counts describe page programs in this run, not remaining lifetime.
* CPU1 uses separate simulated nonvolatile storage beyond the 256 KiB amplifier image. The auxiliary device is modeled as 32 KiB. Metadata is at relative offset 0, the marker at 64 and old pages at 128 + 64 times the compiled page index. Each layout has at most 128 groups. No unknown amplifier EEPROM region is borrowed. A physical implementation still needs a verified storage location and a real bus driver.
* The SQLite physical_pages table persists completed page programs, including partially programmed prefixes when requested in a cut test. It is separate from the last published workspace generation. CPU1 chooses recovery and writes the pages. Python presents the raw media and publishes the guest result. There is no host decision to choose a backup image. Use one Unified process per workspace. Reopen an interrupted workspace in Unified before attempting other editors.

### CPU1 sequence

1. Stage and check the complete logical request. Read each affected physical page. Skip unchanged pages. Save the complete previous page, including adjacent reserved bytes, and verify it. The compiled page map supplies all destinations.
2. Write and verify version, profile, page count, changed bitmap and CRCs. Program the dedicated marker page to zero. No target page changes until it is verified.
3. Merge masked settings or ATU bytes into each saved page and program the destination. Poll for readiness and verify each readback. Work runs in the foreground and yields to interrupt service.
4. Clear the marker to all FF only after verification. This is the commit point. Power failure after this point can lose the reply even when the new settings are durable. Re-read instead of blindly repeating a transaction.
5. On restart, an entirely erased marker permits startup. Any other marker requires validating the header and all saved pages first. Restore from the compiled page map, verify and clear the marker last. A second interruption repeats recovery. A bad active header or checksum inhibits startup. PTT before the commit point aborts the transaction and triggers recovery when required.

This is an undo journal. CRC is an accidental-corruption check. Tests do not prove arbitrary multi-page corruption, power supply failure modes, wear endurance or real-hardware recovery. Firmware/record map changes during an unfinished transaction are unsupported. Retain the same simulator build and a separate user backup.

## Results

| Replacement profile layouts | ATU positions each | Backup | Restore including readback |
|---|---:|---:|---:|
| 17_05_11_A.pk1 | 1608 | 739.5 ms | 3750 ms |
| 35 standard layouts | 1848 | 848 to 849.5 ms | 4295.5 to 4303.5 ms |
| 08_06_26_A_T.pk5 | 2052 | 944 ms | 4797 ms |

The 37 full restores covered 68,340 positions, with deliberately changed data, two CAT settings, antenna assignments, other controls and an unrelated sentinel. Times are simulated at 115200 baud. Preview and UI overhead are excluded. Profile 7 recorded 101 target and 104 journal programs, 820 busy responses and 205 successful readiness polls. The marker page took two program cycles.

* check_cuts.py opened a fresh pair for each of two failures on every layout. After one target page had completed, 31 bytes of the next were programmed before loss. All 37 returned the exact prior image. After durable commit and before acknowledgement all 37 retained the new image.
* journal_sweep.c compiles the same C state machine as a native test with a deterministic page port. It now tests every prefix from 0 through 64 programmed bytes at each write in the full-image fixture. [All 506,155 checks passed](../hardware/auto-integrated/prefix.csv). In 3,838 of those cases a second cut was injected after 23 bytes of the first recovery write. Both metadata and saved-page corruption tests inhibited recovery on each profile. This is a prefix-failure model, not an exhaustive electrical failure simulation.
* check_operating.py selected an antenna, frequency, power and both inputs on all profiles, rejected a frequency change during standby TX and confirmed 25 W through, 0 W PA, no bias and no settings generation change.
* profile_pages.py measured a 96-byte ATU update on profile 7 with timed UART, two CAT inputs, graphics and push telemetry. The uninterrupted run averaged 3,526 and 1,114 translated instructions per half ms on CPU1 and CPU2. Peaks were 17,015 and 1,676, below the dispatcher's 36,000-instruction comparison budget. Five simultaneous INT3/INT4 pulse trials had maximum observed delays of 13 and 101 translated instructions to first and second ISR dispatch, respectively. Injection granularity is a translated block. These values are not cycle-accurate physical latency bounds.

## Reproduce

Run from tools/startup-lab/c-lab in the existing development environment. Use assertions enabled. The native test requires a host C compiler.

~~~powershell
python -c "from build import build;build(True)"
python check_transfer.py
python check_cuts.py
gcc -O2 -Wall -Wextra journal_sweep.c -o build/journal_sweep.exe
build/journal_sweep.exe
python check_operating.py
python profile_pages.py
python -m unittest test_transfer test_state
~~~

Native sweep CSV columns are profile ID, page programs in the fixture, cut cases, and repeated cuts during undo. The browser test in SERIAL-CONFIG.md also checks frequency override, return to tracking and the standby meter.
