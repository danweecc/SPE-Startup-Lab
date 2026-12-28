# Exciter suppression and routing in 37 firmware builds

[Bias and input relay evidence](BIAS-37.md) | [Switch timing](RF-PATH.md) | [Earlier adverse control](SERIAL.md) | [LCD and telemetry design](DISPLAY-DATA.md)

## Finding

**The tested original firmware does not demonstrate a universal, acknowledged exciter mute.** P0 behaves like a band-specific drive reference. In 15 of 37 builds its first observed write followed the entire interband route window. Nobody should use these software traces to decide that hot switching is safe. They show what was commanded, not RF measured at each physical contact.

The [2011 2K-FA schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) distinguishes the U12 P0 ALC_LEVEL path, the two RG select outputs, the RF1 bias control, the RD6 input relay and the analog protection paths. See the board notes linked above. Inhibition of a PA stage does not guarantee that an external exciter stops. Actual smaller-board signal destinations, any independent analog clamp and transceiver response remain unverified.

## Original firmware evidence

[alc_trace.py](alc_trace.py) runs both original processors with CPU1 and CPU2 images from each catalogue entry. Continuous PTT1, no CAT, counter driven from 14.060 MHz to 7.140 then 7.160 MHz, 750 ms initial dwell and 800 ms per destination. See [bias_probe.py](bias_probe.py) for startup and stimulus. All runs used independent disposable EEPROM. The routing window starts at the first changed filter or ATU expander word and ends at the last changed word, excluding K_OUT. The observation interval is 0.5 ms. Within includes both sampled endpoints. A single timestamp does not order simultaneous events.

| Firmware family | P0 before | Within | After |
|---|---:|---:|---:|
| 2K-FA, PK1 | 0 | 1 | 5 |
| 1.3K-FA, PK2 | 6 | 2 | 5 |
| 1.5K-FA, PK3 | 3 | 5 | 5 |
| 1.5K Taurus, PK4 | 4 | 0 | 0 |
| 1K Taurus, PK5 | 1 | 0 | 0 |
| Total | 14 | 8 | 15 |

The original 1K-FA is outside this collection. For each of the 37 builds the study tested seven conditions and two routing changes, giving 259 runs and 518 windows. [alc_report.py](alc_report.py) checks equality of routing start and end, sampled selection, P0 command times, codes, command site and warning time against the control for each build. The synthetic drive values are model inputs, never conclusions about physical watts.

* Control used fixed AN0 and AN2 codes of 250. The feedback trial passed the live P0 and RG values into the [radio model](../simulator/radio_alc.py), with a 65 W synthetic request. The open trial removed feedback. The return trial dropped the request at 40 ms and restored it at 150 ms during the interband stimulus. These three trials drove AN4 while leaving counter and forward samples independent. Seven route windows straddled the return, nine lay entirely inside the gap and 21 followed it.
* High forced AN4 to 1023. Step dropped AN0, AN2 and AN4 to zero from 40 to 150 ms and then restored 250, 250 and 1023. The frequency counter stayed active to isolate detector dependence. Every interband high trial recorded between 1 and 56 AN4 conversions during the sampled window. Six very short adjacent windows contained none. Acquisition alone does not prove a decision uses a sample.
* Pins intercepted the modeled CPU1 port-G output writes inside each slice. All 1,146 captured writes across 74 windows of observation retained RG1:RG0 = 10 binary, consistent with /ALC1 selected. These counts cover both complete 800 ms destination phases. All seven conditions agreed on the compared events. The model does not cover electrical glitches or analog overrides.
* All interband changes used a different final P0 code, 21 higher and 16 lower. 36 builds wrote the destination value twice. Only 17_05_11_A.pk1 wrote once. No intermediate P0 code distinct from the destination appeared. All adjacent changes rewrote the same P0 value once. Earlier change-only logs did not reveal those writes.
* Example 08_06_26_A_V3.pk2 wrote P0 code 49 at 166 and 244 ms via CPU1 +0x7038, with routing at 222 to 244 ms and 23 AN4 conversions. It rewrote 49 at 219.5 ms on the adjacent change. These are SPI1 register-write offsets, not claimed start addresses of C functions.

The controlled stimuli do not characterize every operating mode, cable, trip or processor path. In particular this is not a closed-loop RF measurement. The earlier phase study shows that logic levels can change with the dwell time.

## Replacement guard experiment

The standard policy continues to wait for release. Only the opt-in [guard trials](guard_trials.py) supply the new virtual input. This is a proposed interface, not a discovered SPE pin. Register 129 carries enabled, independent acknowledgement, observed quiet and physical keying bits. Register 130 publishes the following state from [standby.c](standby.c).

| State | Action |
|---|---|
| 0 idle | Detect keyed route change and request inhibition |
| 1 request | Wait for acknowledgement and silence, time out after 100 ms |
| 2 verify | Require five consecutive milliseconds of both. Restart if either drops |
| 3 route | Permit the existing break, filter, antenna, L, C and settle steps. Check for renewed drive or lost acknowledgement |
| 4 release | Keep the request asserted after settling until both PTT indications clear |
| 5 fault | Retain inhibit and latch protection |

On all 37 replacement profiles the simulated 8 ms acknowledgement fixture requested inhibit at 2 ms, entered verification at 15 ms and routing at 20 ms. Release-wait began at 74 ms on 31 profiles and 84 ms on six. No modeled overlap occurred. Unkeying restored OPERATE without automatically keying the PA. This is a common model with different profiles.

Seven adverse trials on the June 2026 1.3K profile covered ALC-only, slow response, open cable, missing acknowledgement, false acknowledgement, lost acknowledgement and early drive return. All ended in FAULT without a changed relay command. Loss and return were injected at route entry, before contact movement. A radio that breaks its promise later can still reapply drive to a moving contact. The earlier adverse control in SERIAL.md demonstrated that limitation. A software latch cannot undo the movement.

## Timing, persistence and endurance

Optional [timed_board.py](timed_board.py) gives each enabled UART an eight-byte FIFO with overrun handling, schedules 32-bit SPI transfers at 2 MHz and defers expander writes using nine clocks per byte at 400 kHz. Completion is visible on the next scheduler boundary. ADC sampling uses a two-microsecond conversion cost and synchronous return. EEPROM bus accesses accumulate cost. Neither cost stalls individual MIPS instructions. UART baud pacing is a separate option. These numbers are chosen test parameters.

[test_guard.py](test_guard.py) masks RX, checks FIFO loss, tests timed traffic, discards uncommitted guest RAM and terminates a database writer inside a transaction. The subsequent restart sees the last committed generation. Brownout and watchdog restarts under held PTT enter FAULT. The earlier independent five-millisecond completion watchdog still requires a simulator reset. Reset reasons are simulator metadata. SQLite transaction recovery does not establish how a physical EEPROM behaves during a torn page write.

[guard_soak.py](guard_soak.py) cycles CAT frequencies, antenna selections, virtual PTT, thermal load, tuning interruption, seeded faults and simulated restarts. It preserves the thermal plant and permits only antenna slot bits in the tested profile. The progress file is incremental. PASS.txt is written only after the requested dwell has elapsed. It uses direct UART injection for throughput. The separate timed FIFO trial covers baud pacing.

## Efficiency measurements

[work_cost.py](work_cost.py) measures 500 ms per case on profile 7. A hypothetical unconditional redraw writes 24 characters on every row request because the current replacement uses 24 of the 40 columns. The actual count is PMP character writes. It excludes positioning overhead and does not compare speed against SPE's firmware.

| Case | Unconditional | Actual | Address seeks | Peak estimated guest instructions per 0.5 ms on CPU1 |
|---|---:|---:|---:|---:|
| Steady | 600 | 0 | 0 | 4841 |
| Serial traffic | 600 | 0 | 0 | 14542 |
| DISPLAY cycling | 3984 | 504 | 112 | 18319 |
| Repeated routing | 1704 | 218 | 40 | 20006 |
| Tuning | 456 | 88 | 16 | 17683 |

Unchanged rows still cost CPU to compose and compare. The next optimization should test invalidating only changed fields and coalescing small spans when address setup costs more than writing an unchanged gap. Timing estimates count translated blocks. They cannot justify reducing RF qualification or contact dwell.

## Reproduce

From c-lab with existing dependencies, replace LIBRARY and OUT with the private firmware folder and a fresh output directory. Only the first four commands require original packages.

~~~text
python alc_trace.py LIBRARY OUT/stock
python alc_trace.py LIBRARY OUT/detector high step
python alc_trace.py LIBRARY OUT/pins pins
python alc_report.py LIBRARY OUT
python -c "from build import build;build(True)"
python -m unittest test_guard test_serial test_nesting
python guard_trials.py OUT/guard.csv
python work_cost.py OUT/cost.csv
python guard_soak.py OUT/two-hours 7200
python lcd_layout.py OUT
~~~

The two-hour run uses simulated seconds and may take longer in wall time. The layout examples require Pillow. None of these commands use a COM port or physical amplifier.
