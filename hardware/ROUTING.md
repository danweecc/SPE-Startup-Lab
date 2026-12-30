# Filter timing, RF controls and auxiliary outputs

[RF0, supply control, protection and thermal decisions](INTERLOCKS.md) · [Original versus replacement I/O](io-gaps.csv)

[Hardware index](README.md) · [Motherboard profiles](BOARDS.md) · [Pin matrix](PINS.md) · [Download the offline timeline](https://raw.githubusercontent.com/danweecc/SPE-Startup-Lab/main/hardware/route-view.html) · [All transition measurements](route-times.csv)

**The newer smaller amplifiers deliberately request two band groups together for about 21 ms.** All 13 overlap builds set CPU2 RF0 high across that interval. CPU1 RF1 and RA7 vary with revision. The ALC selection stays fixed. None of these observations establishes that the exciter is silent or the PA is physically inhibited.

![Two filter commands and the measured control lines in June 2026 V3](route-view.png)

Save [route-view.html](route-view.html) and open it locally. Select a build and either frequency step. Zoom in to distinguish a brief all-zero command from the longer overlap. The shaded area marks a command interval. The traces do not model contact resistance or measure contact movement.

## What the experiment measures

All 37 original application pairs ran offline, each with a fresh synthetic EEPROM. The original non-Taurus 1K is outside the collection. CPU1 saw counter input with PTT held and no CAT tuning. The sequence was 14.060 → 7.140 → 7.160 → 14.060 MHz. The first change is labelled 7140 and the return is labelled back. Each stimulus lasted 800 simulated ms. A parallel set of front-panel trials used BAND+, both inputs, both PTT inputs, power changes and a drive trip.

[Transition summary](route-times.csv) contains both directions with three conditions per build. Connected and open use 0.5 ms scheduling. Fine uses 0.05 ms from the 7.140 MHz step through the return transition. The [edge log](route-edges.csv) records fine samples when selected signals change. Times are relative to each frequency change. I²C byte order is retained within each time slice. Events in one slice cannot be ordered against another peripheral more precisely. Repeated writes that preserve the band word do not count as transitions. Changing the slice also changes simulated scheduling slightly.

**RF limits.** The [radio fixture](../simulator/radio_alc.py) requests 65 W with the ALC cable connected or open. The signal generator continues providing frequency, drive presence and fixed forward detector samples. The radio model updates AN4. The watts column is simulated exciter drive at an edge, not PA output or RF at a relay. No amplifier was connected. External analog inhibit, actual supply decay, contact motion and detector calibration remain unmeasured. Do not use these timings as a hardware switching specification.

## 1. Counter-driven filter switching

| Command path | Builds | 20 → 40 m | 40 → 20 m |
|---|---:|---|---|
| CPU1 0x22 additive | 13 | 0020 → 00A0 → 0080 for 21.10 ms at 00A0 | 20.70–20.80 ms at 00A0 |
| CPU1 0x22 clear first | 8 | 0.05–0.10 ms at 0000 | 0.05 ms at 0000 |
| CPU1 0x22 direct | 10 | One changed command | One changed command |
| 2K CPU1 0x21 B2–4 | 6 | Binary 2 → 4 | Binary 4 → 2 |

At 0.5 ms resolution several clear-first events share a timestamp. Even the fine capture places those gaps close to the sampling limit. A zero word for one slice cannot demonstrate a break in the physical RF path. The binary decoder input does not reveal downstream overlap either.

### What was asserted during 00A0?

All 13 held K_OUT, RD6 and CPU2 RF0 high and selected ALC mask 2. The RF1/RA7 split was identical in both directions.

| RF1 | RA7 | Builds | Packages |
|---:|---:|---:|---|
| 1 | 0 | 6 | 1.3K April and June 2026, 1.5K July 2025 and June 2026, both June 2026 Taurus releases |
| 0 | 0 | 5 | 1.3K September 2023, July and October 2024, 1.5K January 2024, 1.5K Taurus May 2024 |
| 0 | 1 | 2 | 1.5K Taurus March and April 2025 |

On the [2K reference drawing](CONTROL.md), RF1 high requests bias release, RD6 controls input routing and CPU2 RF0 is a supply command. Applying these destinations and polarities to other boards remains an inference. In particular RF0 is a candidate for a common upstream control, with no evidence here that the supply falls to zero.

In the eight clear-first builds RD6 was low, K_OUT high and RF1 low at the first change. In the ten direct builds, six had RF1 and RD6 high, three had RF1 high and RD6 low, and one had both low. Only 09_11_21_B_V3.pk2, 09_11_21_C_V3.pk2 and 18_10_21_B_V3.pk3 had K_OUT low at the first 20 → 40 m filter change. It was high at the first return change in all 37. All six 2K builds held RF1 high at the decoder change. See the edge log for edges outside the narrow switching window.

### June 2026 V3 1.3K example

| Elapsed ms | Observed command |
|---:|---|
| 0 | Counter stimulus changes to 7.140 MHz while keyed |
| 92.00 | RA7 falls and RF1 rises |
| 92.55 | CPU2 RF0 rises |
| 93.00 | CPU2 AUX word updates to E63C |
| 169.90 | P0 changes from 51 to 49 |
| 223.90 | 00A0 selects both groups |
| 245.00 | 0080 leaves 40 m alone |
| 246.35 | P0 is written again with 49 |
| 337.00 | RF1 falls |
| 342.00 | RA7 rises |
| 417.05 | CPU2 RF0 falls |

The March and April 2025 Taurus builds restore both RF1 and RA7 at 172 ms, before the overlap begins. This is why a replacement must track each signal independently. In all 635 recorded interband edge samples the ALC mask was 2. With feedback, the 13 overlapping builds still had 22.9–41.7 model watts at the opening 20 → 40 m edge. Open-cable runs retained 65 W. **P0, ALC selection and K_OUT cannot serve as a universal RF-off acknowledgement.** Keep exciter demand, measured drive, bias request, supply command and confirmed relay state separate in the replacement model.

## 2. RG13 and thermal control

[Temperature steps, PWM and LCD readings](thermal-outputs.csv) · [Code offsets](route-sites.csv)

At CPU1 AN5 = 160 only 18 builds asserted RG13 in standby. Moving into OPERATE with the same stimulus raised the count to 30. CPU2 AN0 and AN8 steps alone did not reproduce this response. The 2015 1.3K and six 2K builds lack the identified set sequence. GPIO activity is consistent with thermal control. The destination of RG13 remains unknown.

| CPU1 comparison | Builds | Result in the OPERATE ramp |
|---|---:|---|
| 43 | 18 | High at displayed 43 °C, low at 42 °C |
| 45 and 43 | 6 | High at 45 °C, low below 43 °C, retaining the previous state at 43–44 °C |
| 50 and 49 | 4 | High at 50 °C, low below 49 °C. March/April 2025 and June 2026 1.5K Taurus plus June 2026 1K Taurus |
| 38 | 1 | May 2024 1.5K Taurus. The ramp skipped from 37 to 39 °C |
| 45 and 44 | 1 | July 2018 1.3K. Already high on entering OPERATE and stayed high after cooling. The comparisons alone do not predict this run |
| No matching set site | 7 | No assertion observed |

These are firmware temperature comparisons with additional conditions. For example June 2026 V3 CPU1 +DFD0 reads the temperature, +DFD4 compares against 45 and +DFF4 against 43. One input can force the high path, another qualifies temperature-based assertion. A branch in September 2020 pk2 at +7B7C gates the path on states 0x12/0x13. Do not treat a constant output during standby as an unused pad. The two PWM channels and the discrete RG13 output respond differently.

## 3. Taurus RA6

All four 1.5K Taurus builds changed RA6 with MID → MAX → MID → LOW as 0 → 1 → 0 → 0. The June 2026 CPU1 +18FAC masks a two-bit mode with 3 and compares against 2. The store at +18FDC sets RA6 for that code and clears it otherwise. Two other masked clears at +B898 and +1709C precede RG12 chip selection and pot activity. The latter path writes P1 at +17108. The mask identifies a relationship with power-control sequencing, without establishing a physical bias connection. The May 2024 implementation differs and has one matched site.

The 1K Taurus contains analogous masked stores, including +18EC4, but its HALF/FULL sequence left RA6 low. Keep that distinction in the model. The raw output and the selected mode should both be captured during future fault tests.

## 4. CPU1 0x22 and the five quiet bits

The [static inventory](route-sites.csv) lists CPU1-relative hexadecimal offsets. It covers 124 initialization calls and 162 runtime calls to the matched expander helper in 31 applications. The matcher identifies direct calls and nearby device arguments. It does not prove the absence of indirect calls, alternate low-level writers, corrupted indices or service-only paths.

The 12 reachable table entries checked contain ten single-bit words, 8080 and zero. No valid entry sets B2–B6. The 13 overlap builds also pass exhaustive pairwise addition of distinct table values without setting those five bits. Keep them unassigned and preserve their state when experimenting.

**Addition matters.** June V3 CPU1 +7E30/+7E34 loads the two words. +7E3C adds them, +7E40 skips the intermediate write when equal, +7EB8 calls a delay with argument 20, and the final writes start at +7ECC. For 60 → 40 m, 8080 + 0080 = 8100. Separate port writes yield 8080 → 8000 → 8100 → 8180 → 0080. B0, normally the 80 m line, appears in the intermediate command. A bitwise OR would miss it. The physical response to this transient is unknown.

## 5. CPU2 expander 0x21

[Dual-input measurements](aux-outputs.csv) · [Updated expander table](expander-pins.csv) · [SPI2 type 0x23](../docs/SPI2.md)

The [2K schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), PDF sheets 21 and 24, shows MCP23017 U2 driving U1/U3 ULN2004 stages and Q1. CPU2 has its own I²C bus. The net names and NC designation below apply to the reference drawing. Logical correlations were checked across the other models independently.

| Raw expander pins | Reference function | Firmware observation |
|---|---|---|
| A0–3 | AUX_A_1 through AUX_D_1 | Complemented input 1 band code |
| A4 | /AUX_EN_1 | High at expander when input 1 selected |
| A5 | /AUX_RLY_1 | High on PTT1 |
| A6 | /PORT_B0 | Complemented route bit 0 |
| A7, B0–2 | AUX_A_2 through AUX_D_2 | Complemented input 2 band code |
| B3 | /AUX_EN_2 | High at expander when input 2 selected |
| B4 | /AUX_RLY_2 | High on PTT2 |
| B5–6 | /PORT_B1, /PORT_B2 | Complemented route bits 1–2 |
| B7 | NC on sheet 24 | No assigned function |

Read raw bits before the inverting drivers. For word W in B:A order, the two logical codes are (~W)&15 and (~W >> 7)&15. The route is ((~W >> 6)&1) OR ((~W >> 12)&6). Startup Lab decodes these fields in **I2C / filters**. The displayed EN and RLY bits are raw expander levels.

| Band in metres | 160 | 80 | 60 | 40 | 30 | 20 | 17 | 15 | 12 | 10 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Decoded code, decimal | 1 | 2 | 0 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |

4 m is exceptional. Input 1 retained code 10 in eleven 1.3K builds and showed 15 in the 2015 and 2018 builds. Input 2 showed 15 in all thirteen 1.3K builds. These are end-of-step observations after BAND+ from 6 m. Do not assume a single inverse mapping. The changed22 column records the CPU1 band writes as elapsed ms/hex word. The original 2011 2K sweep omitted 60 m.

All 37 builds selected the matching relay bit for PTT1 and PTT2. In June V3 CPU2 +21E8 extracts the route from SPI2 bits 3–1. +2210…+223C packs both band nibbles. +2C74…+2C94 places the selected route in bits 6, 13 and 14. +2794 and +27B4 complement the bytes before transmission. Among 481 route observations, 293 had a single distinct type 0x23 route and 188 included two. The settled decoded field matched one observed value in every case. Values 1–6 were seen. This is a routing field, not necessarily the antenna label shown on the LCD. These three discrete PORT lines do not establish a CAT serial interface.

See the [45-build PORT and AUX survey](rear-panel/README.md) for an extended comparison.

## Reproduction

Use a private local firmware directory and a separate working directory for JSONL traces. The report uses only the named trace files below. It writes the CSVs in this directory.

    python experiments/route_probe.py LIBRARY WORK/routes.jsonl connected panel heat open
    python experiments/route_probe.py LIBRARY WORK/aux.jsonl aux fine
    python experiments/route_probe.py LIBRARY WORK/second.jsonl aux2 sensors
    python experiments/route_probe.py LIBRARY WORK/ports.jsonl ports
    python experiments/route_probe.py LIBRARY WORK/hotkey.jsonl hotkey
    python experiments/route_probe.py LIBRARY WORK/ramp.jsonl ramp
    python experiments/route_report.py LIBRARY WORK
    python experiments/route_view.py
    python tests/test_routes.py

The aux trial leaves the default CAT setup. The aux2 trial copies the first input's CAT selection to the second in temporary virtual EEPROM so manual BAND+ works. The ports trial varies antenna assignments with band. The ramp uses 1.35 s per step and reports displayed temperature, not calibrated sensor accuracy. Raw trace files and original applications stay local. The viewer and regression test work without them.
