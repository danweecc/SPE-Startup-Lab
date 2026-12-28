# PA voltage during startup, level changes and STANDBY

[PTT before PA voltage stabilises across 37 original firmware pairs](EARLY-PTT.md)

[Hardware index](README.md) · [Stock supply selection and trims](POWER-PATH.md) · [Replacement C supervisor](../c-lab/rail_guard.h) · [Virtual supply](../c-lab/virtual_pa.py)

**Leaving OPERATE removes the voltage request. The rail still has voltage.** On one 1.3K-FA in receive, the owner observed 36.0 V LOW, 44.1 V MID and 50.3 V MAX. The indication took a few seconds to fall to 0.0 V in STANDBY. We have no timed decay curve or measurements under load. A zero indication cannot verify that hardware is safe to service.

## Try it offline

Follow the [replacement pair setup](../README.md) with profile 7. In the virtual panel, leave PTT released, check **CPU2 supply supervision and variable efficiency**, then click **Use PA model**. Applying the model creates a fresh supply. Leave it running through the experiment.

1. Select OPERATE. Compare Target with Supply while the state moves through starting to stable. Change POWER in receive and watch settling.
2. Select STANDBY. Target becomes zero. Supply continues to fall. The controller reports draining until the rounded reading is below 3.0 V. The off state means the controller has finished waiting. The simulated voltage keeps falling.
3. Press OPERATE during draining. The replacement ignores that press. Press again after the wait to restart. This is a design choice for the simulator. Stock behaviour may differ.

The adjustable standby time constant defaults to 500 ms. Each time constant leaves about 37% of the previous voltage. For a starting voltage of 50.3 V, the example curve gives 18.5 V after 0.5 s, 6.8 V after 1 s, 2.5 V after 1.5 s and 0.046 V after 3.5 s. Display precision and refresh rate matter. The dashboard shows hundredths. The model uses 60 ms on rising steps and 300 ms for downward level changes with the supply still enabled. These are illustrative constants. The separate original-firmware bench retains its existing editable fall time.

## Replacement pair

CPU1 publishes the requested level and waits for CPU2 readiness before simulated TX. CPU2 independently evaluates AN1 and elapsed milliseconds. The two replacement guests exchange requests and acknowledgements over their [SPI extension](../c-lab/SAFETY-LINK.md). The host provides ADC samples and sequence numbers. The fault reaches CPU1 over the replacement peer link. This does not reproduce the electrical enable circuit. Both physical permit fields remain zero. No EEPROM changes are needed.

| Condition | Experimental policy |
|---|---|
| Startup or level change | Require 20 ms within 5% of the target. Allow 2.2 s for startup and 1.2 s for settling |
| Stable | Latch a fault after 10 ms continuously outside ±10%. Above 55 V trips immediately |
| STANDBY | Require below 3.0 V within 4 s. A deliberately long decay constant can exercise this fault |
| Missing samples | Unchanged sample counter for 25 ms trips even at a plausible voltage |
| Fault | Inhibit simulated amplification. Restoring the sample alone does not clear the fault. Use a fresh simulation to repeat |

The 1.3K uses the owner's three indications as nominal targets. The 2K uses example targets of 30/35/48 V, the 1.5K and 1.5K Taurus use 32/38/48 V and the 1K Taurus uses the first two of these. Treat all thresholds and timing as simulation parameters. The original 1K-FA is outside this PIC32 study.

The optional efficiency model scales 0.68 by the square root of the output fraction and the ratio of maximum to loaded voltage, capped at 0.68. The model iterates current with 0.05 ohm series resistance, 0.5 A bias and a 55 A ceiling. The displayed efficiency uses total DC current. Heat includes 4 W overhead, DC input and drive during amplification, less RF output. At the same 400 W into 50 ohms the 1.3K test produces less heat at LOW than MID or MAX. This checks the model's direction. Device losses, fan response and temperature rise need independent measurements.

[99 replacement trials](rail-study/guest-rails.csv) use the same compiled replacement pair across 37 profiles. Each passed startup, level change, virtual TX, sustained undervoltage and fault retention. A second run per profile checked residual voltage, early restart rejection and successful restart. At 1.6 s all had positive voltage below 3 V. At 3.7 s all rounded to 0.0 V at one decimal. One profile per family also passed frozen samples, overvoltage, stuck supply, startup timeout and failed level change. Dwell times are incremental.

## Original applications under controlled inputs

[Transition samples](rail-study/rail-transitions.csv) record the beginning, observed changes and end of each phase. Time restarts with each phase. Sampling at 0.5 ms cannot resolve shorter pulses or order events within one sample. Fixed detector codes exercise the logic independently of the supply model.

* In 148 receive POWER steps P0 moved before the SPI type 0x23 level field by 9.5–104.5 ms. For 124 smaller-unit steps P1 moved in the same sample as P0 110 times and 0.5 ms later 14 times. In 24 2K steps CPU2 RG1:RG0 followed the field by 0.5 ms. Only the four 1.5K Taurus builds changed RA6 in these steps.
* During the held-PTT POWER test 32 builds kept their level. Five changed it within 850 ms. These were 14_10_15_A_15s.pk2 and four pk1 builds, 17_05_11_A, 16_03_16_A_3s, 11_10_17_C_3s and 13_08_20_A. RF1 stayed low, ALC at 2 and K_OUT and RD6 high in the samples. These are command observations. Actual bias current, relay contacts and RF suppression cannot be inferred from these snapshots alone.
* Returning to STANDBY, CPU1 ALC changed from 2 to 3 before CPU2 RF0 changed by 1–47 ms. RF0 rose on 31 smaller units and fell on six 2K builds. The electrical discharge starts separately from the software indication.

### OFF and the 3 V comparison

[148 OFF tests](rail-study/off-final.csv) start from STANDBY with the remote request released. Ignore the held, lower and empty phases in the transition trace for this question because the remote input differed. In each OFF test the emulator held AN1 for five seconds after the key, then forced it to zero. PM2 is bit 2 of the simulated CPU1 panel latch, sampled every 50 ms. The PM columns contain the low three bits.

* With AN1 zero the latch dropped after 2.35–2.85 s. At code 37 all 37 released by five seconds.
* At code 500, 19 still held at five seconds and released by 6.8 s. Those exact 19 show the [below-30 comparison](power-study/voltage-uses.csv). The other 18 released before the forced drop.
* Code 39 yielded 3.0 V on 15 waiting builds and 2.9 V on the other four with different gain. Only the 15 held. All 148 trials had released by eight seconds.

These are software responses to injected readings. They cannot establish a physical capacitor discharge rate or a maximum wait with voltage held indefinitely.

### STATUS and the panel

For the eight voltage samples on each of 36 responding builds, all 288 STATUS 0x90 replies matched the CPU1 tenths-of-a-volt variable at the sample endpoint. The displayed V PA differed in 74 of those samples. The 2011 17_05_11_A.pk1 supplied no usable voltage reply in this test window. For SPE-dash prefer a fresh valid STATUS voltage, retain its timestamp and mark missing feedback unknown. Avoid substituting zero on entry to STANDBY or treating a frozen LCD as proof of a stuck supply.

## Reproduce

Use the repository's native simulation environment and a local original firmware collection. Run from the project root, then enter c-lab for the replacement tests. The unit tests also check the committed CSV evidence.

~~~sh
python simulator/rail_transitions.py PATH_TO_COLLECTION transitions.csv
python experiments/discharge_trials.py PATH_TO_COLLECTION shutdown.csv
cd c-lab
python rail_trials.py replacement.csv
python -m unittest test_rail_guard
~~~
