# K3 and K15 during a CPU1 reset

[CPU2 transmit permission expiry and K3 reset tests](../release-expiry/README.md)

**The 2K-FA circuits can accelerate pickup and delay release. Neither waits for RF silence.** With relay power maintained, K15 can stay energized because its command survives in the expander. K3 responds to the level that the input buffer sees on RD6. The distinction matters even if both windings behave identically.

This is an offline sensitivity study. The [2011 2K-FA exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) establishes the wiring on sheets 18–19, 27–29 and 31. See the [reset and retention map](../reset-retention/README.md) for the source fingerprint and board boundaries. Applying the same circuit to other models is a hypothesis. No contact, RF or winding measurements were made. Do not use these times as switching limits.

## How the two drivers work

| Phase | Input K3A, sheet 31 | Output K15A, sheet 29 |
|---|---|---|
| Released, rails up | +12 V → K3A → D4 → C24 → D5 → ground charges C24 positive on the U1 side. | +12V_F → D16 → C27 → D17 → K15A → ground charges C27 positive at Q1's emitter. |
| Assert | U1 ULN2004 output 14 pulls C24's positive end low. Its other end takes the BC639 Q8 emitter below ground. R9 supplies base current from ground. Q8 pulls the coil low end below ground. | ISO8 raises K_OUT_B. C27 lifts the BC807-25L Q1 emitter above +12V_F. R21 returns base current to that rail. Q1 sources the coil above its normal voltage. |
| Hold | As C24 discharges, D4 carries the holding current to U1. | D17 supplies the winding from K_OUT_B as C27 discharges. |
| Deassert | The charge path through D4 and D5 sustains forward coil current. D3 clamps reverse coil voltage. | D16 and D17 conduct during recharge. D15 limits reverse coil voltage. |

Both 10 µF capacitors store energy between operations. A quick re-key can start with a partially charged capacitor. The 3.3 kΩ resistors bias the transistors. Multiplying 3.3 kΩ by 10 µF does not predict a 33 ms hold. The recharge path includes the winding. A simultaneous relay supply collapse is outside this model.

## Electrical estimates

The [driver](../../simulator/coil_driver.py) integrates winding current with a fixed voltage over each step of at most 5 µs, updates capacitor charge from current and changes to the holding path when available base drive is insufficient. It preserves current and charge through reversals. Winding inductance is fixed. The model omits armature feedback, small bypass capacitors, source impedance, transistor storage and detailed optocoupler characteristics.

For illustration, use 12 V, 360 Ω, 0.36 H, transistor gain 100, 70% pickup and 20% dropout relative to holding current. After a fully charged start and 40 ms on, the predicted **current threshold crossings** are as follows.

| Driver | Pickup after assertion | Dropout after deassertion |
|---|---:|---:|
| Same holding path and flyback clamp alone | 1.21 ms | 1.39 ms |
| K3 with C24 | 0.42 ms | 4.87 ms |
| K15 with C27 | 0.42 ms | 4.86 ms |

In the [162 combinations](winding.csv), pickup advanced by 0.29–2.22 ms and dropout moved later by 0.92–13.92 ms. The grid varies resistance from 180 to 720 Ω, L/R from 0.5 to 2 ms, pickup from 60 to 80% and dropout from 10 to 30%. These are selected examples, not bounds on physical parts.

Enable the model with `Transfer('low', winding=Winding())` or the explicit `'high'` hypothesis. Existing simulations retain their previous lumped timing by default. The study adds illustrative 5 ms operate and 3 ms release travel **after** electrical crossings, then 0.5 ms bounce. Do not add a measured total relay time as travel because that would count coil response twice.

## Stock CPU1 and CPU2

[Instruction trace](rd6.csv) · [Peer observations](peer.csv)

All 45 stock applications enabled RD6 before establishing a known low latch. The first store to TRISDCLR at port offset 0x04 used 0xfcc1 in 19 cases or 0xbcc1 in 26. The following LATD store at offset 0x20 wrote 0x3c01 or 0xbc01 respectively. For build 0 the store offsets in CPU1 are 0xafbc and 0xafc8. Across builds the two PCs differ by 12–92 bytes. PC distance does not measure elapsed time. The trace marks the undetermined output X until the latch write. It cannot establish a high pulse.

With transfer commands asserted, CPU1 was held in reset for 20 ms and restarted for 200 ms. CPU2 kept running. At 0.1 ms sampling, none of the 41 starting with RB15:RB14 mask 01 reached 11. IDs 12, 13, 32 and 33 already had 11. Three starts had RF1 high. This tests inhibit **commands**, without evidence that an exciter actually stopped or that a shorter pulse was absent.

## Replacement firmware

* [CPU1 rail interruption](rail.csv) across 37 AUTO profiles held CPU1 unpowered for 20 ms with external rails maintained. RD6 first drove at 23 ms. CPU2 asserted both inhibit commands at 8–9 ms. K3's first modeled edge was 7.87 ms if floating read low and 30.87 ms if it read high. K15 never released.
* [Immediate CPU1 reset](reset.csv) starts with a locked clock and RD6 already low at the first sample. Both floating hypotheses therefore agreed. Under held PTT, K3 moved in the 8 ms sample. Of 37 responsive radios, 36 reached zero modeled drive and zero input detector at 9 ms. Profile 24 reached both in the 8 ms sample, with no demonstrable margin. All 37 open-cable cases retained drive through the observation window. The 10 W value is a synthetic input at sampled edges. Zero calculated PA output after disconnect does not imply zero RF at K3. Sampling is every 0.5 ms and cannot order events within one sample.
* [Guest identity checks](guest.csv) exercised 142 read-only starts. The host supplies the candidate application pair and profile. CPU1 checks its loaded EEPROM byte at 0xb3 for 2K or 0x9c otherwise against a generated table of matching pairs. It accepted 93 revision cases and raised INVALID for 37 erased, six 0xff catalog entries and six wrong sibling cases. All preserved EEPROM. This guard applies to read-only image boots. Manual profile experiments remain available. An identity byte alone cannot identify arbitrary boards.
* [Timed protection](timed.csv) uses `register_timing=True` with clocked events, opposite ±30 ppm offsets and RA14 and RA15 asserted together. Each ADC conversion takes 1,290 Count ticks from AD1CON3=0x1f0e. Channels update in order at scheduler advances. The scan interrupt follows the completed group. SPI2 uses the existing BRG-derived 594 peripheral clocks per frame. PMMODE=0x2e3 gives 445/473 ns read/write estimates at CPU1's modeled clock. See Microchip's [ADC](https://ww1.microchip.com/downloads/cn/DeviceDoc/cn532819.pdf) and [parallel master port](https://ww1.microchip.com/downloads/en/DeviceDoc/DS-61128E.pdf) references. All 37 profiles showed RF1 high by the 0.5 ms sample, both inhibits by 1.5 ms and both transfer commands withdrawn at 18.5 ms. Each 80 ms window had 160 frames and 67–69 LCD stores with no recorded ADC, SPI or PMP overrun or EEPROM change. These are simulated observations at one fault phase.

## Reproduce

From the repository root, use the project's Python environment with simulator, experiments and c-lab on PYTHONPATH. Create an output directory named results and build both AUTO guests, including graphics, with the current profile generator. The stock probe needs local firmware. The offline tests use only recorded evidence and synthetic models.

~~~text
python simulator/coil_sweep.py results/winding.csv
python simulator/reset_peer.py results --library PATH_TO_STOCK_LIBRARY
python tests/qualify_fidelity.py
cd c-lab
python identity_guest.py ../results/guest.csv
python retention_probe.py ../results/rail.csv --electrical
python driver_probe.py ../results
~~~
