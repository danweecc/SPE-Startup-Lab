# Independent clock drift and SPI reply scheduling

These tests run offline. They cover all 37 archived dual-PIC32 application pairs and the same replacement C pair with 37 board profiles. The older non-Taurus 1K is outside this study. See [clock assumptions](CLOCKS.md).

## Why a full slot matters

Each processor schedules foreground work every 500 µs. At opposite 30 ppm offsets their relative phase changes by 60 µs per second. One slot takes 8.333 seconds to traverse. The tests below cover at least one slot of relative drift. The master remains the source of the SPI bit clock. The changing phase affects *when a reply is ready*, independently of the bit rate.

| Run | Window | Evidence |
|---|---|---|
| Original applications | 12 s per pair, measure 3–12 s | [111 trials](../hardware/phase-study/stock.csv) including equal clocks |
| AUTO Full before change | 200 ms startup plus 9 s | [74 trials](../hardware/phase-study/auto.csv) |
| AUTO Full with paced replies | Same stimulus and timing | [74 trials](../hardware/phase-study/paced.csv) |
| Nested interrupts | Focused sample under load | [37 profiles](../hardware/phase-study/nested.csv) |
| Power interruptions | Five representative profiles × both CPUs | [10 trials](../hardware/phase-study/rails.csv) |

On the original pairs, every 9 s observation contained 18,000 enabled exchanges with no unread receive word, skipped slave response or double write observed. The original instruction engines run at their own rates. The stock link still hands words over at simulator step boundaries. These results establish continuity in that model. They cannot rule out a physical setup or hold violation. The LCD text preview uses tilde for non-ASCII glyphs and was not a test of display content.

## Replacement firmware defect

The baseline already handled reception in an interrupt. CPU1 still supplied replies on its own timer. Moving the relative phase through one slot produced the same signature on all 37 profiles.

| CPU1 / CPU2 ppm | Empty slave transfers per run | CPU1 writes to a full TX slot |
|---|---:|---:|
| −30 / +30 | 2 | 0 |
| +30 / −30 | 1 | 1 |

An empty transfer means that the simulator had no slave word loaded when the master started. It substitutes zero. This includes startup, where the faster master can lead the first slave write. A full write is rejected by the model. Neither issue required a receive overflow or a latched alarm. A shorter test that checked fault status alone missed both.

CPU1 now preloads zero explicitly. Its SPI2 ISR only collects the incoming word. The foreground checks the receive queue between timer ticks and schedules one reply per consumed word. Timer-only passes keep timeout checks running. They cannot consume a transmit opportunity. If the current state has nothing to send, CPU1 supplies an explicit idle word. No display, EEPROM transaction or packet parsing was moved into the ISR.

With paced replies, all 74 runs completed without empty slave slots, full-buffer writes, receive overflow or missed CAT checks. The 1,361,119 completed frames matched the CPU1 SPI receive interrupt counts. No application fault latched during the steady run. These results do not cover a blocked foreground, a failed master or unbounded traffic rates.

Each run changes both CAT feeds every 100 ms, requests LAB data, exercises the graphical LCD and commits a settings change. CAT checks compare the two decoded frequencies at the end of each interval. The dashboard byte count is a transport observation. It does not verify every application field.

### Timing model

Use the graphical comparison panel in AUTO Full mode after rebuilding the C guests.

```
python compare_panel.py --full --profile 7 --clocks -30 30 --events
```

Or use `Pair(7, graphics=True, journal=True, clocks=(PLL(ppm=-30), PLL(ppm=30)), events=True)`. The option subdivides an outer step at oscillator readiness, Count/Compare and SPI completion. The scheduler inverts each processor's fractional clock accumulator, rounding up to a 36 MHz wall tick. A 33-clock frame at BRG 8 takes 594 nominal PBCLK ticks. The receiver sees the word at the completion boundary. This is an event model. It treats each foreground operation as a bounded guest execution and does not timestamp every SFR instruction or simulate pin edges electrically.

The plant receives its full requested integration interval once per outer step. Reusing the first, shorter SPI substep for that callback created false tachometer failures on all five mixed workloads. A regression now checks elapsed plant time and compares 50 and 500 µs outer steps.

In the [mixed workload](../hardware/phase-study/mixed.csv), the five representative models completed four thermal and PTT cycles each. The intentional fan stall then latched a fault and the cold restart preserved the virtual EEPROM byte for byte.

## Pin comparison and remaining hardware work

[All 7,400 package positions](../hardware/phase-study/mapped.csv) join the [stock pin map](../hardware/PINS.md) to fresh write traces. The endpoints are stock at 3 s and AUTO Full at 300 ms. These endpoints cover startup and differ in application phase. The reference net comes only from the 2011 2K drawings.

Read TLOD from left to right as TRIS, output latch, open-drain enable and AD1PCFG digital selection. A question mark means that the trace cannot establish that bit. A dash means inapplicable. The module columns identify possible owners from module enable writes and the known pin map. An enabled peripheral alone does not establish pin drive. OSC-model denotes the assumed external oscillator.

* Of 6,290 GPIO observations, 111 have complete matching evidence, 191 show different latch levels, 93 show different analog selections and 5,895 lack one or more bits without a demonstrated conflict. Another 1,110 positions are fixed. Missing evidence often means the application relies on a reset default.
* CPU2 RB3–RB5 differ on the 31 smaller profiles. Stock selects analog mode. AUTO selects digital mode. The 2K uses auxiliary rail measurements there. Analog selection by itself does not prove that a channel was sampled or wired on a smaller model.
* Latch differences include CPU1 RA7 (14), RD0 (24), RD13 (37) and RG0 (37), CPU2 RB15 (37), RD0 (36) and RG1 (6). Scanning, PWM and opposite startup phases make these candidates for follow-up. Copying endpoint levels into firmware could change an inhibit or supply command.
* Check CPU1 U1, IC1, OC2 and OC3. Stock enabled them at the endpoint where AUTO did not. CPU2 OC1 differs on 14_10_15_A_15s.pk2. Stock ADC control was off at the snapshot despite known samples elsewhere. The module columns are not a lifetime peripheral inventory.

## Reset and resource limits

The rail fixture uses `r.rail(side, millivolts)` with illustrative trip and release levels of 2500 and 2800 mV. An unpowered CPU stays in reset. Its modeled pad through `r.pad(side, bank, bit)` returns Z, its peer continues and any in-flight transfer is invalidated. After voltage recovery the oscillator and PLL must restart before a fresh guest can run. External expanders and the idle EEPROM stay powered. A simulated independent reset enters the application's cold reset path. The fixture does not reproduce an actual PIC32 BOR cause register, analog decay, pull networks or relay contact physics.

The rail study steps each CPU through an asymmetric ramp, three dips of 0.5, 3 and 45 ms plus a 1 ms hysteresis hold, and a separate forced hang. It checks peer progress, no premature restart, watchdog expiry, inhibited commands and unchanged EEPROM at checkpoints. The fault masks after recovery are expected. This test starts in standby and does not establish safe reset under RF drive.

The resource study sends CAT and LAB traffic during a settings write, then injects INT3 at the first instruction of the SPI2 C handler. Both warning inputs are asserted together in a separate follow-up. In standby a single pulse was recorded without a persistent fault. The simultaneous event latched mask 8 on all 37 profiles. The interrupt nesting depth reached two.

| Measurement | CPU1 | CPU2 |
|---|---:|---:|
| Peak translated instructions per sampled 500 µs slot across profiles | 21,248–24,872 | 3,603–3,657 |
| Largest observed stack overwrite in the 2,496-byte probe | 368 B | 248 B |
| Linked BSS | 12,020 B | 1,648 B |

The translated block counter recorded 74 instructions to protection handler entry and 97 to the acknowledgement marker. The latter is before the RF1 write. These numbers exclude real bus stalls, interrupt entry hardware and analog response. Stack painting starts after initialization and cannot bound unvisited code. The CPU1 graphical linker layout has just **12 bytes between BSS and the panel region**. The reserved stack and other gaps are separate. Keep the linker overlap assertions enabled.

## Reproduction

Use the normal c-lab environment with the native simulator, LT-24064A1-603 LCD profile, assertions enabled and fresh WATCH, AUTO, page-test and graphical builds. The two stock-related commands require the private firmware library. The baseline CSV retains results from the previous C guest (73d039e) with the event scheduler in this study. Rebuilding current sources produces the paced variant.

```
python stock_phase.py PATH_TO_FIRMWARE ../hardware/phase-study/stock.csv
python phase_pins.py PATH_TO_FIRMWARE ../hardware/phase-study/mapped.csv
python auto_phase.py ../hardware/phase-study/paced.csv
python phase_cost.py ../hardware/phase-study/nested.csv
python phase_rails.py ../hardware/phase-study/rails.csv
python init_soak.py ../hardware/phase-study/mixed.csv --events
python verify_phase.py
python -m unittest test_phase test_clocks
```

These tests exercise full relative phase movement. They do not demonstrate multi-hour stability, ESD immunity, physical SPI margins or readiness for installation on an amplifier.
