# PTT arbitration, SO2R and transmitter inhibit

[Hardware index](README.md) · [CPU2 timer](PTT-REKEY.md) · [Board observations](BOARD-EVENTS.md) · [Inhibit connections](TX-INHIBIT.md)

**CPU2 accepts one source at a time.** Input 1 wins a simultaneous scan, even when the panel selects input 2. An already accepted input 2 keeps ownership until released. Antenna assignment explains the earlier unexpected SO2R handover result. A separate test also found a timing-dependent disagreement between the selected input and transmitter inhibit.

All tests used paired stock applications offline. Only the selected path received simulated detector inputs. The experiment does not model two real transmitters, the auxiliary termination or the radio's reaction to inhibit. [SPE's 1.3K manual §4.1](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf#page=14) describes the second radio receiving via the SO2R connection. Do not rely on these findings for safe simultaneous transmission.

## Correction to the earlier SO2R result

The original fixture selected ANT1 for both 14.060 and 7.140 MHz. Every checked build displayed “SO2R ERROR ANTENNA SELECTION” in the extended trial. The earlier finding that only three switched input describes a conflict.

We verified the SO2R checkbox after saving and restarting the virtual board on 32 builds. After 300 ms with both requests, only PTT2 remained asserted for three seconds. Each row below was repeated with and without detector stimulus.

| Assignment | LCD error | RD7 selected 2 | Mask 2 | Both inhibited |
|---|---:|---:|---:|---:|
| [Shared antenna](rf-study/longso.csv) | 32 | 3 | 22 | 10 |
| [20 m ANT1 and 40 m ANT2](rf-study/longsplit.csv) | 0 | 32 | 28 | 4 |
| [Only the 40 m slot selection bit changed](rf-study/oneslot.csv) | 0 | 32 | 28 | 4 |

The last control retained the original assignments and selected the existing second slot. Only the two August 2020 and June 2026 2K applications switched RD7 in the conflict. The other five builds in the 37-package collection had no verified SO2R checkbox in the tested configuration. October 2015 and July 2018 pk2 and May 2011, March 2016 and October 2017 pk1 were tested in their available mode. The earlier non-Taurus 1K is outside this study.

## Overlapping requests

[Separate antennas](rf-study/split.csv) · [Shared fixture](rf-study/overlap.csv). Eight sequences in each of 69 configurations yielded 552 trials per table. Two Icom sources sent CAT data at 9600 baud. The profiles included 32 on, 32 off and five without a verified option.

| Assertion order | CPU2 reports through the overlap and handover |
|---|---|
| Simultaneous, either panel choice | 1 → 0 → 2 when PTT1 releases |
| Input 1 leads by 250 µs, 1 or 100 ms | 1 → 0 → 2 |
| Input 2 leads by 250 µs | 1 remains accepted when PTT2 releases |
| Input 2 leads by 1 or 100 ms | 2 → 0 → 1 |

All 69 agreed on the SPI tag 16 sequence in both fixtures. The first scan at 0.5 ms saw both requests for a 250 µs lead. This depends on sampling phase. June 2026 V3 CPU2 checks RF12 at +25FC before RD14 at +2640. A new owner follows the release report after the [6 ms countdown](PTT-REKEY.md).

With separate antennas RD7 agreed with the winner after 300 ms and the remaining PTT after another 500 ms. No sampled mask 0 released both radios. Every single release matched RD7 in this capture. The September and December 2020 pk2 and pk3 builds kept both inhibited. Both April 2020 pk3 revisions also had mask 3 and RF1 high at 300 ms with SO2R off in the reversed-panel tie.

For June 2026 V3 pk2 with SO2R on, after releasing PTT1 CPU2 reported release and inhibited both at 0.5 ms. RA7 fell at 0.81 ms. RF1 rose and KIN dropped at 4.81 ms. PTT2 was reported at 6.50 ms and RD7 switched at 6.51 ms. Filter codes changed to 0xA0 at 6.60 and 0x80 at 27.50 ms. KIN returned at 36.50 ms, bias was requested at 38.50 ms and mask 2 appeared at 39.25 ms. K_OUT remained asserted. RA7 returned at 257 ms. The first 10 ms of each phase used 10 µs slices, then 250 µs.

See [the selector timing study](PTT-SELECTOR.md) for the separate PTT2 mismatch and reproduction instructions.
