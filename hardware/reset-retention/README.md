# Does CPU1 reset hold the RF relays?

[K3 and K15 driver circuits, reset tests and timing estimates](../coil-study/README.md)

**There is no demonstrated independent interlock that keeps both transfer relays in position until RF disappears.** The 2K-FA drawing supports retention of the output command when the expander stays powered. The input relay has a separate, unlatched control path. Whether a particular physical contact changes under RF remains unknown.

The electrical source is the [36-page 2011 2K-FA schematic exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). The locally examined copy has SHA-256 C2FBA90CED11A15184CC519DA890613E258E9FFE9BD4D6BA6B62C802BC424B87. Page numbers below refer to the PDF. Board component numbers repeat. Smaller models share software roles in these tests. Their physical nets have not been verified.

## Two different retention paths

~~~mermaid
flowchart LR
    RD6["CPU1 RD6 pin 83"] --> BUF["U13 74HCT244"] --> DR["U1 ULN2004"] --> P["D4 / Q8 / C24"] --> K3["Input K3"]
    CPU["CPU1 I²C1"] --> EXP["U3 0x21 GPA7"] --> ISO["ISO8 TLP127"] --> Q["Q1 / C27"] --> K15["Output K15"]
    RC["R5 / C7 / D2"] --> EXP
    RF1["CPU1 RF1"] --> B["Separate bias path"]
~~~

| Sheet | What the drawing shows | Reset implication |
|---|---|---|
| 18–19 | RD6 pin 83 feeds KIN_ and U13 pin 15. Pin 5 drives KIN. Both active-low enables are grounded. | The buffer remains enabled with +5 V. No dedicated pull or memory element is visible at its input. A high-impedance MCU pad has no guaranteed logic value. See [TI's HCT244 input guidance](https://www.ti.com/lit/ds/symlink/sn74hct244.pdf). |
| 31 | Input JP5 pin 3 drives U1 input 3. Output 14 sinks through D4 to the K3A coil circuit. Q8, R9, C24 and D5 form an additional transient path. D3 is across the coil. K3B selects bypass or the PA input. | The reactive components can affect coil current. R9 and C24 do not form a simple timer across the coil. There is no RF detector or reset-qualified hold input shown here. |
| 6 | U3 is an [MCP23017](https://ww1.microchip.com/downloads/aemDocuments/documents/APID/ProductDocuments/DataSheets/MCP23017-Data-Sheet-DS20001952.pdf) at 0x21. GPA7 pin 28 feeds filter JP4 pin 8. Its own reset uses R5 4.7 kΩ, C7 4.7 µF and D2 on +5 V. | No direct CPU1 MCLR connection appears on this reset node. The nominal 22 ms RC constant concerns expander power-up, not a minimum hold after CPU1 reset. Retention requires valid expander power, no expander reset and no intervening command. |
| 27–29 | K_OUT feeds R20 and ISO8. K_OUT_B reaches the Q1 driver with C27, D16 and D17. D15 is across the K15A coil. K15B selects filtered RF or bypass. | The optocoupler provides isolation. The driver has no visible measurement of RF silence. Contact timing cannot be determined from the capacitor value alone. |

The [bias circuit](../RF1-RESET.md) uses a different U13 channel. Removing bias does not remove input RF. The [RF path](../RF-ROUTING.md) explains why a retained output relay cannot protect K3 from exciter power.

## Original processor pairs

[All 45 labels](stock.csv) · [Runner](../../simulator/stock_retention.py)

With PTT and the 7.140 MHz counter fixture active, both transfer commands started high. RF1 was already high on IDs 20, 29 and 31, so these are not 45 instances of active PA gain. The fixture deliberately keeps the I²C devices powered and holds only CPU1 for 20 ms. Retention during the hold is a model input. The firmware behaviour after release is the useful observation.

* After release, the first known low RD6 output appeared in the 0.5–0.8 ms application slices. The instruction offsets are in low_pc. The simulation starts at application entry and omits any resident bootloader delay.
* No high RD6 drive was observed in the following 200 ms window. GPA7 remained configured for output and asserted in every 0.1 ms sample. The expander word at the end matched the held word in all 45 cases. Sub-slice glitches and analog contact state are outside this observation.

## Replacement pair

[37-profile rail test](relays.csv) · [Uncertain input model](../../simulator/transfer_retention.py) · [Earlier tests with drive](../closure-45/drive.csv)

The [probe](../../c-lab/retention_probe.py) drops CPU1 logic power for 20 ms while CPU2 continues running. It samples every 0.5 ms. The model leaves RD6 high impedance for 23 ms including oscillator startup. CPU2 asserts both inhibit commands at 8–9 ms. Expander bit 7 remains driven throughout the 80 ms window.

| Assumption while RD6 floats | First simulated K3 release edge | K15 edge |
|---|---:|---|
| Buffer interprets low | 3 ms | None observed |
| Buffer interprets high until CPU1 drives low | 26 ms | None observed |

Both cases assume 3 ms mechanical release. They bound two constant digital interpretations, not every possible analog waveform. A floating node can also change state repeatedly. The earlier immediate reset tests measured a first quiet sample at 8–9 ms with a responsive simulated radio. The rail test measures inhibit commands only. An unresponsive radio can continue driving in either case. Do not infer a safe delay, a physical hot-switching event or a recovery guarantee.

## Other qualification results

**Hardware identity.** [Pair.from_stock](../../c-lab/autonomous.py) takes both original application byte arrays and a full virtual EEPROM snapshot. It matches both application hashes, filters the catalog by the identity at 0x9C or 0xB3 and accepts exactly one profile. It starts the replacement pair cold with storage write-protected. It never infers a model from the filename. Three application pairs are shared across 1.3K and 1.5K labels. [93 of 99 revision fixtures](identity.csv) selected the expected profile with zero endpoint faults and unchanged storage. Six 0xFF identities and all 45 blank images were declined. A blank value can occur on older supported units. This is an offline helper. Neither processor can infer a unique physical board from an arbitrary EEPROM alone. The guest still needs a provisioned descriptor.

**Peripheral timing.** The [timed UART](../../simulator/timed_io.py) can account for a separate transmit shift register in addition to four FIFO entries, following [Microchip's UART reference](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect21_UART_61107C.pdf). The opt-in 9,600 baud, 8N1 fixture advances at slice boundaries. [All 45](timing.csv) returned 371 LCD bytes without lost RX or rejected TX bytes. Each simulated processor was independently restarted. This tests one virtual serial channel per chip and selected IC5 and I²C fault stimuli. ADC acquisition, SPI arbitration and PMP timing remain separate fidelity questions.

**EEPROM journal.** [148 cold recovery trials](journal.csv) used one ATU page per profile. A marker retaining only one programmed byte recovered both after partial arming and after partial clearing. A corrupted header checksum or backup produced journal state 3 and fault mask 33 with no write, transfer command or bias permission at the endpoint. The corrupted snapshot was preserved for diagnosis. These are selected byte patterns with an intact marker in the corruption cases. Physical journal space and arbitrary brownouts are unverified.

**Update and recovery.** [All 45 target packages](update.csv) contained 6–7 CPU2 pages followed by 22–36 CPU1 pages. Each page is 4 KiB. The model checked both erased application markers at offset 0x17F4 and both synthetic boot sentinels. Three interruption points per page yielded 5,088 simulated cuts. Forward retry and full rollback succeeded in every case with the host backup retained. The final committed pairs all answered the LCD request. The oldest target per extension used a same-image reinstall. Same-day ordering uses the revision suffix as a test convention. This says nothing about vendor downgrade acceptance. No resident boot flash or configuration words were recovered. See [update limitations](../../docs/APPLICATION-RECOVERY.md).

## Reproduction

Use the [batch environment](../../experiments/README.md) with local AUTO and graphical guests. Set LIBRARY and OUT to absolute paths for the private package directory and an empty results directory. The commands below are for PowerShell.

~~~powershell
python simulator/stock_retention.py "$OUT/stock.csv" --library $LIBRARY
python simulator/bench_recovery.py "$OUT/timing.csv" --library $LIBRARY --mx-uart
python simulator/update_trials.py "$OUT/update.csv" --library $LIBRARY
Set-Location c-lab
python retention_probe.py "$OUT/relays.csv"
python identify_stock.py "$OUT/identity.csv" --library $LIBRARY
python journal_failures.py "$OUT/journal.csv"
Set-Location ..
python tests/qualify_fidelity.py
~~~

The final command checks committed evidence without loading firmware. The other commands run offline experiments. No physical amplifier or serial port is used.
