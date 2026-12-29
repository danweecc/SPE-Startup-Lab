# Input overdrive and AUTO under load

[Web Lab](WEB-LAB.md) · [Input schematic trace](../hardware/INPUT-SENSING.md) · [Stock protection timing](../hardware/PROTECTION-TIMING.md)

## Amplifier and input model

In Web Lab load a package, leave power off and select **PA VERSION**. The board determines the available profiles even if the firmware model differs. The 1.3K choice survives power cycles within the session. Other models show their single reference. A signal request cannot override gain.

| Hardware | Browser gain | Basis |
|---|---:|---|
| 1.3K-FA standard / EU | ≈23 dB | Estimate from the reported 8 dB input pad difference |
| 1.3K-FA FCC | 15 dB | [SPE version information](https://www.spetlc.com/en/features-3kfa.html) |
| 1.5K-FA | 15 dB | [SPE rated maximum](https://www.spetlc.com/images/download/1.5K-FA/User.Manual.EXPERT.1.5K-FA-EN-rev.3.2.Third.Series.pdf#page=58) |
| 1.5K Taurus | 15 dB | [SPE manual](https://www.spetlc.com/images/download/1.5K-FA_Taurus/User.Manual.EXPERT.1.5K-TAURUS.EN-rev.1.0.pdf#page=59) |
| 1K Taurus | 15 dB | [SPE product information](https://www.spetlc.com/en/products/expert-1-0k-taurus-uk.html) |
| 2K-FA | 14.5 dB | [SPE manual](https://www.spetlc.com/images/download/2K-FA/EXPERT2K-FA-EN-rev.1.1.pdf#page=50) |

The [updated PA and ALC model](../hardware/INPUT-OVERDRIVE.md) applies gain followed by a level-dependent saturation curve. At 1 W that gives about 200 W versus 32 W on the two 1.3K profiles. Standby bypass has unity gain. These are reference values. Real compression, per-band response, ALC and power-level headroom require separate characterization. The reported third-series output flatness of ±0.5 dB on HF and ±0.8 dB on 50 MHz does not specify a gain curve or protection threshold.

### What the drawing establishes

On the [2K-FA drawing](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) pages 31 and 15, TR1 samples the selected input before K3. D11 supplies the fast envelope. U28 compares against TP15 marked 1.95 V and 85 W. D7 reaches the bias circuit and a separate conditioned path reports /PW_IN_PROT to CPU1 RA14. The AN4 meter uses a separate peak stage. A downstream pad changes PA excitation without changing the upstream sample. An 8 dB pad would change power by a factor of 6.31 at its output. Multiplying or dividing the 2K threshold by that factor would require evidence about the pickup, reference and detector on the other board.

The browser uses an 85 W nominal envelope threshold and a separate conditioned RA14 model as a **simulation fixture** for all models. Only the 2K drawing supports that nominal reference. No per-region or LOW/MID/MAX thresholds have been established. A suggested 20 W drive ceiling cannot be used to calibrate U28. Replacing the proxy requires board-specific detector transfer and comparator reference information. Never use these tests as operating limits or reproduce them on equipment.

### Reproduce in the simulator only

Select a matched load and input 1, then enter OPERATE. Enable RF and PTT. Set 1 W drive with a 95 W key-down spike for 40 ms and transmit. The pulse is rectangular, quantized to 0.5 ms and begins with the signal request. **OVERDRIVE SEEN** retains a comparator observation until the next signal or boot. This is separate from the guest LCD alarm. Release and repeat with a sustained 95 W simulation signal. The web comparator only monitors keyed operation on the selected input. The original test used an instantaneous comparator. The new circuit model estimates pulse stretching and exciter response. Neither has been measured.

[Stock results](../evidence/web-overdrive.csv) at 7.140 MHz showed all 37 builds in OPERATE after the short spike. With PTT held, increasing drive to 95 W led all 37 to leave OPERATE within the 2.2 s observation. 33 displayed INPUT OVERDRIVING at one or more samples. The September and December 2020 builds for both 1.3K and 1.5K ended on the standby screen without that text at the sampled times. The warning column covers six samples, the LCD column only the final sample. Alarm log persistence was not tested. [SPE describes the serious alarm](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.0.Second.Series.pdf#page=57). A rapid bias cut and a later qualified firmware warning can coexist.

AUTO latched drive fault bit 0, withdrew its supply request and entered FAULT on all 37 profiles. A standby control with the same simulated drive did not trip. AUTO uses its own fault policy. Mixed pairs remain receive-only.

## Timed AUTO stress

The [matrix](../evidence/web-atu-stress.csv) runs replacement CPU1 graphics and CPU2 radio on each board profile. Each baseline has 600 ms warmup and 10 s timed operation, five alternating complex loads at 14.050 MHz, two 9600 baud CI-V streams at 50 frames/s each and 115200 baud telemetry at 50 requests/s. UART timing uses 125 µs subdivisions. The six-worker run tests correctness under load.

* 296 multi-pulse searches completed with 2,960 probe pulses and 296 commits.
* Three independent replays per profile asserted drive, SWR or both for 4 ms at the highest interrupt-count 5 ms window with RF requested in the first search. The peak was 122–137 interrupts across both processors.
* All 111 latched the expected bits and withdrew probe requests within one 0.5 ms step. Modeled probe RF ceased within 1 ms. Complete fault telemetry arrived in 20–21.5 ms. No probe restarted or EEPROM byte changed during the observation. PA inhibition was already active during probing. This test cannot measure active PA shutdown latency.
* Including warmup and fault replays, 29,390 valid responses and 49,900 CAT cache checks produced no observed misses, sequence errors, sampled backlog, watchdog trips, LCD overruns or modeled relay overlaps.

[Single worker](../evidence/web-atu-single.csv) achieved 0.788× real time. [SPE-dash browser run](../evidence/web-atu-panel.csv) achieved 0.600× over 30 simulated seconds on the June 2026 1.3K profile. Playwright delivered decoded UART frames to the sibling dashboard panel via browser messages. It rendered all 1,530 frames including warmup, with 1,144 tuning frames. 23 searches completed and one remained active at cutoff. The 95th percentile wall time per 20 ms block was 43.2 ms. Browser automation overhead is included. This measures one panel and host, without a physical serial adapter.

Run from the repository root with the native backend, both AUTO programs built, the firmware library installed and Playwright Chromium available. The panel test needs a sibling SPE-dash checkout.

```sh
python tests/web_overdrive.py
python tests/web_auto_overdrive.py
python tests/web_selector.py
python tests/web_atu_stress.py --all --seconds 10 --out evidence/web-atu-stress.csv
python tests/check_web_atu_stress.py
python tests/web_atu_stress.py --seconds 10 --out evidence/web-atu-single.csv
python tests/web_atu_panel.py 30 evidence/web-atu-panel.csv
```
