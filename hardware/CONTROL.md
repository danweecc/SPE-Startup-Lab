# Warnings, control signals and peripheral ICs

[TX inhibit across 37 builds, CAT cables and the replacement SPI handshake](TX-INHIBIT.md)

[Analog bias circuit, SPI scheduling and CAT transmit inhibit across 37 builds](BIAS-READINESS.md)

[Remote shutdown arming, ADC timing and power control](ARMING.md) · [Per-build wiring](wiring.csv)

[USB DTR/RTS, wake sources and PA supply control across 37 builds](SUPPLY.md)

[Hardware index and drawing references](README.md) · [Pin inventory](../evidence/gpio.csv) · [Relay inventory](RELAYS.md)

## From transceiver to PA

CPU2 reads active-low PTT1 on RF12 and PTT2 on RD14. Its [SPI2 tag 16](../docs/SPI2.md) reports the request to CPU1. CPU1 then considers mode, routing, input and protection state. PTT, the TX indicator, drive detection and bias are separate observations. CPU1 also receives a gated frequency-counter signal. See [meter and motherboard](../docs/MOTHERBOARD.md) and [CAT versus counter](../c-lab/CAT-PRIORITY-37.md).

| Controller | Line | Function on the 2011 2K-FA drawings |
|---|---|---|
| CPU1 | RD6 / RD7 | Input bypass or PA route, and transceiver input selection |
| CPU1 | RF1, /BIAS | High requests bias release. U13 buffers the control |
| CPU1 | RG0 / RG1 | /ALC1 and /ALC2 select the external ALC paths |
| CPU1 | RG12 | /CS of U12, SPI digital potentiometer |
| CPU1 | U9 Q2 | ON_ALIM contributes to WAKE_UP_ALIM with T_ON |
| CPU2 | RF0 | ON_3KW supply command. Model polarity differs |
| CPU2 | RG0 / RG1 | SEL_VPA1 and SEL_VPA2, supply programming network |
| CPU2 | RA14 | [AL_3KW supply alarm](SUPPLY-FAULTS.md). Distinct from CPU1 RA14 |

CPU1 RA7 and RG14 have no assigned destination on the reference processor sheet. Observed transitions on other models are insufficient to identify a physical interlock. See [switching study](../c-lab/SWITCH-37.md).

## Protection and warnings

| Source | Observable behaviour | Evidence limit |
|---|---|---|
| CPU1 RA14 / INT3, pin 66 | /PW_IN_PROT low, drive warning path, event 0x16 | The comparator and the displayed drive value are separate |
| CPU1 RA15 / INT4, pin 67 | /SWR1_PROT low, SWR warning path, event 0x15 | Additional detector tests vary by build |
| PA supply voltage and current | CPU2 samples VPA and IPA and reports to CPU1 | Comparator values can differ from displayed units |
| Temperature | Derating stages and a separate trip path, event 0x17 | 2K also monitors a combiner channel on applicable builds |
| Missing peer traffic | State can become stale and different supervisors respond differently | See [SPI loss](../docs/SPI-LOSS.md) |

See the [PORT and interrupt survey, bias circuit and optional supply model](PORTS.md) for pin tests and model differences. The analogue circuitry is on page 15. A warning, a power reduction, removal of bias and a return to STANDBY are different events. A low input can be brief. A pin labelled INT3 or INT4 identifies a capability, not proof of the original interrupt policy. The replacement latches protection events and leaves display work to the foreground. See [conditions and exceptions](../docs/PROTECTION.md), [voltage and current](../docs/RAILS.md) and [alarm history](../docs/ALARM-LOG.md).

## Digital potentiometer and ALC

U12 on page 19 is a single dual-channel MCP42010. The observed commands share chip select. The low byte carries the setting. The 0x11xx command selects P0, wired to ALC_LEVEL. The 0x12xx command selects P1, whose terminals are marked unconnected on this drawing. A second command does not demonstrate a second IC or a bias calibration channel. U22A/B switches the analogue ALC path.

In the [37-build ALC comparison](../c-lab/ALC-37.md) the P0 update occurred before the sampled routing window on 14 builds, inside it on eight and after it on 15. Do not infer exciter silence from the pot code. [Bias and input switching](../c-lab/BIAS-37.md) were measured separately.

## I²C expanders

Addresses below are seven-bit bus addresses. Port assignments are inferred from the drawings and changes in the recorded transactions. Retain the observed direction registers and distinguish the two processor buses.

| Bus | Port | Interpretation |
|---|---|---|
| CPU1 0x20 | A0–7, B0–1 | C0–C9 |
| CPU1 0x20 | B2–7 | ANT1–ANT6 on the reference board |
| CPU1 0x21 | A0–6 | L0–L6 |
| CPU1 0x21 | A7 | K_OUT, separate from the inductor code |
| CPU1 0x21 | B0–1 | C_IN and C_OUT |
| CPU1 0x21 | B2–4 | Filter selection via a 74HCT238 and optocouplers on the reference drawing |
| CPU1 0x22 | A0–7, B0–1 and B7 | [Band selection and 60 m flag](BOARDS.md) on 31 smaller builds. B2–6 stayed low |
| CPU2 0x21 | AUX and PORT | [Both band codes, PTT, enable signals and three route bits](ROUTING.md) |

The historical [expander comparison](../evidence/expander-check.csv) covered 25 builds. B-port directions differ, even between 2K revisions. The later [K_OUT study](../c-lab/SWITCH-37.md) covers all 37. The [EEPROM population study](../c-lab/PHYSICAL-37.md) treats nonvolatile storage separately.

## Fans, temperature and power

On the 2K reference, CPU2 RD0/OC1 controls shared fan PWM. Smaller models also drive [RD1/OC2](BOARDS.md). RD8–11 receive four tachometer inputs via U18. The drawing routes FAN5_SPIN to CPU1 RD9. None of the 37 builds enabled CPU1 IC2 in the [tested states](ANALOG.md#cooling-and-capture). The control and power boards also have supply fan switching. CPU2 AN0/1/2/8 monitor temperature and PA supply signals on the reference board. Some 2K firmware reads additional channels. The [supply model and assumptions](../docs/MOTHERBOARD.md) describe polarity and calibration gaps. Simulated readings are unsuitable as physical operating limits.
