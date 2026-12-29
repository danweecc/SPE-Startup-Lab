# RF switching without exciter acknowledgement

[Retained destinations and stale filter selection](DESTINATION.md)

[RF isolation, detector loss and relay groups](ISOLATION.md)

[Hardware reference](README.md) · [First-edge capture](FIRST-EDGE.md) · [Switching requirements](SWITCHING-QUALIFICATION.md) · [Original behaviour](RF-QUALIFICATION.md)

**An idle observation can justify abandoning obsolete work. It cannot guarantee that an exciter will stay quiet while relays move.** The new AUTO path discards an expired counter-only target. It never synthesizes a mute acknowledgement. No hardware was connected. These are simulator experiments and give no clearance to switch under drive.

## A reproducible ambiguity

The [pickup matrix](bounds-study/pickup.csv) contains two trials with the same CPU1 observations. In one, a 50.5 MHz carrier ended after 72 ms. In the other the source continued until 170 ms, but both the divided counter input and AN4 disappeared at 72 ms. Neither PTT was active. All 37 profiles cancelled in both trials at the same times. During common loss the simulated source was still transmitting when cancellation occurred.

This is a counterexample to any rule based solely on waiting for these readings to remain zero. IC1 and Timer4 share a wire and the [2K drawing](INPUT-SENSING.md) also shows a common upstream pickup. A transmitter can independently start again during contact travel. Even a correct measurement of present silence cannot rule out future RF.

## What CPU1 does

In [standby.c](../c-lab/standby.c), the normal 100 ms deadline takes precedence. The new path applies only to an AUTO request originating from counter frequency and detected drive with neither PTT nor an external handshake. Losing the peer inhibit confirmation, presenting a CAT target, asserting PTT or entering a conflicting state disqualifies cancellation. A stale or mismatched sensor history cannot qualify.

CPU1 requires the route and frequency to have disappeared, no pending relay motion, no PA permit, both CPU2 inhibits confirmed, at least 5 ms clear on the monitored detector and protection inputs, no live counter activity and two fresh empty measurement windows. It invalidates the route and returns to IDLE_RF. It never enters ROUTE_RF by this path. A later target has to be evaluated again. The two-window requirement is a simulator policy, without a claim about physical settling time.

| 72 ms abrupt-end test | Old result | New cancellation from RF onset | Delay after RF end |
|---|---|---:|---:|
| 30 profiles with 4 ms gates | PROTECT | 85.5 ms | 13.5 ms |
| 7 profiles with 8 ms gates | PROTECT | 94.5 ms | 22.5 ms |

See the [earlier deadline replay](bounds-study/edge-deadline.csv), [updated extended replay](bounds-study/edge-cancel.csv) and [gate history](../c-lab/telemetry.c). The abrupt-end fixture intentionally removes the detector value immediately. A decaying detector can prevent cancellation until the deadline.

## RF pickup versus frequency reference

AUTO normally feeds a continuous 7.1 MHz reference for frequency-only experiments. In that mode, forcing AN4 to zero during RF produced eight expander output writes per profile. The new **RF pickup** mode starts at zero and uses live IC1, Timer4 and completed count activity to veto initial standby route changes even if AN4 fails low. Use this mode for RF switching work. The default reference mode remains available for existing experiments that inject a frequency without any RF.

From c-lab with the standard [build environment](RF-QUALIFICATION.md#reproduction), rebuild the guests before opening the panel.

```text
python -c "import build; build.build(watch=True,autonomous=True); build.build(watch=True,autonomous=True,graphics=True)"
python compare_panel.py --full --rf-pickup --sensors --profile 7
```

In the simulation, Counter kHz and AN4 counts are independent inputs. Zero both to remove their signals. The panel shows the route phase. Values 0–5 mean idle, request, verify, route, release and failed respectively. The Python equivalent is `Pair(i, graphics=True, journal=True, rf_pickup=True)`. The mode is a guest image option with no persistent EEPROM changes.

## Switching matrix

[Runner](../c-lab/no_ack.py) · [444 reference trials](bounds-study/no-ack.csv) · [481 pickup trials](bounds-study/pickup.csv)

Each pickup row below ran on all 37 profiles. The runner checked expander writes to registers 18 and 19 on 0x20–0x22, the transfer outputs, CPU1 permit, RF1 and virtual EEPROM. Observations span 200 ms at 0.5 ms steps in standby. They cannot prove contact position or exclude transitions between samples.

| Pickup stimulus | Result on each profile |
|---|---|
| Quiet 14.060 MHz ICOM preselection | Eight output writes, no fault |
| Abrupt end or common sensing loss | Cancelled, zero writes |
| AN4 stuck low with active counter | Blocked, 100 ms protection timeout, zero writes |
| Counter absent throughout, AN4 active | No frequency target, zero writes |
| CAT frequency arriving during drive | Frequency received, no mute confirmation, timeout |
| PTT1 held or both PTTs overlapping | Blocked, timeout |
| RF returns after 9 ms or residual drive remains | Blocked, timeout |
| CW, speech-like envelope or digital burst | Blocked, timeout |

No pickup trial granted a keyed route, operated the transfer pair, requested PA bias or changed EEPROM. PTT in the CSV is the accumulated CPU1-reported mask. CPU2 can report a lockout mask of 3 even with only PTT1 physically asserted in the fixture. The runner drives the two pins separately. The CAT control exercises frequency decoding, without emulating a radio mute protocol.

The [envelope model](../simulator/analog_rf.py) uses a 220 ms peak decay. The runner supplies keyed ramps, a three-tone speech-like envelope with a pause, a constant-envelope digital burst and a 2% amplitude tail. These deterministic inputs test timing and missing signals. They are not recordings, calibrated detector thresholds or a validation of real SSB behaviour. There is no general no-acknowledgement solution for an active keyed change. Further evidence would require an independent means of holding off drive through the complete movement and settling interval.

## Repeated requests

The [seeded panel replay](bounds-study/repeated-deadline.csv) used independent CPU clocks, the reference fixture and up to 128 intermittent test steps per profile. There were 344 observed cancellations. Thirty-two profiles finished the adverse sequence without a route fault. Five reached the 100 ms deadline on an unresolved request. No request entered the keyed routing or release phases. Each profile sees a different seeded sequence, so this split does not establish a hardware difference. The subsequent intentional protection injection and CPU reset are separate from this result.

## Stock timing and alternative clocks

[518 processor replays](bounds-study/irq-clock.csv) · [Runner](../c-lab/irq_clock.py) · [Budget model](../simulator/interrupt_budget.py)

The optional sequential stock scheduler subtracts completed ISR instruction estimates plus six entry cycles from a pool of two SYSCLK cycles per CP0 tick. Overruns carry into the next slice. Foreground work uses the existing lab rate of 2,500 execution units per 36,000 free cycles. This preserves baseline foreground pacing. The optional stress scenario additionally reserves up to 45 cycles per divided edge, subtracting IC1 service already charged and saturating at available time. It does not queue extra interrupt handlers. This deliberately pessimistic reservation cannot predict actual interrupt merging or silicon response.

At 72 MHz with coalesced dispatch, all 148 trials returned 371 bytes within 90 ms. With the additional reservation all 37 did so at 1.85 MHz. At both 7.14 and 50.5 MHz, 22 completed, 13 returned partial data and two had not started within 90 ms. The latter were 09_03_21_A.pk2 and 09_04_21_B.pk3. This demonstrates sensitivity to the scheduling model. It does not establish a stock firmware bug.

The clock experiment changes both simulated domains after a common powered checkpoint. Results below are nonzero CPU1 RAM readings in kHz for a 7,140 kHz source. Some end samples at 60 and 80 MHz were zero. Alternative-rate trials used 42 ms and nominal load trials used 90 ms. All 518 U1BRG readings were 233.

| SYSCLK | Divide by four | Divide by eight | Implied UART baud at PBCLK = SYSCLK/2 |
|---:|---:|---:|---:|
| 60 MHz | 17,136 | 8,568 | 8,013 |
| 64 MHz | 16,065–16,066 | 8,032–8,033 | 8,547 |
| 72 MHz | 14,280 | 7,140 | 9,615 |
| 80 MHz | 12,852 | 6,426 | 10,684 |

Only the 72 MHz and effective divide-by-eight combination matches both frequency and nominal 9,600 baud here. Division by four would require 144 MHz with the same gate logic, outside the [documented device range](../docs/RF-COUNTER.md). The physical factor of two remains unresolved.

## Repeat the studies

```text
python no_ack.py --reference
python no_ack.py
python edge_deadline.py
python route_timeout.py current-repeated-deadline.csv
python irq_clock.py <private-firmware-directory>
python -m unittest test_capture_load test_route_qualification
```
