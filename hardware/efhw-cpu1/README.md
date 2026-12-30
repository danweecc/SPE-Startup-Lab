# AUTO CPU1 calibration on the EFHW sweep

[Interactive comparison](index.html) · [All 1,344 trials](runs.csv) · [Frequency summary](summary.csv) · [Hardware profiles](profiles.csv) · [Interruption tests](aborts.csv)

Open the HTML file locally to compare a build against earlier detector configurations. The LCD traces are from the [earlier stock experiment](../efhw-bridge/README.md).

See the [follow-up with detector noise and radio foldback](../efhw-dynamic/README.md) for results using the released eight-scan meter.

## What changed

The v0.25.0 experimental CPU1 accepts the revised detector model directly. In the [previous test](../efhw-bridge/README.md), all 443 initiated searches with v0.24.0 on raw detector inputs stopped before moving a relay. The simulated forward signal at 5 W was 39–55 counts, outside the 100–122 window expected by AUTO.

The new CPU1 image requests raw samples through bit 9 of board descriptor word 4. Older images retain their original source. After a coherent scan, [CPU1](../../c-lab/local_board.h) applies [profile-specific references](../../c-lab/probe_cal.h) only during the inhibited internal tuning pulse and its decay. It scales each raw code by 112 divided by the reference, rounding ties to even. AN0, AN2 and AN3 use the forward reference. AN1 uses a separate reverse reference of 58–89 counts. Profile 35 distinguishes identities 61 and 62. Overrange values remain visible to protection.

This leaves external drive sensing, ordinary transmit metering, trip limits and factory EEPROM calibration unchanged. The coefficients describe the simulator's inferred 40 m response applied across bands. They have **no hardware validation**. Do not use these numbers to calibrate a physical amplifier.

## Results

Each trial began with a fresh virtual board on ANT1 at nominal 5 W. We interpolated 12 frequencies from the [5,001-point sweep](../../web/sweeps/EFHW.s1p), with relay operate and release times of 5 and 3 ms. Final SWR comes from the settled network independently of LCD averaging.

All 38 stock builds ran 456 cases, with 359 completions and 190 at or below 1.50 SWR. The February 2019 1.5K-FA build `13_02_19_B.pk3` has no matching replacement profile. The table compares the same 37 profiles on both sides.

| Measure | Stock | AUTO CPU1 |
|---|---:|---:|
| Completed out of 444 | 350 | 333 |
| Completed at SWR ≤ 1.50 | 185 | 333 |
| Median final SWR on 333 common completions | 1.4601 | 1.0533 |
| Median simulated time on common completions | 10.7725 s | 0.8225 s |
| Median commanded network transitions on common completions | 193 | 14 |

Stock used continuous drive until search exit. AUTO used short pulses through journal commit. The time comparison includes those procedural differences. AUTO finished with lower SWR in 253 cases, stock in 56, and 24 tied at reported precision. Stock often finished slightly lower at 21.200 and 24.920 MHz. All AUTO profiles saved matches at 7.140 and 50.100 MHz with median SWRs of 1.0312 and 1.0645 respectively.

**Remaining gaps** include 110 AUTO bridge protection stops (1032) at 1.850, 3.600 and 5.357 MHz. The 2011 2K-FA had no verified route at 5.357 MHz. Stock completed 17 additional searches at 3.600 MHz, all above 1.50 SWR.

Both graphical and text AUTO matched every recorded outcome, timing, network and write count from the earlier host conversion. The replacement results are counted once. All 296 interruption tests withdrew the tuning pulse within 6.5 ms with no EEPROM changes. The tests sample alarms at withdrawal and again 60 ms later because some clear automatically.

## Reproduce

Use the [benchmark setup](../../c-lab/EFHW.md#reproduce), native simulator, a fresh OUT directory and the additional private 2019 package. Run from c-lab with the project root, simulator, experiments and c-lab on PYTHONPATH. Adjust the worker count of 12 to suit the machine.

~~~text
python -c "from build import build;build(watch=True,autonomous=True);build(watch=True,autonomous=True,graphics=True)"
python test_probe_cal.py
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 12 --web-bridge --stock-only
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 12 --cpu1
python auto_abort.py OUT/aborts.csv --raw
python efhw_cpu1_report.py OUT ../hardware/efhw-cpu1
~~~

The [report generator](../../c-lab/efhw_cpu1_report.py) checks all three sets against the archived stock and host-converted results. The [web integration test](../../tests/web_probe_cal.py) checks both old and new image interfaces.
