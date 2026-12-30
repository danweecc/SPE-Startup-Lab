# Repeated overdrive, bias recovery and CPU2 capture

[Follow-up with detector feedback and persistent AUTO counters](BIAS-LOOP.md)

**A clean gap between overloads matters as much as pulse length.** In the stock 08_06_26_A_V3.pk2 simulation a single 40 ms drive fault cleared without a trip. Repeated 40 ms pulses separated by 10 ms raised RF1 at 111 ms. With 11 ms gaps the same firmware continued to permit bias throughout the observation.

[Per-profile burst results](response-study/bursts.csv) · [Recovery boundaries](response-study/boundary.csv) · [Single-pulse baseline](DRIVE-RESPONSE.md) · [Runner](../simulator/drive_bursts.py)

These are offline observations for 38 labels (35 distinct CPU1 images). The input to the stock processor is a digital fault. The bench holds the other ADC readings fixed. It does not feed actual amplifier output back into the detector. **None of these durations establishes a safe exposure time.** Do not reproduce these stimuli on an amplifier.

## How long must the input remain clear?

After a 40 ms pulse, the bench reads the peak recovery countdown from the halfword immediately before the qualification countdown. From the same keyed checkpoint it tries 40 ms pulses separated by that many milliseconds, then tests one millisecond on either side. Each train runs up to 1.8 s or until RF1 goes high. Times have a 0.5 ms simulation resolution. All 114 boundary trials agreed with the following grouping.

| Profiles | Qualification | Clear timer | Gaps that tripped | Gap with no trip | Packages |
|---:|---:|---:|---:|---:|---|
| 5 | 80 ms | 2 ms | 1, 2 ms | 3 ms | April 2020 E 1.5K and September/December 2020 pk2 and pk3 |
| 22 | 100 ms | 10 ms | 9, 10 ms | 11 ms | Compact models from March 2021 onward, including both Taurus models |
| 2 | 80 ms | 40 ms | 39, 40 ms | 41 ms | July 2019 A and April 2020 A 1.5K |
| 1 | 500 ms | 250 ms | 249, 250 ms | 251 ms | February 2019 B 1.5K |
| 8 | 1,000 ms | 500 ms | 499, 500 ms | 501 ms | All six 2K and October 2015 / July 2018 1.3K |

The April 2020 1.5K A and E revisions both start with 80 ticks, yet their clear timers differ by a factor of 20. The distinction would be missed in a sustained-input test. At the equality boundary a sampled reassertion can keep the fault sequence alive. This is one starting phase and one menu setup. There may be other outcomes between the tested points or with a different configuration.

A second sweep ran nine schedules per profile for 1.5 seconds followed by 300 ms clear. The counts below refer to the first observed RF1-high command. The RAM fault flag and RF1 agreed on whether a trip occurred in all 342 trials.

| Pulse | Gap | Profiles tripping |
|---|---|---:|
| Continuous | None | 38 |
| 40 ms | 1 ms | 38 |
| 40 ms | 5, 9 or 10 ms | 33 each |
| 40 ms | 11 or 20 ms | 11 each |
| 5 ms | 5 ms | 33 |
| 5 ms | 20 ms | 11 |

The firmware can carry elapsed qualification time through an interruption. For example, on June 2026 V3 pk2 the 5 ms on / 5 ms off trial set the fault at 102 ms despite only about half that much asserted time. No fault in this report means the monitored RAM bit stayed clear at the sampled times. The experiment did not inspect every alarm-log write.

## Can gain return repeatedly without a software trip?

**The model permits it. Physical recurrence is unconfirmed.** The 2011 2K-FA [comparator and bias topology](BIAS-READINESS.md) is a hypothesis when applied to other boards. The model asserts comparator inhibit immediately during each pulse. It separately counts transitions back to positive bias permission for three assumed release holds. Those assumptions have no effect on the stock pin traces.

For 08_06_26_A_V3.pk2, 5 ms on / 20 ms off produced 60 modeled returns in 1.5 s with either zero or 5 ms hold. With a full 20 ms hold there were none during the train. None of those counts measures the number of actual RF bursts. The CSV excludes the final 300 ms from the return counts. A zero gap represents one continuous pulse.

### Analog sensitivity on the 2K drawing

[Calculations](response-study/analog.csv) · [Calculator](../simulator/drive_analog.py) · [Detailed component assumptions](BIAS-RECOVERY.md)

R22/C9 gives a 10 µs RC. For an ideal rising step, reaching 10%, 50% and 90% takes approximately 1.05, 6.93 and 23.03 µs. The actual switching fraction is unknown. A separate unloaded 47 nF wiper model uses an instantaneous negative clamp at −9.35 V and an instantaneous positive regulator at +5 V. For three illustrative trim fractions (0.25, 0.50, 0.75), crossing an arbitrary +2 V marker takes 2.69–6.14 µs falling and 350–587 µs rising.

These are independent step responses. Do not add them to predict RF suppression. The schematic lacks R23/C10 values, saturated amplifier recovery and loaded gate response. The marker is not an RF threshold. Neither actual RF suppression time nor automatic RF return can be inferred from the RC values alone.

## IC5 and the zero Timer2 period

[Conflicting timestamp tests](response-study/ic5.csv) · [Runner](../simulator/ic5_source.py) · [Earlier fan experiments](ANALOG.md)

All 32 smaller profiles used a live TMR2 read to populate a three-entry RAM buffer and drained IC5BUF separately. The test deliberately supplied conflicting timer and FIFO timestamps. Each enabled application serviced 420 interrupts and consumed 420 FIFO words per scenario. All 32 stored the following first triplets.

| Live TMR2 | Capture FIFO | Stored in CPU2 RAM | SPI type 04 on 2015/2018 1.3K |
|---|---|---|---:|
| 25% | 75% | 100, 350, 1100 | 2500 |
| 75% | 25% | 100, 850, 1100 | 7500 |
| All zero | 25% | 0, 0, 0 | 0 |

The samples deliberately exceed some programmed periods to identify the data path. This is a diagnostic injection. Thirty smaller profiles emitted no type 04 in this interval. The six 2K profiles left IC5 disabled and sent zero with AN5 held at zero. Do not equate the 2K field with the older 1.3K duty measurement.

* On 09_11_21_B_V3.pk2 CPU2 +0x1C78 samples TMR2. +0x1C9C checks RD12 before accepting the first edge, +0x1CC8 stores the sample and +0x1CE0 drains IC5BUF. The ISR entry time can therefore affect the computed duty.
* Nineteen smaller profiles explicitly write PR2=0 and 13 write 449. The latter also have PR3=449. All 32 select Timer3 for OC2 (0x800E). A zero PR2 does not imply that the OC2 PWM has stopped.
* The normal fixture uses period PR2+1, consistent with the general match/reset description in [Microchip's timer reference](https://ww1.microchip.com/downloads/en/DeviceDoc/61105E.pdf). Zero gives a constant timestamp in this model. The test establishes what the firmware does with such samples. It cannot resolve device-specific zero-period behavior on silicon or identify the source wired to RD12. The four other tachometer inputs have separate evidence.

## Optional peripheral timing in normal Rig execution

[Paired results](response-study/runtime.csv) · [Runtime](../simulator/timed_io.py) · [Test harness](../simulator/runtime_study.py)

Call this once on an idle Rig before starting its scheduler. Defaults remain unchanged for existing users.

~~~python
timing = rig.enable_timing(config=(1 << 16, 1 << 16), baud=9600, write_ms=5)
with rig.cores(False):
    rig.advance(3000)
    rig.command(128)
    rig.advance(rig.time + 700)
print(timing.ports[0].nacks, timing.resets)
~~~

The example supplies two synthetic DEVCFG1 samples. It selects WDTPS=1 (nominal 2 ms) with firmware enable initially clear. **Actual installed configuration words are absent from the packages.** The example does not represent SPE watchdog settings. See [Microchip's watchdog reference](https://ww1.microchip.com/downloads/en/DeviceDoc/61114D.pdf) and [stock watchdog audit](WATCHDOG-RECOVERY.md).

* Each chip has one selected timed UART (default UART2), 10 bits per frame, eight slots in each direction and overrun handling. Rig.send uses that queue for the selected port. Timing advances at slice boundaries. Other UARTs use the original transport.
* I²C2 starts a configurable busy interval on STOP after data writes. The EEPROM still receives bytes during the transfer. No atomic page commit, analog bus or bit-level contention is implied. A busy address returns NACK. NACK counts are simulator polls and cannot predict real retry rates.
* The optional runtime uses sequential scheduling to allow independent processor resets. WDTCON enable and clear, DEVCFG1 postscale, forced enable and RCON.WDTO are modeled. Checkpoints and the separate flash fixture are excluded in this mode.
* NVM operations are restricted to a read-only mapped, disposable 4 KiB scratch page at the end of each virtual 512 KiB program space. Register requests can program an aligned word or erase that page. Host model defaults are 1 and 5 ms. A reset cancels pending work. No installed application, boot flash, package file or physical device is modified. Row writes, real brownout damage, instruction stalls and bootloader recovery remain outside this model.

All 38 timed profiles reached Standby and matched the baseline LCD reply digest, EEPROM digest and write count. No UART bytes were lost or rejected. The controller tests executed isolated MIPS stores forwarded to each virtual processor's register handler after the stock workload. Each completed a word write, serviced the watchdog, expired during erase, retained the word across reset and erased it successfully on retry. These are synthetic controller tests across 76 instances. Stock code did not initiate the flash operations.

## Reproduction

Use the native setup in [the baseline experiment](DRIVE-RESPONSE.md#repeat-locally). The final command checks the recorded evidence and isolated models without stock packages.

~~~powershell
$env:PYTHONPATH = "simulator"
python simulator/drive_bursts.py bursts.csv --library PATH_TO_LIBRARY
python simulator/drive_bursts.py boundary.csv --boundary --library PATH_TO_LIBRARY
python simulator/drive_analog.py analog.csv
python simulator/ic5_source.py ic5.csv --library PATH_TO_LIBRARY
python simulator/runtime_study.py runtime.csv --library PATH_TO_LIBRARY
python tests/test_drive_bursts.py
~~~
