# CPU1 scheduling, RF model and switching interlocks

[Subsequent implementation of INT3/4 and history](INTERRUPTS.md) | [Earlier bias and input relay study](BIAS-37.md) | [Unified simulator](UNIFIED.md)

All times are from the simulator. Use these results to test software only. RF extinction, contact timing and external pin functions have not been measured. The 37 profiles include the 1K Taurus and exclude the original 1K-FA.

## Why the 2022 PK2 can switch late

CPU1 offsets below refer to 21_09_22_A_V3.pk2. Input 1 stays keyed while the virtual counter changes from 14.060 to 7.140 MHz. ADC inputs are held constant in the original firmware experiment. The phase test changes only the initial 750 ms dwell.

* At +0x39A0..39B8 the acquisition counter at GP-0x7FEE decrements. On expiry the code averages accumulated samples with divisor 0x60, reloads 96 at +0x39F8 and posts event 2 at +0x3A84. Event 2 dispatch at +0x19768 calls a series of routines including display work. This explains the 96 ms repetition in this fixture.
* The switch timer chooses 160 or 60 half-ms ticks at +0x2BD4..2BE8. The observed 160-tick path lowers RA7 at +0x2C34 and decrements GP-0x7F50. It calls the RF1 high path at +0x2C64 after 10 ticks, then posts event 3 at +0x2C78 after 20 ticks. The conditional RF1 restoration at +0x2CB4 occurs with 10 ticks left. RA7 rises at +0x2D08 on expiry. The restore path checks mode flags but does not wait for an event 3 completion acknowledgement in this sequence.
* The ring at RAM +0x508 has 64 two-byte entries. Enqueue at +0x1818 and dequeue at +0x1884 use GP-0x7F6B and GP-0x7F6C. The event 3 dispatch passes +0x18CA4 to +0x192E8. The filter call is at +0x192F4. Corresponding expander writes occur at the simulated I2C service site +0x1BD50.

| Observation in ms | Initial dwell 750 | Initial dwell 766 |
|---|---:|---:|
| Event 3 pending | 102 | 99.5 |
| First changed filter output | 192 | 108.5 |
| RF1 returns low | 167 | 164.5 |
| RA7 returns high | 172 | 169.5 |

At 102 ms the queue contains 3 and 9 with 2 most recently dequeued. At 190 ms it still contains 3, 9 and 26. During that period the LCD write count increases from 15,776 to 16,797. At 192 ms event 3 has left the queue and the timer has expired. Compare queue.csv with sites2.jsonl. GPIO and I2C callbacks occur at slice start, so the sampled values at slice end are 0.5 ms later. Neither LCD duration nor real-time execution rate is calibrated against the original board. The queue and timer are independent in the guest, but the frequency of late service on physical equipment is unknown.

## Differences across releases

The offset sweep tests 16 phases from -112 through +128 ms in 16 ms increments on the 14 profiles with RA7 transitions. The other 23 profiles are included in the wider replay. Open phase.html for the complete matrix. The three exceptional 2022 samples were at -96, 0 and +96 ms. Counts are observations, not probabilities.

| Profiles | RF1, RA7 and CPU2 RF0 during routing |
|---|---|
| September 2022 PK2 | 13 high/low/low and 3 low/high/low |
| Sep 2023, Jul and Oct 2024 PK2, Jan 2024 PK3, May 2024 PK4 | All 80 low/low/high |
| Mar and Apr 2025 PK4 | All 32 low/high/high |
| Jul 2025 PK3, Apr 2026 PK2 and Jun 2026 PK2/3/4/5 | All 96 high/low/high |

The 2023 and 2024 PK2 samples extend the RA7 interval to 250 ms while RF1 still restores early. The two 2025 Taurus samples show why an RA7-only check is insufficient. Both levels return before routing, but RF0 is high. By April 2026 the tested PK2 holds RF1 high for 245 ms. The exact intervening revision and physical effect of these outputs remain unknown.

## Interrupt capability

The [2K drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) pages 15 and 18 identify CPU1 as PIC32MX360F512L-80. The [Microchip family data sheet](https://ww1.microchip.com/downloads/en/devicedoc/61143h.pdf#page=8) maps /PW_IN_PROT on RA14 to INT3 and /SWR1_PROT on RA15 to INT4. IEC0 bits 15 and 19 enable these inputs. CPU2 RA14 has another function.

check_extint.py accumulates the bitwise OR of CPU1 IEC0 at each 0.5 ms boundary for 2200 ms startup, 500 ms after CAT, 700 ms keyed with virtual samples and 300 ms of a forced drive trip. All profiles returned 0x18000021 in every interval. Neither external interrupt was enabled at a sampled boundary. This does not exclude very short enables, timer-driven sampling or other modes.

For a future replacement use immediate edge capture plus level checks at initialization, rearming and before state changes. Record both causes and a timestamp independently of the display queue. Acknowledge only serviced sources, retain latched causes until explicitly handled and qualify recovery outside the ISR. Do not move display work, EEPROM or relay sequencing into an interrupt. Keep analog protection independent. This revision tests the existing level checks and does not implement INT3/4 delivery.

## Simulation and limits

rf_path.py replays stock signals through input and output contacts, a PA gain and decay model, filter loss and an ATU incident-power estimate. It uses the existing radio ALC model, independent comparator and bias gate, and the existing contact model. Defaults are 5/3 ms operate/release and 1 ms bounce, 50x gain, 400 W ceiling, 0.97 filter transmission, 1.5 ms power decay, 30 ms supply decay if commanded off, comparator conditioning 2 ms and hold 5 ms. The scenario threshold of 0.1 W is illustrative. Supply stays available in the replay because the meaning of RF0 is uncertain. RA7 and RG14 are recorded without assuming they cut power. The filter model has no frequency response. The monitor uses incident power, not contact voltage, and does not estimate arc damage.

The stock study is a read-only replay. The gap, mismatch and ALC variations change the modeled envelope without feeding new samples back to the recorded application. The independent replacement run executes both guests with live feedback. It deliberately defers keyed rerouting until release and applies only the latest route. It is not a latency or safety comparison between equivalent physical hardware. The replacement uses its existing virtual PA, detector and ATU model with a single conservative PA envelope for the switched bank. The detailed input and output relay model is confined to the stock replay.

* stock-current.csv records 5,308 changed contact commands across scenarios. 76 first exceeded the illustrative threshold during subsequent movement rather than at the command sample. Excluding KIN and K_OUT, 18 of 37 control traces flagged at each transition with 8 W and the connected model. This result is sensitive to unverified inhibition paths, contact assumptions and residual decay.
* The replacement C state machine now waits for prior bank motion before advancing. Virtual register 96 bit 0 is contact feedback, bit 1 is residual RF after PA inhibition. PTT and forward ADC checks remain. A stuck feedback condition times out. The application continues to inhibit physical PA permission. The dashboard displays the envelope and overlap count. The analog comparator model continues monitoring keyed drive after the bias gate opens.
* current.csv contains 185 independent replacement trials. Each starts at 14.060 MHz and changes to 7.140 and 7.160 under the same keying. Cases cover 8 W steady, a 120 ms drive gap per stage, 65 W with slow ALC, and separate 50 ms protection pulses at +50 ms of the second change. The replacement uses a fixed illustrative ALC code 49 and stops the run 200 ms after release. The original fault recordings retain the longer 1900 ms observation. CPU permission and virtual EEPROM revision are checked separately.
* The conservative hold can interrupt service and skip intermediate routes. No real amplifier should rely on the modeled quiet threshold, on the assumed relay delays or on the existence of an ALC cable.

## Reproduce

Run from c-lab in the existing lab environment. Create OUT first. IMAGES is the private directory. The replay needs the original routes.jsonl from the previous study or the first command below.

```text
python bias_probe.py IMAGES OUT/routes.jsonl 5 control drive swr drivepulse swrpulse
python phase_trace.py IMAGES OUT/sites2.jsonl
python bias_phase.py IMAGES OUT/sweep.jsonl --all-ra7
python phase_report.py OUT
python check_extint.py IMAGES OUT/extint.csv
python path_study.py OUT/routes.jsonl OUT/stock-current.csv
python route_compare.py OUT/current.csv 6
python -m unittest test_rf_path test_interlocks test_replay test_unified
```
