# First-edge capture in replacement CPU1

[RF pickup mode, expired requests and the limits of silence detection](NO-ACK.md)

[Hardware index](README.md) · [Prior stock interrupt study](IC1-LOAD.md) · [Input circuit](INPUT-SENSING.md) · [Switching qualification](RF-QUALIFICATION.md)

## What changed

In AUTO CPU1, [the gate timer](../c-lab/watch.c) enables IC1 in both-edge mode at priority 1 while RD0 still holds the external divider reset. It clears the pending flag, enables vector 5 and opens the gate. The [interrupt](../c-lab/startup.S) masks the source, stops capture, clears the flag and latches a single activity bit. The timer also considers a pending interrupt at gate close, before asserting reset. This avoids treating the reset transition as new activity.

Timer4 counts throughout the gate. The one-shot never supplies a frequency or grants permission to switch. Bit 23 of the internal gate sample carries the activity indication separately from the low count and high multiplier. CPU1 strips it before frequency processing. The existing AN4 and Timer4 episode counters remain independent.

In the replacement 0x21 sensor report, flags bit 2 (mask 0x04) now records a disagreement between IC1 activity and a nonzero count. This is sticky for the session and visible in RF diagnostics. It does not localize a fault. Both digital inputs can lose their common pickup. No EEPROM layout or stock protocol changes are involved.

## Stock foreground and divider

[444 matched replays](bounds-study/ic1-foreground.csv) · [Runner](../c-lab/edge_stock.py)

Each build started from its own keyed checkpoint with CAT disabled. Each 180 ms replay sent command 0x80. Half included a DISPLAY press. With the 100 µs scheduler, the first UART response byte appeared after 0.9–10.3 ms and the first text-buffer difference from the unpressed control after 27.3–67.9 ms. Each run produced 371 bytes. Both latencies were invariant within each build across the tested cases. The number of foreground basic blocks with DISPLAY at 50.5 MHz differed by less than 0.1% from 1.85 MHz in every build.

The simulator gives foreground execution its own budget and coalesces interrupt flags. These observations cannot establish whether the physical front panel slows under RF. The earlier high interrupt load estimate remains a timing scenario.

| Injected kHz | Effective division | CPU1 frequency RAM at 180 ms, all 37 builds |
|---:|---:|---:|
| 0 | 8 | 0 |
| 1,850 | 8 | 1,850 |
| 7,140 | 8 | 7,140 |
| 14,050 | 8 | 14,050 |
| 50,500 | 8 | 50,500 |
| 7,140 | 4 | 14,280 |

At a modelled 72 MHz, use effective division by eight. The [2011 drawing](../docs/RF-COUNTER.md) still shows division by four. These runs validate the combined timebase and divider ratio. They cannot identify the physical source of the missing factor of two.

## Bursts and sensor failures

[259 AUTO Full trials](bounds-study/edge-bursts.csv) · [Runner](../c-lab/edge_auto.py)

Each isolated fixture ran 72 ms of stimulus at 100 µs resolution, then 21 ms of silence before querying the guest. The long gate can retain partial counts into a subsequent report. A 12 ms wait proved too short in the initial test. Each trial ended with an empty fresh gate, unchanged virtual EEPROM, no fault and the PA inhibited.

| Stimulus at 50.5 MHz | Active Timer4 gates | IC1 services |
|---|---:|---:|
| Silence | 0 | 0 |
| Continuous carrier | 573 | 573 |
| 200 µs every 3.7 ms | 543 | 543 |
| Two unequal bursts per 12 ms | 543 | 543 |
| AN4 absent | 573 | 573 |
| Counter source absent, AN4 present | 0 | 0 |
| IC1 disabled independently | 573 | 0 |

All 37 IC1-only failures set mask 0x04. The intermittent cases also produced counter-only episodes when the sampled envelope had already fallen. These synthetic envelopes exercise timing and dropout, without representing a measured SSB waveform. Multiple bursts can share one gate and bursts can fall entirely during reset. The counts above describe active gates, not individual burst detection probability.

## Mixed load and deadline

[Mixed workload](bounds-study/edge-mixed.csv) · [Handler and deadline records](bounds-study/edge-deadline.csv) · [Deadline replay](../c-lab/edge_deadline.py)

The mixed trial combined a 7.1 MHz counter source, simulated CAT input, a binary dashboard request, graphical LCD processing and a paced five-page settings save under opposite ±30 ppm processor offsets. Each profile produced a CRC-checked 69-byte frame and matched its reference EEPROM hash. The test uses injected protocol traffic without an external dashboard session.

| Modelled peak over 11,840 half-millisecond slots per CPU | Cycles | Time at 72 MHz | Slots over 500 µs |
|---|---:|---:|---:|
| CPU1 | 20,852 | 289.6 µs | 0 |
| CPU2 | 7,067 | 98.2 µs | 0 |

The new handler uses a full register frame under EXL. The cycle model charged up to 280 cycles including entry, about 3.9 µs of service, excluding dispatch latency. This corresponds to about 0.086% of a 4.5 ms period or 0.043% of a 9 ms period at one service per period. The earlier 45-cycle example described a hypothetical shorter handler. The timer's arming work is included in the mixed workload. Simulator slices cannot verify microsecond physical response or worst-case interrupt latency.

**Before expired-request cancellation, a separate extended test produced a protection trip on all 37 profiles.** With a 72 ms simulated 50.5 MHz carrier and no cooperating exciter, the route request remained in REQUEST_RF after the carrier ended. Continuing in silence was enough to reproduce FAILED_RF and PROTECT (0x08), 13 ms after the query returned on 30 profiles and 18 ms on seven. No second burst was necessary. The [100 ms route deadline](../c-lab/standby.c) runs from the original request. The PA remained inhibited. A quiet input alone does not satisfy the handshake. The timeout and protection policy are unchanged.

## Reproduction

From c-lab with the existing simulator environment and local stock library, rebuild both AUTO targets first.

```text
python -c "import build; build.build(watch=True,autonomous=True); build.build(watch=True,autonomous=True,graphics=True)"
python edge_stock.py <firmware-directory>
python edge_auto.py
python edge_deadline.py
python -m unittest test_capture_load test_ic1
```
