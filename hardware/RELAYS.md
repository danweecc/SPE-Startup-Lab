# Relay inventory and RF routing

[RF isolation, detector loss and relay groups](ISOLATION.md)

[Compare the 2K decoder with the smaller models’ direct band outputs](BOARDS.md)

[Hardware index and schematic source](README.md) · [I/O expanders](CONTROL.md) · [Switching tests](../c-lab/SWITCH-37.md)

Designators restart on each board. Use the PDF page and board identifier together. A and B commonly identify the coil and a contact of one device. Additional poles can carry other suffixes. This inventory covers the relay groups identifiable on the 2011 2K-FA drawings. Physical assignments on smaller amplifiers need their own board evidence.

## RF input, PA and bypass

| Page | Board and device | Function |
|---|---|---|
| 31 | RF input K1, K2 | Input selection and SO2R routing between the two transceiver ports and auxiliary paths |
| 31 | RF input K3 | Routes the signal after the input detector toward S4 bypass or the PA input. CPU1 RD6 drives KIN through U13. RD7 controls /IN1_2 |
| 27–29 | Filter K15 | K_OUT via ISO8, Q1 and K15A. K15B selects direct RF-4 or filtered RF-2 for the SWR meter |
| 35 | ATU shunt K1, K2 | Paired contacts insert the ATU path or switch to an ambiguous second position. See the [contact trace](RF-ROUTING.md). The coils share a diode-fed control network |

The drawing labels suggest an external S4 to J5 bypass connection. This can leave the meter in circuit during bypass. A valid displayed SWR also depends on detector sensitivity and firmware. K_OUT is independent of the input relay, the ATU shunt and bias.

## Filter board

Pages 28–30 show optocouplers ISO1–7 commanding relay pairs. Page 30 gives the nominal ranges below. These are filter labels, not ATU sub-band memory limits or measured cutoffs.

| Relays | MHz |
|---|---:|
| K1, K2 | 50–54 |
| K3, K4 | 19–30 |
| K5, K6 | 12–19 |
| K7, K8 | 8–12 |
| K9, K10 | 4.8–8 |
| K11, K12 | 2.7–4.8 |
| K13, K14 | 1.6–2.7 |

## ATU and antenna board

Follow the contacts on page 10 and coil wiring on page 11. The inductor numbering wraps at both ends. See the [contact trace](RF-ROUTING.md).

| Relays | Lines | Function |
|---|---|---|
| K1–K7 | L6, L1, L2, L3, L4, L5, L0 | Seven inductor switching positions |
| K8–K17 | C0–C9 | Ten capacitor switching positions |
| K18–K23 | ANT1–ANT6 | Six antenna routes on this board |
| K24 | C_IN | Input-side capacitor connection |
| K25 | C_OUT | Output-side capacitor connection |

Treat L, C, placement and antenna as separate controls. An antenna number in a menu does not identify a physical relay across models. Remote antenna switching changes the available routes on smaller models and can hide RX settings.

## Power and fans

Page 4 K1 and K2 switch the supply programming resistor network under SEL_VPA1/2. K3 switches the fan-control path. K4 switches the AC feed. Page 5 has a separate K1 on the supply fan board. These board designators must not be confused with the RF relays.

## Sequence and timing

In the [37-build release study](../c-lab/SWITCH-37.md), K_OUT rose 1–2 simulated ms after key-down and fell 2–30 ms after release. CPU1 RF1 went high at or before that falling edge. Route changes could occur considerably later. The study separates controller delays from the [assumed contact travel](../docs/RELAY-TIMING.md). Inspect [bias and KIN](../c-lab/BIAS-37.md) and [exciter suppression](../c-lab/ALC-37.md) independently.

A command, coil energization, contact travel and stable RF path are four distinct events. Model and revision differences, relay substitutions, contact bounce and RF decay prevent these numbers from serving as hardware switching delays.
