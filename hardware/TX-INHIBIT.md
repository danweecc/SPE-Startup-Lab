# Transmitter inhibit during switching and protection

[1.5K-FA CPU2 release logic, the 2020 gap and filter timing across 13 builds](auto-normal/CPU2-INHIBIT.md)

[CPU2 hang tests, framed SPI2 and guest watchdog lockout](CPU2-HANG.md)

[PTT overlap and SO2R](PTT-OVERLAP.md) · [Input selection and inhibit timing](PTT-SELECTOR.md) · [Filter writes, RA7 and cooling](BOARD-EVENTS.md)

[Rapid PTT re-keying, CPU2 countdown and transfer commands across 37 builds](PTT-REKEY.md)

[37-build table](inhibit-study/summary.csv) · [Bias circuit and initial 0x30 tests](BIAS-READINESS.md) · [Hardware index](README.md) · [Replacement SPI and PA model](../c-lab/SAFETY-LINK.md)

**On these original applications the CAT inhibit outputs primarily select the exciter and control key-up. They did not provide a general RF mute around relay changes.** An amplifier can withdraw its own bias while the exciter still has permission to transmit. This is evidence from a simulator, not a measurement of relay contacts, RF voltage, analog protection or safe switching intervals.

[Stock CPU1 release timers and standby exceptions across all 37 builds](../docs/RELEASE-TIMER.md)

## Reading the table

Values are sequences of sampled CPU2 RB15:RB14 states in decimal. For example, 31 means 3 then 1. A dash means no trial. The 2011 [2K-FA drawing](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), pages 21, 25 and 26, crosses the internal signal names. RB15 drives the CAT1 circuit and RB14 drives CAT2. This physical interpretation is provisional on other boards.

| Value | CAT1 | CAT2 |
|---|---|---|
| 3 | inhibited | inhibited |
| 1 | released | inhibited |
| 2 | inhibited | released |
| 0 | released | released |

Bias columns are raw CPU1 RF1. A 0 requests bias, a 1 withdraws it. RF0 is CPU2 supply control with model-dependent polarity. KIN and K_OUT are relay commands. In the raw CSV, x20/x21/x22 are expander command words with K_OUT removed from x21. M30 counts type 0x30 messages within the phase. The first sample is 0.5 ms after each phase begins, so a change can occur between the end of one phase and the first row of the next. No pulse shorter than the sample interval can be ruled out.

## Observed stock state transitions

[Routing, ATU and SO2R traces](inhibit-study/routes.csv) · [Settled PTT and fault controls](inhibit-study/checks.csv) · [Input, power and additional key tests](inhibit-study/extra.csv)

| Event | Observation |
|---|---|
| STANDBY, input 1 | State 1. The selected radio remains available for bypass |
| Enter OPERATE in receive | 1 → 3 in all 37. Selecting input 2 in OPERATE receive retained 3 |
| PTT after settling | 3 → 1 on input 1 or 3 → 2 on input 2 in 33 builds. Four remained at 3 despite a bias request |
| Both PTTs after keying input 1 | Input 1 retained on 33 builds. Four remained at 3 |
| Release only input 1 with input 2 still held | Both initially inhibited. 32 released input 2, four kept both inhibited, 16_03_16_A_3s.pk1 returned to 1 in this trial |
| PTT released in OPERATE | Both inhibited by the first sample of the counter release on all 37 |
| Manual antenna change in receive | 35 changed expander words with both inhibited. No change seen on 17_05_11_A.pk1 or 16_03_16_A_3s.pk1 |
| ANT during PTT | No changed routing words on any build in the 650 ms observation. Three late releases overlapped this window. The key cannot be credited with an actual antenna transition |
| POWER or input key during settled PTT | No extra inhibit transition in the extra trials. Test of the key, not proof a new selection took effect |
| Counter 14.060 → 7.140 MHz during PTT | All 37 changed routing words. No inhibit edge. State 1 on 33 and 3 on four |
| Counter 7.140 → 7.160 MHz | Same inhibit result. 36 changed expander words. No changed word for 08_06_26_A_T.pk5 |
| Standby TUNE with synthetic RF | All 37 kept CAT inhibit state 1 through arming, the 1550 ms stimulus and signal loss. Separately, [seven builds requested RF1 low with KIN and K_OUT both low](SWITCH-AUDIT.md). 36 had at least four distinct x20/x21 pairs. 17_05_11_A.pk1 had less activity |
| TUNE key from OPERATE | Both inhibited during the key window. During subsequent PTT the usual 33/4 split appeared. These traces alone do not prove an automatic search began from OPERATE |

The manual band key with CAT configured did not establish a band change. The frequency-counter runs provide the interband evidence. For the 7140 phase, 36 builds withdrew and restored the bias command inside 850 ms. 17_04_20_A.pk3 restored it in the following phase. Twelve dropped KIN at some point and 13 changed RF0. These are overlapping groups. The optional external inhibit stayed constant through the switching window.

### Example, June 2026 V3 1.3K-FA

With PTT already held, elapsed time from changing the simulated counter to 7.140 MHz was 92.5 ms to RF1 high, 93 ms to RF0 high, 222.5–244 ms for observed expander changes, 337.5 ms to RF1 low and 471 ms to RF0 low. The CAT inhibit state stayed 1 for the entire interval. The detector and counter inputs were imposed independently of those commands. This is one phase alignment and EEPROM fixture.

### Protection while keyed

Use the checks file for the following comparisons. These runs allow 600 ms for PTT to settle before injecting a single event and observing for 1650 ms.

* **Input overdrive pin:** all 37 withdrew bias. The 33 already in state 1 stayed there. The other four changed from 3 to 1 at 364 ms. All ended with the selected CAT path released.
* **SWR pin:** 35 withdrew bias. 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2 kept RF1 low. The four initially at 3 changed to 1 at 334 ms. This pin injection does not model the independent comparator clamping the physical gate.
* **Existing drive fault before PTT:** in the extra trials all 37 sampled RF1 high, then low, then high, and the inhibit field moved from 3 to 1. This is a reason to model the hardware override independently.
* **SPI disconnected while keyed:** all 37 retained their previous inhibit field and RF1 low for the tested interval. No conclusion about longer watchdog timeouts follows.

A return to the standby-style mask is compatible with bypass. It is not proof of RF silence. Separate overdrive and SWR responses also depend on model, detector inputs, duration and startup state.

### SO2R and input handover

> See the [later verified antenna comparison](PTT-OVERLAP.md) before interpreting these earlier configuration probes.

The [follow-up study](RF-ROUTING.md) uses SET, SAVE and a fresh boot to verify the checkbox. The results below describe the earlier synthetic configuration.

The separate so phases set the SO2R policy bytes in synthetic EEPROM on 32 candidate layouts. They ran PTT1, both, PTT2 only, neither, INPUT, then PTT2. After releasing PTT1 while holding PTT2, 15 ended at 3, 14 at 1 and three at 2. Those three were 13_08_20_A.pk1, 13_08_20_D.pk1 and 08_06_26_A.pk1. After the explicit INPUT key and PTT2, 25 showed 3 → 2 and seven stayed at 3. Three early pk3 cases did not request bias on the first PTT. These are configuration probes. Menu acceptance and actual SO2R wiring were not independently verified. Do not assume a universal handover rule.

## The four missing releases

30_09_20_D and 02_12_20_C on **both pk2 and pk3** share a byte-identical CPU2 application with 17_04_20_E.pk3, 09_03_21_A.pk2, 09_04_21_B.pk3 and 13_05_21_A.pk3. Those four comparison builds send the release message normally.

In the September and December 2020 CPU1 timer paths, the countdown ends with a conditional local call at +2DC8 and flag housekeeping. The priority enqueue of 0xC0000000 is absent there. In March 2021 pk2 and April 2021 B pk3, +2DBC/+2DC8 load the value and +2DCC calls the priority queue at +1970. In May 2021 pk3 the corresponding call is +2E08. The earlier April 2020 E pk3 already had the call at +2CD4. This is a revision difference, not a new capability unique to 2021.

In the four affected builds both outputs remained inhibited for 300 ms of PTT. In a separate simulated control, replacing one idle receive slot with the observed type 0x30 word produced the expected input-specific release on the next sample in **all eight** input trials. CPU2 could handle the message. We cannot infer why CPU1 omitted it or whether the physical connectors on those units were populated. There is no evidence here for a compensating release via another tag during ordinary PTT.

## Which cables carry inhibit?

The SPE Expert 1.3K-FA second-series [English manual](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf) separates CAT data, optional control connections and transmit inhibit. Page numbers below refer to the 91-page 1.3K and 1.5K copies examined. The 2011 2K issue 2 discusses inhibit on pp. 41–42, and the 93-page 1.5K Taurus manual on pp. 48–49.

| SPE connection example | Signal carried | Inhibit in that diagram? |
|---|---|---|
| Icom CI-V, pp. 39–40 | CI-V and optional query interface | No. The TX interface there sends data |
| Kenwood, p. 41 | RS-232 or TTL CAT | No |
| Yaesu, p. 42 | RS-232 or TTL CAT | No |
| Band data, p. 43 | Four band lines and ground | No |
| Ten-Tec, FlexRadio, Elecraft, p. 43 | RS-232 CAT | No |
| ALC and relay, p. 46 | Analog ALC and keying | No |
| Dedicated inhibit, pp. 47–48 | TX-INH or /TX-INH | Yes, as a separate optional connection |

The 2K drawing labels DB15 pin 12 TX_INH and pin 2 /TX_INH. SPE describes complementary positive and open-collector outputs. This is a document inventory, not a wiring recommendation. A brand, a CAT setting or functioning serial data cannot identify the actual cable or radio capability. The Flex power-setting example is separate from transmitter inhibit.

## Repeat offline

~~~sh
python experiments/inhibit_events.py PATH_TO_COLLECTION routes.csv
python experiments/inhibit_events.py PATH_TO_COLLECTION checks.csv checks
python experiments/inhibit_events.py PATH_TO_COLLECTION extra.csv extra
python tests/test_inhibit_events.py
~~~

Use the native environment. The summary script reads the three committed raw tables under hardware/inhibit-study and the replacement link table. It collapses consecutive equal samples, so consult the raw data for timing. These tests cover the listed states, not all possible firmware paths, radio configurations, faults or hardware revisions. The original non-Taurus 1K-FA is excluded.
