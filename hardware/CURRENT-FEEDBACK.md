# PA current from ADC to LCD, STATUS and protection

[Cooling experiments](CURRENT-COOLING.md) | [Firmware history](../docs/HISTORY-37.md) | [Browser controls](../docs/WEB-LAB.md)

All tests ran offline. The 37 package labels cover 34 distinct hashes. These values describe emulator inputs and firmware arithmetic. They are unsuitable for setting drive, calibrating hardware or choosing protection limits on an amplifier.

## Stock measurement path

CPU2 samples AN2. CPU1 converts the received code to an internal current in tenths of an ampere (dA). The [meter trace](../evidence/current-trim.csv) identifies the RAM locations and instruction offsets per package.

| Family | Internal dA | EEPROM offset / gain |
|---|---|---|
| 2K-FA | floor((8064 x code + 5000) / 10000) | 0x809B / 0x809C |
| Standard 1.3K and 1.5K | same | 0x80A1 / 0x80A2 |
| Both Taurus models | floor(8695 x max(code - 512, 0) / 10000) | 0x80A1 / 0x80A2 |

1. Multiply internal dA by the gain percentage and divide by 100, discarding the remainder. The STATUS arithmetic uses this value in 36 builds. The 2011 2K formatter remains unverified.
2. Add the signed offset for the LCD and suppress negative values. Twenty-seven builds also blank readings below 0.3 A to zero. The exceptions are all six 2K images, the 2015 and 2018 1.3K images, and 29_07_19_A and 17_04_20_A for the 1.5K.
3. For example, internal 120, gain 69% and offset -1 give 82 for STATUS arithmetic and 81 on the meter, or 8.2 and 8.1 A respectively. The low-efficiency check still sees 120.

We executed 65 combinations per image (13 base values and five trim pairs) in isolated CPU1 code. All 2,405 LCD and 2,340 identified STATUS calculations matched. The STATUS test stops at the arithmetic result before wire formatting.

[Paired boots](../evidence/current-boot.csv) loaded synthetic trims of -7 at 80% and +9 at 120% on all 37 profiles. Fixed AN2 codes of 250 or 800 yielded internal 202 or 250 respectively. Under high current with little forward output, the first RF1 inhibit appeared after 3.17 to 3.19 s in 34 profiles, unchanged within each pair at 10 ms sampling. The 2011 and 2016 2K and 2015 1.3K showed no such transition within 3.7 s. This checks one protection path. Other power-control decisions may consume scaled values.

## Taurus current sensor and antenna mismatch

Code 512 is the digital origin. Code 513 still gives zero and 514 gives 0.1 A. Code 1023 yields 44.4 A before calibration. A gain of 108% would yield 47.9 A before offset. With an assumed 3.3 V, 10-bit converter the implied input is centered near 1.65 V with about 37 mV/A. Neither the sensor part nor the actual hardware current limit follows from that fit.

[24 isolated boundary tests](../evidence/taurus-current.csv) found two current-qualified antenna SWR flags in 29_04_25_A_T.pk4 and both June 2026 Taurus images. The same pair was absent from May 2024 and March 2025. Addresses below refer to the June 2026 1.5K Taurus.

| Entry | Starting with cleared state | Result after three qualifying evaluations |
|---|---|---|
| +0x82B0 | Raw current >= 91 dA (code 617), SWR 1.00 to 5.49, rise >= 0.61 from the stored 1.00 reference | 0x398 asserted |
| +0x83CC | Raw current >= 51 dA (code 571) and SWR >= 5.00 | 0x397 asserted |

The rise calculation can retain a previous difference. Reference adjustments and counter decay make history relevant. The flags feed separate timed logic at +0x3590 and +0x3970. Three samples alone do not establish when a complete amplifier would enter standby.

## Experimental AUTO feedback

CPU1 now lowers the simulated ALC potentiometer P0 during qualified normal TX when the current code reaches 500 on conventional profiles or 932 on Taurus. Each 10 ms interval permits at most four steps down. Hard trips take priority. A volatile reduction follows the current input, band and power level. It can persist across PTT release and clears on a scope change, tuning path or processor reset. No calibration or user power target is saved by this loop.

CPU1 also requests up to two fewer CAT units per step, capped at 50 units of reduction with a floor of five. Targets already below five stay unchanged. CPU2 defers writes while keyed, allows the transfer relays to park through a brief HOLD (100 ms), and reads back the last override before changing it. An intervening user edit cancels ownership.

[Virtual CAT results](../evidence/feedback-cat.csv) cover the PC command fixture on both inputs. All 74 cases restored the original 73. In 72 the next target fell, while the 2018 1.3K started at two on both sides. Five extra operator edits were preserved (verify 5, requested target shown). This fixture enables managed CAT separately. The default web session tests the ALC path.

### Controlled comparison

[Prior AUTO](../evidence/carrier-baseline.csv) and [v0.22.0](../evidence/carrier-feedback.csv) ran 7.140 MHz into a virtual 50 ohms with variable efficiency, two thermal masses, immediate ALC and the source ramp off. All 37 profiles remained in TX without a fault for the one-second connected test.

| Virtual model | Profiles | Requested W | Previous drive at 1 s | New drive at 1 s |
|---|---:|---:|---:|---:|
| 1.3K | 13 | 15 | 15 | 15 |
| 1.5K | 13 | 46 | 46 | 34.65 to 35.92 |
| 2K | 6 | 40 | 40 | 27.88 to 29.02 |
| 1.5K Taurus | 4 | 41 | 41 | 27.13 to 27.50 |
| 1K Taurus | 1 | 60 | 43.09 | 27.88 |

After release and 1.6 s of recovery, an abrupt open-ALC challenge still tripped six 2K and four 1.5K Taurus profiles. This is a short response test. It cannot establish sustained thermal stability or control of an uncooperative exciter.

## Compare with passive logs

[Record existing SPE-dash status](https://github.com/danweecc/SPE-dash#passive-thermal-logging) and run the following from the Startup Lab root.

~~~sh
python experiments/pa_efficiency.py my-log.csv > summary.csv
~~~

The report groups by model, firmware, band, input, antenna, level and 100 W bucket. It uses the final sample of each rolling three-sample window with 0.5 to 2 s spacing, stable RF and DC power within 5%, SWR 1 to 1.5, active OPERATE TX and no alarm or warning. The median ratio is forward watts divided by reported PA volts times amps. Missing and implausible readings are excluded. Meter calibration and different averaging windows can bias this apparent efficiency. Only synthetic logs have been validated so far.

## Repeat offline

Use the development environment and native helper described in the browser guide. Build the current AUTO pair before the feedback run. These commands regenerate evidence files.

~~~sh
python experiments/current_trim.py
python experiments/current_boot.py
python experiments/taurus_current.py
python experiments/thermal_history.py
python tests/web_drive_loop.py baseline
python tests/web_drive_loop.py feedback
cd c-lab
python feedback_matrix.py ../evidence/feedback-cat.csv
~~~
