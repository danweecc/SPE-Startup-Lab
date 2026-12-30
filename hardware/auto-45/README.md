# AUTO checks alongside the 45-label stock audit

These experiments use the development C source on the 37 existing replacement profiles. The stock additions have no new replacement profiles. Selecting bundled v0.26.0 runs the previous binary. Use a locally built AUTO pair to reproduce these results. All measurements are simulator outputs.

## Dependencies

The [audit](../fidelity/README.md) includes [source tables](../fidelity/inputs.zip). In private.csv, WATCH CPU1 used 53 or 54 monitored read slots and 32 write slots, while CPU2 wrote four. Both AUTO processors recorded zero reads and writes to that region. State comparisons at boot, band change and input change matched on all 37. The host still supplies the virtual board, identity, test stimuli and some fixed peripheral responses. These tests cannot establish independence from every simulator service.

Of 99 hardware identity fixtures one difference remains. With profile 5 and identity 23, stock uses an ATU admission limit of 500 and AUTO uses 350. We retained the more conservative limit pending verification.

## EFHW detector and 6 m search

CPU1 allows one extra reverse detector count when screening the initial averaged reading. This reduces acceptance of loads just over the 3.50 limit but can also reject loads just below it. Near the 6 m boundary the search tries capacitance offsets of ±1, ±2 and ±3 with room for verification and return within 40 probes. Final acceptance reserves extra margin at a reflection coefficient of 0.19. A repeatable return to the starting network after an unsuccessful search now reports **no match** and leaves memory alone. Inconsistent returns and hard faults still follow protection handling.

- [Exhaustive comparison](oracle.csv) tested 128 × 1,024 × 2 modeled networks per frequency independently of CPU1. Five minima exceed 1.50. At 52.649 MHz the minimum is 1.4997998, too close to claim a reliable pass with the simulated ADC.
- [Three detector seeds on profile 7](edge.csv) gave 18 no-match results at six challenging frequencies, all with zero writes. The 7.006 and 50.100 MHz controls saved on every seed. The 29.143 MHz control reached protection with no writes.
- [111 runs across 37 profiles](matrix.csv) repeated the 29.143 MHz rejection, 50.100 MHz save and 53.062 MHz no-match once per profile. These are targeted checks. The earlier full sweep comparisons retain their original firmware and detector versions.

## Reversible virtual EEPROM

[Recovery results](rollback.csv) cover a setting and a three-byte ATU change through CPU1, followed by logical restore. Cold restarts at journal arming and after a target page write recovered the original data outside the scratch region in all 74 cases. The test captures completed page operations and does not model arbitrary mid-byte brownouts.

**Restoring settings alone left 68 or 69 bytes different in the journal.** Full snapshots restored all 262,144 bytes in a fresh workspace for every profile. The original workspace remained intact. This includes simulated spare space. The prototype journal uses addresses within 0xC000 through 0xE8FF. Safe physical reservation remains unverified.

Stop the simulator before taking a snapshot. From c-lab with the [batch environment](../../experiments/README.md) active, replace 7 with the AUTO profile number and use a workspace containing its saved auto-07.sqlite3 file.

```sh
python auto_snapshot.py export MY_WORKSPACE 7 before.bin
python auto_snapshot.py restore before.bin NEW_WORKSPACE
```

The archive and destination must be new. Restore verifies the digest and profile and reads back the image. The tool saves virtual EEPROM only. It cannot recover a physical bootloader, convert an AUTO workspace into a stock image or resume a running processor. Keep an independent copy of the original stock workspace.

## Repeat the offline tests

With the local development guests compiled, run from c-lab. Use a fresh results directory.

```sh
python efhw_edges.py results
python edge_matrix.py results/matrix.csv 4
python native_storage.py results/rollback.csv --audit
python -m unittest test_auto_snapshot
```
