# PTT during PA supply startup

[Analog bias circuit, SPI scheduling and CAT transmit inhibit across 37 builds](BIAS-READINESS.md)

[Per-build timing table](rail-study/ptt-summary.csv) · [Primary traces](rail-study/ptt-rails.csv) · [Phase and zero-voltage trials](rail-study/ptt-extra.csv) · [Signal definitions](CONTROL.md) · [Replacement supervisor](RAIL-SUPERVISION.md)

**In these original applications, an accepted PTT could request bias with CPU1 still reading 0.0 V.** Moving the OPERATE press within the polling cycle could even reverse the order of bias and supply commands. The results describe software outputs in Startup Lab. They cannot establish transistor bias, contact position, electrical isolation or RF output. Never use the intervals below to time real equipment.

## Method and scope

555 runs covered 13 1.3K, 13 1.5K, four 1.5K Taurus, one 1K Taurus and six 2K firmware pairs. The original 1K-FA is excluded. Each pair booted with synthetic EEPROM, CAT and tuner configured, then returned to the same 2800 ms checkpoint for each case. Both original applications ran. No replacement supply guard or automatic PA model intervened.

The harness drives CPU2 PTT1, holds other alarms inactive and supplies AN1 directly. It records CPU1 voltage in tenths (V10) separately from the injected code. Linear ramps deliberately separate voltage from elapsed time. They start at the RF0 enable edge and end at the selected nominal voltage converted at 78.2 mV per ADC count. The 1.3K uses 36.0/44.1/50.3 V, others use fixture values. Firmware gain and averaging affect the reported result. The experiments use the initial level and one subsequent POWER step per build. The [four-step receive study](RAIL-SUPERVISION.md) covers the other level transitions.

## When does PTT take effect?

| PTT stimulus | Original firmware response |
|---|---|
| Held from 100 ms before OPERATE | All 37 stayed in the standby command state through the press and 160 ms after PTT release |
| 20 ms after OPERATE key closure | All six 2Ks and 31_07_18_C_15s.pk2 requested bias. The other 30 retained standby commands |
| At CPU1 ALC selection | All 37 requested bias in 2.5–7 ms at the baseline phase |
| 1 ms after CPU2 RF0 enable | Identical per-build bias delay for 50 ms ramp, 600 ms ramp, zero voltage and 600 ms ramp with detector input |
| 250 ms into a 600 ms ramp | All 37 requested bias with CPU1 reading only 6.3–10.4 V |
| 750 ms after enable with a 600 ms ramp | All 37 requested bias. This is the settled comparison |

In the long zero test AN1 stayed zero while the simulated detector codes were 180, 8, 180, 8, 100 on CPU1 AN0–4. This deliberately inconsistent sensor combination tests the decision logic. All 37 kept RF1 low, K_OUT and KIN high through 5.28–5.42 s of PTT. There was no observed absolute undervoltage interlock on that path. This does not exclude later timeouts, independent supply alarms, current checks or analog protection. [Other fault tests](INTERLOCKS.md) exercise those mechanisms separately.

## Why the order changes

At the first observed ALC change from 3 to 2 we asserted PTT, repeating after four different delays before pressing OPERATE. The count is for the first RF1 low relative to CPU2 RF0 enable. RF0 falls on smaller builds and rises on 2K.

| Delay from checkpoint | Bias command first | Supply command first |
|---:|---:|---:|
| 0 ms | 32 | 5 |
| 31 ms | 37 | 0 |
| 67 ms | 25 | 12 |
| 103 ms | 11 | 26 |

In all 148 cases the first observed SPI type 0x23 control field of 01 preceded RF0 by one 0.5 ms sample. The variable delay occurred before that message. CPU1 could process PTT while the supply request was still waiting to appear on the bus. RF1 led RF0 by up to 148.5 ms. Sampling cannot resolve events inside one half-millisecond or establish a precise physical bus latency.

### Example with 08_06_26_A_V3.pk2 at LOW

| Time from OPERATE | Observed command at baseline phase |
|---:|---|
| 99 ms | CPU1 P0 = 50, ALC = 2. Harness asserts PTT1 |
| 99.5 ms | P1 = 95 |
| 101 ms | K_OUT and KIN high, RA7 low |
| 103 ms | RF1 low, RA7 high. AN1 and CPU1 voltage still zero |
| 198 ms | Type 0x23 bit 6 asserted |
| 198.5 ms | CPU2 RF0 low. Test begins voltage ramp |
| 1500 ms | Harness releases PTT |
| 1501.5 ms | RA7 low |
| 1505.5 ms | RF1 high, KIN low |
| 1514.5 ms | K_OUT low, RA7 high |

The same build with a 103 ms phase offset requested bias **2 ms after** RF0 instead of 95.5 ms before it.

## Voltage selection and RF inhibition

At baseline P1 appeared with the ALC edge in 12 smaller builds and one sample later in 19. The six 2K builds use CPU2 RG1:RG0 for voltage selection. P0 is the ALC level command. In all four phase trials K_OUT rose at or before KIN, and KIN rose at or before RF1 went low. At baseline K_OUT rose 1–2 ms and KIN 1–4 ms after PTT. After release RF1 rose in 1–25 ms, KIN fell in 2–6.5 ms and K_OUT fell in 2–30 ms. These ranges pool different builds.

Fourteen builds pulsed RA7 low during routing. The baseline assertion pulse lasted 2 ms on 13 and 10 ms on 21_09_22_A_V3.pk2. The other 23 showed no edge. Neither RA7 nor the ALC field proves exciter suppression. RF1 low removes a digital bias inhibit. See the [analog path and schematic limitations](../c-lab/BIAS-37.md).

In the powerPot trial, pressing POWER in receive and keying at P0 change led to RF1 low **60.5–120.5 ms before** the new SPI level in every build. The harness held the previous voltage until the SPI level changed, then ramped over 600 ms. The separate power trial keyed 1 ms after that field changed. All 37 also accepted that request. The selector may already have changed locally. This is distinct from [pressing POWER when already keyed](RAIL-SUPERVISION.md).

For the replacement pair, retain independent voltage qualification, freshness checks and inhibition during level changes. Do not infer readiness from ALC, RF0 or the lapse of a fixed delay. These experiments do not establish safe voltage or relay limits.

## Reproduction

Use the native offline environment with the private firmware directory. The last command regenerates the compact table and runs consistency checks.

~~~sh
python experiments/ptt_rails.py PATH_TO_COLLECTION hardware/rail-study/ptt-rails.csv
python experiments/ptt_rails.py PATH_TO_COLLECTION hardware/rail-study/ptt-extra.csv extra
python tests/test_ptt_rails.py
~~~

Times in the traces are simulated milliseconds relative to initial sampling. The held case starts 100 ms before key closure. Phase offsets precede initial sampling. In the summary early20 is 1 for an observed bias request. Positive alc*_lead means RF1 went low before RF0 enable. The *_ms columns describe baseline ALC-triggered PTT. zero_bias_delay and zero_hold are measured from PTT. power_lead is the new SPI level time minus the first bias request. Blank P1 means no command observed.
