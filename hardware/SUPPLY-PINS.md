# Supply control from CPU outputs

[Strict mode](STRICT-PEER.md) · [Original selector study](POWER-PATH.md) · [Voltage supervision](RAIL-SUPERVISION.md) · [Analog ALC](ALC-FEEDTHROUGH.md)

**Simulator only.** The strict pair now lets a bad selector command produce a bad measured voltage. It still models the power supply, RF path and timing. No test in this study established safe switching on hardware.

## Try a stuck selector

Start a new profile 7 workspace from c-lab after [installing the lab](../README.md#run-the-experimental-pair-without-an-spe-package).

~~~sh
python unified.py selector-demo.sqlite --new 7 --strict-peer --graphics
~~~

Use the [local panel](http://127.0.0.1:17333/). Leave physical connections disabled. In **PA model and fault tests**, enable CPU2 supply supervision, choose **Use PA model**, then expand **Independent CPU2 sensors and fan monitoring** and apply normal inputs.

![Simulated RF0, selector and digital potentiometer monitor](../docs/images/supply-pins.png)

1. Choose an in-band source such as 7.100 MHz. In the virtual panel select LOW, enter OPERATE and wait for stable voltage.
2. In **Virtual supply wiring**, select **Stuck at highest code** and apply it. Watch the target increase and the feedback follow it. CPU2 should withdraw qualification and latch a high-voltage fault.
3. Select **Follow firmware** and apply. The fault stays latched. Restart the virtual workspace to repeat. **Force supply off** exercises the opposite failure.

The pin display shows the electrical inputs seen by the simulated supply, including overrides. Target is the modeled voltage for those inputs. Feedback is the modeled loaded voltage. The firmware evaluates a quantized AN1 sample. Changing a selector in this panel never writes calibration or settings.

## Startup and peripheral boundaries

The strict peer starts at a synthetic reset vector at 0xBFC00000. A four-instruction in-memory stub branches to the linked application. The CPU begins with input directions on all seven ports. The application clears BSS, preloads RF0 inactive and both transmitter inhibit bits high before setting their directions, and sets the 2K selector to LOW. The loader checks the resulting register values before connecting the simulated peer.

The nominal 72 MHz source remains a simulator assumption. CPU2 selects a 1:2 peripheral clock divider, configures the interrupt controller, both UARTs (initial BRG 233), SPI2, ADC, CP0 Compare and interrupt enables. The first supervision pass sets up timers, captures and PWM. The host still schedules CPU slices, implements interrupt entry and ADC completion, supplies clock timing and creates the virtual board identity. The reset stub does not reproduce the manufacturer's bootloader, oscillator startup, configuration fuses or recovery behavior. Register initialization does not prove UART baud tracking or signal timing.

CPU2 cannot read the private diagnostic page. CPU1 also traps accesses to the old injected counter words 112 and 113 once paired. CPU1 still uses other private inputs including routing, contact feedback and the operating-state model.

## What drives the supply

| Signal | Replacement behavior |
|---|---|
| CPU2 RF0 | High enables the six 2K profiles. Low enables the other 31. Dropping enable selects a zero target. The rail decays with the configured time constant. |
| CPU2 RG1:RG0 | 2K uses 11, 01, 00 for LOW, MID, MAX. The unused 10 combination is modeled as an open circuit for fault testing. Real behavior is unresolved. |
| CPU1 SPI1 | Active-low RG12 frames each 16-bit command. The virtual MCP42010 commits the value at deselection. P0 selects the drive reference. P1 selects voltage on smaller profiles. |
| CPU1 RA6 | Recorded for the four 1.5K Taurus profiles. Its electrical effect remains unknown. No extra voltage is assigned to it. |
| CPU2 RB14/RB15 | The virtual PA reads the inhibit latch. A changed diagnostic request alone cannot change the target voltage or release a transmitter. |

The [supply model](../c-lab/selector_plant.py) uses fixed model-specific P1 knots from the earlier erased-calibration experiments and interpolates between them. The firmware independently reads the virtual EEPROM and uses fallback codes if erased. The physical code-to-voltage curve remains unmeasured. The 1.3K targets use the reported 36.0/44.1/50.3 V receive readings. The other targets are illustrative. RA6 mismatch reporting compares against the nominal high knot and can disagree with a separately calibrated P1.

The [40 m comparison](strict-study/gates.csv) matched all 110 P1 or RG selections and the applicable RA6 levels. The replacement P0 base code matched only **27 of 110** observed stock P0 commands. P0 uses a band and level lookup, accepts stored values through 250 and otherwise takes the profile fallback. The final stock temperature and other compensation paths have not been reproduced. With feedback selected the bench feeds P0 into the [analog loop](../c-lab/alc_micro.py) in ten 50 µs steps per slice. Applying this 2K-derived approximation to smaller units is an assumption. P0 does not prove an exciter mute.

## Why the inhibit latch changed

A forced supply loss during TX on 13_08_20_D.pk1 caused the rail to fall. The original replacement logic withdrew permission, removing the load. The resulting voltage rebound briefly restored permission with PTT held. This was a defect in our experimental firmware.

The updated logic withdraws qualification on the first out-of-window conversion. After a rebound, it requires 20 ms inside the tighter 5% settling window. If a previously released transmitter lost qualification while keyed, both PTT inputs must also clear. A persistent excursion beyond 10% for 10 ms trips supervision. These are experimental thresholds.

[Held-PTT recovery trials](strict-study/sequence.csv) applied a 3 ms zero-code disturbance to AN1 on each of 37 profiles. Both inhibit bits were set at the first 0.5 ms observation. Voltage requalified at 24 ms. All profiles stayed in HOLD until release, then allowed a fresh key. This tests a measurement disturbance separately from the actual modeled rail decay.


### Sustained virtual wiring faults

| Injection | Profiles | Both inhibited | Latched fault |
|---|---:|---:|---:|
| RF0 forced inactive | 37 | 31.5–39.5 ms | 63–65.5 ms |
| Wrong P1 or RG selection | 37 | 20–131.5 ms | 30.5–143 ms |
| RG1:RG0 forced to 10 | 6 | 31.5 ms | 63 ms |
| RA6 inverted | 4 | No change by design | None |

[All 84 trials](strict-study/faults.csv) started in virtual TX. The first 80 inhibited and remained faulted after clearing the overrides. The RA6 cases demonstrate a modeling boundary. All figures are elapsed simulated time. The largest delay comes from waiting for a changing voltage to exceed the fault window. These measurements describe firmware decisions, not physical RF cessation.

### Timing compared with original firmware

| First change from command | Original | Replacement |
|---|---:|---:|
| RF0 after OPERATE | 83–214.5 ms | 1 ms |
| P0 after first receive POWER step | 20.5–61 ms | 1 ms |
| P1 on smaller models | 21–61 ms | 1 ms |
| RG1:RG0 on 2K | 102–122 ms | 1 ms |

The [original observations](rail-study/rail-transitions.csv) use the operate and rx0 stages. The [replacement sequence](strict-study/sequence.csv) uses a serial key request and a different startup fixture. Neither the command paths nor the initial power levels are guaranteed identical. These are 0.5 ms samples. Same-sample events cannot establish electrical order. The replacement selects earlier and waits for AN1. Initial qualification occurred at 198–202 ms, and qualification after the first POWER change took 75–401 ms. A 7.100 to 14.050 MHz shift after unkey produced the first expander write at 8–12 ms and P0 at 33.5–38.5 ms. The measurements do not verify all relay contacts, analog recovery or a full keyed band change.

## Reproduce

Use the [strict build instructions](STRICT-PEER.md#reproduce-the-bench). Then run the following in c-lab.

~~~powershell
python pin_trials.py "$out/faults.csv"
python pin_sequence.py "$out/sequence.csv"
python strict_trials.py "$out/gates.csv"
python -m unittest test_strict_peer
python check_peer_ui.py build --strict
~~~

The optional final command requires Playwright Chromium. No vendor images or COM ports are required for these tests.
