# When AUTO lets an exciter transmit

[Transfer contact tests](../hot-transfer/README.md) · [Private SPI format](../../c-lab/SAFETY-LINK.md) · [Guest code](../../c-lab/safety_link.h) · [Injection harness](../../c-lab/release_qualification.py) · [Results](matrix.csv)

This experiment runs replacement CPU1 and CPU2 on 37 virtual hardware profiles. It does not run 37 original applications. It observes the simulated RB15 and RB14 output commands every 0.5 ms. A mask of 3 inhibits both inputs. Masks 1 and 2 permit the corresponding input.

## Results

All 703 cases passed across the 37 profiles. The following times are simulated elapsed times to observe both inhibits asserted after installing each injection.

| Injection | Observed response |
|---|---|
| Previous transmission with its sequence corrected to the current value, or missing valid preparation | Stayed inhibited on rekey |
| Wrong input, level, high transaction bits, missing confirmation, excessive forward jump or withdrawal | 1–1.5 ms |
| Valid antenna change while keyed | 1–3 ms |
| Corrupted return echo of the antenna byte | 3.5 ms |
| No route updates, other commands still flowing | 5.5–7.5 ms, depending on age at injection |
| Overlapping PTT or zero voltage sample | 0.5 ms |
| ADC stalled | 2 ms in this fixture |
| Duplicated or backward release numbers, or CPU1 commands replaced by zero | 3 ms |
| One renewal erased or healthy sequence rollover | Continuous permission for input 1 |

The [196 separate expiry trials](expiry.csv) passed, including 48 reset trials at 2–2.5 ms, processor power loss at 2–2.5 ms and a stopped CPU1 at 2.5–3 ms. These times include the simulated scheduler and wire. The timer runs from the last accepted request. The [normal key trials](key.csv) passed on both inputs as part of 370 regression cases covering keying, cold boot, shutdown and interrupted writes, integrated operation, supply, alarms and radio control. [Guest hashes](guests.sha256) identify the tested images.

## Who makes the decision?

1. CPU2 samples the two active-low PTT inputs on RF12 and RD14. It increments a ten-bit transaction number when the observed PTT or antenna pair changes. It reports the owner, transaction and cached assignments to CPU1. Overlap, a direct handoff or a route change while keyed locks both inputs until both PTTs clear.
2. While muted, CPU2 must receive a command for that transaction, input and level with an already qualified supply. A release word cannot choose a new level and authorize it in the same exchange.
3. CPU1 checks the expander registers on entry to transmit, waits for its switching and pre-bias sequence, then compares the reported owner and antenna pair with its own selection. It sets the route confirmation bit only for a matching release. [CPU1 readback](../../c-lab/standby.c) covers the commanded filter, antenna and ATU settings.
4. CPU2 checks that confirmation, the stored preparation, the live PTT, the transaction, the advancing sequence, the pair handshake and its own supply feedback before accepting the request. It also requires the existing AN2 no-load indication on first admission. Current can rise after release. CPU2 checks the supply again after servicing the ADC and protection inputs, even on a duplicate frame.
5. A conflicting advancing grant or an explicit withdrawal under held PTT cancels permission until unkey. Repeated and backward sequences cannot refresh permission. Five 0.5 ms ticks without a renewal latch a link fault. The independent route age limit is 10 ms from the last accepted assignment. A queued frame can change the delay measured from the start of a test.

The [rail guard](../../c-lab/rail_guard.h) requires 20 ms within 5% of the simulated target to settle and uses a 10% running window. AUTO withdraws qualification if the last conversion is older than 3 ms. These are experimental values.

## Limits

CPU2 has no independent mechanical contact feedback. It checks CPU1's readback indication against a shared route and local conditions. A stuck contact, a false confirmation or a transmitter ignoring inhibit can still leave RF present. See the [CPU1 loss study](../release-expiry/README.md). Neither the voltage model nor the timing has been qualified on an amplifier.

The eight-bit sequence and ten-bit transaction wrap. The transaction counts observed changes, including both PTT edges. Identical words after wrap or reset, or a faulty peer emitting a plausible advancing stream, are indistinguishable on this link. The route message itself has no independent sequence. Tests exercise bounded delays and ordinary link faults.

## Reproduce

From the repository's configured simulator environment, change to `c-lab` and run the following commands with assertions enabled.

~~~sh
python qualify.py results-release --workers 7 --groups key cold event full supply keyed_alarm radio
python release_qualification.py matrix.csv
python expiry_probe.py expiry.csv
~~~

Use a fresh results directory. The first command builds the paired guests including the graphical CPU1. The injection harness uses the graphical pair, independent −30 and +30 ppm clocks and register timing. Its starting condition is an established transmission on input 1. The normal key suite separately exercises both inputs. Each injection checks unchanged CPU1 EEPROM and rejects any observed permission for the other input.

The CSV counts release requests seen on the wire before editing. For the two rekey trials, the output must stay inhibited throughout the new assertion, so mute time is blank. Other delays start when the injection is installed. A zero fault code can accompany a local PTT lockout. A link fault requires recovery beyond simply resuming the stream.
