# Why three early 1.5K-FA builds take 757 ms to request bias

**Keep AUTO's readiness checks.** The original 757 ms observation is a normal 7 ms PTT sequence plus a conditional 750 ms extension in CPU1. The extension depends on recent switching history. An OP-to-PTT interval alone cannot predict it.

[Stock traces](rf1-stock.csv) · [AUTO traces](rf1-auto.csv) · [Original operating comparison](README.md) · [Replay code](../../c-lab/rf1_delay.py)

## What triggers it

In the [original sequence](operations.csv), CPU1 changes input 2 from 7.140 to 14.200 MHz. A comparison of two 16-bit selector values sees 80 → 97 and sets a byte in a group of five pending flags. Switching back to input 1 updates a shared timestamp. OP follows 400 ms after the input key and PTT follows another 400 ms later. The foreground has yet to expire the flag when PTT arrives.

In 29_07_19_A, the flag was set at 6513.5 ms, the last pre-PTT timestamp write occurred at 6910.5 ms and PTT arrived at 7650 ms. The recorded time between the last write and PTT was only 739.5 ms. With the longer OP wait the flag cleared at 7911 ms, before PTT at 8050 ms. This accounts for the apparent 650–700 ms OP boundary in the [earlier sweep](delays.csv). The timer was already running when OP was pressed.

| Variation in the two-input sequence | July 2019 | Both April 2020 builds |
|---|---:|---:|
| Original sequence | 757 ms | 757 ms |
| Input 2 stays at 7.140 MHz or moves to 7.141 MHz | 7 ms | 757 ms |
| Input 2 moves to 7.290 MHz within 40 m | 757 ms | 757 ms |
| Wait 1,000 ms before OP, then 400 ms to PTT | 7 ms | 7 ms |
| Wait 200 ms before OP, then 800 ms to PTT | 757 ms | 757 ms |
| Wait 400 ms before OP, then 800 ms to PTT | 7 ms | 7 ms |
| Original sequence with CPU2 AN1 at 0, 500 or 614 | 757 ms | 757 ms |

The two April builds also recorded a 77 → 80 selector change after selecting input 2 on the initial fixture. That earlier event explains the same-frequency exception. In the 7.290 MHz trial the observed selector changed 80 → 86. These are internal values, not EEPROM addresses.

A change of selector alone is insufficient. With no input switches, the 7.290 and 14.200 MHz changes on input 1 set the flag and the foreground cleared it in the same 0.5 ms observation slice, before the next timestamp refresh. All three took 7 ms. In the short-delay paths the firmware can therefore discard a newly asserted flag based on the age of the previous timestamp.

## CPU1 instruction trace

Virtual addresses below are hexadecimal. The extension executes only on the gated Operate path. The firmware checks five flags. In these trials only the selector-change flag was still set on the slow path. The other four flag meanings are outside this experiment.

| Firmware | Selector flag store | Add 1,500 | Clear selector in PTT | Clear on expiry | RF1 low store |
|---|---|---|---|---|---|
| 29_07_19_A.pk3 | 9D014708 | 9D002CA0 | 9D002CB4 | 9D015A60 | 9D0141A8 |
| 17_04_20_A.pk3 | 9D014D64 | 9D002C9C | 9D002CB0 | 9D0160F8 | 9D0147DC |
| 17_04_20_E.pk3 | 9D014BE0 | 9D002CA0 | 9D002CB4 | 9D015F94 | 9D014658 |

For 29_07_19_A the following chain explains both clocks.

1. At 9D0146F8–9D014708 unequal selectors set GP−0x7E1A. The foreground at 9D015A10–9D015A60 tests the flag group and calls 9D001EEC with the saved time at GP−0x7EC0 and that time plus 1,000. The helper implements a wrap-aware inclusive interval. Once outside the interval the foreground clears the group. This window is in milliseconds.
2. On PTT, 9D002C40–9D002C4C initializes a halfword countdown at GP−0x7F42 to 11. The state machine checks the group at 9D002C5C–9D002C90. If any is pending, 9D002CA0 adds 0x5DC and the next instructions store the extended count and consume the flags.
3. The decrement is stored at 9D002CC8. The half-millisecond snapshots show 11 → 1,510 → 1,509 on the extended path and 11 → 10 → 9 otherwise. All 39 early-build trials matched this split. The extra wait is 1,500 × 0.5 ms, independent of the time remaining on the foreground window.
4. At zero, 9D002CCC calls 9D014154. The helper rechecks conditions before clearing LATF bit 1 at 9D0141A8. K_IN was already asserted at 1 ms. CPU2's RB15:14 mask reached 1 at 757.5 ms on the extended path. The extra time occurs after the transfer command and before the bias command.

## What changed

The first different image in this collection is **30_09_20_D.pk3**. At 9D002D7C–9D002D98 CPU1 commands the transfer and starts a two-tick counter. The decrement and test are at 9D002DA4–9D002DC0. The call at 9D002DC8 reaches a short helper at 9D014810 that clears LATF bit 1 at 9D014820. The five-flag extension is absent from this path. The same replay gave K_IN at 2.5 ms and RF1 low at 3.5 ms.

All ten later non-Taurus 1.5K builds requested bias within 2.5–7 ms on the original sequence. The exact release that introduced the redesign and SPE's intent remain unknown. The [CPU2 inhibit investigation](CPU2-INHIBIT.md) traced the separate SPI release path. On 30_09_20_D and 02_12_20_C the observed RB mask stayed at 3 through the one-second no-drive window. A fast RF1 edge alone does not demonstrate exciter release.

## Implications for AUTO

The [CPU1 operating loop](../../c-lab/unified.c) requires a ready route and a matching stable supply response, checks output readback and inhibits premature PTT until release. [Route sequencing](../../c-lab/standby.c) also requires RF quiet. Across 13 matching profiles, keying during supply startup or a CAT route change kept both transfer commands open, RF1 high and the inhibit mask at 3 throughout the 118 ms observation. All 26 recovered after release and rekey. The 13 settled controls commanded K_OUT at 1 ms, K_IN at 19 ms, RF1 low at 32.5 ms and the mask change at 37.5 ms. These checks use a different stimulus from the graphical replay.

No fixed 750 ms wait was added. A historical software flag is a poor substitute for confirming that the current route is ready. The simulator reads command latches, with no independent measurement of relay contacts, transistor bias or RF energy. These results neither establish safe physical timing nor validate hardware deployment.

## Reproduction

Use the [local build environment](README.md#reproduce) and run from c-lab with the stock packages present.

~~~sh
python rf1_delay.py results/normal/rf1-stock.csv
python rf1_delay.py results/normal/rf1-auto.csv --auto
~~~

The stock run covers 88 cases on the 13 non-Taurus 1.5K pairs. Each starts with the same synthetic EEPROM and no RF. The three early builds and the September control get every variation. The other nine get four comparisons each. The probe observes memory writes and snapshots the guest countdown without modifying firmware. Times ending in _ms and start in the stock file use the rig clock for flag and timestamp events. kin, rf1 and release are milliseconds relative to PTT. Blank release means mask 1 was never observed after RF1 within the window. The flag and timer columns apply only to the early code. Hook times mark the start of a 0.5 ms slice and pin samples mark its end.
