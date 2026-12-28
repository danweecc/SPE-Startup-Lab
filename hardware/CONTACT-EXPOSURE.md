# Can RF reach a moving relay during counter tracking?

[Does firmware wait for RF to cease? 37-build ADC, SPI and PTT traces](RF-GATE.md)

[Hardware index](README.md) · [Switching audit](SWITCH-AUDIT.md) · [Synchronized pins](rf-study/exposure-pins.csv) · [Contact scenarios](rf-study/exposure.csv)

**The 16 flagged builds have two different exposure mechanisms.** Nine commanded the input transfer relay away from the PA before changing L/C. Seven kept both transfer commands asserted and requested supply shutdown. No available trace measures RF at a real contact. The results identify when the amplifier depends on other hardware or on the exciter going quiet. They cannot establish that any unit actually hot-switches, arcs or suffers damage.

SPE discusses QSK and initial RX/TX settling in [section 4.3](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf#page=17) and describes a settling time under 6 ms and optional TX-INH wiring in [section 13.3](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf#page=44). The experiment here keeps PTT asserted during an adjacent frequency change. An initial PTT-to-carrier delay cannot explain suppression hundreds of milliseconds later. The stock inputs are deliberately imposed. No live radio, physical transmission, hardware writes or modifications to original instructions were involved.

## Original paired applications

A new capture recorded both processors at 10 µs intervals during the 7.140 → 7.160 MHz transition. A regression test verifies that the projection onto the original GPIO fields matches every earlier sampled transition in all 37 traces. The following table refers to the last capacitor command in the 16 cases with RF1 already low.

| Builds | KIN / K_OUT | CPU2 RF0 | RA7 | Consequence |
|---|---|---|---|---|
| Nine 2020–21 pk2/pk3 | 0 / 1 | 0 | 0 | Input commanded away, output still on the PA branch |
| Three pk2, one pk3 and May 2024 pk4 | 1 / 1 | 1 | 0 | Both transfer commands held. Possible additional inhibition |
| March and April 2025 pk4 | 1 / 1 | 1 | 1 | Both transfer commands held. RA7 already reasserted |

For these smaller profiles RF0 high corresponds to the [supply-off request](INTERLOCKS.md). A command is not rail feedback. All 16 kept the input 1 ALC selector at 2. The input inhibit field was 3 on the September and December 2020 pk2 and pk3 applications and 1 on the other twelve. The former four could already have had a cooperating radio inhibited. Assuming a continuous carrier tests an uncooperative or independently driven input. None of these observations proves how an individual radio responds.

### Nine builds with the earlier KIN command

The interval from KIN low to the C command was 8.46–16.93 ms. With the illustrative 3 ms release and 1 ms bounce, KIN finished transferring before the ATU contacts moved. K_OUT still selected the PA path. With continuous external drive, KIN itself had incident RF in all nine replays. Removing drive from the PA by changing a contact can move the switching exposure upstream.

Eight of these nine also cleared and reasserted the [40 m filter selection on 0x22 A7](expander-pins.csv) for 50–60 µs. Only 28_09_21_A_V3.pk3 lacked this pulse in the group. A 3 ms inertial release would not follow that pulse. No interruption of the filter RF path was credited. Optical drive or a different downstream topology would require independent evidence.

The tightest cases were **30_09_20_D.pk3** (8.46 ms) and **30_09_20_D.pk2** (9.45 ms). A 12 ms transfer delay exposed a modeled capacitor edge in both cases. A separate 1.5 ms RF power decay model also crossed the reporting threshold on both networks. The other seven in this family had no modeled L/C exposure above threshold in those two trials.

### Seven builds with the 80 ms timer release

For 24_01_24_A_V3.pk3, relative to the counter change, RF1 went high at 89.50 ms and RF0 high at 90.01 ms. RF1 returned low at 169.50 ms. The first modeled C contact transition was at 223.68 ms, L at 225.26 ms. RA7 rose at 339.50 ms and the supply request returned at 365.01 ms. Available energy at the drains between those times is unknown.

In the March and April 2025 Taurus builds the RF1 restore helpers at CPU1 offsets +1672C and +166C8 also set LATA bit 7 at +16750 and +166EC respectively. Both pins change in the 169.50 ms sample. The January 2024 pk3 helper at +16934 clears RF1 only. Its timer sets RA7 at +2CA0 on expiry. The software difference is real even though the physical destination of RA7 remains unresolved.

## What mode 2 means

[35 controlled runs](rf-study/timer-modes.csv) varied only the simulated routing fixture on the seven affected builds. Each run records the distinct mode bytes observed in first-seen order, not the full time series.

| Virtual setting | Builds entering mode 2 during adjacent recall |
|---|---:|
| Enabled, different L/C values | 7/7 |
| Enabled, identical adjacent L/C values | 7/7 |
| Enabled, zero L/C values | 7/7 |
| Bypass selected in antenna assignment | 0/7 |
| Enabled, OPERATE key omitted | 7/7 |

Mode 2 behaves like a request for the **tuner-enabled switching sequence** in this path. It does not require actual relay movement or an OPERATE keypress. In January 2024 pk3 the timer reads GP−7DC1 at +2BE8. Stores at +16B70 and +16DB8 select 2 after an indexed flag test and a state check. Other stores use 1, and the timer clears the byte at +2CA8. The March/April 2025 pk4 builds use GP−7DAF. The comparison with 340 remaining ticks and the extra call at +2BFC explain early restoration. The bypass experiment changes the route, so it does not establish a universal meaning for every writer or why SPE chose that timing.

## What the simulation can bound

The [replay](../c-lab/contact_exposure.py) samples the larger incident power immediately before and after each **modeled contact edge**, including a bounce and return. It uses the [2K circuit topology](RF-ROUTING.md) as a hypothesis on smaller boards. The KIN common sees the source. K_OUT can see the bypass or filtered PA branch. L and C figures are incident network power proxies, not dissipation, individual current, arc energy or voltage across an open contact. The 0.1 W reporting threshold has no safety significance.

| Independent scenario | Builds above threshold at a C edge out of 16 |
|---|---:|
| 8 W continuous, slow unloaded rail decay, no extra gate | 7 |
| Source quiet throughout | 0 |
| Also require RA7 high to enable gain | 2 |
| Immediately disable gain on RF0 shutdown request | 0 |
| 30 ms voltage decay instead of 1 s | 0 |
| 12 ms transfer movement instead of 5/3 ms | 9 |
| 1.5 ms residual RF power decay | 9 |

The comparison uses nominal 5/3 ms operation/release, 1 ms bounce, a 430 µs illustrative bias recovery, 50× power gain at full rail and 97% filter transmission. The [ALC model](ALC-FEEDTHROUGH.md) estimates onset around 20–32 W for the observed P0 settings. Its 2K-derived calibration is unverified here, so the 8 W case is a stipulated input, not a prediction from ALC. The slow unloaded voltage case deliberately overestimates available energy under load. The model also includes a 1% passive power transfer sensitivity case.

**A no-load discharge over seconds cannot settle this question.** For the seven builds with RF0 shutdown, a second model cuts off incoming supply power immediately and discharges storage into the PA. It assumes 50.3 V initially, 60% efficiency and RF output proportional to voltage squared. With nominal 400 W at full voltage, the driven voltage time constant is 0.6 × C × 50.3² / 400 seconds, with C in farads, in addition to the illustrative unloaded decay. The January 2024 pk3 peak incident C-edge estimates span below 0.1 W at 1 mF, about 1 W at 5 mF, 17 W at 10 mF and 72 W at 20 mF. None of those capacitances is a measured board value. The model omits low-voltage cutoff and converter dynamics. The [RSP-2000 specification, remote ON/OFF section](https://www.meanwellaustralia.com.au/sites/default/files/2024-09/MEAN%20WELL%20RSP-2000%20DATA%20SHEET.pdf#page=4) describes the control interface. It does not provide the installed amplifier's loaded voltage trace.

## Replacement transfer interlock

The existing watch pair remains simulation-only. The new fixture is opt-in so older timing and protocol experiments retain their original contract. With a supervised VirtualPA bridge attached in idle STANDBY, call `r.enable_transfer()` before OPERATE. The [executable example](../c-lab/transfer_stress.py) uses only temporary storage. This mode expects a quiet input during transfer. The positive control supplies simulated drive after TX.

* SIM181 selects the fixture. SIM182 commands K_OUT (bit 0) and KIN (bit 1). SIM183 gives simulated feedback with bit 2 for motion or disagreement. SIM184 indicates that return or release is required. Real contact sensors have not been identified.
* [CPU1](../c-lab/relay_lock.c) waits for quiet, contact agreement and peer inhibit acknowledgement, then selects K_OUT before KIN. The return sequence removes the TX request, waits for suppression and reverses the order. A 13-count command interval and six-count quiet test allow for the 1 ms counter phase. These are conservative simulator policies. Persistent disagreement faults after 100 ms. The virtual PA independently checks both feedback bits.
* A silent early PTT during a route change holds without moving the remaining banks when the inhibited peer is acknowledged and no cooperating source is configured. Release allows routing to finish. A fresh key is required. This does not relax the RF-present, failed handshake, stuck contact or lost-link paths. A lost acknowledgement can leave a contact commanded in place with bias inhibited.
* Random button sequences exposed a settings refresh long enough to starve CPU2 of its safety message. CPU1 now continues sending inhibited status during refresh. The link timeout remains unchanged.

[Endurance results](rf-study/transfer-stress.csv) include a deterministic early hold and release, a successful re-key with simulated drive, 24 randomized key cycles per build with 1–2 ms interruptions of one SPI direction, and 100 mixed events per profile. The 3,700 mixed events comprised 705 key, 757 release, 728 frequency, 733 idle protection and 777 virtual button requests. These requests can be ignored in some states. Idle trips can leave the unit in standby. The 888 short interruptions were separate. All 37 deliberate sustained link losses ended in FAULT as expected. Across 2,268 command edges no sampled TX request coincided with unsettled transfer feedback or pending network motion. Antenna changes may update each throwaway workspace. Nothing was written to a physical device.

## Remaining physical evidence

| Unknown | Evidence needed to distinguish the alternatives |
|---|---|
| Smaller-board KIN and K_OUT contact mapping, including bypass path | Board-specific schematic or continuity map with relay common and both throws identified |
| RA7 downstream load, polarity and independent inhibit | CPU1 pin 92 net through any buffer, optocoupler or gate to its destination |
| RF0 to drain voltage and usable gain | Synchronized loaded PA voltage and gain response, including any separate mute |
| Whether RF actually overlaps movement | Time-aligned source and ATU input RF envelopes, contact movement and the pin trace for the same board, firmware and transition |
| Actual relay bounce and cutoff, ALC response and radio mute | Device-specific traces or manufacturer data under the relevant loading |

Outside the transfer sequence, the [model and revision profiles](BOARDS.md), [pin survey](PINS.md) and [analog study](ANALOG.md) separate observed commands from board connections. The smaller models still lack a verified downstream filter contact map, physical OC2 fan load identification and per-board analog calibration. The earlier 1K-FA is outside the paired application set. The 1K Taurus pk5 is a separate architecture from that earlier unit. None of the 16 cases is a pk1 or pk5 image.

Firmware and the available 2K drawings cannot uniquely resolve those physical unknowns. No live test is proposed on the user's only amplifier.

## Reproduce

Use the native environment described in the [switching audit](SWITCH-AUDIT.md#reproduce-offline). Only the first two captures require private original firmware. Run in a disposable checkout with the repository root on PYTHONPATH.

~~~sh
python simulator/exposure_capture.py "$FW" hardware/rf-study/exposure-pins.csv
python experiments/mode_trials.py "$FW" hardware/rf-study/timer-modes.csv
cd c-lab
python -c "from build import build; build(watch=True)"
python contact_exposure.py ../hardware/rf-study/exposure.csv
python transfer_stress.py ../hardware/rf-study/transfer-stress.csv
python -m unittest test_contact_exposure test_transfer_contacts
~~~
