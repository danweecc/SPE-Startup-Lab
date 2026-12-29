# A second band request can disappear while CPU1 finishes the first

[80 and 250 ms switching, lost ATU requests, queue capacity and 2K filter model](SWITCH-PERIOD.md)

[Stock issues](STOCK-FIRMWARE-ISSUES.md) · [Earlier replay and package list](DESTINATION.md) · [Hardware index](README.md)

**In 13 stock application pairs, a new band request reused a busy request byte. CPU1 recorded the new band, then cleared that byte without queuing a second switching event.** The second event never reached the queue insertion routine. The traces show the digital fault in Startup Lab. They do not establish physical contact positions, damage, or a real-world failure rate. Do not attempt this test with live RF.

## Which versions changed?

| Family | Matched the direct filter in this test | Earliest mismatch in the library | Affected |
|---|---|---|---:|
| 2K-FA | All six pk1 | None seen | 0/6 |
| 1.3K-FA | Through 21_09_22_A_V3.pk2 | 19_09_23_A_V3.pk2 | 5/13 |
| 1.5K-FA | Through 18_10_21_B_V3.pk3 | 24_01_24_A_V3.pk3 | 3/13 |
| 1.5K Taurus | No earlier comparison | 02_05_24_A_T.pk4 | 4/4 |
| 1K Taurus | No earlier comparison | 08_06_26_A_T.pk5 | 1/1 |

These are bounds on introduction, not release dates for the change. The original 1K-FA and the special recovery package are outside the 37. The [instruction table](bounds-study/filter-sites.csv) identifies the band store for each build. Ten matching builds showed a separate request clear before the second request. For another 14 matching builds the same request-byte idiom was not verified. Their blank fields do not imply that those processors lack switching logic.

## Instruction trace

All offsets below refer to CPU1 in 08_06_26_A_V3.pk2, relative to 0x9D000000. RAM offsets refer to the start of data RAM. The corresponding sites differ by build. The two runs used the same keyed 7.140 MHz starting state, CAT disabled, then a 14.060 MHz step and a second step to 3.600 MHz.

| PC offset | Operation and evidence |
|---|---|
| +0x17390–0x173A0 | Compare the current band with the next record. The branch delay slot loads 2. On a band difference the byte store at +0x173A0 writes 2 to RAM 0x3B3. |
| +0x174A0 and +0x174AC | Copy the selected band and ATU row into 0x163C and 0x163E. These stores do not wait for the output sequence. |
| +0x2B28–0x2B44 | Test request and busy flag 0x223. The branch at +0x2B38 skips initialization of the busy flag and phase byte 0x222 when already active. |
| +0x2B60–0x2BBC | The interband path selects 500 ticks, stores the countdown at 0x220 and enters phase 1. The observed tick interval is 0.5 ms. |
| +0x2BC0–0x2BE4 | Decrement and compare with 240 remaining. At equality call +0x1818 with argument 3. |
| +0x1850 | Store event 3 into the halfword ring at 0x520. The index wraps modulo 64. We traced this store directly. |
| +0x2C58–0x2C7C | At zero, restore RA7 and clear phase, request and busy. The store at +0x2C78 clears 0x3B3 without comparing the destination or a generation number. |

The [RAM log](bounds-study/filter-access.csv) includes same-value writes. The [queue trace](bounds-study/filter-queue.csv) records actual event stores and sampled 0x22 output changes. All 13 had the same times in this fixture. The earlier 500-tick code variants use +0x2C10 for event dispatch and the later variants use +0x2BE0.

| Time from first frequency step | Second step at +0.1 ms relative to first output | Second step at +25 ms |
|---:|---|---|
| 89.5 ms | Request 0 → 2, band 2 → 4 | Same |
| 219.5 ms | Queue event 3 | Same |
| 241.5 ms | Filter 0x80 → 0xA0 | Same |
| 262.0 ms | Filter 0xA0 → 0x20 | Same |
| 332.5 ms | **Request 2 → 2**, band 4 → 1 | First operation still active |
| 339.5 ms | Request cleared, second request lost | Request cleared |
| 359.5 ms | No new request | Request 0 → 2, band 4 → 1 |
| 489.5 ms | No new event | Queue event 3 |
| 529.5–550.0 ms | Filter stays 0x20 | Filter 0x20 → 0x120 → 0x100 |

On 21_09_22_A_V3.pk2 the band-change count was 160 ticks. Request 0x3A3 was written at +0x17014 and cleared at +0x2D0C. The first interval was 89.5–169.5 ms and the next began at 193 ms. The longer busy interval in the later builds allows a second accepted band change to fall after dispatch but before cleanup. We cannot infer the manufacturer's reason for the timing change.

## Timing and direction

The [526 follow-up trials](bounds-study/filter-window.csv) used a fresh direct route as the reference for each frequency and build. With the second step at +100 µs the same 13 builds retained 0x20 for **each** of 3.600, 7.140, 21.200, 28.500 and 50.500 MHz. All 185 controls at +25 ms matched. Every final RAM row matched the direct destination.

For 3.600 MHz we bisected the interval on those 13 builds and also sampled 5, 10, 15 and 20 ms. Every +6.0 ms case failed and every +6.1 ms case matched. This brackets a transition for this checkpoint and 100 µs simulation slices. Other gate phases, initial bands and oscillator offsets could shift it. There is no general safe delay implied here.

## Why an SWR alarm may miss it

[407 direct selections](bounds-study/filter-direct.csv) establish the digital mapping at eleven frequencies per package. The 2011 2K stayed on band 2 for the 5.350 MHz probe, so that sample gives no evidence of a separate 60 m selection. For the smaller boards the 160 m and 80 m commands use the **high byte** of 0x22. The 5.350 MHz sample gave 0x8080. The 2K decoder uses 0x21 bits 10–12, including code zero at 50.5 MHz.

The optional FilterRF model in [analog_rf.py](../simulator/analog_rf.py) uses the actual commanded expander outputs. The 2K now uses the schematic network. For the smaller models with a matched termination the illustrative lossless low-pass power transfer is 1 / (1 + (f / edge)^14). The unused fraction reflects toward the PA. Unknown group combinations use an open-load scenario. This is a sensitivity test with assumed edges and no measured filter curves, harmonic model or mechanical relay feedback.

In [148 paired firmware replays](bounds-study/filter-response.csv), we preserved the original inputs for 850 ms, then drove AN0–AN4 and AN8 from the model for 200 ms. Available forward power was 90 W with RF1 low and both transfers asserted, zero otherwise. This isolates the consequence of an existing mismatch. It does not model the RF during contact motion. On the 13 affected builds with filter 0x20 still selected, the final ADC codes were as follows.

| Input | PA forward AN0 | PA reflected AN1 | Antenna forward AN2 |
|---|---:|---:|---:|
| 3.600 MHz | 186 | 0 | 186 |
| 28.500 MHz | 186 | 279 | 1 |

The lower frequency passes through the higher-cutoff filter in this model. A low reflected reading cannot verify harmonic filtering. Forward and reflected channels have different sensitivities. Do not divide the raw codes to estimate SWR. The fixture did not drive independent analog trip lines, so the results cannot establish real protection thresholds or trip times.

## Replacement CPU1

AUTO now uses the observed two-byte 0x22 selection and 2K decoder values. CPU1 compares GPIO readback against the staged antenna, inductance, capacitance, placement and filter after settling and again before entering bias preparation. K_OUT shares a register and is sequenced separately. A mismatch raises BUS (32), invalidates the plan and inhibits RF1. The virtual MCP GPIO readback reflects output latches and directions. It can expose a lost write or changed output but cannot detect welded contacts, incorrect wiring or all bus failures. There is no continuous contact monitor.

* [111 stress trials](bounds-study/filter-stress.csv) used deterministic frequency bursts with SPI jitter, conflicting CAT and intermittent pickup, and an altered expander output during settling. All 37 bursts converged to 3.600 MHz. All 37 conflicts ended in protection with no observed route writes during the driven windows. All 37 altered outputs raised BUS.
* [74 key-up trials](bounds-study/filter-bias.csv) compared an undisturbed transfer and a changed filter latch immediately after both transfer commands. All 37 controls reached simulated bias and exciter release. All 37 injected cases inhibited both and returned transfer outputs to zero.
* [148 plan regressions](bounds-study/plans.csv) repeated direct CAT, repeated CAT, loss and replacement-frequency scenarios on the updated graphics guest.

## Reproduction

From c-lab use the simulator Python environment and the existing destination study. Run the following scripts in order with the private package directory as their single argument. They record results under hardware/bounds-study.

~~~text
python filter_direct.py <firmware-directory>
python filter_window.py <firmware-directory>
python filter_access.py <firmware-directory>
python filter_sites.py <firmware-directory>
python filter_queue.py <firmware-directory>
python filter_response.py <firmware-directory>
~~~

With the AUTO and AUTO graphics guests rebuilt, run the replacement trials and firmware-free evidence checks.

~~~text
python plans.py
python filter_stress.py
python filter_bias.py
python -m unittest test_destination
~~~
