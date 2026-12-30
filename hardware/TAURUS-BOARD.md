# Do the 1K and 1.5K Taurus share a control board?

**The June 2026 releases support one common digital controller design.** They can share a virtual motherboard interface. The evidence cannot distinguish identical PCBs from different boards with compatible connections. It does not establish interchangeable firmware, power stages or component populations.

The comparison uses stock `08_06_26_A_T.pk4` (1.5K Taurus, ID 6) and `08_06_26_A_T.pk5` (1K Taurus, ID 25). Both run offline from application entry in Startup Lab. The physical reset interval, configuration fuses, bootloaders and PCB traces are outside this test.

## 1. Peripheral initialization and the first three simulated seconds

Each accepted configuration was started with the same CAT and tuner fixture, varying only the application pair and synthetic identity. The [register table](taurus-study/registers.csv) records bits explicitly written by the applications. A missing mask bit tells us nothing about the physical reset state. The [trace definition](../c-lab/init_matrix.py) covers selected special function registers. It excludes peripheral payloads and does not represent every bus transaction.

| Evidence on accepted identities | CPU1 | CPU2 |
|---|---:|---:|
| Registers with matching masks and values, excluding SYSKEY | 65 of 65 | 56 of 56 |
| Tracked writes per run, including SYSKEY | 139,932 | 56,625 |
| Registers with different individual write sequences | 0 | 0 |
| Positions differing in the combined write order, PK4 vs PK5 | 37 | 0 |
| SYSKEY writes per run | 20 | 20 |

Both models write the same TRIS masks for ports A through G, interrupt priorities, ADC configuration and clock selection bits. Examples include CPU1 PMMODE `0x02D3`, CPU2 PR3 `449` and AD1PCFG `0xFEC0` on both processors. OSCCON has a written mask of `0x180000` and value `0x080000`. This partial observation cannot identify the installed crystal.

The [37 ordering differences](taurus-study/interleaving.csv) occur between zero-based positions 27,450 and 27,502. Two I2C1CON writes move relative to SPI2 servicing and a TMR4 write. Comparing the ordered writes separately for each register eliminates the difference. The two accepted PK4 identities give identical combined sequences. See [comparison](taurus-study/comparison.csv) and [stream hashes](taurus-study/streams.csv). These comparisons exclude timestamps.

## 2. Application binaries

* **CPU2 is byte-for-byte identical**, including all 28,672 extracted bytes. See [image lengths and hashes](taurus-study/images.csv).
* CPU1 images are each 147,456 bytes. A linear disassembly up to each catalogued code end finds 2,327 direct JAL instructions and 344 distinct direct targets in each. Sorting targets by address and comparing their ranks gives the same sequence of outgoing direct targets in 343 of 344 spans.
* The exception starts at PK4 `+0x160C4` and PK5 `+0x16008`. The [five differing calls](taurus-study/cpu1-calls.csv) contain the same targets. PK5 calls the routine at rank 163 first where PK4 calls it last. This is static instruction order. It does not establish the cause of the register interleaving.
* Of the [344 CPU1 spans](taurus-study/cpu1-spans.csv), 76 match exactly and 17 more match after replacing direct call destinations with their ranks. The remaining 251 include changes such as RAM offsets, register allocation and branch logic. Eleven spans differ in length. A span runs from one direct-call target to the next or the code boundary. This approximation can include multiple routines, padding or data and misses indirect-only entries. Matching call patterns do not prove equivalent behaviour.

## 3. Identity selection and possible straps

The CPU1 paths at PK4 `+0xA9A4` and PK5 `+0xA98C` both call the EEPROM reader at `+0x4220` for byte `0x009C`. PK4 tests two consecutive values. PK5 tests one. The resulting series byte is at RAM offset `0x03CC`. All values in the table are decimal.

| Synthetic identity | 1.5K Taurus | 1K Taurus |
|---:|---|---|
| 61 | Standby, series code 1 | Wrong Firmware |
| 62 | Standby, series code 2 | Wrong Firmware |
| 100 | Wrong Firmware | Standby, series code 2 |
| 255 | Wrong Firmware | Wrong Firmware |

**Series code 2 alone cannot identify the amplifier.** The [eight cold starts](taurus-study/identity.csv) retained the identity byte. All eight, including the rejected starts, ended with changes at five other synthetic EEPROM addresses (`0xBE`, `0xBF`, `0xC7`, `0xC8`, `0x80E0`). These are net differences from a seeded image. No physical EEPROM or updater was involved.

No separate model-select strap was required to reproduce these screens. The [PORT read trace](taurus-study/ports.csv) shows CPU1 reading B at `+0x4A68` and extracting RB10 through RB14, consistent with keypad rows. CPU2 reads D, F and G through the same site in both packages. This leaves open analog identification, signals read through expanders, startup code preceding the application and unmodelled board options.

## 4. Pins that look unused

The [startup output writes](taurus-study/gpio.csv) match in aggregate by processor, offset, width, value and count. The separate [GPIO sweep](gpio-activity.csv) agrees on 88 of 89 processor/pad activity classifications. The exception is **CPU1 RA6**.

Both CPU1 applications retain the same two-bit power-mode test and set LATA bit 6 for code 2. The stores are at PK4 `+0x18FDC` and PK5 `+0x18EC4`. The 1.5K sweep reached that state on MAX. The 1K HALF/FULL sweep left it low. The dormant path is evidence for shared software. It cannot establish whether the pin has a populated load. [RA6 and power switching](ROUTING.md#3-taurus-ra6)

## 5. Implications for replacement firmware

| Share in the hardware abstraction layer | Keep in model or series data | Keep explicit and test separately |
|---|---|---|
| Peripheral setup, SPI transport, keypad, LCD, dual PWM and filter expander interface | Identity mapping, displayed model, available power levels and mode encoding | Admission checks, power transitions, independent protection and calibration behaviour |

The [offline profile check](../simulator/taurus_board_audit.py) reproduces the eight observed identity outcomes and the RA6 classification with a common register profile and model data. That is sufficient for these observations only. The applications have different control flow, so replacing all model differences with constants remains unproven. Keep unknown identities unsupported. Continue using separate calibration data and the [existing virtual board overrides](../simulator/board_profiles.py). No runtime mappings have been changed.

A matching PCB assembly number and revision, followed by component and connector comparisons around RA6, RB9, the analog inputs and supply controls, would give stronger evidence of physical commonality. The [older 1K analog drawings](BOARDS.md#1k-taurus-and-the-older-1k-fa) remain a reference for circuit functions.

## Reproduce

From the repository root with the simulator and development dependencies installed, use the default Python backend. The first command regenerates the CSVs from the two bundled packages. The second checks saved observations without running either application.

~~~sh
python simulator/taurus_board_audit.py
python simulator/taurus_board_audit.py --check
~~~
