# Cooperative OFF and a coordinated warm restart

[CPU2 hang tests, framed SPI2 and guest watchdog lockout](../hardware/CPU2-HANG.md)

[Watchdog recovery, retained RAM, power latch and final SPI timing](../hardware/WATCHDOG-RECOVERY.md)

[Reset wiring and the independent PIC32 software-reset experiment](../hardware/PIC32-WARM-RESET.md)

A wake request during the Morse **73** queues one restart. CPU1 finishes the farewell, checks that the virtual PA has discharged and asks CPU2 to confirm both inhibits. Only then does the simulator reset the pair. A successful restart ends in **HOLD** until a valid frequency returns. It never restores OPERATE automatically.

This is an experiment with **two replacement C programs** and 37 profile-specific workspaces. The build names identify the EEPROM layouts and board profiles. The experiment does not execute 37 vendor shutdown routines. See [original shutdown observations](../hardware/SHUTDOWN.md) for the separate DTR and REMOTE ON experiments. The 1K-FA is outside this PIC32 model.

## Try it offline

Use the [unified lab environment](UNIFIED.md) from the c-lab directory. Pick an unused workspace name. The write option affects that virtual workspace only.

```powershell
python unified.py wake-demo.db --new 7 --write --strict-peer --graphics
```

1. Open the printed web address. Apply 7100 kHz with zero RF and both PTT inputs released. Wait for STANDBY.
2. Enable **CPU2 supply supervision and variable efficiency**, click **Use PA model**, then **Apply CPU2 inputs** under independent sensors. Keep the healthy defaults. Leave the separate timed transfer-contact fixture disabled.
3. Record the two boot IDs. Select OPERATE, allow the rail to stabilize and press OFF.
4. Click **Queue warm restart** while OFF. Try **Cancel restart** before the farewell ends to remain parked. A parked pair can accept a fresh request later.
5. Check that both IDs changed. Reapply the frequency to leave HOLD. After a fault use the explicit reset control and recheck the board inputs.

The web panel reads the simulator directly. A separate LAB3 client can run `python boot_client.py` with exclusive use of the loopback bridge. It queries the IDs without requesting wake. No production SPE-dash or amplifier firmware changes are required for this test. Never send the experimental commands to an amplifier.

## Who decides

| Phase | CPU1 action | Conditions to advance |
|---|---|---|
| 0 RUN | Service keys, UART, SPI and protection | OFF enters the inhibited path. An active transaction must first finish or abort. |
| 1 DRAIN | Request zero rail and play ten marks on a timer | Farewell finished, idle sensing and relay feedback, no transfer, paired peer, both inhibits and discharged rail stable for 20 ms |
| 2 PARKED | Continue monitoring inputs and servicing the watchdog | A wake is pending and the idle checks still pass |
| 3 PREPARE | Send OFF with a restart request | CPU2 confirms no PTT, no rail request or active rail phase, both inhibits and no fault |
| 4 COMMIT | Publish the decision to the supervisor | Host rechecks board and storage, reloads both guests and requires two fresh IDs and an inhibited response |

DRAIN can go straight to PREPARE when wake is already queued. The dot is 55 ms, a dash is three dots and the character gap is three dots. There is one final dot interval before quiet qualification. Repeated requests do not extend the six-second deadline. Another OFF, cancel, PTT, detected RF or a protection event cancels a pending wake. A late board veto also withholds restart. If the returning pair cannot be confirmed the lab freezes in FAULT. The reset itself is a simulator operation. There is no implementation of a physical reset circuit, powered-off USB listener or bootloader here.

## Paired session protocol

In the strict lab each virtual boot supplies a nonzero random 32-bit ID to each guest. CPU1 gets its existing session word and CPU2 gets a word in its virtual profile at offset 0x1F10. IDs indicate continuity, with a small possibility of a collision. They do not authenticate messages.

[CPU1 and CPU2 handshake](pair_boot.h) uses a sixth CPU1 SPI slot. Bits 31..26 carry type 0x3A, 25..20 a rolling six-bit sequence, 19 prepare or acknowledgement, 18 OFF and 15..0 a halfword. The low two sequence bits select sender low, sender high, peer echo low and peer echo high. CPU2 responds in place of its ordinary report for that exchange. Both halves and their echoes must match before enabling the rail. A changed established ID or expired exchange triggers link failure. The session timeout is 32 ms once exchanges start. CPU1 accepts a ready acknowledgement for at most 8 ms. The six-bit counter wraps and provides no guarantee against arbitrary replay.

The simulator reserves CPU1 words 935..939 for relay feedback and 940..946 for the wake command, phase, peer ID, paired flag, ready acknowledgement, queued flag and deferred OFF. Power preferences retain their own 180..251 range.

LAB3 uses the existing UART request bytes `55 55 55 01 op op`. A5 returns 24 bytes. A6 queues wake and A7 cancels during strict OFF. Poll A5 to observe the result. A0..A4 retain their existing layouts.

| Offset | Little-endian field |
|---|---|
| 0..5 | 53 50 01 03 04 00 |
| 6..17 | CPU1 ID, CPU2 ID, CPU1 uptime in ms, each 32 bits |
| 18..21 | Phase, flags, mode, inhibit mask, one byte each |
| 22..23 | CRC-16/CCITT-FALSE over bytes 0..21 |

Flag bits 0, 1 and 2 indicate paired, wake pending and ready. Treat a missing paired bit as unconfirmed even when cached IDs look valid. [Example decoder](boot_client.py) compares two confirmed samples. This extension has no dependency on LCD contents.

## Measurements

| Campaign | Observed result |
|---|---|
| [Queued wake](../hardware/p0-study/cooperative-wake.csv) | 37/37 returned to HOLD after 1,713 ms of simulated time from the test's post-OFF timestamp. All ten marks were observed. Duplicate requests, cancellation and requeue produced one restart, two changed IDs and identical EEPROM. All reached STANDBY on fresh frequency input. |
| [Guards](../hardware/p0-study/cooperative-guards.csv) | 37/37 refused immediate restart during discharge and PTT2. The thermal input and wrong-profile controls also tripped. |
| [Reset and SPI loss](../hardware/p0-study/cooperative-faults.csv) | 740/740 reached FAULT with inhibit mask 3. The five injection points were after initial bootstrap, immediately after OFF, 30 ms into drain, PREPARE and after paired reload before verification. The last 148 froze on failed qualification. |
| [Parked after cancellation](../hardware/p0-study/cooperative-parked.csv) | 148/148 remained OFF after cancellation via A7 and reached inhibited FAULT on injection. Each of the six stages was tested with a CPU1 reset, CPU2 reset and loss in each SPI direction. |
| [OFF while writing](../hardware/p0-study/cooperative-busy.csv) | 37/37 finished the targeted ATU transfer before acting on queued serial OFF and wake. The saved image survived both processor resets. |
| [One CPU reset during storage](../hardware/p0-study/cooperative-storage.csv) | 74 pending writes recovered the previous image. 74 post-commit cases retained the new one. All latched FAULT and required a paired reset before STANDBY. |
| [Scattered torn writes](../hardware/p0-study/scattered-pages.jsonl) | 1,665 recovery cases across settings, ATU and combined updates, including 888 with another cut during recovery. The resulting image matched the expected transaction outside reserved journal scratch. |

The normal PA fixture uses a 500 ms exponential discharge time constant. **1,713 ms is not a restart timer.** CPU2 requires a reading below 3.0 V and faults after 4 s without adequate discharge. In [the profile 7 test](test_pair_boot.py), both 1 s and 2 s time constants kept the pair OFF at 1.8 s. By 4.2 s the first had reached HOLD and the second had latched FAULT without rebooting. These limits are replacement firmware choices. They do not establish physical amplifier timings.

The page campaign uses a separate virtual internal U3 journal fixture. Each 64-byte page has a nominal 5 ms programming window after STOP. The seeded model picks a fraction of 512 bit positions according to elapsed time and applies those target bits in shuffled order. Cuts sample start, one intermediate point and completion for each recorded program. The follow-up cut occurs halfway through a selected recovery program when reached. Actual EEPROM failure patterns, physical journal availability and arbitrary corruption remain unverified. Do not reserve or overwrite these addresses on an amplifier.

## Reproduce

Run with Python assertions enabled. The scripts use temporary databases and create reports in the current directory. The tests use build-specific profiles and the lab's configured MIPS toolchain.

```powershell
python -c "import build;build.build(watch=True);build.build(watch=True,strict=True)"
python -m unittest test_pair_boot
python warm_matrix.py wake.csv
python warm_matrix.py faults.csv --faults
python warm_matrix.py parked.csv --faults --stages parked
python wake_trials.py guards.csv
python check_cuts.py --shutdown busy.csv
python check_cuts.py --independent storage.csv
python powercuts.py --internal --scattered --workers 4 | Set-Content -Encoding ascii scattered.jsonl
```

For a quick check, append `--one` to the normal wake command. The matrix is a sample of event boundaries. It does not cover every instruction boundary, every sensor combination or every possible message delay.
