# CPU1 startup, RF sensing and rollback

See the [later settings-save study](SAVE-TIMING.md) for the revised CPU1 timings and exact rollback tool.

[Hardware index](README.md) · [Profile names and model IDs](headroom-study/signals.csv) · [Previous asynchronous storage measurements](ASYNC-STORAGE.md)

**CPU1 AUTO Full stayed below 400 µs in both startup tests on all 37 profiles.** These are estimates for the replacement firmware running in Startup Lab at nominal 72 MHz. The profiles cover 13 1.3K-FA, 13 1.5K-FA, six 2K-FA, four 1.5K Taurus and one 1K Taurus. The older 1K-FA is outside this PIC32 study. Original applications were run separately for peripheral comparison. No physical amplifier was connected. Neither replacement image is ready to install.

## Where the time went

| CPU1 interval | Previous cycles | Current maximum | Time | Margin to 400 µs |
|---|---:|---:|---:|---:|
| [Synthetic reset vector to first idle](headroom-study/reset.csv), after clock lock | 45,427 | 14,973 | 208.0 µs | 192.0 µs |
| [Paced startup](headroom-study/startup.csv), 96 Count ticks per I²C bit | [35,777](async-study/stress.csv) | 27,614 | 383.5 µs | 16.5 µs |
| Startup with wire delay removed | — | 27,653 | 384.1 µs | 15.9 µs |

The earlier profiler attached after 16 half-millisecond ticks. It missed RAM clearing entirely. [The reset code](../c-lab/startup.S) now issues 16 word stores per loop and handles the remaining words separately. It clears the same ranges, preserving the retained records. [111 paired restarts](headroom-study/sram.csv) used initial RAM patterns 55, AA and FF hex. Both processors reached standby with watchdog feeds, no contact closure at the endpoint and no EEPROM changes.

The second peak occurred when the settings audit finished just as the instrument, route and display code could run together. [The foreground loop](../c-lab/watch.c) now lets the instrument pass finish first. It defers route storage service and first composition by one pass in this case. Protection, the peer link and LCD transfer servicing continue. Faults and active journal work take precedence.

Profile 25, 08_06_26_A_T.pk5, had both recurring maxima. With modeled 375 kHz transfers the settings became ready at tick 71, the LCD started at 72 and the route became available at 75. With wire delay removed these were 45, 46 and 49. Each tick spans 500 µs. **The first committed frame still takes 378–378.5 ms from simulated power-on.** The 400 µs limit concerns processor work per interval.

[Cycle accounting](../c-lab/cycle_model.py) assumes one cycle per instruction plus two per redirect, three per modeled flash miss, two per peripheral access and six per interrupt entry during dispatch. Reset is counted separately before dispatch exists. The recurring test uses opposing −30 and +30 ppm clocks, through the first committed frame. Wire events are batched. The smallest margin is 1,147 nominal cycles. Cache behavior, interrupt phase and physical bus stalls could consume it.

## Can CPU1 prove the exciter has stopped?

**No independent digital indication of RF disappearance was established.** In the [2K drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), sheets 31 and 15, the selected input feeds FREQ_PW_IN ahead of K3. The [ALC trace](ALC-FEEDTHROUGH.md) separates two nodes.

| Signal | Evidence | Limitation during switching |
|---|---|---|
| TP5, D11, C12 and divider to U22A | Ideal decay constant 46.3 µs | No confirmed independent CPU input from this fast node |
| U29 peak stage, C13, R30 to TP6 and AN4 | Nominal 220 ms decay, 1 ms maximum stock TX sampling gap in this trace | Faster polling still sees stored charge |
| RA14 /PW_IN_PROT and RA15 /SWR_PROT | Threshold alarms. Original drive fault appeared after 80.5–1,001 ms and RF1 response after 92–1,002 ms in the [pin tests](reset-study/pin-gates.csv) | An inactive alarm permits nonzero drive. These are simulated response times, outside the analog comparator itself |
| Frequency counter, PTT and downstream detectors | Can establish activity under some conditions | A closed gate, reset, absent PTT or isolated output can hide upstream RF |

The [illustrative decay](headroom-study/decay.csv) starts at an assumed 10 W equivalent. At 3 ms the early node rounds to zero and the peak path still reads 205 modeled counts. This simple RC calculation omits loading and tolerances. It establishes no safe switching threshold. The smaller boards still need independent circuit evidence.

[Startup hooks](../c-lab/startup_peripherals.py) covered CVRCON, CM1CON, CM2CON and CMSTAT including aliases per the [PIC32MX3xx/4xx register map](https://docs.rs-online.com/037a/0900766b8171f8fe.pdf#page=68). [All 74 CPU comparisons](headroom-study/peripherals.csv) showed zero accesses in the original 3 s and AUTO 300 ms startup windows. External comparators and later code remain possible. [Earlier independent reset tests](ASYNC-STORAGE.md) found modeled contact movement at 3 ms while responsive drive took 8–9 ms to disappear. Keep this a release blocker. A faster CPU startup cannot guarantee quiet contacts during reset.

## EEPROM capacity and reversibility

[Storage audit](headroom-study/storage.csv) used the non-graphical AUTO pair, a disposable 128 KiB address window and paced I²C. The settings masks and three-byte ATU slots occupy 89–116 distinct 64-byte pages. There was no overlap with the reserved virtual scratch area. Two metadata pages plus one preimage per indexed target require 5,824–7,552 bytes. Even the largest layout ends at 0xDD7F, leaving 2,944 bytes within 0xC000–0xE8FF. No extra simulated EEPROM is required. This is the indexed capacity, independent of the number of pages changed by one test.

Each profile exported all fields, changed one beep bit and one ATU slot, then restored the original export. Separate reboots after arming and after programming the target recovered the original data outside scratch in 74/74 cases. The test compares every byte outside scratch, including unrelated calibration. It does not cover every possible torn page.

**A logical restore left 68 different bytes on each 2K-FA and 69 on every other profile.** All differences were inside scratch. Reinstating the saved scratch region offline reproduced the entire original backing image in 37/37 cases. Keep an independent, verified pre-change image of every fitted EEPROM and its board identity. Preserve that image outside the journal. Never assume erased-looking bytes are disposable. No physical region has been cleared for use by factory tools, service modes and loaders. Writes remain restricted to provisioned lab images. This exercise does not establish a way back through a physical bootloader.

[CPU1 RAM layout](../c-lab/lab.ld) leaves 1,852 bytes between BSS and the panel, and 414 bytes after the 6,242-byte staging area. These gaps are separate. The 3,840-byte panel and 2,624-byte tile cache can both be live during a transfer. [The journal](../c-lab/journal.h) uses separate 64-byte header, page and expected-value buffers plus a transfer window. Comparing readback against the still-live page before overwriting it could save 64 bytes if all retry paths preserve the page. This remains a candidate. No buffers were aliased and no EEPROM addresses changed.

## Traffic and protection tests

[The paced save test](headroom-study/stress.csv) repeated a full dashboard request and two ICOM messages every 10 ms during a menu save. All 592 replies passed CRC. The highest active interval was 30,759 cycles, **427.2 µs** on the 2011 2K-FA. It fits 500 µs. The tighter 400 µs result applies to startup only.

[Mixed runs](headroom-study/endurance.csv) used deterministic seeds 700 + profile ID. Each pair started a telemetry subscription and tuned at 14.050 MHz into a modeled 82.8145 + j27.4115 Ω load. It then made four menu saves with temperature changes, both CAT inputs, frequency changes, PTT and release. The frequency pool was 7.100, 14.050, 18.100 and 21.200 MHz. These phases share a running pair. Bulk upload and power cuts are separate tests.

All 37 profiles completed 148 keyed cycles, 185 commits and 5,588 telemetry reports. Runs lasted 8.35–11.23 simulated seconds each. One seeded fault per profile exercised a fan stall (12), drive alone (11), SWR alone (8) or both protection lines (6). The harness checks for overlap, panel overrun, SPI overflow, unexpected faults, contact release, inhibited RF1, unchanged EEPROM across the fault and a clean reboot from the saved image.

[Longer runs](headroom-study/extended.csv) on one profile from each family completed 60 additional keyed cycles and 65 commits, with 25.19–29.98 simulated seconds per pair. These accelerated scenarios exercise repeated transitions. They do not establish multi-hour reliability.

The initial test incorrectly required every single alarm to latch during quiet standby. [Protection handling](../c-lab/protection.c) separates immediate inhibition from qualification. The revised test checks continued inhibition without a latched fault in quiet standby, waits for the discharge lockout to end, enters Operate, keys the input and repeats the same fault. All 19 single-line cases latched in TX by the 2 ms observation and released the contacts by the later check. Both lines together also latched in standby. The test did not alter the protection logic.

## What remains between AUTO and an amplifier

| Area | Current evidence and unresolved dependency |
|---|---|
| Execution | [Earlier private-memory traces](auto-integrated/private.csv) recorded zero mailbox reads and writes on both AUTO CPUs. WATCH still uses the host. [Local fields](../c-lab/local_board.h) live in guest RAM. Board descriptors, revision selection, synthetic boot entry, clock lock, watchdog behavior and reset ordering still depend on the lab. The field 1020 GPIO tap is bench-only. |
| Interprocessor communication | The replacement pair uses its own SPI messages. The simulator supplies bus timing and arbitration. Mixed original and replacement processors remain unqualified. |
| CPU1 | Stock-only control bits include T2, T3, IC1, OC2–4 and UART1 on every profile. Check the actual functions and pins, especially UART1, OC2 and OC3, before claiming front-panel and port parity. Different timer assignments and interrupt priorities can be intentional. |
| CPU2 | T3 control bits differ across all profiles. IC5 has stock-only bits on the 31 smaller units. OC1 has additional stock-only bits on 14_10_15_A_15s.pk2. Confirm input capture, fan and supply wiring separately by revision. |
| Inputs | [Port masks](headroom-study/signals.csv) include CPU1 RA14/15, RB10–14, legacy RD9 and RC3 on three builds. CPU2 reads include PTT, remote and band data. The [earlier endpoint comparison](port-study/parity.csv) had four differences in 148 cases, involving SWR alone and held RD9 on 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2. These still need resolution. |
| Outputs and feedback | GPIO polarity, expander retention, relay contacts, RF1 during reset, cooling, rail decay, detector gain, ADC timing, ALC response, LCD busy timing, CAT radio responses and the antenna load rely on models. Check [RF1 reset](RF1-RESET.md) and independent inhibition before any powered work. |
| Persistence | Board ID and the journal authorization marker are provisioned for disposable images. Factory, loader and service ownership and a verified independent recovery path remain open. |

The [peripheral comparison](headroom-study/peripherals.csv) lists register names for differing commonly written bits and for bits written by only one implementation. A stock-only bit may explicitly disable a feature. These are priorities for tracing, not a count of missing peripherals. This startup comparison cannot establish behavior on every service, shutdown or fault branch.

## Reproduce offline

From the [C lab](../c-lab/), build CPU1 AUTO, AUTO Full and CPU2 AUTO with the usual lab environment and LT-24064A1-603 display profile. Supply a local firmware directory to the original startup test. For the historical comparison build the same targets at 6065bc6 separately and keep those ELFs in build/before-headroom. The commands below regenerate the CSV files. Use disposable outputs for independent runs.

```text
python startup_compare.py ../hardware/headroom-study/reset.csv build/before-headroom build
python startup_budget.py ../hardware/headroom-study/startup.csv build
python startup_sram.py ../hardware/headroom-study/sram.csv
python async_stress.py ../hardware/headroom-study/stress.csv
python init_soak.py ../hardware/headroom-study/endurance.csv --events --mixed --all
python init_soak.py ../hardware/headroom-study/extended.csv --events --mixed --ids 0,2,4,6,25 --cycles 12
python native_storage.py ../hardware/headroom-study/storage.csv --audit
python startup_peripherals.py FIRMWARE_DIRECTORY ../hardware/headroom-study/peripherals.csv
python startup_signals.py
python -m unittest test_startup_headroom
```

The final command checks the saved tables without running the firmware.
