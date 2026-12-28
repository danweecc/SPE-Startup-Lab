# What arms remote shutdown?

[Hardware index](README.md) · [Power sources](SUPPLY.md) · [Qualification traces](remote-arm.csv) · [Reassertion traces](remote-reassert.csv) · [Wiring inventory](wiring.csv)

**CPU1 has to process a sustained remote assertion before it will recognise a release.** In 14 builds the CAT NONE startup path delays that processing. CPU2 continues to report the remote level. Release during this delay can disappear before CPU1 starts qualifying the assertion.

All timings below are simulated. The test uses the 2K reference wake circuit, synthetic settings and the 37 original application pairs. The non-Taurus 1K is outside the collection. These measurements do not specify a hardware pulse width or a safe physical shutdown procedure.

## Controlled comparison

The [earlier wake test](SUPPLY.md) included a simulated 25 ms logic ramp. Here the applications start at t = 0 with REMOTE ON already asserted. We release at 6,525 or 14,525 ms to align with those earlier tests. The CAT fixture changes the synthetic configuration at 0x8029 using [configured()](../simulator/rx28.py). No radio traffic is needed. The display column is captured just before release. The final observation extends 5.6 s beyond release or ends when logic power drops.

| Setup | Armed before release | Shut down |
|---|---:|---:|
| Usual fixture, early | 23/37 | 23/37 |
| Alternate CAT fixture, same early release | 37/37 | 37/37 |
| Usual fixture, late | 37/37 | 37/37 |

Every exception showed the CAT NONE notice at release. The same 14 contain the matched 6,000-count startup delay. The September 2022 1.3K build has that delay but still uses the older 1,000-count qualification. The two changes are distinct.

| Group in this collection | Builds | First observed armed time with usual fixture |
|---|---:|---:|
| Earlier 1.3K, earlier 1.5K and all six 2K | 23 | 2,627–2,717 ms |
| September 2022 1.3K | 1 | 8,791 ms |
| 1.3K from September 2023, standard 1.5K from January 2024 and both Taurus families | 13 | 9,463 ms |

With the alternate CAT fixture the 13 armed at 3,388 ms. These values depend on message alignment and scheduling. Active input, startup screens, alarms and prior settings can affect what happens on a real unit. A successful communication response or a lit display does not certify that remote shutdown is armed.

### Example instruction path, June 2026 V3 1.3K

* CPU2 inverts RG15 into type 0x07 bit 4. CPU1 +20C0 stores the report at RAM 0x3B9. The sampled assertion first appeared at 1,003.5 ms even on the delayed path.
* CPU1 +18788…+187AC selects the active input record at 0x1630 with stride 0x16 and compares the first byte with 7. A match calls +6B24 and then the delay at +1F18 with 0x1770 (6,000) at +187BC.
* The ordinary service path at +19D84 calls +841C. The state byte is 0x448 and the timestamp is at 0x44C. In the early CAT NONE test the report cleared at 6,640.5 ms while state was still zero. In the late trial qualification began at 7,777 ms. The earlier release was never queued for later use.
* On qualified release, +84F0 calls +1818 with event 0x10A and resets the state. The dispatcher at +189A8 can defer OFF by posting other events and requeueing 0x10A. It checks the remote flag again at +189FC before calling +163E8. Shutdown can write EEPROM before CPU1 releases ON_ALIM. Report, qualification, OFF event and loss of power are separate observations.

## Four states

| State | Remote asserted at service | Remote released at service |
|---|---|---|
| 0, idle | Save time and enter 1 | Remain idle |
| 1, qualifying assertion | Enter 2 once elapsed time exceeds the threshold | Cancel and return to 0 |
| 2, armed | Stay armed | Save time and enter 3 |
| 3, qualifying release | Return to 1 using the existing timestamp | After the threshold post OFF and return to 0 |

Both directions use 1,000 counts in 24 builds and 1,600 in 13. The elapsed check in the June example handles wraparound and still waits on equality. The input is sampled through the interprocessor link and service loop. Pulse width at a connector is not identical to time in a state.

### What happens if the connection comes back?

The [second run](remote-reassert.csv) uses the alternate CAT fixture. REMOTE ON is interrupted at 2,000–2,500 ms and again at 4,700–5,250 ms before final release at 7,500 ms. All 37 produced the same sequence of state changes.

```text
0 → 1 → 0      first interruption cancels assertion
    1 → 2 → 3  second interruption starts release qualification
    1 → 2      reassertion cancels release and reuses its timestamp
    3 → 0      final release posts OFF
```

On June V3 the second interruption entered 3 at 4,732 ms, returned to 1 at 5,404 ms and armed again at 6,364 ms. That is 960 ms after reassertion was processed, but 1,632 ms from entry to 3. +84CC…+84DC returns to 1 without storing a new time. All 37 shut down after the final sustained release. No physical cable was disconnected.

## ADC scheduling on both processors

[1,700 channel measurements](adc-survey.csv) · [Direct call sites and arithmetic](acquisition-sites.csv)

Each phase lasted 1,024 simulated ms. The probes observe conversion requests in the MMIO interface. The simulator returns a conversion result immediately, so the figures describe firmware scheduling and do not measure analog settling or simultaneous sampling.

| Processor | Channels | Requests per channel per phase | Processing evidence |
|---|---|---:|---|
| CPU1 | AN0, AN1 | 1,718–1,808 | Main scan plus a second pair of calls for the RF detectors |
| CPU1 | AN2, AN3, AN4, AN5, AN8 | 1,024 | Main scan, 96-count block on 36 builds, 128 on May 2011 2K |
| CPU2 | AN0, AN1, AN2, AN8 | 1,024 | 128-sample accumulator, right shift by seven |
| CPU2, six 2K builds only | AN3, AN4, AN5 | 1,024 | Additional +12, −12 and +5 rail channels on the reference board |

June V3 CPU1 triggers conversion at +4808 and polls completion at +4810. The scan calls +47C8 seven times starting at +39D8, divides at +3AA0 and reloads 96 at +3AD4. The separate +CD34/+CD48 path adds samples on AN0/AN1. The 96-count interval cannot describe all power or peak detection. CPU2 starts its four calls at +2878, decrements the block counter and shifts sums at +28F0. The earlier [voltage conversion and calibration tests](SUPPLY.md) cover the subsequent CPU1 calculation.

There were eight type 0x02 reports per window. The first complete changed 480/22 pair in TX appeared at 180.5 or 181 ms in this run. A partially filled averaging window explains why packet spacing alone is insufficient to predict a settled reading.

## Power supply interface and unresolved outputs

The [2011 2K drawing](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf#page=4), sheet 4, identifies power control board AZ000011. The reference is historical. Current [Mean Well RSP-3000 specification](https://www.meanwell.com/Upload/PDF/RSP-3000/RSP-3000-SPEC.PDF) and [RSP-2000 specification](https://www.meanwell.com/Upload/PDF/RSP-2000/RSP-2000-SPEC.PDF) identify plausible functions. Check the distinction between a function and a particular revision's connector numbering.

| Function | 2K reference | Smaller-board evidence |
|---|---|---|
| Logic wake | WAKE_UP_ALIM, K4 and auxiliary logic supply | Same firmware-level remote sense behaviour. External wiring unconfirmed |
| Main supply | CPU2 RF0, ON_3KW via U1 and K3 | Opposite request polarity. RSP-2000 CN501 pin 7 supports remote control. Intermediate stages unverified |
| Voltage programming | RG0/SEL_VPA1 and RG1/SEL_VPA2 through U1 to K1 and K2 | CPU1 P1 follows requested power. RSP-2000 supports PV on CN501 pin 3. The electrical link is inferred |
| Alarm | CPU2 RA14, AL_3KW. RSP-3000 offers contact and logic power-good signals | RSP-2000 has DC-OK and T-ALARM on CN501 pins 5 and 6. Their destination on SPE boards is unknown |
| Cooling | Separate fan-control circuit and FAN_FILTRI_ACC | OC2 on RD1 responds to temperature. A specific fan or supply connection remains unverified |

### The fourth selector combination

The [Panasonic TQ contact drawing](https://mediap.industry.panasonic.eu/assets/download-files/import/mech_eng_tq.pdf#page=13) identifies the de-energized contacts. On sheet 4 K1 released connects PS directly to PV irrespective of K2. Energizing K1 inserts the resistor network selected by K2. The calculated ratios assume high input impedance and ignore loading and component tolerances.

| RG1:RG0 | K1 | K2 | PS to PV | Ideal PV/PS |
|---|---|---|---|---:|
| 00 | Released | Released | Direct | 1.000 |
| 01 | Energized | Released | 1.33 kΩ parallel 8.66 kΩ | 0.741 |
| 10 | Released | Energized | Direct | 1.000 |
| 11 | Energized | Energized | 4.64 kΩ parallel 2.87 kΩ | 0.650 |

R5 is 3.3 kΩ to the reference return. These are programming ratios, not measured output voltages. The optional simulator setting `reference_2011=True` interprets 10 like 00 on this circuit only. The default continues to hold the previous target for unknown boards. Firmware command 11 in the power-index field produces selector 10. That does not establish a fourth usable power level.

### Remaining I/O

The ADC experiment includes idle, keyed, warm receive and warm receive with CPU2 RA14 high. The run repeated without the alarm input produced a byte-identical CSV. This comparison covers the selected endpoints and sample counts only. It cannot rule out a separate fault handler or analog circuit. The warm AN5 step raised RG13 in 30 builds and produced nonzero OC2 values in 31. RA7 activity remains correlated with switching. CPU1 expander 0x22 B2–B6 stayed clear at all measured endpoints. None of these observations proves a spare pin or a physical load. See the [thermal overrides](INTERLOCKS.md) and [fan evidence](BOARDS.md).

## Virtual wiring inventory

[Per-build CSV](wiring.csv) · [Read-only model](../simulator/wiring.py) · [Model comparison](PINS.md)

Each build has 200 processor pins and 64 expander positions. Use `inventory()[build]["CPU2", "RG15"]` or `inventory()[build]["CPU1 0x22", "B2"]`. The 2011 net column is always reference information. The evidence column separates 2K drawing references, observed firmware activity without a confirmed destination, inferred filter assignments, package pins and unknowns. Family activity is aggregated. Individual observations come from the I/O comparison, ADC survey, switching and thermal captures. A blank per-build observation is not proof of absence. Records never authorize output or change virtual pin directions.

## Reproduce offline

Use the native simulator prerequisites and a local firmware directory. Use scratch outputs for the probes. The wiring and site generators rebuild the checked-in tables from the corresponding reference captures.

```sh
python experiments/remote_arm.py "$FW" arm.csv
python experiments/remote_arm.py "$FW" bounce.csv --bounce
python experiments/adc_survey.py "$FW" survey.csv
python experiments/adc_survey.py "$FW" control.csv --control
python experiments/acquisition_sites.py "$FW"
python simulator/wiring.py
python -m unittest test_remote_arm test_supply_logic test_interlocks
```

## Power-on during the Morse farewell

[Follow-up on external holds, interrupted saves and separate CPU resets](SHUTDOWN.md)

[185 virtual wake trials](p0-study/farewell.csv) · [Reproduction script](../experiments/farewell37.py)

A wake level can supply the logic while CPU1 is waiting for power to disappear. It does not cause a reset by itself. In 37 simulated application pairs, pressing OFF from standby, then asserting USB wake or REMOTE ON during the closing tones never returned the application to normal operation. Neither source changed the final virtual EEPROM contents relative to uninterrupted shutdown. This comparison does not establish the outcome of cutting power during storage.

The harness measures CPU1 OC4 tone edges and starts each request 10 ms into the first or last qualifying tone. On 36 builds it saw the ten marks of 7 and 3. The 2011 2K trace was different and lacked a baseline STATUS response. Its raw duration classification should not be interpreted as a decoded Morse character. The original non-Taurus 1K is outside this collection.

* A one-second KTerm wake during the first mark ended before ON_ALIM fell. The normal shutdown completed.
* During the last mark of 73 the same pulse held logic up for another 599–607 simulated ms after ON_ALIM fell. The 2011 case overlapped by only 11 ms. Power dropped at the end of the pulse. No fresh application instance started.
* Holding the USB wake combination or CAT REMOTE ON kept all 37 powered in a self-branch until the stimulus was released two seconds beyond the baseline shutdown time. No STATUS bytes were seen in the 350 ms probe window starting 150 ms after the baseline drop. Rows with live150 = 0 skip that probe.
* USB DTR asserted alone was inactive in this [modeled wiring](../docs/MOTHERBOARD.md). The USB wake combination is DTR deasserted and RTS asserted at the host API. An adapter driving CAT REMOTE ON from DTR is a different path.

For 08_06_26_A_V3.pk2 the ten tones ran from +1,069 through +2,528 ms relative to OFF, with normal power release near +2,789 ms. CPU1 calls the hold-clear routine at +16518 and branches to itself at +16528. In a separate replay, STATUS at +1,140 ms still returned a standby report during the tones. With a held wake the LCD memory retained SHUTDOWN / STORING DATA even after CPU1 entered the loop. Remote-triggered shutdown also reached that loop. After all wake sources cleared and virtual power actually fell, a new KTerm sequence restarted both processors and STATUS responded again.

For automation, queue a new ON request locally until shutdown completes. Treat an isolated standby reply or an open USB port as insufficient evidence of a new session. Do not force a mains interruption. The simulator assumes a wake circuit, startup grace and immediate loss of logic when the last hold disappears. It does not determine the physical minimum off interval, backlight state or watchdog response.

Run from c-lab with the usual native simulator setup and both simulator and experiments on PYTHONPATH.

~~~powershell
python ../experiments/farewell37.py $firmware "$out/farewell.csv"
~~~
