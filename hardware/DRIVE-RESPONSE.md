# From input overdrive to PA bias withdrawal

[Repeated overdrive, bias recovery, IC5 and timed peripheral tests](DRIVE-BURSTS.md)

**The stock processor waits for a persistent fault. The 2011 2K-FA schematic also shows an analog path that can inhibit bias without waiting for CPU1.** Neither observation establishes the instant when RF at the output or at any relay becomes negligible. These are offline tests. Never interpret a timeout as a permissible duration of overdrive.

[152 stock traces](response-study/drive.csv) · [Test source](../simulator/drive_delay.py) · [Related RA15 and recovery tests](PROTECTION-TIMING.md) · [Bias circuit](BIAS-READINESS.md)

## What the processor did

All times start at assertion of CPU1 RA14 (/PW_IN_PROT, active low). A high RF1 requests bias inhibition. The table groups 38 package labels, representing 35 distinct CPU1 images. The two phases differ by one 0.5 ms scheduling interval. Each range gives the two observed endpoint times, without extrapolating to other phases or worst-case operation.

| Profiles | Timer ticks | Fault bit set (ms) | First RF1 high (ms) | Builds |
|---:|---:|---:|---:|---|
| 3 | 80 | 80.5–81 | 81–81.5 | July 2019 and April 2020 1.5K |
| 4 | 80 | 80.5–81 | 91.5–92 | September and December 2020 1.3K and 1.5K |
| 18 | 100 | 100.5–101 | 109.5–110 | Later compact models including both Taurus families |
| 4 | 100 | 100.5–101 | 111.5–112 | March–July 2021 1.3K and 1.5K |
| 1 | 500 | 500.5–501 | 506–506.5 | February 2019 1.5K |
| 7 | 1000 | 1000.5–1001 | 1001–1001.5 | 2015/2018 1.3K and post-2011 2K |
| 1 | 1000 | 1000.5–1001 | 1031.5–1032 | May 2011 2K |

For example, on **08_06_26_A_V3.pk2**, phase zero, CPU1 read PORTA at +0x30E8 and armed 100 ticks by 1 ms. At 101 ms, RAM 0x3EC bit 1 was set and RD6 was low. At 110 ms, +0x1099C wrote LATF with bit 1 high. The extra 9 ms came after qualification. Across the whole set, the gap between fault and output was 0.5–31.5 ms. The timer value alone cannot predict that gap.

### Measurement boundaries

The bench starts stock applications with synthetic EEPROM, CAT and ATU enabled. It requests the LCD, supplies CI-V frequency data, visits SET, returns via DISPLAY, selects OPERATE and keys input 1 with fixed ADC values. A checkpoint requires RF1 low, RA14 high and the overdrive fault clear. The bench then changes the digital input alone.

* All 38 unasserted controls remained clear for 1.8 s.
* All 38 pulses of 40 ms armed the timer. None produced a sampled fault or an RF1-high write during 1.8 s.
* Both sustained assertions per build ran until the flag and output appeared, with a 1.8 s ceiling. Every first observed RF1 rise agreed with the write hook at SFR offset 0x86160 (LATF).
* The CSV gives CPU1 application offsets for the first PORTA read while low and the RF1 write, RAM offsets, timer peak and observed times. The first PORTA read alone does not identify which bit the code tested. Timer arming supplies the independent evidence of recognition. Blank fields mean no observation before the trial ended.

Instruction locations are exact for these binaries. Timing is quantized to 0.5 ms of simulator time. A physical propagation delay, a minimum triggering pulse width, and a worst-case interrupt latency cannot be deduced. Other operating conditions can select different timeouts, including [COMBINER on early 1.5K firmware](../docs/PK3-2019.md). The original non-Taurus 1K-FA is outside this population.

## Can the analog path act first?

On the [2011 2K-FA drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), follow sheets 15, 18–19 and 7. U28 senses input overdrive. Its output branches before the filtered digital report reaches RA14.

~~~text
U28 → D7 ─┐
U27 → D6 ─┴→ R22/C9 → U22C → R19 ─┐
CPU1 RF1 → U13 → D9/R24 ──────────┴→ U22D → Q2/Q3 → TP11 → PA bias
~~~

Either detector can oppose the positive bias command while RF1 remains low. R22 × C9 gives 10 µs for one RC stage. That is neither a trip delay nor a bound on the decay of gain. R23/C10, bias distribution, device response and residual feedthrough matter. See [bias recovery](BIAS-RECOVERY.md) and [ALC and leakage](ALC-FEEDTHROUGH.md). No equivalent smaller-board circuit or measured RF envelope has been verified here.

A digital-only pin injection leaves the comparator branch inactive. The [separate model check](../tests/test_drive_response.py) deliberately delays the digital report and verifies that a raw comparator trip can inhibit modeled bias first. This tests the assumed topology. It cannot establish attenuation, remove the exciter signal, or certify cold switching.

## Other peripheral trials

[Paired panel and counter results](response-study/lcd-counter.csv) · [Capture, UART, bus and reset results](response-study/recovery.csv)

* **Panel.** The optional Leader Time timing model at 2.4576 MHz and 16 clocks per accepted transfer produced the same 371-byte LCD reply digest as the fast path on every build. All reached Standby and SETUP. Zero early accesses and zero busy status samples were recorded. An explicit back-to-back test exercises busy status. Aggregate host time through SETUP increased from 76.39 to 104.13 seconds (+36%, six concurrent workers, fast first). This is a workload comparison, independent of real amplifier speed. MCU-only reset now retains the powered panel and accepts repeated character-generator selection.
* **RF counter.** With CAT off, a 14.050 MHz source drove the divided input for 450 ms followed by 250 ms off. Guest Timer4 reads peaked at 7,025 counts in 31 profiles and 14,050 in seven, consistent with 4 and 8 ms at RF/8. IC1 totals count passive candidate edges, not serviced interrupts.
* **CPU2 capture.** A synthetic 1,475 rpm equivalent at two pulses/revolution supplies 59 edges over 600 ms. IC5 mode 6 follows the [Microchip capture reference](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect15_InputCap_61122C.pdf). The 32 enabled profiles each serviced 59 interrupts and read 59 FIFO entries. Six 2K profiles left IC5 disabled. CPU2 explicitly wrote PR2=449 in 13 profiles and PR2=0 in 19. With the fixture's modulo (PR2+1) rule the latter have a single timestamp. Treat those as FIFO coverage only. The physical source of RD12 and hardware behavior at zero period remain unverified. See [earlier duty-cycle trials](ANALOG.md).
* **UART and I²C.** The selected CPU1 UART2 bench queues 10-bit frames at an assumed 9,600 baud, with eight slots per direction and slice-boundary delivery. All returned 371 bytes with no rejected or lost bytes. Separate tests force overrun and recovery. Scripted EEPROM address probes on the paused controller exercise busy NACK, contention and successful retry. They carry no data. These probes do not test stock retry policy, electrical arbitration or bit timing.
* **Recovery.** The fixture stops each core in turn for two slices under a synthetic 1 ms watchdog. The other clock continues. Each disposable flash copy completes a scratch write and retains it when reset interrupts a pending page erase. This is an atomic operation model outside executable flash. It does not exercise a vendor loader, fuse configuration, real erase interruption or processor-issued NVM instructions. All 38 reached Standby after each individual restart. LCD state is a liveness indicator only.

### Repeat locally

From the repository root, with the simulator dependencies and native backend available, supply a directory containing the missing stock packages. The runners also check the bundled library by hash. Use a fresh output directory. Timed serial and capture fixtures are opt-in and scoped to the bench.

~~~powershell
$env:PYTHONPATH = "simulator"
python simulator/fast_blocks.py
python simulator/drive_delay.py drive.csv --library PATH_TO_LIBRARY
python simulator/bench_timing.py lcd-counter.csv --library PATH_TO_LIBRARY
python simulator/bench_recovery.py recovery.csv --library PATH_TO_LIBRARY
python tests/test_drive_response.py
~~~

The last command checks committed evidence and peripheral behavior without firmware.

## Per-build instruction locations

Times below are milliseconds for phase zero / phase +0.5 ms. Offsets are relative to CPU1 application start.

| Model | Package | PORTA read | LATF write | Fault | RF1 high |
|---|---|---:|---:|---:|---:|
| 2K-FA | 17_05_11_A.pk1 | 0x2a28 | 0xd254 | 1000.5 / 1001.0 | 1032.0 / 1031.5 |
| 2K-FA | 16_03_16_A_3s.pk1 | 0x2cf8 | 0x106d4 | 1001.0 / 1000.5 | 1001.5 / 1001.0 |
| 2K-FA | 11_10_17_C_3s.pk1 | 0x2cf8 | 0x11944 | 1001.0 / 1000.5 | 1001.5 / 1001.0 |
| 2K-FA | 13_08_20_A.pk1 | 0x2cf8 | 0x12178 | 1000.5 / 1001.0 | 1001.0 / 1001.5 |
| 2K-FA | 13_08_20_D.pk1 | 0x2cf8 | 0x121a0 | 1000.5 / 1001.0 | 1001.0 / 1001.5 |
| 2K-FA | 08_06_26_A.pk1 | 0x2d2c | 0x12228 | 1000.5 / 1001.0 | 1001.0 / 1001.5 |
| 1.3K-FA | 14_10_15_A_15s.pk2 | 0x2d40 | 0x109e0 | 1001.0 / 1000.5 | 1001.5 / 1001.0 |
| 1.3K-FA | 31_07_18_C_15s.pk2 | 0x2dc0 | 0x12324 | 1001.0 / 1000.5 | 1001.5 / 1001.0 |
| 1.3K-FA | 30_09_20_D.pk2 | 0x2e9c | 0xf43c | 80.5 / 81.0 | 91.5 / 92.0 |
| 1.3K-FA | 02_12_20_C.pk2 | 0x2ea4 | 0xf504 | 80.5 / 81.0 | 91.5 / 92.0 |
| 1.3K-FA | 09_03_21_A.pk2 | 0x2ea4 | 0xf74c | 101.0 / 100.5 | 112.0 / 111.5 |
| 1.3K-FA | 09_11_21_B_V3.pk2 | 0x30b4 | 0x105c4 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 09_11_21_C_V3.pk2 | 0x30b4 | 0x105c4 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 21_09_22_A_V3.pk2 | 0x3174 | 0x1065c | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 19_09_23_A_V3.pk2 | 0x3118 | 0x107b4 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 26_07_24_A_V3.pk2 | 0x3118 | 0x108b4 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 22_10_24_A_V3.pk2 | 0x3118 | 0x108b4 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 15_04_26_A_V3.pk2 | 0x30e8 | 0x1099c | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.3K-FA | 08_06_26_A_V3.pk2 | 0x30e8 | 0x1099c | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K-FA | 13_02_19_B.pk3 | 0x2dec | 0x141b4 | 500.5 / 501.0 | 506.5 / 506.0 |
| 1.5K-FA | 29_07_19_A.pk3 | 0x2e78 | 0x141bc | 80.5 / 81.0 | 81.0 / 81.5 |
| 1.5K-FA | 17_04_20_A.pk3 | 0x2e74 | 0x147f0 | 80.5 / 81.0 | 81.0 / 81.5 |
| 1.5K-FA | 17_04_20_E.pk3 | 0x2e78 | 0x1466c | 80.5 / 81.0 | 81.0 / 81.5 |
| 1.5K-FA | 30_09_20_D.pk3 | 0x2e9c | 0xf43c | 80.5 / 81.0 | 91.5 / 92.0 |
| 1.5K-FA | 02_12_20_C.pk3 | 0x2ea4 | 0xf504 | 80.5 / 81.0 | 91.5 / 92.0 |
| 1.5K-FA | 09_04_21_B.pk3 | 0x2e9c | 0xf650 | 101.0 / 100.5 | 112.0 / 111.5 |
| 1.5K-FA | 13_05_21_A.pk3 | 0x2ed8 | 0xf45c | 100.5 / 101.0 | 111.5 / 112.0 |
| 1.5K-FA | 01_07_21_A.pk3 | 0x2efc | 0xf5f8 | 100.5 / 101.0 | 111.5 / 112.0 |
| 1.5K-FA | 28_09_21_A_V3.pk3 | 0x2f38 | 0x102a8 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K-FA | 18_10_21_B_V3.pk3 | 0x2fec | 0x1034c | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K-FA | 24_01_24_A_V3.pk3 | 0x3118 | 0x10828 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K-FA | 29_07_25_A_V3.pk3 | 0x30e8 | 0x10884 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K-FA | 08_06_26_A_V3.pk3 | 0x30e8 | 0x1099c | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K Taurus | 02_05_24_A_T.pk4 | 0x3118 | 0x106f8 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K Taurus | 28_03_25_A_T.pk4 | 0x3148 | 0x10718 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K Taurus | 29_04_25_A_T.pk4 | 0x3148 | 0x106a4 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1.5K Taurus | 08_06_26_A_T.pk4 | 0x3118 | 0x10708 | 101.0 / 100.5 | 110.0 / 109.5 |
| 1K Taurus | 08_06_26_A_T.pk5 | 0x3118 | 0x1067c | 101.0 / 100.5 | 110.0 / 109.5 |
