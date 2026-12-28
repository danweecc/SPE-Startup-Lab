# CPU1 timing and fault behaviour across 37 board profiles

Follow-up results cover [asynchronous EEPROM, paced bus timing and RF hold experiments](ASYNC-STORAGE.md).

These experiments run replacement AUTO Full on 37 firmware-derived profiles. The original applications supply the hardware comparison. No amplifier was attached.

## A settings save crossed the deadline

At nominal 72 MHz the 500 µs allowance is 36,000 cycles. [Before](budget-study/before.csv), each of the 37 profiles exceeded it once. The worst was profile 25, the 1K Taurus, at slot 28. Of 44,740 modeled cycles (621.4 µs), 10,594 belonged to end_idx, 10,470 to backup_next and 10,017 to local_read. The last figure includes other callers. The profiler assigns each translated block to its ELF symbol, including inlined code, and accounts separately for interrupt entry. It checks the sum against the [cycle model](../c-lab/cycle_model.py) every slot.

The journal was still checking every later EEPROM group after reaching the end of the edit. [The new lookup](../c-lab/journal.h) binary searches the ordered logical start indices, then stops at the first group beyond the edit. [The generator](../c-lab/serial_layout.py) limits the table to 128 groups, so the initial seek needs at most seven comparisons. Physical page addresses need not be ordered. The existing cooperative service still prioritizes protection and the processor link, issues one journal operation at a time and separates heavy LCD work from storage. No change to the on-media record format.

| CPU1 workload | Maximum cycles | At 72 MHz | Over budget |
|---|---:|---:|---:|
| Original lookup, 48 slots per profile | 44,740 | 621.4 µs | 37 / 1,776 |
| [New lookup](budget-study/after.csv), same workload | 34,813 | 483.5 µs | 0 / 1,776 |
| [Extended](budget-study/extended.csv), 320 slots per profile | 35,240 | 489.4 µs | 0 / 11,840 |

The workload saves a menu edit, requests a dashboard frame and sends 14.050 MHz ICOM traffic on both CAT ports. CPU1 runs at −30 ppm and CPU2 at +30 ppm. See the exclusive contributions [before](budget-study/before-functions.csv), [after](budget-study/after-functions.csv) and [over 160 ms](budget-study/extended-functions.csv). The new short peak is telemetry-heavy. The later peak at slot 97 includes wait_bus, receive_bytes, LCD work and field initialization. [Final EEPROM comparisons](budget-study/equivalent.csv) include journal bytes.

**Only 760 modeled cycles remain at the longest peak.** The estimate includes branch redirects, flash line misses, peripheral accesses and interrupt entry. It does not stall the processors for actual I²C wire time. Even 64 data bytes with ACKs alone would take 1.44 ms at 400 kHz. The page driver still needs byte-level asynchronous operation and hardware timing validation before claiming a physical deadline.

## RF path and reset

```mermaid
flowchart LR
  TX[Exciter] --> IN[Input transfer]
  IN --> PA[PA with bias] --> OUT[Output transfer]
  IN --> BY[Bypass] --> OUT
  OUT --> ATU[Filter and ATU path] --> ANT[Antenna]
  CPU2[CPU2 inhibits] -.-> TX
  ALC[CPU1 ALC] -.-> TX
  RF1[CPU1 RF1] -.-> PA
```

Functional overview only. See [contact routing](RF-ROUTING.md) for the physical paths. [Fault trials](budget-study/rf.csv) use 10 W requested drive, matched load, illustrative 10× power gain, 48 V fixed, exponential gain response (0.43 ms rise, 0.5 ms fall), independent detector decay and held PTT. Commands are sampled every 500 µs for 80 ms after a 10 ms driven precondition. Each trial compares a radio responding to ALC and both inhibits together against a radio ignoring both. The responsive model cuts drive immediately when both inhibits assert. It cannot resolve the individual cable assignment. A floating RF1 conservatively requests gain. Both warning inputs together model a hardware bias clamp.

The relay model applies 5 ms pickup, 3 ms release and 0.5 ms bounce to 0x21 bit 7 and RD6. Drive at an edge is upstream available power. PA power assumes both modeled contacts made. Neither quantity measures voltage across a moving contact. First quiet means zero requested RF reaching the input and zero forward detector sample. It excludes the slower peak hold. Require confirmed quiet throughout movement and settling before considering a bypass. A reset can remove software’s ability to enforce that condition.

### Observed outcomes

All 592 trials preserved the EEPROM. A blank edge time means no modeled movement during the window. In that case the zero peak-at-edge columns are placeholders.

| Fault | First edge | Responsive drive at edges | Unresponsive drive at edges | Final commands |
|---|---:|---:|---:|---|
| Independent CPU1 reset | 3 ms | 10 W | 10 W | Expander only |
| CPU1 rail loss | 26 ms | 0 W | 10 W | Expander only |
| CPU1 hang | 35 ms | 0 W | 10 W | Expander only |
| CPU2 reset, rail loss, hang, SPI loss or both warnings | None | — | — | Both held |

The responsive CPU1 reset trials first reached quiet at 8 ms on 36 profiles and 10 ms on one. RD6 had already released. With both warnings asserted the held detector trace kept the commands active through 80 ms, unlike the earlier [zero-drive fixture](ram-study/keyed.csv). No case demonstrated a completed safe bypass. A reset-independent inhibit and real contact measurements remain open requirements.

## Supply and protection

```mermaid
flowchart LR
  OP[Operate and power level] --> SEL[P1 and CPU2 RG0/RG1] --> V[PA rail]
  V --> FB[Voltage and current feedback] --> GUARD[Supply supervision]
  GUARD --> PERMIT[Transmit permission]
  STBY[Standby] --> DECAY[Rail decays toward zero]
```

```mermaid
flowchart LR
  DET[RF detectors] --> ADC[ADC and peak hold] --> C1[CPU1]
  WARN[Active-low warnings] --> C1
  C1 --> B[RF1 bias request]
  C1 --> A[ALC and transfer commands]
  C1 <-->|SPI| C2[CPU2] --> I[Exciter inhibits]
```

[Bias recovery](BIAS-RECOVERY.md), [ALC](ALC-FEEDTHROUGH.md) and [CPU2 loss](CPU2-HANG.md) explain why a bias command alone cannot establish absence of RF.

## Frequency selection and model differences

```mermaid
flowchart LR
  CAT[Radio CAT] --> C2[CPU2] --> CACHE[CPU1 frequency cache]
  RF[RF divider] --> T[Timer4 gate] --> CHECK[Stability and calibration]
  CACHE --> PICK[Source selection]
  CHECK --> PICK --> BAND[Band and sub-band] --> MEM[ATU memory]
  BAND --> F[Filter selection]
```

[Counter](../docs/RF-COUNTER.md) · [CAT priority](../c-lab/CAT-PRIORITY-37.md) · [Per-build pin evidence](budget-study/pins.csv)

* All 37 stock CPU1 traces enable UART1 (BRG 0xe9), OC2 and OC3 (0x800e, RS 0xa50 and 0xc80). AUTO lacks these initialization writes. RF2/RF3 are the reference PORT pair. RD1/RD2 are contrast and illumination on the 2K drawing. Do not assume identical loads or apply those duty values blindly.
* RG0 toggles in every stock sweep. RA7 toggles in 14, has no later writes in five and lacks a dedicated activity row in 18. The last group remains unresolved. The phase snapshot alone cannot identify its load.
* Stock CPU2 explicitly selects AN3–5 only on the six 2K profiles. AUTO scan masks 0x13f and 0x107 reproduce the two channel sets. Analog pin configuration alone overstates the number of monitored rails on smaller models.
* The [expander map](expander-pins.csv) and [filter sweeps](filter-observed.csv) cover 31 smaller profiles using 0x22. All 806 sampled steps match the predictions across 13 overlap, ten direct and eight gap profiles. B2–B6 stayed low in these tests. Their destinations remain unknown. The 2K uses a different filter interface.

## Virtual EEPROM

```mermaid
flowchart LR
  EDIT[Logical edit] --> MAP[Ordered page groups] --> OLD[Read old 64-byte page]
  OLD --> SAVE[Backup and verify] --> ARM[Arm journal] --> APPLY[Apply and verify] --> CLEAR[Clear marker]
  ARM --> RESET[Interrupted apply] --> VERIFY[Check backup digest] --> UNDO[Restore old pages] --> CLEAR
```

The journal test reserves virtual storage. No physical spare region or bootloader rollback has been certified. Preserve the entire factory image. Do not use this fixture to allocate physical EEPROM.

## Reproduction

From c-lab use the same toolchain and LCD profile LT-24064A1-603 for both builds. Preserve the baseline AUTO Full and CPU2 ELF files from c1d3c12 in build/before-budget. Rebuild the current pair in build. Use an empty output directory for a fresh comparison.

```text
python budget_profile.py results/before build/before-budget 48
python budget_profile.py results/after build 48
python budget_profile.py results/extended build 320
python budget_equivalence.py build/before-budget build results/equivalent.csv
python budget_rf.py results/rf.csv
python budget_pins.py
```

The last command regenerates the pin table in hardware/budget-study from existing initialization, GPIO, phase and filter traces.
