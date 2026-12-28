# How much of the replacement firmware runs on PIC32 peripherals?

See the [current strict pair and hardware readiness audit](SELF-CONTAINED.md).

This baseline describes commit `2d2e49f`. The [strict CPU2 follow-up](STRICT-PEER.md) removes private CPU2 reads and tests CPU1 timer gates.

The pair runs in Startup Lab. It still depends on the host for board setup, time, measurements, routing information and simulator-only services. **Do not install either application on an amplifier.** Both physical PA permission fields remain zero. TX in these tests is a virtual operating state.

[Per-build results](peripheral-study/summary.csv) · [Peripheral traces](peripheral-study/registers.csv) · [Private fields](peripheral-study/mailbox.csv) · [C call sites](peripheral-study/sources.csv)

## What we measured

We traced CPU1 and CPU2 in each of 37 original application pairs and ran the replacement C pair with each corresponding profile. Each run used a temporary virtual EEPROM. The stimulus was boot, a 14.050 MHz ICOM message, antenna selection, OPERATE, PTT, a forced drive trip and release. The replacement also received a matching counter reference, a supervised virtual supply and independent CPU2 inputs. It reached STANDBY, OPERATE, TX and FAULT on every profile. A phase identifies the stimulus. It does not establish identical internal states or timing in the original application.

| Per profile | CPU1 | CPU2 |
|---|---:|---:|
| Original-only register signatures | 86–101 | 76–97 |
| Signatures shared with the replacement | 27–29 | 23–26 |
| Replacement-only signatures | 10–12 | 9–10 |
| Private fields read | 74–75 | 15 |
| Private fields written by the guest | 58 | 10 |
| Private fields assigned by the host through CPU.put | 107 | 15 |
| C read / output sites across the common build | 425 / 178 | 34 / 17 |

A register signature counts one offset and direction once per build and CPU, including CLR, SET and INV offsets separately. For example, 949 CPU2 signatures were common across 4,313 original observations summed over the 37 profiles. Those counts measure exercised code, not a percentage of working hardware. Clock configuration alone can produce dozens of differences. Access to the same register does not establish the same values or sequencing.

In registers.csv, CPU 1 is the main processor and CPU 2 the peer. Filter type=sfr for offsets from 0xBF800000, bank for named groups, adc for sampled channels and gpio for levels or directions written, including initialization. The remaining rows include port reads, expander states, SPI fields, LCD commands and replacement modes. A GPIO write cannot identify its physical destination. UART1 illustrates the limits of this workload. Both replacement UART drivers exist, but the stimulus exercised UART2.

## Peripheral implementation by function

| Function | What ran | What still depends on the lab |
|---|---|---|
| Startup and interrupts | MIPS guests with interrupt handlers and UART queues | ELF loading, initial registers, clock, interrupt delivery, timer and idle scheduling. No cold reset or bootloader test. |
| CPU1 display and keys | PMP data and address operations on every profile, firmware tile drawing and fault page | Host LCD controller and timing, virtual panel actions and option flags. Key scanning and indicator timing still need independent checks. |
| CPU1 radio frequency | SPI2 communications, counter estimator and calibration code | Host supplies a counter reference. Original IC1, T3, T4, OC2 and OC3 accesses were absent from this replacement trace. Verify gate edges, overflow and timing before retiring injected counts. |
| CPU1 sensing and protection | ADC AN2–5 shared, drive and SWR comparator handling | AN0, AN1 and AN8 were original-only in this exercise. AN6–7 were replacement-only. Synthetic contact feedback, RF quiet indication and detector scaling remain. |
| CPU1 routing, ALC and storage | I²C1 and I²C2 transactions, virtual expanders and EEPROM | Original SPI1 appeared in every trace, replacement SPI1 did not appear here. Exercise the pot driver independently. Bus completion, write failure, relay contacts, configuration metadata and rollback still need validation. |
| Both processors, serial and SPI2 | UART2, SPI2, interrupts, queues and replacement supervision messages | Host schedules delivery. Replacement reports and acknowledgements use a private protocol. No stock/replacement mixed pair is implied. |
| CPU2 cooling and sensing | AN0, AN1, Timer3 and OC1 on 37, OC2 on 31. AN8 sampled in the six 2K profiles in board mode. | Host raises capture flags. Original IC1–4 and I²C1 were seen on 37, IC5 and T2 on 31. Capture FIFOs, speed conversion, expander traffic and extra analog channels remain incomplete. |
| CPU2 power and inhibition | Firmware qualifies voltage and checks freshness, samples PTT, drives virtual LATB and reports the reason over SPI | Host supplies targets, sample sequence, route metadata, virtual plant and external alarm levels. Current protection and actual analog suppression remain unverified. |

Some replacement ADC traffic comes from the common startup path before independent inputs take over. In board mode the lab stops mirroring the shared detector array into CPU2. A channel observed once is insufficient evidence of continuous supervision.


## What the private interface does

[hal.c](../c-lab/hal.c) maps sim_read and sim_out to 1,024 private words at virtual 0xBF870000. The entire range now behaves as ordinary memory. Previously writes above slot 287 could also change an adjacent field through PIC32 register alias emulation. The private addresses have no implied physical counterpart.

The source inventory preprocesses the actual WATCH C files for each role, deduplicates shared header locations and records a column and first argument. It includes inactive runtime branches and helper functions that may be optimized out. Dynamic indices can cover many fields. The dynamic inventory counts distinct builds per index and shows the phases where guest or host activity occurred. Host counts cover CPU.put calls after tracing starts. They exclude earlier initialization, direct memory loading and simulated register side effects. A host assignment and a guest read can occur in either order.

| Slots | Responsibility and remaining work |
|---|---|
| 0–8, 32–63 | Test ports, frequency, keys, SPI snapshots, profile and routing. Move internal state to guest RAM and obtain identity from validated configuration. |
| 96–193, 252–255 | Contact feedback, counter, display, transfer, radio and menu controls. Replace injected measurements one at a time. Expose diagnostics as read-only snapshots. |
| 950–959 | Board probes and alarm injection. Keep these behind the simulator boundary. |
| 960–968 | Supply request, voltage targets, sample sequence and supervision switch. Derive freshness from ADC completions and targets from an independently verified profile. |
| 972, 976, 980, 984, 988 | CPU2 state, cause, voltage, qualification and inhibition. CPU2 now owns the request, phase and qualification in C and exports these diagnostics without reading them back. |
| 992–1016 | Release, acknowledgements, policy, antenna routing, opt-in board signature and RF quiet feedback. CPU1 still depends on this interface. |

The next experiment should remove the CPU2 sample sequence input while retaining the frozen-conversion test. A stationary voltage with fresh conversions must remain valid. A stopped conversion at exactly the same voltage must withdraw qualification. Then replace CPU1 counter injection and verify the SPI1 and expander sequence with contact and RF feedback. Leave physical enables disabled throughout.

## Try the independent CPU2 inputs

Start the [experimental pair](../README.md#run-the-experimental-pair-without-an-spe-package). In standby with both PTT inputs released, open **PA model and fault tests**, enable CPU2 supply supervision and click **Use PA model**. Expand **Independent CPU2 sensors and fan monitoring**. Enter 150 for AN0 and click **Apply CPU2 inputs**. Change the tach selection to IC1 missing and apply again. The alarm remains latched. Restart the virtual session to return to the default sensor model. No EEPROM write option is needed.

![CPU2 controls with the AN0 sample set to 150](../docs/images/cpu2-controls.png)

![Emulated LCD reporting missing CPU2 fan feedback](../docs/images/fan-fault.png)

[CPU2 board code](../c-lab/peer_board.h) samples active-low RF12 and RD14, asserts both inhibit bits before changing RB14/RB15 selection and checks AN0, the 2K RA14 alarm and model-dependent AN8. It programs PR3 to 1439 on six 2K profiles, 899 on three smaller profiles and 449 on the remaining 28. It drives OC1 and, on smaller profiles, OC2. The second output follows the first in this experiment. Its physical load remains unresolved.

The test policy uses raw AN0 transitions at 100, 135 and 180 for 25%, 45%, 70% and full duty, with a fault at 225. Four later 2K profiles also trip at AN8 code 160. These are experimental decisions. They are unsuitable for setting physical temperature limits. The lab supplies IC1–4 flags every 10 ms for selected channels. CPU2 checks elapsed time since each flag, without calculating RPM. The mask and PWM observations are digital latch and compare values. They cannot establish that RF has ceased or a fan has turned.


## Fault and arbitration results

| Test on the replacement pair | Observed result |
|---|---|
| [259 board cases](peripheral-study/faults.csv) starting in TX | 158 latched faults, 37 overlapping PTT holds and 64 continued transmissions on profiles where the injected alarm was inapplicable |
| Heat, SWR, applicable module and supply alarms | Both inhibits asserted at the first 0.5 ms sample. The six 2K builds reacted to the supply alarm. Four reacted to the module threshold. |
| Frozen rail sample sequence | Both inhibited after 25 ms on all profiles |
| Lost fan indication | Both inhibited after 242 ms from injection. The 250 ms timer starts at the last edge, 8 ms earlier in these trials. One of four channels was removed per profile. |
| [74 one-way SPI cuts](peripheral-study/link.csv), each with three observations | Zero virtual output, both inhibited after the cut, fault retained on reconnection. CPU2 reports LINK alone. |
| [888 arbitration observations](peripheral-study/dual.csv) | Two selected inputs per profile, 12 successive steps per input. Overlap, contested routes and stale echoes held both inhibited. Fresh ownership and acknowledgement enabled virtual TX. |

The fault column named cause records CPU2's reason. A CPU1 SWR fault therefore correctly shows none there. CPU1 now keeps sending a heartbeat with zero intent during faults. A local trip no longer creates a second, misleading link alarm. CPU2 also keeps link and rail diagnostics separate from its thermal fault calculation. All delays are simulation observations with 0.5 ms sampling. No relay contact, analog bias or RF timing guarantee follows from them.

## Reproduce

Use the [normal installation](../README.md#run-the-experimental-pair-without-an-spe-package), including the native helper. From c-lab, set the firmware directory to a private tree with the 37 original packages. The original comparison requires those files. The replacement trials use generated profiles and temporary workspaces.

~~~powershell
$env:PYTHONPATH = "../simulator;.tools"
$env:SPE_FAST = "native"
$env:AUDIT_FULL = "1"
$env:AUDIT_BOARD = "1"
$out = "../hardware/peripheral-study"
python io_coverage.py $firmware build/coverage.json build/coverage.csv
python audit_report.py build/coverage.csv $out
python dependency_audit.py "$out/sources.csv"
python peer_trials.py "$out/faults.csv"
python link_trials.py "$out/link.csv" --board
python dual_trials.py "$out/dual.csv" --board
python -m unittest test_rail_guard test_supervisor test_link
~~~

For a replacement-only run, compile with `python -c "from build import build; build(watch=True)"` and skip the first two Python commands. The optional [browser check](../c-lab/check_peer_ui.py) uses local Playwright Chromium and a temporary workspace. Run `python check_peer_ui.py build`. The [evidence checks](../tests/test_peripheral_audit.py) reread the CSVs without running either application.
