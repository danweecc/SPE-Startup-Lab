# Peripheral coverage and reset qualification

[Original audit](../FIDELITY.md) · [963 baseline gaps](../fidelity/unseen.csv) · [Matched instructions](resolved.csv)

**Offline only.** The original audit identified 7,657 direct register access combinations in 45 stock labels representing 42 distinct packages. The new paired workloads increased observed coverage from 6,694 to **6,847 / 7,657 (89.4%)**. The remaining 810 were reproduced in isolated guest routines. These counts describe execution under test. They cannot establish hardware accuracy or recovery of a physical board.

| Additional test | Paired | Isolated | Stimulus |
|---|---:|---:|---|
| CPU1 TMR4 | 45 | 0 | Keyed 7.140 MHz source with the RF gate active |
| CPU2 IC5BUF | 32 | 0 | RD12 edges with capture timestamps |
| CPU2 U1TXREG and U2TXREG | 76 | 0 | Kenwood polling on both CAT inputs |
| CPU1 U1TXREG | 0 | 45 | Guest load and transmit store with a synthetic byte |
| CPU1 I2C1 | 0 | 60 | Receive helper on 12 of the 13 2K labels |
| NVM | 0 | 540 | One scratch word per processor |
| RSWRST | 0 | 165 | Reset sequence ending in a read of RSWRST |
| **Total** | **153** | **810** | |

The [join](../../simulator/fidelity_join.py) combines the Python baseline with new native paired and Python isolated traces. It gives paired observations priority. Each row must match the package label, CPU, register offset, width and direction. Its first observed instruction offset must appear in the original site list. Multiple call sites can contribute to one combination. Other instructions and indirect references remain outside this denominator.

## Board and serial differences

The [board table](boards.csv) combines the assigned model, filter and fan profile with register readbacks and UART counts at 3.2 simulated seconds. The assignments are hypotheses about wiring.

* CPU1 TRISB returned 0x7C00 on all 45. All 32 smaller profiles returned IC5CON 0x8286 and OC2CON 0x800E on CPU2. The 13 2K profiles returned zero for both. This supports separate capture models. It cannot identify the physical OC2 load or prove board interchangeability.
* Raising an interrupt flag alone left the capture FIFO empty. The [paired runner](../../simulator/fidelity_live.py) queued nine edges per enabled pair and used the board divider for the TMR4 test.
* [CAT replay](../../simulator/fidelity_cat.py) used the low seven bits of recorded Kenwood menu codes, assuming code 2 on stock-only profiles. Thirty-eight labels emitted IF queries on both ports. IDs 24 and 38–43 sent one byte on each port without an IF query in this window. Those 14 transmit combinations were outside the static list. This does not establish their full CAT capabilities.
* The CPU1 transmit test stopped at the store. Its external trigger remains unresolved. The I2C test exercised byte-sized control and status operations and a receive read. It does not identify a physical slave.

## Flash and software reset

The [routine harness](../../simulator/fidelity_routines.py) calls the stock word writer on a disposable virtual page outside the application. It checks for a pending operation, advances time at the poll boundary and verifies the resulting word. The original packages remain unchanged.

The optional software_reset argument to enable_timing models protected RSWRST writes, readback and replacement of one processor at the next scheduler boundary. The normal guard remains enabled by default. The test supplies register inputs to the final straight-line reset sequence. It checks the reset cause, retention of the scratch word and unchanged EEPROM. All 90 applications issued reset requests. The original scanner saw only 75 set writes because 15 CPU2 builds carried a register base from earlier code.

The harness bypasses update selection. It cannot establish what a resident bootloader accepts or how a damaged application recovers. See the [separate placement study](../../docs/APPLICATION-RECOVERY.md).

## Replacement firmware and RF exposure

[Follow-up on relay retention, floating RD6 and journal corruption](../reset-retention/README.md)

Only 37 profiles have replacement AUTO firmware. The [keyed fault matrix](active.csv) ran eight cases per profile with held PTT, no RF and clock offsets of −30 and +30 ppm. All 296 ended at 80 ms with bias off, both exciter inhibits asserted and EEPROM unchanged. Only simultaneous warning inputs cleared both transfer commands, after 18.5 ms. CPU1 hang, rail loss or reset left command mask 1. CPU2 equivalents and interrupted SPI left mask 3.

**CPU1 reset remains an unresolved switching hazard in the model.** The [148 driven reset trials](drive.csv) used a 10 W exciter, illustrative 5 ms pickup, 3 ms release and 0.5 ms bounce, with 0.5 ms sampling. Both processors were reset separately with responsive and nonresponsive radios.

* All 74 CPU1 resets gave a first modelled contact transition at 3 ms with 10 W of drive. The first quiet sample with a responsive radio arrived at 8 ms on profile 24 and 9 ms elsewhere. Unresponsive radios continued to drive.
* No CPU2 reset produced a transfer contact transition during this window.
* Two [hypothetical independent holds](../../c-lab/async_reset.py) waited for two milliseconds of quiet, one including peak decay. Neither produced an exposed edge. Some trials simply held the contacts throughout. No such physical latch is confirmed.

Input drive at a simulated edge does not establish the power at a particular physical contact. No safe switching delay can be inferred from these tests.

## Startup and reversible storage

* [Cold start](cold.csv) withheld the clock and later cycled the logic supply. All profiles reached inhibited idle without EEPROM writes. The fixture recorded 112.5 ms after clock return and 122 ms after power restoration.
* [Descriptor checks](descriptor.csv) restarted both processors from unchanged provisioned bytes. All reached state 10. Removing either descriptor signature produced fault 16 on that processor. At the endpoint, transfer commands were clear, bias was off, both inhibits were asserted and EEPROM was unchanged. A provisioned identity is still necessary.
* [Fault controls](fault.csv) included missing storage, stuck bus, stalled ADC on either processor, overlapping PTT and a frozen CPU2 foreground.
* The [completed-write rerun](../auto-45/rollback.csv) reproduced 74 recoveries and 37 byte-exact virtual snapshot restores. Restoring settings alone left 68 or 69 journal bytes changed.
* [Mixed-byte tests](torn.csv) interrupted a three-byte ATU change at page 0x10400 in two patterns per profile. All 74 recovered the baseline outside the journal. This assumes an intact journal. A torn journal header, arbitrary bit loss and physical availability of 0xC000–0xE8FF remain unverified.

## Reproduction

Use the [batch environment](../../experiments/README.md), local AUTO, graphical, page-test and peer guests, and all missing stock packages in a private directory. From the repository root choose a fresh results path. The worker count applies to the stock runners. The AUTO scripts use separate pools.

~~~sh
python tests/qualify_fidelity.py --supplemental --built --library PATH_TO_LIBRARY --workers 4 --work results/closure
~~~

For the committed evidence alone, run the following without any amplifier files.

~~~sh
python tests/qualify_fidelity.py
~~~
