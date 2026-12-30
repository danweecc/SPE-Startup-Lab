# Power meter calibration and protection

> **Simulation limits.** The [hardware models](README.md#how-to-interpret-the-results) have not been validated on physical amplifiers. Use the estimates to test firmware behavior. They cannot establish calibration values or safe operating limits.

[Hardware reference](README.md) · [Calibration editors and EEPROM](../docs/CALIBRATION.md) · [RF measurement chain](RF-CHAIN.md) · [37-build thresholds and code offsets](rf-study/multiplier-limits.csv) · [Paired trials](rf-study/multiplier-trials.csv)

**The RF multiplier changes more than the meter.** Every tested application contains a sustained power comparison using the corrected PA reading. The 1K Taurus panel selects only HALF and FULL, neither of which reduced in [the reachable-level replay](OUTPUT-LEVELS.md). Eight also use it to decide whether to start the software timer for an asserted SWR protection input. A meter adjustment can therefore change the detector level at which protection responds. The numerical comparison constants stay fixed.

These results come from 37 stock application pairs in Startup Lab. No real equipment was operated. The original non-Taurus 1K is outside the study. This is an independent engineering reference. I found no factory service calibration procedure in the [SPE 1.3K second-series user manual](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf). Its warranty and service terms are on pp. 86–87. Consult the matching manual and SPE service for the actual unit.

## Which readings matter?

CPU1 keeps more than one representation of forward power. A detector-derived peak has already been sampled, squared and scaled. Here “uncorrected” means before the band and power-level RF multiplier. It does not mean a literal ADC count. The mean path squares a mean detector envelope and is not a true average-watt measurement for arbitrary modulation.

| Function | Evidence and effect of RF multiplier |
|---|---|
| PA OUT | The displayed value changed on all 37. The peak display can apply RF correction downstream even though the stored peak stayed unchanged. The corrected mean and LCD need not match under modulation. |
| Sustained power reduction | All 37 compare the corrected mean word. Increasing the multiplier brings the same detector input closer to reduction. Under-reporting may delay reduction. The timer duration itself is separate. |
| /SWR1_PROT on CPU1 RA15 | The input comes from hardware. CPU1 qualifies it in software. Eight builds use corrected mean power, 28 use an uncorrected peak and one uses an uncorrected mean. See below. |
| Calculated PA and antenna SWR | Separate forward and reverse detector calculations. Changing the multiplier left both ratios unchanged in the steady baseline. Later values can diverge after one trial trips. |
| Software mismatch and current checks | For example, June 2026 pk2 uses the uncorrected peak in the high-current/low-forward check and in SWR timer qualification. Changing the multiplier did not change RF1 timing in the paired current or ratio-only tests. Those routines vary by generation. |
| Drive protection | /PW_IN_PROT is a separate input. All 37 inhibited in the drive test with identical first RF1 times between multipliers. This does not calibrate the external comparator. |
| Exciter control, ALC and supply | P0, P1 and the observed ALC command stayed equal in the normal paired runs. They can change following a different protection decision. The experiment does not establish all possible CAT, thermal or analog feedback behaviour. |
| STANDBY RTX power | Separate renderer and calibration. The 31 smaller builds have a band table beginning at 0x0030. Do not use it to correct PA OUT. The 2K path differs. |

For **08_06_26_A_V3.pk2** CPU1 loads the RF multiplier at +16870, stores the pre-correction mean at +16894 and the corrected result at +168D8 (RAM 0x358). The separate peak store at +16910 writes 0x356. The sustained-power routine reads 0x358 at +8318 and +833C. The current check at +3324 and SWR qualification at +345C read 0x356. With the forward ADC fixed at 180 the 40 m fixture displayed 47 and 71 W PEP for the two simulated settings. The internal peak stayed at 599 deciwatts.

## Sustained-power limits

The table expresses internal deciwatts in watts for readability. These numbers are neither rated outputs nor recommended test powers. The timer column shows the first elapsed counter value producing a reduction in a two-call replay. For example, at 3,000 the level remained MAX and at 3,001 it changed to MID. The selector refers to the internal byte in the linked CSV.

| Firmware group | Builds | Corrected comparison | First reduction tick |
|---|---:|---:|---:|
| Standard 1.3K and 1.5K V3 from September 2022 in this collection | 9 | 1,050 W | 3,001 |
| Earlier smaller units with 1,100 W comparison | 16 | 1,100 W | 15,001, 60,001 or 480,001 depending on build and selector |
| October 2015 1.3K | 1 | 1,200 W | 15,001 |
| 2K May 2011, March 2016, October 2017 and August 2020 A | 4 | 1,200 W | 3,001 |
| 2K August 2020 D | 1 | 1,120 W | 3,001 |
| 2K June 2026 | 1 | 1,200 W or 1,600 W for selector 3 | 3,001 |
| 1.5K Taurus May 2024 | 1 | 2,050 W | 90,001 |
| 1.5K Taurus March and April 2025, June 2026 | 3 | 1,050 W | 60,001 |
| 1K Taurus June 2026 | 1 | No reduction observed in HALF or FULL | Earlier 1,050 W result used an unavailable third level |

Two exceptions matter. August 2020 D on the 2K also reduced MID to LOW in the isolated test. The May 2024 Taurus really does compare against 0x5014 (20,500 deciwatts). The test injected the internal word. It does not show that a real detector can reach that value before another protection trips, or explain SPE's intent.

## SWR protection input by generation

The physical comparator and CPU1 response are different questions. The following are software conditions on the path from an asserted input to its timer. Values are internal deciwatt codes. The other state, screen, timer and TX conditions must also be satisfied.

| Builds | Power qualification |
|---|---|
| All six 2K | Corrected forward at least 51 |
| 1.3K October 2015 and July 2018 | Corrected forward at least 51 and reverse at least 101 |
| 1.5K July 2019 | Uncorrected mean at least reverse |
| Ten smaller 2020–21 builds | Uncorrected peak at least reverse and at least 51 |
| Four later 2021 builds | Uncorrected peak at least reverse and at least 11 |
| Fourteen newer builds including both Taurus families | Uncorrected peak at least reverse, with no separate minimum at this branch |

See the [exact package mapping](rf-study/multiplier-limits.csv) for overlapping dates. **All six 2K builds** received the same asserted virtual pin with peak code 50. At corrected code 40 none requested RF1 inhibition in 1.8 seconds. At 60 all six did, after 1,125.5–1,242 ms. The two older 1.3K builds showed the same split only with an additional high reverse signal. That intentionally inconsistent detector combination isolates a branch and is not a physical load model.

Four 2K builds (October 2017, both August 2020 and June 2026) also inhibited 96 ms earlier in the higher multiplier trial near 30 W. This happened with low and high reverse inputs. The timing is consistent with one acquisition block. It does not establish another 30 W trip threshold. The ratio-only case did not reproduce the timing change.

## Checking a suspected calibration error

**Start with verification.** The following is a measurement and service workflow, not an SPE adjustment specification. The hidden editor can write immediately. Accepting its warning may leave a persistent marker. A normal factory reset is not a reliable undo. Do not accept the warning simply to check a reading.

1. Identify the exact amplifier, hardware series, firmware, input, band, level and meter page. Establish whether the discrepancy is PA OUT in OPERATE or RTX power in STANDBY. Record the initial state without entering the editor.
2. Have a qualified station or service technician use a calibrated directional reference meter and a matched 50 Ω load. Verify the sensor, leads, connectors and load are rated for the frequency, peak, average power, temperature and duty cycle involved. Follow the applicable equipment instructions. [Bird's RF load selection guidance](https://birdrf.com/hubfs/learning-center/technical-docs/Bird_2024_Test-Measurement_Catalog-web.pdf#page=78) explains those ratings.
3. Compare the same quantity at a documented measurement plane. Use a reference capable of the relevant PEP measurement. Do not equate average voice power with an indicated peak. Account for meter direction, cable loss, ATU insertion loss, reflected power and peak hold. A reading at the antenna connector can differ from the PA-side reading. Record tuner state and allow old held peaks to clear.
4. Under the manufacturer's permitted test conditions, record repeated stable readings at several points in the same band and level. Stay within all carrier limits. Do not force a trip, prolong a carrier to observe the timer or defeat an interlock. Stop if readings are unstable, a warning appears or the load is unsuitable.
5. Calculate signed error as 100 × (indicated − reference) / reference for a nonzero reference. Compare with the combined uncertainty and repeatability. A consistent proportional error can warrant calibration review. If the error changes with power, temperature or mismatch, investigate the detector, connectors, load and measurement method before changing a coefficient.
6. For adjustment, obtain the model-specific service procedure, reference plane, test points and tolerances from SPE or its distributor. Preserve a verified recoverable copy of the unit's own calibration and original values before any write. If the procedure or recovery path is unavailable, stop at the measurement report. Keep POWER_IN, P0/P1, current, voltage, identity and standby trims separate.
7. After authorised service, repeat the same points and an independent check point. Verify neighbouring bands and levels, persistence after restart and the specified protection checks using approved service equipment. Record as-found and as-left values. An LCD match alone cannot establish that protection is correctly calibrated.

[Blank measurement log](rf-study/calibration-log.csv) · [SPE manual, metering on p. 56](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf#page=56)

### Worked example for the simulator only

If the same measurement plane gives 95 W indicated and 100 W reference, the error is −5%. For a linear correction and a virtual original coefficient of 100, a first estimate is 100 × 100 / 95 = 105.26. Compare the neighbouring representable values in a disposable simulation and repeat at other levels. Integer truncation, detector nonlinearity, temperature compensation and peak hold limit this approximation. It is not an instruction to enter 105 on an amplifier. A larger coefficient also raises the corrected value presented to the limiter.

## Reproducing the evidence

Run these commands from the project root with the private firmware library available for the first two. The tests use the saved tables alone.

```text
python experiments/multiplier_trials.py FIRMWARE_DIRECTORY trials.csv
python experiments/multiplier_limits.py FIRMWARE_DIRECTORY limits.csv
python -m unittest test_multiplier
```

[Paired replay](../experiments/multiplier_trials.py) changes one 40 m virtual EEPROM RF cell before boot, 80 versus 120 percent for discrimination only. Each pair starts from equivalent virtual boards with the same ADC stimulus. There are 446 paired scenarios, 892 runs, three observations per run. The case names near5 and near30 refer to approximate detector stimuli. The pin cases assert the SWR input, swr and near30 also raise reverse, ratio30 raises reverse alone, current and zero apply high current with small or zero forward. First inhibition is the first observed RF1 high in 0.5 ms slices. A blank means none yet. The preselected operating level is not MAX in every trial.

[Limit replay](../experiments/multiplier_limits.py) executes the stock CPU1 comparison and clock routines with screen eligibility supplied and auxiliary calls stubbed. It checks one count below and at the limit with contrasting peak words, then searches for the first reducing tick across 165 build/selector combinations. This isolates the decision from other protections. The pin column comes from a separate instruction inspection. Reader columns list GP-relative halfword load offsets in hex, with an immediately following same-register comparison constant in decimal where detected. They do not cover every indirect read or downstream use. These tests do not measure a real PA, prove analog cutoffs or certify a calibration.
