# CPU pin comparison by model

[Remote shutdown arming, ADC timing and power control](ARMING.md) · [Per-build wiring](wiring.csv)

[Hardware index](README.md) · [All models CSV](pins.csv) · [One column per firmware](pin-builds.csv) · [Download interactive filter](pins.html) · [Raw SFR evidence](io.jsonl)

[CPU1](#cpu1) · [CPU2](#cpu2) · [Expander directions](#expanders) · [Peripheral counts](#peripheral-counts)

**Read each row across.** Pin numbers follow the 100-pin PIC32MX360F512L on the 2011 2K-FA drawings, pages 18 and 26. Only the reference net column comes from those drawings. Other model columns describe firmware behaviour on that pinout. The board traces, installed MCU package and external signal destinations remain unverified on other hardware. The original 1K-FA has a different controller. Only the 1K Taurus has a column.

- **I / O** means an explicit input or output direction write. **O±** means both output levels were commanded while configured for output, including initialization. I+O means both directions were seen. A bulk port write can include unconnected pins.
- **AN** means a conversion was observed. UART (U), IC, OC, SPI, I2C and PMP mean the peripheral was enabled and the pad is a candidate on that package. They do not prove that every pin was driven. In particular the peripheral can override TRIS. Chip selects and UART handshakes are excluded from automatic peripheral assignment.
- **—** means insufficient evidence. **fixed** identifies dedicated pins. **OSC?** denotes oscillator pads with an unverified external circuit. A cell with × counts shows how many packages exhibited each pattern. The totals count builds, including repeated code.
- Bold pin numbers flag differing observations. A direction difference can reflect startup code clearing unused ports. It cannot be used to allocate a spare pin.

## Main differences

* Only the six 2K builds sampled CPU2 AN3/4/5 (pins 22/21/20). The 2K drawing labels the corresponding rails +12 V, −12 V and +5 V. The other 31 configured those pads as outputs in some revisions or left them unresolved.
* All 31 smaller/Taurus builds enabled CPU2 OC2 (RD1, pin 76). None of the 2K captures enabled OC2. The 2K drawing leaves this pad unassigned. The [OC2 study](BOARDS.md) links the second PWM demand to IC3/4 in 13 builds. Physical fan connectors remain unknown. OC1 is common.
* CPU1 RA7 (92) and RG14 (95) are useful revision discriminators. See the per-build CSV. A change of output state does not establish what those pins drive.
* The CPU1 PMP configuration and keyboard lookup were common. See [LCD](LCD.md) and [panel](PANEL.md). CPU1 IC1 was enabled. The IC2 alternate function on the fan 5 pad is not evidence that firmware used input capture there.
* CPU2 PTT requests and PA, filter and ATU commands travel over different interfaces. See [controls](CONTROL.md) and [relay paths](RELAYS.md) for functional interpretation.

## Expanders

These are final direction registers in the virtual I²C devices. Each pair is hexadecimal IODIRA / IODIRB. A set bit denotes input. A missing access does not prove absence of a physical device. The processor buses are independent.

| Bus / device | 2K-FA (6) | 1.3K-FA (13) | 1.5K-FA (13) | 1.5K Taurus (4) | 1K Taurus (1) |
| --- | --- | --- | --- | --- | --- |
| CPU1 0x20 | 00/00 | 00/00 | 00/00 | 00/00 | 00/00 |
| CPU1 0x21 | 00/E0 ×5, 00/00 ×1 | 00/EC | 00/EC | 00/EC | 00/EC |
| CPU1 0x22 | — | 00/00 | 00/00 | 00/00 | 00/00 |
| CPU2 0x21 | 00/00 | 00/00 | 00/00 | 00/00 | 00/00 |

The all-output 0x21 exception is 17_05_11_A.pk1. At CPU1 0x21, EC leaves B2 and B3 as inputs but E0 makes them outputs. Do not transfer the complete 2K filter decoder mapping to smaller units. The [band study](BOARDS.md) decodes 0x22 on all 31 smaller builds. The bus trace establishes an accessed address without identifying the physical IC or its loads.

[64 expander positions as CSV](expander-pins.csv). Direction reflects final virtual register state. Reference names are provisional, particularly B2–B4 on CPU1 0x21. Each question mark denotes an unresolved load.

| Bus | Pin | 2K reference | 2K-FA (6) | 1.3K-FA (13) | 1.5K-FA (13) | 1.5K Taurus (4) | 1K Taurus (1) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CPU1 0x20 | A0 | C0 | O | O | O | O | O |
| CPU1 0x20 | A1 | C1 | O | O | O | O | O |
| CPU1 0x20 | A2 | C2 | O | O | O | O | O |
| CPU1 0x20 | A3 | C3 | O | O | O | O | O |
| CPU1 0x20 | A4 | C4 | O | O | O | O | O |
| CPU1 0x20 | A5 | C5 | O | O | O | O | O |
| CPU1 0x20 | A6 | C6 | O | O | O | O | O |
| CPU1 0x20 | A7 | C7 | O | O | O | O | O |
| CPU1 0x20 | B0 | C8 | O | O | O | O | O |
| CPU1 0x20 | B1 | C9 | O | O | O | O | O |
| CPU1 0x20 | B2 | ANT1 | O | O | O | O | O |
| CPU1 0x20 | B3 | ANT2 | O | O | O | O | O |
| CPU1 0x20 | B4 | ANT3 | O | O | O | O | O |
| CPU1 0x20 | B5 | ANT4 | O | O | O | O | O |
| CPU1 0x20 | B6 | ANT5 | O | O | O | O | O |
| CPU1 0x20 | B7 | ANT6 | O | O | O | O | O |
| CPU1 0x21 | A0 | L0 | O | O | O | O | O |
| CPU1 0x21 | A1 | L1 | O | O | O | O | O |
| CPU1 0x21 | A2 | L2 | O | O | O | O | O |
| CPU1 0x21 | A3 | L3 | O | O | O | O | O |
| CPU1 0x21 | A4 | L4 | O | O | O | O | O |
| CPU1 0x21 | A5 | L5 | O | O | O | O | O |
| CPU1 0x21 | A6 | L6 | O | O | O | O | O |
| CPU1 0x21 | A7 | K_OUT | O | O | O | O | O |
| CPU1 0x21 | B0 | C route | O | O | O | O | O |
| CPU1 0x21 | B1 | C route | O | O | O | O | O |
| CPU1 0x21 | B2 | Filter | O | I | I | I | I |
| CPU1 0x21 | B3 | Filter | O | I | I | I | I |
| CPU1 0x21 | B4 | Filter | O | O | O | O | O |
| CPU1 0x21 | B5 | ? | I ×5, O ×1 | I | I | I | I |
| CPU1 0x21 | B6 | ? | I ×5, O ×1 | I | I | I | I |
| CPU1 0x21 | B7 | ? | I ×5, O ×1 | I | I | I | I |
| CPU1 0x22 | A0 | ? | — | O 6/4 m | O 6 m | O 6 m | O 6 m |
| CPU1 0x22 | A1 | ? | — | O 10 m | O 10 m | O 10 m | O 10 m |
| CPU1 0x22 | A2 | ? | — | O 12 m | O 12 m | O 12 m | O 12 m |
| CPU1 0x22 | A3 | ? | — | O 15 m | O 15 m | O 15 m | O 15 m |
| CPU1 0x22 | A4 | ? | — | O 17 m | O 17 m | O 17 m | O 17 m |
| CPU1 0x22 | A5 | ? | — | O 20 m | O 20 m | O 20 m | O 20 m |
| CPU1 0x22 | A6 | ? | — | O 30 m | O 30 m | O 30 m | O 30 m |
| CPU1 0x22 | A7 | ? | — | O 40/60 m | O 40/60 m | O 40/60 m | O 40/60 m |
| CPU1 0x22 | B0 | ? | — | O 80 m | O 80 m | O 80 m | O 80 m |
| CPU1 0x22 | B1 | ? | — | O 160 m | O 160 m | O 160 m | O 160 m |
| CPU1 0x22 | B2 | ? | — | O low | O low | O low | O low |
| CPU1 0x22 | B3 | ? | — | O low | O low | O low | O low |
| CPU1 0x22 | B4 | ? | — | O low | O low | O low | O low |
| CPU1 0x22 | B5 | ? | — | O low | O low | O low | O low |
| CPU1 0x22 | B6 | ? | — | O low | O low | O low | O low |
| CPU1 0x22 | B7 | ? | — | O 60 m | O 60 m | O 60 m | O 60 m |
| CPU2 0x21 | A0 | AUX_A_1 | O | O | O | O | O |
| CPU2 0x21 | A1 | AUX_B_1 | O | O | O | O | O |
| CPU2 0x21 | A2 | AUX_C_1 | O | O | O | O | O |
| CPU2 0x21 | A3 | AUX_D_1 | O | O | O | O | O |
| CPU2 0x21 | A4 | /AUX_EN_1 | O | O | O | O | O |
| CPU2 0x21 | A5 | /AUX_RLY_1 | O | O | O | O | O |
| CPU2 0x21 | A6 | /PORT_B0 | O | O | O | O | O |
| CPU2 0x21 | A7 | AUX_A_2 | O | O | O | O | O |
| CPU2 0x21 | B0 | AUX_B_2 | O | O | O | O | O |
| CPU2 0x21 | B1 | AUX_C_2 | O | O | O | O | O |
| CPU2 0x21 | B2 | AUX_D_2 | O | O | O | O | O |
| CPU2 0x21 | B3 | /AUX_EN_2 | O | O | O | O | O |
| CPU2 0x21 | B4 | /AUX_RLY_2 | O | O | O | O | O |
| CPU2 0x21 | B5 | /PORT_B1 | O | O | O | O | O |
| CPU2 0x21 | B6 | /PORT_B2 | O | O | O | O | O |
| CPU2 0x21 | B7 | NC | O | O | O | O | O |

## Peripheral counts

Cells count builds with an observed enable or ADC conversion. CPU1 uses an external Timer 4 clock on RC3 in every build. The 32-bit timer uses Timer 5 as its upper half. There need not be a separate Timer 5 enable. See [frequency counter](../docs/RF-COUNTER.md). CPU2 Timer 2 and OC2 are enabled on the 31 non-2K builds. Their shared occurrence does not prove a particular timer selection or load. All 31 write nonzero OC2RS in the extended heat test. The shorter pin survey captured one case with only zero. The register observations are in the raw file.

| Resource | 2K-FA (6) | 1.3K-FA (13) | 1.5K-FA (13) | 1.5K Taurus (4) | 1K Taurus (1) |
| --- | --- | --- | --- | --- | --- |
| CPU1 I2C1 | 6 | 13 | 13 | 4 | 1 |
| CPU1 I2C2 | 6 | 13 | 13 | 4 | 1 |
| CPU1 SPI1 | 6 | 13 | 13 | 4 | 1 |
| CPU1 SPI2 | 6 | 13 | 13 | 4 | 1 |
| CPU1 U1 | 6 | 13 | 13 | 4 | 1 |
| CPU1 U2 | 6 | 13 | 13 | 4 | 1 |
| CPU1 PMP | 6 | 13 | 13 | 4 | 1 |
| CPU1 OC2 | 6 | 13 | 13 | 4 | 1 |
| CPU1 OC3 | 6 | 13 | 13 | 4 | 1 |
| CPU1 OC4 | 6 | 13 | 13 | 4 | 1 |
| CPU1 IC1 | 6 | 13 | 13 | 4 | 1 |
| CPU1 T2 | 6 | 13 | 13 | 4 | 1 |
| CPU1 T3 | 6 | 13 | 13 | 4 | 1 |
| CPU1 T4 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN0 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN1 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN2 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN3 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN4 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN5 | 6 | 13 | 13 | 4 | 1 |
| CPU1 AN8 | 6 | 13 | 13 | 4 | 1 |
| CPU2 I2C1 | 6 | 13 | 13 | 4 | 1 |
| CPU2 SPI2 | 6 | 13 | 13 | 4 | 1 |
| CPU2 U1 | 6 | 13 | 13 | 4 | 1 |
| CPU2 U2 | 6 | 13 | 13 | 4 | 1 |
| CPU2 OC1 | 6 | 13 | 13 | 4 | 1 |
| CPU2 OC2 | 0 | 13 | 13 | 4 | 1 |
| CPU2 IC1 | 6 | 13 | 13 | 4 | 1 |
| CPU2 IC2 | 6 | 13 | 13 | 4 | 1 |
| CPU2 IC3 | 6 | 13 | 13 | 4 | 1 |
| CPU2 IC4 | 6 | 13 | 13 | 4 | 1 |
| CPU2 T2 | 0 | 13 | 13 | 4 | 1 |
| CPU2 T3 | 6 | 13 | 13 | 4 | 1 |
| CPU2 AN0 | 6 | 13 | 13 | 4 | 1 |
| CPU2 AN1 | 6 | 13 | 13 | 4 | 1 |
| CPU2 AN2 | 6 | 13 | 13 | 4 | 1 |
| CPU2 AN3 | 6 | 0 | 0 | 0 | 0 |
| CPU2 AN4 | 6 | 0 | 0 | 0 | 0 |
| CPU2 AN5 | 6 | 0 | 0 | 0 | 0 |
| CPU2 AN8 | 6 | 13 | 13 | 4 | 1 |

## Method

[io_survey.py](../simulator/io_survey.py) hooks writes to PIC32 TRIS, PORT, LAT and their CLR/SET/INV aliases. It also records peripheral enables, ADC channels and expander directions. Each pair boots with synthetic tuner data, then receives LCD, antenna, band, OPERATE, both PTT and input stimuli. Requests may be ignored by the application. Whole-port reads are deliberately excluded as proof of individual input use. Earlier [pin inventory](../evidence/gpio.csv) supplies reference net names. See the [Microchip register map](https://ww1.microchip.com/downloads/en/devicedoc/pic32mx_datasheet_v2_61143b.pdf#page=113).

Regenerate the tables with Python 3.12 and the root requirements installed. Only the first two commands require native execution and the private library. Run the last command alone to rebuild from the published observations.

    python fast_blocks.py
    python simulator/io_survey.py PATH_TO_LIBRARY hardware/io.jsonl
    python experiments/io_report.py

## CPU1

| Pin | Pad | 2011 2K net | 2K-FA (6) | 1.3K-FA (13) | 1.5K-FA (13) | 1.5K Taurus (4) | 1K Taurus (1) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | RG15 | RTC reset | — | — | — | — | — |
| 2 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| 3 | RE5 | PMD5 | PMP | PMP | PMP | PMP | PMP |
| 4 | RE6 | PMD6 | PMP | PMP | PMP | PMP | PMP |
| 5 | RE7 | PMD7 | PMP | PMP | PMP | PMP | PMP |
| **6** | RC1 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **7** | RC2 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **8** | RC3 | FREQ | T4CK | T4CK+I ×10, T4CK ×3 | T4CK+I ×9, T4CK ×4 | T4CK+I | T4CK+I |
| **9** | RC4 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 10 | RG6 | SCK_F | SPI2+I | SPI2+I | SPI2+I | SPI2+I | SPI2+I |
| 11 | RG7 | SDI_F | SPI2+I | SPI2+I | SPI2+I | SPI2+I | SPI2+I |
| 12 | RG8 | SDO_F | SPI2+O | SPI2+O | SPI2+O | SPI2+O | SPI2+O |
| 13 | /MCLR | /MCLR | fixed | fixed | fixed | fixed | fixed |
| 14 | RG9 | /SS_F | I | I | I | I | I |
| 15 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 16 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| **17** | RA0 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **18** | RE8 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **19** | RE9 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 20 | RB5 | TEMP1 | AN5 | AN5 | AN5 | AN5 | AN5 |
| 21 | RB4 | PW_IN_PEP | AN4 | AN4 | AN4 | AN4 | AN4 |
| 22 | RB3 | PR2 | AN3 | AN3 | AN3 | AN3 | AN3 |
| 23 | RB2 | PD2 | AN2 | AN2 | AN2 | AN2 | AN2 |
| 24 | RB1 | PR1 | AN1 | AN1 | AN1 | AN1 | AN1 |
| 25 | RB0 | PD1 | AN0 | AN0 | AN0 | AN0 | AN0 |
| 26 | RB6 | PGC2 | — | — | — | — | — |
| 27 | RB7 | PGD2 | — | — | — | — | — |
| **28** | RA9 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **29** | RA10 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 30 | AVDD | AVDD | fixed | fixed | fixed | fixed | fixed |
| 31 | AVSS | AVSS | fixed | fixed | fixed | fixed | fixed |
| 32 | RB8 | PD1_PEP | AN8 | AN8 | AN8 | AN8 | AN8 |
| **33** | RB9 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 34 | RB10 | /R0 | I | I | I | I | I |
| 35 | RB11 | /R1 | I | I | I | I | I |
| 36 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 37 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| **38** | RA1 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **39** | RF13 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **40** | RF12 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 41 | RB12 | /R2 | I | I | I | I | I |
| 42 | RB13 | /R3 | I | I | I | I | I |
| 43 | RB14 | /R4 | I | I | I | I | I |
| 44 | RB15 | /PMALL | PMP | PMP | PMP | PMP | PMP |
| 45 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 46 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| **47** | RD14 | /PORT_CTS | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 48 | RD15 | /PORT_RTS | O | O | O | O | O |
| 49 | RF4 | USB_232_RX | U2 | U2 | U2 | U2 | U2 |
| 50 | RF5 | USB_232_TX | U2 | U2 | U2 | U2 | U2 |
| 51 | RF3 | PORT_TX | U1 | U1 | U1 | U1 | U1 |
| 52 | RF2 | PORT_RX | U1 | U1 | U1 | U1 | U1 |
| 53 | RF8 | SDO1 | SPI1+O | SPI1+O | SPI1+O | SPI1+O | SPI1+O |
| 54 | RF7 | SDI1 | SPI1+I | SPI1+I | SPI1+I | SPI1+I | SPI1+I |
| 55 | RF6 | SCK1 | SPI1+O | SPI1+O | SPI1+O | SPI1+O | SPI1+O |
| 56 | RG3 | SDA1 | I2C1 | I2C1 | I2C1 | I2C1 | I2C1 |
| 57 | RG2 | SCL1 | I2C1 | I2C1 | I2C1 | I2C1 | I2C1 |
| 58 | RA2 | SCL2 EEPROM | I2C2 | I2C2 | I2C2 | I2C2 | I2C2 |
| 59 | RA3 | SDA2 EEPROM | I2C2 | I2C2 | I2C2 | I2C2 | I2C2 |
| **60** | RA4 | unassigned | — | I+O ×8, — ×5 | — ×7, I+O ×6 | I+O | I+O |
| **61** | RA5 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 62 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| 63 | RC12 | XTAL | OSC? | OSC? | OSC? | OSC? | OSC? |
| 64 | RC15 | XTAL | OSC? | OSC? | OSC? | OSC? | OSC? |
| 65 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 66 | RA14 | /PW_IN_PROT | I | I | I | I | I |
| 67 | RA15 | /SWR1_PROT | I | I | I | I | I |
| 68 | RD8 | FREQ | IC1 | IC1 | IC1 | IC1 | IC1 |
| 69 | RD9 | FAN5_SPIN | — | — | — | — | — |
| 70 | RD10 | /C0 | O± | O± | O± | O± | O± |
| 71 | RD11 | /C1 | O± | O± | O± | O± | O± |
| 72 | RD0 | /GATE | O± | O± | O± | O± | O± |
| **73** | RC13 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **74** | RC14 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 75 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 76 | RD1 | /CONTR | OC2 | OC2 | OC2 | OC2 | OC2 |
| 77 | RD2 | /ILL | OC3 | OC3 | OC3 | OC3 | OC3 |
| 78 | RD3 | Buzzer Q8 | OC4 | OC4 | OC4 | OC4 | OC4 |
| 79 | RD12 | /C2 | O± | O± | O± | O± | O± |
| 80 | RD13 | /C3 | O± | O± | O± | O± | O± |
| 81 | RD4 | /PMWR | PMP | PMP | PMP | PMP | PMP |
| 82 | RD5 | /PMRD | PMP | PMP | PMP | PMP | PMP |
| 83 | RD6 | KIN | O± | O± | O± | O± | O± |
| 84 | RD7 | /IN1_2 | O± | O± | O± | O± | O± |
| 85 | Vcap_VDDcore | Vcap_VDDcore | fixed | fixed | fixed | fixed | fixed |
| 86 | ENVREG | ENVREG | fixed | fixed | fixed | fixed | fixed |
| **87** | RF0 | unassigned | — | O± ×11, — ×2 | O± ×11, O ×2 | O± | O± |
| 88 | RF1 | /BIAS | O± | O± | O± | O± | O± |
| 89 | RG1 | /ALC2 | O± | O± | O± | O± | O± |
| 90 | RG0 | /ALC1 | O± | O± | O± | O± | O± |
| **91** | RA6 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **92** | RA7 | unassigned | — | O± ×6, — ×5, O ×2 | — ×7, O± ×3, O ×3 | O± | O± |
| 93 | RE0 | PMD0 | PMP | PMP | PMP | PMP | PMP |
| 94 | RE1 | PMD1 | PMP | PMP | PMP | PMP | PMP |
| **95** | RG14 | unassigned | — | O ×9, — ×3, O± ×1 | O ×9, — ×4 | O | O |
| 96 | RG12 | /CS | O± | O± | O± | O± | O± |
| **97** | RG13 | unassigned | — | O ×11, — ×2 | O | O | O |
| 98 | RE2 | PMD2 | PMP | PMP | PMP | PMP | PMP |
| 99 | RE3 | PMD3 | PMP | PMP | PMP | PMP | PMP |
| 100 | RE4 | PMD4 | PMP | PMP | PMP | PMP | PMP |

## CPU2

| Pin | Pad | 2011 2K net | 2K-FA (6) | 1.3K-FA (13) | 1.5K-FA (13) | 1.5K Taurus (4) | 1K Taurus (1) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | RG15 | Remote sense via Q10 / U18 | I | I | I | I | I |
| 2 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| 3 | RE5 | BD_B_2 | I | I | I | I | I |
| 4 | RE6 | BD_C_2 | I | I | I | I | I |
| 5 | RE7 | BD_D_2 | I | I | I | I | I |
| **6** | RC1 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **7** | RC2 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **8** | RC3 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **9** | RC4 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 10 | RG6 | SCK_F | SPI2+O | SPI2+O | SPI2+O | SPI2+O | SPI2+O |
| 11 | RG7 | SDI_F | SPI2+I | SPI2+I | SPI2+I | SPI2+I | SPI2+I |
| 12 | RG8 | SDO_F | SPI2+O | SPI2+O | SPI2+O | SPI2+O | SPI2+O |
| 13 | /MCLR | /MCLR | fixed | fixed | fixed | fixed | fixed |
| 14 | RG9 | /SS_F | O | O | O | O | O |
| 15 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 16 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| **17** | RA0 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 18 | RE8 | INV1 | O | O | O | O | O |
| **19** | RE9 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **20** | RB5 | V+5 | AN5 | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **21** | RB4 | V-12 | AN4 | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **22** | RB3 | V+12 | AN3 | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 23 | RB2 | IPA | AN2 | AN2 | AN2 | AN2 | AN2 |
| 24 | RB1 | VPA | AN1 | AN1 | AN1 | AN1 | AN1 |
| 25 | RB0 | TMP2 | AN0 | AN0 | AN0 | AN0 | AN0 |
| 26 | RB6 | PGC2 | — | — | — | — | — |
| 27 | RB7 | PGD2 | — | — | — | — | — |
| **28** | RA9 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **29** | RA10 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 30 | AVDD | AVDD | fixed | fixed | fixed | fixed | fixed |
| 31 | AVSS | AVSS | fixed | fixed | fixed | fixed | fixed |
| 32 | RB8 | TMP3 | AN8 | AN8 | AN8 | AN8 | AN8 |
| **33** | RB9 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **34** | RB10 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **35** | RB11 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 36 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 37 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| **38** | RA1 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **39** | RF13 | INV2 | O | O ×8, O± ×5 | O ×10, O± ×3 | O± | O± |
| 40 | RF12 | RELAY_1 via U18 | I | I | I | I | I |
| **41** | RB12 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **42** | RB13 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **43** | RB14 | INH_1 | O± | O± ×11, O ×2 | O± ×11, O ×2 | O± | O± |
| 44 | RB15 | INH_2 | O± | O± | O± | O± | O± |
| 45 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 46 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| 47 | RD14 | RELAY_2 via U18 | I | I | I | I | I |
| **48** | RD15 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 49 | RF4 | RXD2 | U2 | U2 | U2 | U2 | U2 |
| 50 | RF5 | TXD2 | U2 | U2 | U2 | U2 | U2 |
| 51 | RF3 | TXD1 | U1 | U1 | U1 | U1 | U1 |
| 52 | RF2 | RXD1 | U1 | U1 | U1 | U1 | U1 |
| **53** | RF8 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **54** | RF7 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **55** | RF6 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 56 | RG3 | SDA1 | I2C1 | I2C1 | I2C1 | I2C1 | I2C1 |
| 57 | RG2 | SCL1 | I2C1 | I2C1 | I2C1 | I2C1 | I2C1 |
| **58** | RA2 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **59** | RA3 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **60** | RA4 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **61** | RA5 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 62 | VDD | VDD | fixed | fixed | fixed | fixed | fixed |
| 63 | RC12 | XTAL | OSC? | OSC? | OSC? | OSC? | OSC? |
| 64 | RC15 | XTAL | OSC? | OSC? | OSC? | OSC? | OSC? |
| 65 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| 66 | RA14 | AL_3KW | — | — | — | — | — |
| 67 | RA15 | unassigned | — | — | — | — | — |
| 68 | RD8 | FAN1_SPIN | IC1 | IC1 | IC1 | IC1 | IC1 |
| 69 | RD9 | FAN2_SPIN | IC2 | IC2 | IC2 | IC2 | IC2 |
| 70 | RD10 | FAN3_SPIN | IC3 | IC3 | IC3 | IC3 | IC3 |
| 71 | RD11 | FAN4_SPIN | IC4 | IC4 | IC4 | IC4 | IC4 |
| 72 | RD0 | FANS_PWM | OC1+O | OC1+O | OC1+O | OC1+O | OC1+O |
| **73** | RC13 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **74** | RC14 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 75 | VSS | VSS | fixed | fixed | fixed | fixed | fixed |
| **76** | RD1 | unassigned | — | OC2 | OC2 | OC2 | OC2 |
| **77** | RD2 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **78** | RD3 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 79 | RD12 | unassigned | — | — | — | — | — |
| **80** | RD13 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **81** | RD4 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **82** | RD5 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **83** | RD6 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **84** | RD7 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 85 | Vcap_VDDcore | Vcap_VDDcore | fixed | fixed | fixed | fixed | fixed |
| 86 | ENVREG | ENVREG | fixed | fixed | fixed | fixed | fixed |
| 87 | RF0 | ON_3KW | O± | O± | O± | O± | O± |
| **88** | RF1 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **89** | RG1 | SEL_VPA2 | O | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **90** | RG0 | SEL_VPA1 | O± | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **91** | RA6 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **92** | RA7 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 93 | RE0 | BD_A_1 | I | I | I | I | I |
| 94 | RE1 | BD_B_1 | I | I | I | I | I |
| **95** | RG14 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **96** | RG12 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| **97** | RG13 | unassigned | — | O ×8, — ×5 | — ×7, O ×6 | O | O |
| 98 | RE2 | BD_C_1 | I | I | I | I | I |
| 99 | RE3 | BD_D_1 | I | I | I | I | I |
| 100 | RE4 | BD_A_2 | I | I | I | I | I |
