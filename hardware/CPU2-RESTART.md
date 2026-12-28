# CPU2 restart and missed PTT release

[Charged supply interruption, warning timers and repeated SPI reports](CHARGED-RESTART.md)

[Reset sequence](RESET-SEQUENCE.md) · [RF1 circuit](RF1-RESET.md) · [SPI2 scheduling](SPI-ARBITRATION.md) · [Replacement safety link](../c-lab/SAFETY-LINK.md)

**All 37 original application pairs missed a simulated PTT release during CPU2 restart.** CPU1 continued to request bias even after fresh periodic reports arrived. RF1 is a control output. The experiment does not establish actual gate voltage, RF gain, relay position or transmitter output. Do not reproduce this fault on an amplifier.

## What the two applications reset

[Caller and replay results](p0-study/reset-callers.csv) · [Trace](../experiments/reset_callers37.py) · [Instruction replay](../experiments/migration_handoff.py)

The direct software-reset sequence previously found in each of 74 applications belongs to the update handoff. The CPU1 dispatcher has one direct call to the handler in each image. Its jump-table index is 24 in 19 builds, 26 in 13 and 27 in five. In the isolated handler, internal selector bytes 12 and 101 branch away from reset. Byte 102 selects the update path. These are internal states, not an instruction to send a byte to the amplifier.

CPU1 queues a priority SPI2 request and waits 500 firmware counts. CPU2 compares the payload and queues local event 1. The event loop dispatches the first jump-table entry. The five 2K builds from 2016 onward add a 1,000-count wait there. For the June 2026 V3 pk2, CPU1 calls +E0B8 from +1A494 and requests reset at +E214. CPU2 matches at +207C, enqueues at +2088 and reaches +4EC0 through case +4E48. All offsets are application-relative hexadecimal.

The isolated replay rejected a one-bit change in every pair. Both CPUs requested a zero word at their own program-flash offset +17F4 and reached RSWRST even with a modeled write error. This is a flash marker, separate from EEPROM. The replay stubs helper functions and stops at the reset request. It cannot show actual flash completion, bootloader recovery, or exclude indirect entry, brownouts and external resets.

## Interrupted transmission

[555 runs](p0-study/outage37.csv) · [37 longer runs](p0-study/rekey37.csv) · [Outage script](../experiments/outage37.py) · [Longer script](../experiments/rekey37.py)

Each trial starts from a fresh virtual image with a synthetic ICOM configuration. CPU1 remains running. Time zero is 4.7 simulated seconds after start. The harness replaces CPU2 with a new application instance except in control rows. It samples at 0.5 ms intervals. Blanks mean no observation in that window. The PTT and remote changes occur at +10 ms. RF detector inputs are cleared at release.

| Observation | Uninterrupted control | CPU2 restart |
|---|---|---|
| PTT release report | +10.5 ms | None through +1,500 ms |
| First RF1 high | +11 to +35 ms | None through +1,500 ms |
| CPU1 remote cache reads low | +20.5 ms | +1,003.5 ms |
| PTT held across restart | Already asserted | PTT report at +752 ms on all 37 |

With remote held on and PTT released at +10 ms there was still no PTT report or RF1 high in the first five seconds. The second synthetic assertion at +5,000 ms and release at +5,300 ms produced reports 0.5 ms later. RF1 went high at +5,301 to +5,325 ms. This is consistent with an idle CPU2 starting with no release edge to send. The later press is a diagnostic stimulus in a model, never a recommended recovery procedure.

### Other inputs

* CPU2 resumed clocks at +752 ms and health reports at +1,003 ms. Those are separate from PTT events. The power column is the last transferred CPU1 status index, not a voltage measurement. The same five builds changed that index after POWER with and without the restart.
* CI-V 14.250 MHz was presented at +50 and +1,200 ms. RX trials first reported 14250 kHz at +149 to +150.5 ms with no reset and +1,265 to +1,266.5 ms with reset. During held PTT neither group produced that frequency within 2.5 s. The double stimulus cannot establish whether the first frame survived.
* With simulated drive or SWR trip asserted at +10 ms, 29 builds drove RF1 high by +122 ms. All six 2K images and the two early 15s pk2 images took about a second for drive. The six 2K images took about a second for SWR. The October 2015 and July 2018 15s pk2 images did not raise RF1 for SWR within 1.5 s. The same grouping occurred in the uninterrupted controls. The CPU2 AL high stimulus alone produced no RF1 high in either group. These are pin injections, separate from any earlier action of the analog trip circuit.

## Replacement CPU1

[Report checks](../c-lab/watch.c) · [Drop test](../c-lab/freshness.py) · [185 results](p0-study/freshness.csv)

The replacement pair sends periodic PTT state, unlike the stock event stream. CPU1 requires all five classes before READY. Decimal types 2, 5, 6, 7 and 16 cover PA measurements, each CAT port, health and PTT. Each gets a separate 10 ms age limit starting with the first report. A timeout latches LINK, cancels the release request, clears qualification and requests both inhibits. No transmit permit is issued. The original slow-report monitor retains its own timeout.

Dropping just one class during simulated TX caused FAULT in 9–11 ms from injection, including with continuing health reports. All 185 stayed faulted through 40 ms of restored traffic. Timing depends on the last report and millisecond tick. These checks monitor arrival, not authenticity or measurement age inside the sender. A repeated stale payload with a live tag is a separate failure mode.

## Bias with one rail missing

[2K drawing, sheet 15](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) · [OP470 specifications](https://www.analog.com/media/en/technical-documentation/data-sheets/op470.pdf) · [Balance calculation](../simulator/aux_sequence.py)

U22C is a voltage follower. Pin 10 feeds back to pin 11 and drives R19. Its input is the D6/D7 trip junction with R22 and C9. U22D compares the R19, D9/R24 and feedback sum against TP16. For an illustrative settled crossing at TP11 = 0 V, D8 is reverse biased. With R in kΩ the net current into the summing node in mA is

    Vref = 5 / (1 + 2.2/1.27 + 2.2/3.3)
    I = (V_U22C - Vref) + max(0, V_U13 - V_D9 - Vref) - Vref/100

Positive current favors inhibition. With U22C at zero and an assumed 0.65 V diode drop the crossover is about 3.61 V at **U13 output**, downstream of CPU1. The formula does not apply the PIC pin voltage directly to D9. A positive trip output above about 1.49 V can oppose release by itself in this idealized case.

Loss of +12 removes the intended positive drive source for Q2. Loss of −12 removes Q3's intended negative sink rail. Neither condition guarantees a defined TP11 voltage. OP470 normal specifications do not establish the behavior of these stages during partial power, backfeed or saturation. The model returns unknown for either missing rail or missing +5. R23/C10, downstream stored charge and the unverified wiring on smaller units preclude a physical recovery-time claim.

## Meter latency

[Meter results](p0-study/refresh-delta.csv) · [518 screen checks](p0-study/lcd-delta.csv) · [Baseline](p0-study/meters.csv)

CPU1 tracks changed scan lines for both graphics pages. After a meter flip it updates the hidden page in idle time. A new submission can supersede this work at a transaction boundary. Stable bitmap meter layouts skip the failed glyph allocation attempt. The tradeoff is additional background bus use. The measurement allows settling between changes and excludes glass response.

| Change | Earlier | Updated across 37 profiles |
|---|---:|---:|
| TX power | 116.5 ms | 57 ms |
| Standby SWR | 113 ms | 49.5 ms |
| Manual C including key scan | 140.5 ms or 110.5 ms | 75.5 ms |

All 111 meter images matched full recomposition. The separate screen suite recorded 44–48 ms retunes, 1 ms alerts and zero reported budget overruns. The TX result still trails the quickest RX updates.

## Reproduction

Use the [compiled lab setup](STRICT-PEER.md) from c-lab with the private package directory and a separate output directory containing boot-controls.csv from the [reset experiment](RESET-SEQUENCE.md#reproduction).

~~~powershell
$env:PYTHONPATH += ";../simulator;../experiments;."
$env:SPE_FAST = "native"
python ../experiments/reset_callers37.py $firmware $out
python ../experiments/outage37.py $firmware "$out/outage37.csv"
python ../experiments/rekey37.py $firmware "$out/rekey37.csv"
$env:SPE_LCD_MODULE = "LT-24064A1-603"
python freshness.py "$out/freshness.csv"
python meter_refresh.py "$out/refresh-delta.csv"
python check_tiles.py "$out/lcd-delta.csv"
~~~
