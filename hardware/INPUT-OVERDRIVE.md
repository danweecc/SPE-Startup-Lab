# Does input power alone trigger the stock overdrive alarm?

[Web Lab](../docs/WEB-LAB.md) · [Input wiring](INPUT-SENSING.md) · [RA14 timing](PROTECTION-TIMING.md) · [Prior stress tests](../docs/AUTO-ATU-STRESS.md)

## Result

CPU1 stayed in OPERATE with the input peak detector at full scale and RA14 inactive in every admitted case. With AN4 at zero and RA14 held low it withdrew RF1 permission and left OPERATE. The experiment found no additional AN4-only shutdown threshold. It does not rule out other alarm paths, special modes, different bands or different physical comparator settings.

| Firmware family | Builds | Distinct admitted build, identity and level cases |
|---|---:|---:|
| 2K-FA | 6 | 54 |
| 1.3K-FA | 13 | 165 |
| 1.5K-FA | 13 | 111 |
| 1.5K Taurus | 4 | 18 |
| 1K Taurus | 1 | 2 |
| Total | 37 | 350 |

[Primary traces](../evidence/stock-an4.csv) and [additional LOW cases](../evidence/stock-an4-low.csv) cover 118 board identity pairings. March 2025 Taurus 28_03_25_A_T.pk4 with ID 62 displayed Wrong Firmware before keying. Its three trials are excluded. The other 117 include all 37 builds. The POWER key cycles through MID twice on some builds. Counting each combination once gives 116 three-level pairings and one HALF/FULL pairing. The EEPROM identity is a simulator input and does not establish the presence of an FCC attenuator.

CPU1 and CPU2 executed original code with synthetic EEPROM and ADC inputs. At 40 m on IN1, a checkpoint 140 ms after keying was replayed twice. Both runs used AN0–3 = 180, 8, 180, 8. In the first, AN4 stepped through 0, 200, 400, 600, 800 and 1023 for 270 ms each except the final 1300 ms. Peak and mean RAM slots tracked every value. In the second, AN4 remained zero and /PW_IN_PROT stayed asserted for 1300 ms. The CSV fault field samples bit 1 at each endpoint. The bit may already be cleared by the standby transition. See the separate [time-resolved trials](reset-study/protection-windows.csv) for assertion timing. The sweep does not measure alarm log retention.

## Instruction trace

[Per-build offsets](../evidence/stock-an4-sites.csv) are application-relative, RAM values are offsets in data memory. The scanner follows GP-relative halfword loads of the acquisition slots and the add and store into a word accumulator. It counts direct word reads of that accumulator. Indirect pointers and alternative representations remain outside this scan.

* June 2026 V3 pk2 reads mean RAM 0x362 at +0x165BC, adds at +0x165D4 and stores to RAM 0x490 at +0x165F0. Direct reads are the previous sum and the halving operation. The latter loads at +0x1663C, shifts at +0x16650 and writes back at +0x1665C. The nearby 0x1A and 0x15 comparisons operate on forward channels, not AN4. The 31 non-2K images all have two direct accumulator loads and no direct peak-slot halfword load.
* In 13_08_20_D.pk1 the mean at 0x300 enters the sum at 0x3A4. The read at +0x7594 feeds scaling by 10000/310 and squaring. The direct peak read at +0x7878 feeds multiplication at +0x78A8. All six 2K images have four direct sum reads and one peak read. This agrees with the [2K gain display tests](ANALOG.md). No tested level turned either value into an independent drive trip.
* The separate [digital input path](PROTECTION-TIMING.md) qualifies a sustained active-low report. Varying power level can change the P0 ALC reference and available output headroom even when the drive fault input behaves identically.

## Web RF circuit estimates

The [2K drawing](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), sheet 15, marks TP15 at 1.95 V and 85 W. R17 = 2.15 kΩ and R20 ∥ R21 = 3.83 kΩ ∥ 2.15 kΩ give about 1.95 V from 5 V. D11 has an estimated 46.3 µs falling time constant. The separate AN4 peak model uses 220 ms. The simulator cannot resolve the short detector transient within a 500 µs step.

U28 uses R18 = 4.02 kΩ and R14 ∥ C7 = 1 MΩ ∥ 10 nF. The model uses a 10 ms feedback time constant and an assumed 11.5 V upper rail. The fast bias inhibit uses the envelope threshold directly. For the digital report, D1 charges C1 (470 nF). D2 clamps U23A near 5.1 V. Above the clamp knee the nominal decay through R1 is 0.47 ms. Below it R1 + R2 give 2.679 ms. U23A uses illustrative 1.41/0.85 V Schmitt thresholds from the [Nexperia 74HCT14 table at 4.5 V](https://assets.nexperia.com/documents/data-sheet/74HC_HCT14.pdf#page=7). The drawing supplies 5 V. Actual charging current, saturation recovery and logic thresholds are unknown. A 40 ms, 95 W synthetic pulse produced a report at the first 0.5 ms sample and released at 46 ms. This estimate is distinct from the stock qualification timer. The 85 W reference is a proxy on smaller models. Never use these values as real drive limits.

## Try the response model

In the simulator, select a matched load, RF and PTT. Choose **ALC cable**, enter an ALC delay and set the optional **Key-down spike**. Release before changing the stimulus. The displayed input is the exciter model output. P0 and RG0/RG1 select the existing feedback model. Delay gates feedback after key-down. It uses a synthetic 10 dB/V response and a rectangular overshoot. A cable cannot reduce power if firmware does not route ALC to that input.

[Stock ALC replay](../evidence/web-rf-response.csv) used 60 simulated watts on IN1, 3 ms delay, default power and a 900 ms sample. With the cable open all 37 retained 60 W. Connected results ranged from 23.19 to 47.90 W. At the June 2026 1.3K LOW setting both readings reached the 500 W model ceiling even though ALC reduced drive. This is a useful example of why ALC and PA saturation need independent controls.

[Web RF implementation](../simulator/web_rf.py) applies P = linear / (1 + (linear / knee)^6)^(1/6). Estimated LOW/MID/MAX knees in watts are 800/1100/2000 for 2K, 500/900/1300 for 1.3K and 500/1000/1500 for both 1.5K families. HALF/FULL uses 500/1000. These are simulation assumptions, especially the 2K values approximated from voltage ratios. Standby bypass is unity gain. The optional supply fixture can constrain output further. The graph scales automatically. Some detector channels reach 1023 before the modeled PA saturates. Look for the ADC warning and distinguish model output from the firmware meter. AUTO tuning probes keep their separate calibrated search fixture.

## UART and browser costs

[Six-second comparison](../evidence/web-uart-profile.csv) on the June 2026 V3 pk2 AUTO profile, 50 tuning pulses per run. The untimed controls isolate cost. Normal timed tests retain 125 µs scheduling subdivisions.

| UART timing | Traffic | SPE-dash panel | Speed |
|---|---|---|---:|
| Off | Off | No | 1.025× |
| Off | On | No | 0.991× |
| On | Off | No | 0.826× |
| On | On | No | 0.697× |
| On | On | Yes | 0.624× |

The [browser run](../evidence/web-panel-profile.csv) delivered 330 frames including warmup. A [separate instrumented run](../evidence/web-uart-cost.csv) recorded 132,990 Unicorn starts, 154,763 interrupt drain calls and 360,052 run.py I/O callbacks. Inclusive times overlap. Timing alone has a measurable cost because the scheduler subdivides even idle serial periods. Reducing host transitions while preserving guest deadlines is a better target than dropping UART timing. Browser automation and host load affect these single-run figures.

## Reproduction

Use the native simulator environment and local firmware library. From c-lab with simulator and experiments on PYTHONPATH run the following commands.

```sh
python stock_an4.py
python stock_an4.py --low
python check_stock_an4.py
```

From the repository root run the following tests. The browser profile needs Chromium, Playwright and a sibling SPE-dash checkout.

```sh
python tests/web_rf_response.py
python tests/web_overdrive.py
python tests/web_auto_overdrive.py
python tests/web_standby.py
python tests/web_selector.py
python tests/web_uart_profile.py
```
