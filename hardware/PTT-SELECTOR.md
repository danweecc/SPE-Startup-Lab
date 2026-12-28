# Input selection can disagree with transmitter inhibit

[Two-radio tests](PTT-OVERLAP.md) · [CAT modes](rf-study/modepeer.csv) · [Delayed PTT](rf-study/modedelay.csv) · [Timing sweep](rf-study/peersweep.csv) · [10 µs replay](rf-study/zoompeer.csv)

**An older input selection received over SPI can supersede CPU2's PTT selection before transmitter release.** This is a simulated firmware interaction. The cable, external radio and actual RF behaviour are unverified. Here mask 1 means the input 1 path is released, mask 2 input 2, and mask 3 neither. These meanings follow the 2K drawing and are provisional for smaller models.

## Isolating the effect

No serial reply traffic or RF stimulus was applied. Requests were PTT2, both, PTT1, neither for 450 ms each. All 116 profiles reported 2 → 0 → 1 → 0. The 37 Icom and 42 Kenwood trials included the firmware's available polling and passive or Y-cable selections. With PTT2 they released input 2 apart from the four 2020 builds retaining mask 3. With CAT NONE, eight 2021 builds instead released input 1 while RD7 selected 2. Delaying the initial assertion by 50 ms eliminated those eight cases. The CAT option alone does not predict this behaviour.

We then moved PTT2 in 2 ms increments from 0 to 100 ms after an OPERATE checkpoint, separately for Icom and NONE. RD7 selected input 2 in all 3,774 trials. The last column is a zero-based input index in CPU2 RAM at the time of the release message.

| Inhibit output at 80 ms | Cases | Selector |
|---|---:|---|
| Input 2 released | 3,242 | 1 |
| Input 1 released | 124 | 0 |
| Both inhibited | 408 | No release message |

The mismatches occurred in 31 builds, 69 times with Icom and 55 with NONE. Both April 2020 pk3 revisions showed no mismatch in this sweep. The September and December 2020 releases on pk2 and pk3 retained both inhibits. The 10 µs replay tested four Icom offsets per build and reproduced 41 cases on 23 builds. The precise phases are scheduler dependent. These are selected test points, not field probabilities.

## Why the outputs can disagree

In November 2021 B pk2, CPU2 +252C stores the PTT2 selection. CPU1 type 0x23 status can write that same byte via CPU2 +1FF0…+1FF8. Type 0x30 carries no input number in the observed release word. CPU2 +1F70 and +1FAC…+1FD4 choose which inhibit to release using the current byte.

In the NONE capture CPU2 selected index 1 at 0.5 ms, received status 0x8C182252 at 1 ms and held index 0 at 1.5 ms. CPU1 sent 0xC0000000 at 13 ms and the field changed to mask 1 at 13.5 ms. A later 0x8C182253 at 158 ms corrected the selector without changing the output in that phase. June 2026 V3 pk2 also reproduced the mismatch at finer resolution.

A replacement implementation should require agreement between the accepted PTT, confirmed route and current peer request before releasing either transmitter. A status update must not silently replace ownership. A software acknowledgement does not establish RF silence.

## Reproduction

From c-lab with the project root on PYTHONPATH, native execution available and FW replaced by the private library path. The first five commands reproduce the antenna comparison. Updates are elapsed ms and bit 0 of type 0x23. Tag16 is decimal 16, tag30hex refers to hexadecimal 0x30.

~~~text
python overlap.py FW overlap.csv
python overlap.py FW split.csv --split
python overlap.py FW longso.csv --long
python overlap.py FW longsplit.csv --long --split
python overlap.py FW oneslot.csv --long --single
python ptt_modes.py FW modepeer.csv
python ptt_modes.py FW modedelay.csv 50
python ptt_modes.py FW peersweep.csv --sweep
python ptt_modes.py FW zoompeer.csv --zoom
~~~

[Overlap harness](../c-lab/overlap.py) · [Selector trace](../c-lab/ptt_modes.py) · [Firmware-free checks](../tests/test_overlap.py)
