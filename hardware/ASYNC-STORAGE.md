# CPU1 asynchronous EEPROM and telemetry

See the [follow-up measurements](STARTUP-HEADROOM.md) for the optimized startup, reset vector timing and byte-level rollback audit.

These measurements use the replacement CPU1 AUTO Full and CPU2 AUTO pair with 37 firmware-derived board profiles. They cover the modeled CPUs, virtual UARTs, I²C2 and EEPROM. No physical amplifier was connected. The CPU1 driver applies to AUTO. The separate WATCH test target retains its existing storage implementation. The change does not touch any stock firmware or bootloader.

## What changed

[CPU1 storage](../c-lab/async_storage.h) owns I²C2. It starts a hardware action, checks for completion on a subsequent service opportunity and yields immediately if the bus is busy. The idle loop can advance pending bytes between foreground passes. Only the foreground publishes completion. This is cooperative polling with interrupts enabled. It needs no new I²C interrupt vector.

```mermaid
flowchart LR
    A[Startup reads] --> Q[One I2C2 owner]
    B[ATU cache miss] --> Q
    J[Journal and readback] --> Q
    Q --> S[Start and address]
    S --> R[Repeated start and receive]
    S --> W[Page transmit]
    S --> P[Probe for write completion]
    R --> E[Stop and publish result]
    W --> E
    P --> E
    E --> V[Journal verifies committed bytes]
    E --> C[Cache and deferred consumers]
```

* The driver performs at most 16 data octets per invocation even when the simulator returns ready immediately. START, repeated START, receive, ACK, final NACK and STOP all have explicit completion checks. The 12 ms deadline is per bus transaction. A normal busy NACK on an acknowledgement probe remains distinct from an unexpected NACK or collision. A timeout sets the bus fault and disables the controller.
* During startup the transmitter remains inhibited. CPU1 services protection and sends inhibited SPI reports while it loads 768 bytes of settings and calibration into RAM. The cache covers 0x0000–0x00ff, 0x7fc0–0x813f and 0x8200–0x827f. It refreshes resident pages on journal reads. A different writer modifying EEPROM behind the driver's back would require invalidation.
* Eight 16-byte lines cover on-demand reads. A missing line defers route admission, tuning recall or the next serial response. It cannot stand in for a real all-ones record. Journal page reads invalidate overlapping lines. The old direct byte writers are excluded from the autonomous build.
* Static CPU1 data grew by 976 bytes, from 9,204 to 10,180 bytes. The remaining gap before the fixed panel buffer is 1,852 bytes. The journal still uses the existing disposable storage fixture. This change allocates no additional nonvolatile space.
* [Telemetry](../c-lab/telemetry.c) shares the existing transfer CRC table. The maximum exclusive cost of emit fell from 8,271 to 2,699 modeled cycles. The new helper also incurs a call and table access. The reduction applies to that symbol alone. The end-to-end measurements below include the helper.

## Execution time

At 72 MHz, 500 µs allows 36,000 cycles. The [previous journal lookup study](CPU1-BUDGET.md) peaked at 35,240 cycles across 320 slots per profile. The [matched experiment](async-study/timing.csv) applies the same menu save, one full telemetry request and two ICOM messages, with opposing 30 ppm clock offsets. The [stress experiment](async-study/stress.csv) repeats those messages every 10 ms while saving.

| CPU1 observation | Peak cycles | Peak µs | Spare µs | Slots over budget |
|---|---:|---:|---:|---:|
| Save, immediate bus | 29,120 | 404.4 | 95.6 | 0 of 11,840 |
| Save, paced bus | 27,893 | 387.4 | 112.6 | 0 of 11,840 |
| Save and 100 full reports/s, paced | 30,682 | 426.1 | 73.9 | 0 of 11,840 |
| Startup ticks 17–350, paced | 35,777 | 496.9 | 3.1 | 0 of 12,358 |

The narrowest margin was on profile 25 at tick 71, where a storage service pass coincided with LCD and instrument work. The startup sample excludes the first 16 ticks, including oscillator startup. The 592 full telemetry replies in the stress run passed independent CRC checks. The single-request runs also checked the 69-byte frame and matched every final EEPROM hash from the previous study, including journal bytes.

Pacing spreads the work over more passes. The menu edit completed after 49.5–50 ms on the immediate bus and 61.5–62 ms on the paced bus, including transport. The paced average CPU cost was slightly higher. Each paced run returned 379 busy indications. The [virtual peripheral](../c-lab/mx_eeprom.py) uses 96 timer ticks per SCL bit for this experiment, equivalent to 375 kHz at 36 MHz. It accounts for address, data, ACK and control events and permits up to 500 µs of accumulated bus time. The normal simulator default remains immediate. EEPROM programming takes a separate simulated 5 ms.

The cycle estimator charges translated blocks, redirects, flash cache misses, peripheral operations and interrupt entry. The wire model batches events. Neither model proves worst-case physical timing. Small changes to code placement or interrupt phasing could consume the remaining startup margin.

## Integrity and interruption

[Readback](async-study/reads.csv) compares a complete logical backup with the seeded EEPROM and repeats five 60-byte reads including the SET-to-ATU boundary, the bank boundary, the final block and a revisit after cache eviction. All 37 complete backups matched, including 4,892 to 6,242 logical bytes per image. These are accelerated virtual UART tests. The simulator does not export arbitrary physical addresses.

[Recovery](async-study/cuts.csv) interrupts a write to address zero after two bytes, restarts from the torn image, and checks that all bytes outside the journal match the original. All 37 profiles recovered with RF1 inhibited and no transfer contact commands. The settings-ready indication returned after 65–65.5 ms. This covers a specific interrupted write. The [focused tests](../c-lab/test_async_storage.py) also check a missing device, a stalled bus, a simultaneous protection event, the absence of legacy writers and a broken quiet interval.

## What a processor reset can and cannot guarantee

[148 driven reset cases](async-study/reset.csv) repeat the [earlier RF experiment](CPU1-BUDGET.md) for each processor, with a responsive and an unresponsive exciter. Commands are sampled every 0.5 ms for 80 ms after reset. No EEPROM data changed.

On every independent CPU1 reset the first modeled contact edge occurred at 3 ms with 10 W available upstream, even when the radio obeyed both inhibits. The responsive model reached quiet after 8 ms on the 2011 2K and 9 ms on the other profiles. CPU2 reset alone produced no movement during the window. These observations do not establish the power dissipated across an actual contact.

The [independent hold experiment](../c-lab/async_reset.py) replays the same signals into two hypothetical relay latches. The latches can delay release of an existing command and cannot pick up a relay. They do not feed back into the guest.

| Independent hold assumption | Responsive radio after CPU1 reset | Unresponsive radio |
|---|---|---|
| Require zero drive, forward sample and held input peak for 2 ms | No release in 80 ms | No release |
| Require zero drive and forward sample for 2 ms, without peak hold | First edge at 13–14 ms, zero modeled drive | No release |

The second row assumes an independent fast indication of actual drive. In both cases the test supplies the actual modeled exciter power to the hold logic. Neither scenario includes drive returning after the quiet period. The fast case measures an optimistic limit. Software cannot infer it from RF1 or the exciter command. The first row illustrates how the 220 ms peak detector can prolong a hold. No board circuit has been established that keeps RD6 asserted through reset or enforces the independent hold. A real design would need to maintain inhibition through settling and prevent re-keying, including a return of RF during movement. **Independent CPU1 reset remains an unresolved hardware risk.** This experiment does not establish a safe physical bypass or authorize a hardware trial.

## Reproduce

From c-lab with the standard development environment, build the AUTO, PAGE_TEST and AUTO Full targets and use the LT-24064A1-603 display profile. Keep the previous [EEPROM hashes](budget-study/equivalent.csv) available. Run in a separate output directory if preserving these tables.

```text
python async_timing.py ../hardware/async-study/timing.csv
python async_stress.py ../hardware/async-study/stress.csv
python async_readback.py ../hardware/async-study/reads.csv
python async_cuts.py ../hardware/async-study/cuts.csv
python async_reset.py ../hardware/async-study/reset.csv
python -m unittest test_async_storage
```
