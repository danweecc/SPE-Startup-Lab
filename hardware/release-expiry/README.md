# CPU2 response to a missing CPU1

[Current AUTO release conditions and replay trials](../release-qualification/README.md)

[CPU2 reset indications, RF inputs and early CPU1 latch initialization](../reset-inputs/README.md)

**In replacement AUTO, CPU2 now withdraws transmit permission when CPU1 stops renewing it.** The two output pins were both high within 2–2.5 ms of a simulated CPU1 reset. This leaves about 5.4–5.9 ms before the example K3 contact moves. The radio can still be producing RF at that point.

These results apply to 37 replacement hardware profiles. The [45 stock traces](../coil-study/README.md) describe the original firmware. Nothing here changes a stock image or establishes a physical switching limit.

## How the decision works

The [2K-FA schematic investigation](../reset-retention/README.md) has not identified a dedicated CPU1 reset indication at CPU2 or an independent CPU2 override of K3. A stopped CPU1, a failed SPI link and CPU1 losing power can all look alike. They need the same immediate response.

1. [CPU1](../../c-lab/watch.c) interleaves sequenced 0x3C safety words with ordinary SPI slots while release is requested. It refreshes roughly every millisecond. Normal slots retain their order at reduced throughput. Withdrawals have priority.
2. [CPU2](../../c-lab/safety_link.h) uses its own 500 µs timer. Only accepted, advancing safety sequences renew permission. Repeated words, idle words and ordinary route messages do not. This uses the existing 8-bit sequence window and cannot distinguish a stream of plausible advancing commands from a healthy application.
3. At five ticks without renewal, CPU2 asserts both RB14 and RB15 inhibits, clears its request and flags LINK before processing a late command. Normal supervision then withdraws the supply request. There is no automatic re-release on renewed traffic in these trials. The general 10 ms link watchdog remains for other states.
4. The check runs in CPU2 foreground. It requires a functioning CPU2 clock, foreground and output path. A queued word, scheduler phase or stalled foreground can change the delay. The five-tick limit is measured from the last accepted command, not directly from reset. Rebuild both AUTO guests together. Older CPU1 senders can exceed the shorter timeout. Stock-monitor operation is unchanged.

## What was tested

[196 dual-processor trials](expiry.csv) used opposite ±30 ppm clocks and 0.5 ms sampling. Each profile ran all five cases at one starting offset. Profile 4 also covered the other eleven offsets of a twelve-tick interval. The observations cover 80 ms following each injection. EEPROM was unchanged.

| Injection | Both inhibits observed | Result |
|---|---:|---|
| Immediate CPU1 reset | 2–2.5 ms | LINK latched |
| CPU1 logic rail lost for 20 ms | 2–2.5 ms | LINK latched |
| CPU1 foreground halted | 2.5–3 ms | LINK latched |
| Last release word repeated | 3 ms | LINK latched |
| One release word replaced by zero | No interruption | All profiles continued |

On profile 4, a separate one-second keyed run passed through five sequence wraps without an unexpected inhibit. This is a functional simulation under selected conditions. It does not establish worst-case interrupt latency.

### Inhibition and RF silence are separate events

[74 closed-loop reset cases](fast_drive.csv) repeat the [earlier test](../coil-study/reset.csv) with a 10 W synthetic source. For the instantly compliant radio the first zero drive plus zero input ADC sample moved from 8–9 ms to **4.5 ms** in all profiles. The first contact edge was sampled at 8 ms. All 37 open-cable trials still had 10 W incident at the edge. Removing PA bias cannot remove power arriving from the exciter.

The additional columns in expiry.csv replay the measured pin times through a separate radio model with no ALC or CAT intervention. They estimate incident power at the first modeled K3 release, assuming floating RD6 reads low. These values do not feed back into the firmware. The nominal 7.865 ms edge includes assumed mechanical travel. The [winding study](../coil-study/winding.csv) illustrates its uncertainty.

| 10 W source response | Remaining incident power at first K3 edge after immediate reset |
|---|---:|
| Instant mute | 0 W |
| 2 ms response delay and 1 ms exponential time constant (typical_W fixture) | 0.21–0.35 W |
| 5 ms delay and 2 ms time constant | 6.49–8.33 W |
| First delayed case with 0.25 W residual | 0.45–0.59 W |
| Ignores inhibit | 10 W |

No measured relay rating or verified safe RF threshold is implied. The [SPE 2K-FA manual, page 10](https://www.spetlc.com/images/download/2K-FA/EXPERT2K-FA-EN-rev.3.0.pdf#page=10) describes RELAY as the radio keying the amplifier and ALC as power control. Neither supplies positive evidence of RF silence.

## If the exciter ignores inhibition

A fixed delay cannot solve indefinite RF. The [independent hold experiment](../../simulator/reset_hold.py) assumes a separate powered latch can maintain the already keyed K3 position through CPU1 reset, with K15 retained, PA inhibited independently and both exciter inhibits maintained. The fixture models only K3 retention and incident power. It does not validate PA or load safety while waiting.

The [24 scenarios](hold.csv) use an illustrative detector upstream of K3, 0.1 ms sampling, a 1 mW detection floor and 2 ms continuous quiet after PTT goes inactive. The PTT indication clears at 10 ms except in the held case. The latch has no timeout that forces switching. Unknown detector state, persistent drive or held PTT kept K3 stationary for all 50 ms. With an ignoring exciter manually unkeyed at 10 ms, first movement occurred at about 29 ms after reset.

False silence, RF returning during travel and loss of latch control all permitted movement under drive. Independent control of the RF source throughout contact travel and bounce would still be required, along with a verified safe load or dissipation path if drive persists. No such circuit has been demonstrated on these amplifiers. The latch is a simulator experiment only. It must not be assumed safe to leave the PA input connected indefinitely.

## Reproduce offline

Use the project environment with simulator, experiments and c-lab on PYTHONPATH. From c-lab, build the updated AUTO pair and graphics guest and write results to a scratch directory. No physical radio or serial connection is used.

~~~text
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,graphics=True)"
python expiry_probe.py expiry.csv
python expiry_probe.py fast_drive.csv --drive
python ../simulator/reset_hold.py hold.csv
python ../tests/qualify_fidelity.py
~~~
