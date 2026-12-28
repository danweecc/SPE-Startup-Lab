# Why the 2K-FA restores the bias request so soon after switching

[Hardware index](README.md) · [Analog bias recovery](BIAS-RECOVERY.md) · [ALC and earlier trials](ALC-FEEDTHROUGH.md) · [Timer and GPIO records](rf-study/bias-diff.csv)

**In 2011 the timer was still counting down after capacitor placement. In 2016 it had already expired.** Five additional software holds delayed release in the newer application. The final hold cleared just **before** the last placement command. The interrupt could then restore the bias request on its next pass even though the foreground task was still waiting for that command to settle.

The whole RF1 inhibit interval actually grew from 50 to 155 ms. The time left after the last placement command shrank from 28.35 ms to 460 µs. Neither duration appears as a programmed delay from placement. This explains the execution order in one reproducible transition. It cannot establish the designer's reason for changing it.

## Compare the same events

Both original PIC32 applications ran together in each trial. The virtual amplifier was keyed on input 1 with CAT disabled and the tuner enabled. Time zero is the simulated counter input change from 14.060 to 7.140 MHz during transmission. This is a stored tuning network change during an interband transition, not a full automatic matching search.

| Event in the 10 µs run | 17_05_11_A.pk1 (ms) | 16_03_16_A_3s.pk1 (ms) |
|---|---:|---:|
| RF1 high, withdraw bias request | 93.500 | 91.500 |
| Countdown loaded | 93.500 | 92.000 |
| Filter command, x21 → 0x1100 | 114.540 | 191.960 |
| Timer ready | 143.500 | 192.000 |
| Inductance, x21 → 0x1104 | 114.760 | 224.140 |
| Capacitance, x20 → 22 | 115.000 | 235.230 |
| Last outstanding stage clears | — | 246.000 |
| Capacitor placement, x21 → 0x1204 | 115.150 | 246.040 |
| RF1 low, request bias | 143.500 | 246.500 |
| Foreground leaves final wait, first sample outside | — | 257.000 |

Here x21 excludes K_OUT, recorded separately. KIN and K_OUT stayed at 1 and the ALC selector stayed at 2. P0 changed from 95 to 90 at 115.220 ms in 2011, and from 68 to 75 at 166.280 ms in 2016. **Correction to the earlier comparison** — subtracting the last 2011 P0 change gave 28.28 ms. The placement write preceded it by 70 µs. The [original pin trace](rf-study/fine.csv) and new observer agree on all sampled pin changes.

| Scheduler step | 2011 placement to RF1 low | 2016 placement to RF1 low |
|---|---:|---:|
| 100 µs | 28.400 ms | 500 µs |
| 25 µs | 28.350 ms | 475 µs |
| 10 µs | 28.350 ms | 460 µs |

The older [5 µs window](rf-study/zoom.csv) also gave 460 µs for 2016. The other four later 2K builds share the 10 µs external timing signature. Internal flag tracing here covers only the two named binaries. We have no intervening build to date the change more precisely.

## CPU1 code and data map

Hex code offsets are relative to 0x9D000000. GP offsets refer to bytes in the corresponding application. Names describe observed uses. The PC and return address fields in the CSV sample where execution resumed, not the instruction that last wrote each byte. The observer samples through 315 ms and records changes. A zero in the 2011 waiting column means that the 2016 wait detector does not apply.

| Function | 2011 | 2016 |
|---|---|---|
| Trigger | Changed selector clears GP−7EB1 at F6DC | 10ADC…10AF4 sets restart GP−7E66, marks five stages pending and clears GP−7E5F |
| Withdraw | ISR 280C → D248, RF1 high at D254 | ISR 2A80 → 106C8, RF1 high at 106D4. State and restart reset at 2A88…2A94 |
| Timer | 2814…281C loads GP−7FA4 with 100. 2828…2840 counts down and sets GP−7EB1 | 2AC4 stores 200 in GP−7F5C (low byte of −56). 2AD8…2B0C counts down, calls 1818 with argument 3 at 160 and sets GP−7E5F at zero |
| Restore | State 2 at 28DC → D1E4 checks GP−7EA9 set, GP−7EC4 clear and ready. RF1 low at D228 | 2BC8 → 10654 checks GP−7E4F set, GP−7E78 clear, ready and all five holds clear. RF1 low at 106A8 |

Each timer tick spans 500 µs. In 2011, 57 ticks remained at the placement sample. In 2016 a separate TX state counter at 2B50…2B9C selects 11 or 200 depending on mode. TX state had already reached 2 at 97.5 ms. That counter does not explain the final delay.

| 2016 hold | Clear site | First observed clear (ms) | Associated operation |
|---|---|---:|---|
| GP−7E61 | 6B60 | 202 | Filter |
| GP−7E65 | 6BE0 | 213 | Antenna helper |
| GP−7E62 | 8EF4 | 224 | Earlier pass through placement helper |
| GP−7E64 | 91C8 | 235 | Inductance |
| GP−7E63 | 8C74 | 246 | Capacitance |

The foreground sequence at 12404, 12418 and 12420 invokes 8EF8, 91CC and 8FA8. In the last routine, 90D4 calls 8BF8. That helper finishes the capacitor count wait and clears the last outstanding hold. Then 90DC calls 8E7C for placement. Its write at the call around 8EC0 is followed by a ten-count wait at 8ED8 → 1F18. The helper clears GP−7E62 again, but that byte was already zero. No fresh hold covered the final wait.

At 246.500 ms the sampled PC is 1EEC with return address 1F3C inside that wait. The interrupt has already changed RF1. This separates a foreground delay from a genuine interlock. The 460 µs is the observed remainder of the interrupt period. Other phases could leave a different margin.

**Implication for replacement firmware.** Keep the inhibit asserted until the last relevant contact command has settled and RF absence is verified. Do not use the measured 460 µs as a relay specification. RF1 is a digital request. The analog circuit, protection inputs, actual coil movement, RF drive and time to recover gain remain separate variables. These simulations cannot establish that the original amplifier switches under load or that any physical switching interval is safe.

## Feedback through the PA with bias withdrawn

The [2K drawings, page 7](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) show TR2 pins 1 and 4 on the two drains, 2 and 3 joined at the feed and a path through 5 and 6. R24 and R27 connect opposite ends of the TR1 secondary to that path through zero-ohm links and L3/L4 marked short circuit. Their combined resistance is 30 Ω. The symbol does not establish the effective turns ratio or fitted population.

The [new differential model](../c-lab/pa_feedback.py) separates TR1 secondary, gates and drains. Each gate bank is 15 ∥ 15 ∥ 15 ∥ 10 = 3.33 Ω. The two banks span a 141 nF capacitor bank. Gate coupling is 94 nF per side, output coupling and return are 124 nF per side, C8 is 150 pF and C16 is omitted. The [previous analysis](ALC-FEEDTHROUGH.md) gives the device capacitance assumptions. Feedback current is (Vsecondary − n × Vdrains)/(30 + jωLleak). The solver checks real power balance including damping and feedback resistors. Open removes the branch. Zero coupling leaves its resistive load.

| Signed effective ratio | Model output at 8 W available input, 7.140 MHz, 6/12 Ω ports, ideal magnetics |
|---|---:|
| Open | 0.071 mW |
| 0 | 0.058 mW |
| 0.25 | 34.6 mW |
| 0.5 | 121.9 mW |
| −0.5 | 122.6 mW |
| 1 | 313.6 mW |

[252 replay cases](rf-study/feedback.csv) cover six original 2K traces, three effective loads, seven coupling cases and two illustrative magnetic models. The second adds 100 nH series leakage and 1 µH shunt magnetizing inductance. At the simulator's arbitrary 0.1 W event threshold, 22 runs flagged no contacts, 110 flagged two and 120 flagged eight. The replay includes modeled gain recovery and uses the coarser stock route records. These counts are sensitivity results, not failure probabilities. Transformer data, nonlinear device behavior and the six-module combining network remain unverified. No default physical coupling was inferred.

## Replacement tuner and radio transactions

The [pulsed C search](../c-lab/scalar.c) first measures the settled route under supervision. After the usual detector checks, a reflected/forward amplitude ratio at or below 0.0476 (about 1.10 SWR) ends the search without changing a relay or rewriting memory. This decision uses a single 60-sample acquisition. For a close rechecked candidate at or below 0.0700 the search skips the coarse local round and tries C−4, L−1, C+4, L+1 before diagonals. The non-pulsed search retains the old order.

| Load | Pulses before → after | Command events before → after | Search time before → after | Final simulated SWR |
|---|---:|---:|---:|---:|
| TR0003 21.010 MHz | 19 → 8 | 77 → 27 | 1901 → 777 ms | 1.0610 |
| TR0003 21.126 MHz | 14 → 8 | 56 → 32 | 1401 → 777 ms | 1.0961 |
| Synthetic 50 Ω, 14.050 MHz | 6 → 1 | 28 → 0 | 601 → 77 ms | 1.0224 |

[Before](rf-study/loadmatrix.csv) and [after](rf-study/revised.csv) agree on all 144 completion classifications. 94 returned to standby (93 saves, one already matched), 50 faulted without saving. The four higher 15 m samples from 21.242 to 21.416 MHz still faulted. The comparison spans two frequencies across 37 profiles plus additional loads on one profile. The final SWR is computed on the resulting network, including when nothing was saved. A separate repeat test retained a previously tuned nonzero route and revision. [222 pulse trials](rf-study/revised-pulse.csv) and [35 latency trials](rf-study/revised-radio.csv) kept their expected outcomes.

The [offline host controller](../c-lab/radio_transaction.py) snapshots settings, prepares the virtual radio, checks readback and waits for explicit launch. The replacement C pair controls pulse requests and checks detector input, isolation and quiet intervals. The host tracks ownership, cancels queued starts and waits for quiet before restoring only unchanged temporary values in reverse order. An operator edit takes precedence. Lost communication during TX can leave the virtual carrier present until reconnection. The host cancels tuning and only releases its own TX after control returns. A rejected release remains unresolved.

| Virtual radio | Model behavior | Nominal transaction |
|---|---|---:|
| IC-7300 | CI-V level and mode, AM carrier, 1C 00 keying. Linear level conversion is illustrative | 686 ms |
| FTDX10 | PC and MD0 changes, TX command and local ownership | 686 ms |
| TS-590SG | TX2 with a separate preset, RX release. Normal power is preserved | 616 ms |
| Flex host | Separate tune power and tune state through semantic host operations | 656 ms |

[Transaction results](rf-study/transactions.csv) cover 148 nominal combinations of four models and 37 replacement profiles at 14.050 MHz, plus 27 adverse cases on one profile. Nominal runs saved once. No adverse run saved. All preserved expected settings including operator edits. No modeled carrier coincided with moving contacts in those cases. Adverse cases cover pending and active link loss, existing and competing manual PTT, refusal, delay, external edits and a 10 W Kenwood preset. The normal preset fixture is 5 W. Each exchange costs an assumed 10 ms, or 80 ms in late trials. Times include preparation and restoration and exclude the final 350 ms persistence check.

See [radio references](ALC-FEEDTHROUGH.md) for capability boundaries. Commands and replies are illustrative log entries generated from in-memory state. These are behavioral models with direct access to ownership, queue cancellation and state. They cannot establish real CAT readback, radio latency, carrier accuracy or cancellation of an already transmitted command. No physical port, amplifier or transmitter is involved.

## Reproduction

Use the native simulator environment with the repository root on PYTHONPATH, the C toolchain installed and absolute paths for the private firmware directory and output directory. Only the stock capture needs original images. The regression test compares the two published captures.

~~~sh
python fast_blocks.py
python experiments/bias_diff.py "$FW" "$OUT/bias-diff.csv"
python -m unittest test_bias_diff
cd c-lab
python -c "from build import build; build(watch=True)"
python pa_feedback.py ../hardware/rf-study/rf-live.csv "$OUT/feedback.csv"
python pulse_loads.py "$OUT/revised.csv"
python pulse_trials.py "$OUT/revised-pulse.csv"
python radio_latency.py "$OUT/revised-radio.csv"
python transaction_trials.py "$OUT/transactions.csv"
python -m unittest test_pa_transaction
~~~
