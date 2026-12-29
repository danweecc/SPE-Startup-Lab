# Why a keyed radio can produce 0x30 without RF

[Per-build instruction sites and timings](../evidence/release-paths.csv) · [CPU1 execution traces](../evidence/release-timer.csv) · [Original queue analysis](../hardware/SPI-ARBITRATION.md)

**The trigger in the eleven builds is PTT followed by expiration of a CPU1 timer.** With neither PTT asserted, the idle control did not produce the command. No RF input was needed. The original CPU2 supplied the clock and the original CPU1 produced the word in this experiment. This rules out the replacement processor as the source of the original observation.

## Matched stock controls

Each mode started from a fresh simulated board, with the original pair, tuner fixture and zero RF. The operator key was applied only to the OPERATE trial. With no key closure on the radio at first, the harness sampled five 120 ms phases in order. It then asserted PTT1, added PTT2, released PTT1 and finally released PTT2. The time origin resets at each phase. Times are simulated, with 0.5 ms scheduling resolution.

| Behaviour | Builds | PTT1 to 0x30 on the wire in STANDBY | PTT1 to 0x30 in OPERATE |
|---|---:|---|---|
| All six 2K releases, 2015 and 2018 pk2, July 2019 and both April 2020 pk3 | 11 | 7 ms | 7 ms |
| September and December 2020 pk2 and pk3 | 4 | None | None |
| March 2021 pk2, April B and May 2021 pk3 | 3 | None | 2.5–3 ms |
| November 2021 B/C and September 2022 pk2, July, September and October 2021 pk3 | 6 | None | 11.5–12 ms |
| 2023 onward in this sample excluding 2K | 13 | None | 3.5–4 ms |

The first eleven queued the word at 6.5 ms and clocked it out at 7 ms. Both PTTs held caused no additional release. When input 2 took over, the second word was queued 12.5 ms after PTT1 went inactive and reached the wire at 13 ms. These are the two words previously counted in each mixed trial. All six 2K releases retain this behaviour including June 2026. There is no universal calendar cutoff.

## Instructions and state

Addresses are hexadecimal offsets from CPU1 application base 0x9D000000. RAM values are offsets. The enqueue hook checks the actual argument 0xC0000000 and recovers the caller from the return address. The trace lists visited instruction offsets in sorted order, not instruction counts or chronological order.

* In 13_08_20_D.pk1, +2B2C loads the TX byte at 0x33F. +2B50 tests it in the idle state. The tested path selects 11 ticks at +2B60, stores the halfword at +2B68 and decrements at +2B74 through +2B84. At zero +2B88 calls the local routine and +2B90 calls the priority queue at +1970. Its delay slot loads 0xC0000000. The sender does not require OPERATE. The alternate 200-tick initialization was outside this test.
* In the two April 2020 pk3 revisions the countdown can be extended by other flags. The tested path expires normally. The direct enqueue is at +2CD0 for A and +2CD4 for E.
* The September and December 2020 revisions have an operating-state gate but no identified direct sender for this word. Both radio selects remained inhibited in the keyed OPERATE sample. The [earlier injection test](../hardware/SPI-ARBITRATION.md) found a working receiver. Missing transmission and inability to interpret the command are different failure modes.
* The 22 other senders have a separate arming byte two bytes above the OPERATE byte. The standby trace takes a forward branch around the countdown. In 08_06_26_A_V3.pk2 the PTT paths test OPERATE at RAM 0x3B2 and conditionally set 0x3B4 at +16CA4 or +16EE8. The timer loads the latter at +2ED8 and branches at +2EE0 unless it is one. The tested OPERATE path loads 17 at +2F30 and queues at +2F94 when the counter reaches 13. It does not wait for zero. The 2021–22 intermediate versions have different countdowns.

The CSV lists nearby stores preceded by a load of OPERATE within five instructions. These are static candidates. The branch trace, actual enqueue hook and measured wire words provide separate evidence. The results establish what the program did in the tested configurations. They cannot establish SPE's design intent.

**At the end of the first keyed standby phase all 37 showed radio mask 1 and RF1 high.** This includes the 26 that did not send the word. In OPERATE all 37 sampled RF1 low, including the four with mask 3. Neither a release word nor the bias command certifies silence at the contacts. These tests make no claim about RF under drive.

## Fan activity and mode

[Counter measurements](../evidence/health-timer.csv) · [Stock protocol](SPI2.md)

All 37 inspected 0x07 senders initialize a type-only word and OR in masks 1, 2, 4, 8 and 16. The first four are nonzero capture countdowns. The fifth is inverted RG15. The inspected sender does not populate the high halfword even where CPU1 has storage for it. There is no indication that it carries a release acknowledgement.

The harness pulses IC1–4 every 10 ms for 100 ms, stops them, then raises RG15. On 24 builds the four counters reached 1,000 and remained nonzero through 999.5 ms after the last stimulus. On the 13 faster recent non-2K builds only IC1/2 qualified in cool standby and lasted through 99.5 ms. With OPERATE selected and CPU1 AN5 at 210 the same thirteen qualified all four at 100. The prior [fan study](../hardware/RF-CHAIN.md#cooling-and-capture-feedback) covers additional thermal stages.

AUTO radio models these two reporting windows. Its secondary-pair enable uses an approximate operating and temperature condition. It retains its independent 250 ms fault policy. The browser decodes the input, routing, level, OPERATE, alternate path, both bands, temperature and flags 24/25 of 0x23. AUTO panel follows CAT bands, defaults to 40 m until a valid report, keeps its standby route and leaves undocumented flags clear. This does not reproduce every alternate antenna or service mode.

## Supply and transmit qualification

[Rail measurements](../evidence/mixed-rail.csv) · [Model](../simulator/mixed_supply.py)

Use Signal path → Independent virtual supply on a mixed board. The fixture requests a separate simulated rail without changing firmware outputs. It feeds the resulting voltage to CPU2 AN1, then reads the voltage reported on SPI 0x02. A stale mode, health or voltage report cuts the modeled source after 300 ms. It uses a 60 ms rise time constant and 500 ms discharge time constant at zero load. Only the 1.3K values 36.0, 44.1 and 50.3 V use the supplied measurements. Other voltages and all timing constants are simulation assumptions.

Each of 74 mixed configurations stepped LOW → MID → MAX. PTT was asserted at every step. A request arriving before 50 ms of continuous feedback within 5% remains premature until released. The alarm after MAX removed the modeled source. The table repeats the final discharge samples on the three level rows. All 222 reports settled within one ADC step of target and all 74 final rail readings fell below 0.05 V by 3.7 s.

The qualification display lists missing evidence. It checks message age, a single matching PTT, route and band agreement, independent counter and detector silence, rail stability, contact settling, protection status and confirmed inhibition. Unknown counter information, contact feedback and exciter acknowledgement remain blockers. The fixture cannot enable amplification. This is a diagnostic procedure for the simulator, not a physical transmitter interlock.

## Reproduction

Use the [web bench build instructions](WEB-LAB.md), install Capstone, and set SPE_FAST to native. Keep local firmware private.

~~~sh
python tests/stock_release.py PATH_TO_FIRMWARE evidence/release-timer.csv
python tests/release_paths.py PATH_TO_FIRMWARE
python tests/stock_health.py PATH_TO_FIRMWARE evidence/health-timer.csv
python tests/mixed_rail.py PATH_TO_FIRMWARE evidence/mixed-rail.csv
python -m unittest discover -s tests -p test_stock_timer.py
~~~
