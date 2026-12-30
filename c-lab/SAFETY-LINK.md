# Replacement pair supply and inhibit handshake

[Original inhibit traces](../hardware/TX-INHIBIT.md) Â· [C protocol](safety_link.h) Â· [Virtual PA](virtual_pa.py) Â· [Link tests](../hardware/inhibit-study/link.csv)

This is private simulator traffic between the two replacement applications. It is incompatible with stock firmware. The lab never grants physical PA permission. In the replacement dashboard select CPU2 supply supervision and apply the PA model. The old unsupervised experiments keep their original transport.

## AUTO release protocol

Build both replacement processors together. [Release qualification](../hardware/release-qualification/README.md) documents the simulated pin observations, replay tests and limitations. AUTO extends the original WATCH layout below.

| Direction | Type | AUTO additions |
|---|---|---|
| CPU1 to CPU2 | 0x3B | Profile in 19–14, radio modes in 13–8 and antenna assignments in 7–0. The low nibble belongs to input 1. |
| CPU2 to CPU1 | 0x10 | Bits 17–8 carry a ten-bit PTT and route transaction. Bits 19–18 echo the top two antenna bits and 7–2 echo the bottom six. Bits 1–0 report the owner. |
| CPU1 to CPU2 | 0x3C | Bit 25 confirms CPU1 checked the route. Transaction bits 9–8 occupy 7–6 and bits 7–0 occupy 23–16. Bits 5–4 carry cooling demand. The selected input, level, release and sequence remain in their original positions. |
| CPU2 to CPU1 | 0x07 | Bit 7 reports the simulated no-load check. |

CPU2 checks advancing release words against the armed transaction and accepts a sequence step of one or two. The latter allows one missing renewal within five CPU2 timer ticks. A normal mute can interrupt a release immediately. In AUTO, a changed antenna assignment with PTT held requires both keys up before another release.

## WATCH words and timeouts

The simulator exchanges 32-bit numeric words. Bits 31â€“26 select the type. Supervision replaces the periodic standby-only 0x23 slot with 0x3C. A changed command takes the next available foreground send opportunity ahead of ordinary traffic. CAT settings and power management keep their other slots.

| Direction | Type | Payload bits |
|---|---|---|
| CPU1 to CPU2 | 0x3C | 24 extension marker, 23â€“16 PTT generation in dual mode, 15â€“8 rolling sequence, 3 release request, 2 input index, 1â€“0 requested level (0 off, 1â€“3 active) |
| CPU2 to CPU1 | 0x07 | 25 fault, 24 extension marker, 23â€“16 echoed sequence, 13â€“12 inhibit mask, 11â€“10 command, 9â€“8 qualified level, 6â€“4 supply state, 0 alive |

CPU2 accepts advancing commands modulo 256, rejecting duplicate and backward sequence values outside the forward half-range. CPU1 checks advancing echoes within four sends of its current sequence. Neither duplicates nor unmarked legacy reports refresh the safety timer. Each end latches a link fault after more than 10 simulated ms without progress. This is a freshness check for an offline fixture. It provides no authentication, CRC or real hardware transport guarantee.

CPU2 obtains the requested voltage level from the received word. The host supplies virtual ADC samples and model targets. CPU2 returns the qualified level via SPI. CPU1 requires the matching level, stable state, settled route, valid configuration and no fault before requesting release. CPU2 checks its local PTT and supply qualification and can withhold release. Both start inhibited. Mask 1 releases input 1, mask 2 releases input 2, mask 3 inhibits both. CPU1 stays in HOLD until the selected mask is acknowledged. Early PTT requires release and a fresh press. A fault or loss of progress withdraws simulated output. An acknowledgement describes a simulated command, never independently detected RF silence. The default fixture retains a single aggregate PTT.

## Independent simulated PTTs in WATCH

With the supervised pair, use Unified.dual_ptt(mask, antenna1, antenna2) from the [trial harness](dual_trials.py). Start with mask 0, then use 1, 2 or 3 for PTT1, PTT2 or both. The separate antenna numbers are explicit virtual routes, independent of any saved antenna table. The plant still senses aggregate keying. This is an opt-in firmware test interface.

CPU2 reports the sampled owner in type 0x10 bits 1â€“0 and an eight-bit generation in bits 15â€“8. Every observed change to the fixture increments it. CPU1 echoes the generation in 0x3C. CPU2 compares it locally before granting release. Legacy 0x23 cannot replace the selected side while supervision is enabled. A wrong-side request stays inhibited. Overlap, a direct handoff without idle, equal antennas or unknown routes latch conflict 3 until both keys clear. This conservative policy differs from the [stock first-owner logic](../hardware/PTT-OVERLAP.md). It does not permit two transmissions.

[888 phase results](../hardware/rf-study/dual.csv) cover 37 profiles, two selected inputs and twelve phases each. The stale test preserved advancing command numbers while replacing the generation with zero. All 74 stale phases retained mask 3 throughout. Each fresh phase runs for 650 ms. The trial checks every half millisecond after the first 50 ms for uninterrupted selection, including across command sequence rollover. The acknowledgement window saturates at five sends so the eight-bit serial counter cannot reset the age of a steady request. [Link interruption tests](../hardware/rf-study/link-check.csv) retained the latched fault on reconnection. A generation can wrap after 256 changes. This check assumes bounded transport delay and cannot detect an unsampled pulse or verify independent RF silence.

The earlier host relay of the level and acknowledgement through simulator registers 965/966 is retired. Register 960 on each CPU is now local, 984 is CPU2 qualification, 988 is the local mask or echoed mask, 992 is CPU1 release intent, 1000 and 1004 are CPU1 decoded state and qualification. These are instrumentation points.

## PA branches

The [branch model](../simulator/pa_modules.py) uses six branches for the schematic 2K and a single equivalent branch on other models. Each has a trim, connection flag, local temperature and estimated idle current. The existing supply model handles ramp, discharge and load sag. The branch model uses a nominal total 0.5 A at 25 Â°C, residual 0.1%/Â°C slope, 1 ms rise and 0.2 ms fall of a normalized gate response, and a 4 s first-order local thermal response with 0.08 Â°C/W above the shared sink. They are experiment parameters, not SPE specifications. Removing a branch scales the available RF output. The full RF stage and combiner are still aggregate models.

The comparator path can suppress simulated output on the current 0.5 ms sample independent of the slower software response. The gate fraction can still decay after the logical cutoff. It is not an analog voltage measurement. The dashboard reports mask, gate fraction, total idle current and branch temperatures. For offline sensitivity tests use pa.modules.trim, connected and residual_per_c on a supervised VirtualPA instance. Never copy these model settings to hardware.

## Results and reproduction

[74 one-way cuts](../hardware/inhibit-study/link.csv) used input 1 for CPU1-to-CPU2 loss and input 2 for CPU2-to-CPU1 loss on each profile. Each began with output and a matching release mask. At the 25 ms sample both masks were 3, output was zero and the pair was faulted. Reconnecting for 45 ms while still keyed did not restore output. This sampling does not establish exact shutdown latency. The pair also passed the [early PTT trials](../hardware/rail-study/ready-check.csv) and [99 rail trials](../hardware/rail-study/guest-rails.csv). Both permit fields stayed zero throughout.

Rebuild both guest applications using the [C lab setup](README.md) and run from c-lab.

~~~sh
python link_trials.py link.csv
python ready_trials.py ready-check.csv
python rail_trials.py guest-rails.csv
python -m unittest test_rail_guard test_link
~~~

The root test_inhibit_events.py checks the committed results and exercises temperature, mismatched trim, one disconnected module, supply absence and comparator-like cutoff.
