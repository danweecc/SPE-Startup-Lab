# Can the two PIC32s restart each other?

[Watchdog recovery, retained RAM, power latch and final SPI timing](WATCHDOG-RECOVERY.md)

**Both processors can reset themselves while logic power stays on.** The available drawings show no path by which a healthy CPU can force the other CPU's reset pin low. The replacement pair therefore agrees over SPI2 and then each performs its own software reset. A failed last exchange can leave only one CPU restarted. The design must handle this as a fault.

## Electrical trace

The source is the [36-page 2K-FA schematic exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). Page numbers are PDF pages. Both sheets identify the processor as PIC32MX360F512L-80.

| Signal | CPU1 | CPU2 |
|---|---|---|
| Board drawing | SCE-PE000083 M1, pp. 14 and 18 | SCE-PE000084 M1, pp. 21 and 26 |
| Processor | U1 pin 13, active-low MCLR | U17 pin 13, active-low MCLR |
| Pull-up | R53, 4.7 kΩ to local +3.3 V | R53, 4.7 kΩ to local +3.3 V |
| Local regulator | LM1117-3V3/SO | LM1117-3V3/SO |
| ICSP reset contact | JP6 pin 3 | JP4 pin 3 |
| Other ICSP contacts | 1 +3.3 V, 2 NC, 4 PGD2, 5 PGC2, 6 GND | Same order |

```text
CPU1 board                              CPU2 board
local +3.3 V                            local +3.3 V
     |                                       |
 R53 4.7k                                R53 4.7k
     |                                       |
     +--- U1.13 /MCLR                        +--- U17.13 /MCLR
     |                                       |
   JP6.3                                   JP4.3
```

The repeated reference designators and net labels belong to the respective board drawings. The drawings show no shared reset wire, cross-reset transistor, reset capacitor or reset supervisor on these nets. They cannot exclude undocumented wiring, board revisions or components on another model. The supply paths and the input to the bias buffer are separate questions. See [logic power sequencing](RESET-SEQUENCE.md) and [RF1 during reset](RF1-RESET.md). In particular, the GPIO may be high impedance during reset even if its last latch value was high.

A warm reset assumes logic power is sustained through the entire exchange and reboot. It cannot wake an unpowered CPU. Neither CPU may rely on toggling DTR, dropping the logic supply or removing the PA supply to generate a controlled local reset. The logic latch through reset and the bootloader's pin configuration remain unverified.

## Original firmware evidence

The [original reset trace](CPU2-RESTART.md) and [37 caller paths](p0-study/reset-callers.csv) show local RSWRST instructions in both applications of every package. The [startup register traces](p0-study/boot-controls.csv) show CPU2 as SPI2 master and CPU1 as slave. CPU1 initiates the update request at the protocol level. CPU2 supplies the clocks. CPU1 waits 500 firmware counts. Five 2K builds add a 1,000-count CPU2 wait. These are update-path counts, not a timing prescription for a normal restart.

The update path also requests a zero word at program-flash offset +0x17F4 on each CPU. Do not reuse that handler for warm restart. The replacement implementation makes no such write. App-level evidence cannot establish how the resident loader interprets reset causes or flash contents. No vendor loader was run here.

## Firmware-controlled alternative

The [PIC32MX3xx/4xx register map](https://ww1.microchip.com/downloads/en/devicedoc/61143h.pdf#page=69) identifies SYSKEY at BF80F230, RCON at BF80F600 and RSWRST at BF80F610. [Microchip's reset reference, section 7](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32_Family_Reference_Manual_Resets.pdf#page=11) describes the unlock, arm and triggering read. Each core can reset only itself using this sequence.

1. [CPU1](../c-lab/unified.c) remains in cooperative OFF until the farewell, storage, relay, sensor, inhibition and PA discharge checks pass. Its phase is held in guest RAM. The lab's mode selector is word 947.
2. [CPU2](../c-lab/cat_peer.c) grants READY only when paired, healthy, unkeyed, with both inhibits asserted and its supply state off. The next consecutive 0x3A sequence may carry COMMIT in bit 17 within 8 ms. An isolated COMMIT does not qualify.
3. CPU2 echoes COMMIT, then checks PTT, faults, the rail and the inhibit mask again at its local 1 ms deadline. CPU1 requires the matching echo within 8 ms while its own shutdown checks still pass. Retries cannot replace a missing commit acknowledgement. Neither CPU waits for a host command to execute its reset.
4. Each [local reset routine](../c-lab/mx_reset.h) records its own next ID and the expected next peer ID, their complements and a role tag in 20 bytes of uncached SRAM at 0xA0000080. The replacement linker excludes the area from startup clearing. IDs increment with zero skipped. The role tag is consumed once. This is a continuity check, not authentication.
5. Each CPU disables interrupts, clears previous reset flags, unlocks SYSKEY, arms RSWRSTSET and reads RSWRST. The [virtual controller](../c-lab/mx_reset.py) recognizes the triggering read and resets only that core. The host models RAM retention and RCON.SWR, leaving the virtual PA and EEPROM powered. Cold IDs still come from the lab. On software restart the C programs derive both next IDs themselves.
6. On return, bit 16 of the [paired exchange](../c-lab/pair_boot.h) indicates software reset. A mismatched cause, missing or damaged warm record with SWR set, or unexpected peer identity prevents qualification. The two halves of each ID and their echoes must match. HOLD permits fresh frequency acquisition. A continuing virtual counter signal can supply a new measurement without the operator re-entering a frequency.

A final exchange cannot guarantee simultaneous reset. After the echo is sent, CPU2 cannot know whether CPU1 received it. If the peer stops responding completely, software alone cannot force its reset from the other chip. A separately qualified watchdog and an independently effective hardware inhibit would be needed for that failure. Neither is proven here.

## Offline reproduction

Use the [cooperative OFF setup](../c-lab/COOPERATIVE-POWER.md) with the additional flag below. The original supervisor experiment remains the default for comparison.

```powershell
python unified.py warm-sfr.db --new 7 --write --strict-peer --software-reset --graphics
python -m unittest test_mx_reset
python reset_matrix.py firmware-reset.csv
```

The [campaign](../c-lab/reset_matrix.py) disables the host coordinator, paired reset and wake guard by replacing them with test failures. A serial wake during the farewell is the only start request. For the normal case it cycles twice, first with the counter running and then with the frequency removed until HOLD is verified. Each reset must include the key sequence, arm and read. A separate [unit test](../c-lab/test_mx_reset.py) checks locked writes, triggering reads and 44 invalid RAM records across both processors on profile 7.

## Results across 37 profiles

[All 148 trials](p0-study/firmware-reset.csv) ran the replacement pair. The separate original-application caller replay matched the archived results for all 37 firmware packages.

| Scenario | Observed reset order | Final state | Profiles |
|---|---|---|---:|
| Two successive warm restarts | CPU1, CPU2, CPU1, CPU2 | STANDBY after fresh frequency | 37 |
| Suppress final COMMIT | Neither | FAULT | 37 |
| Suppress CPU2's final echo | CPU2 alone | FAULT | 37 |
| Assert PTT2 after CPU1 resets but before CPU2's deadline | CPU1 alone | FAULT | 37 |

Both inhibits were asserted at the sampled boundaries and the complete virtual EEPROM remained unchanged. For each profile the maximum of its two measured OFF-to-confirmed-pair intervals was **1,688 ms**. CPU1 and CPU2 reset events were separated by **one 0.5 ms scheduler step**. The endpoint is the paired flag, not receipt of frequency data or completion of a physical loader. The earlier supervisor measurement used a different endpoint.

## Remaining hardware dependencies

- The strict transport passes whole words through virtual queues. The firmware must still be validated against the actual CPU2 master clock, SPI2 receive pipeline, shift completion and chip-select timing. The 1 ms interval is a test value. It cannot prove the last bit left the wire.
- The simulator starts replacement applications and models reset cause and a retained RAM region. The physical loader might use this RAM or clear RCON. Losing both the tag and SWR is indistinguishable here from cold startup. SRAM placement must be reconciled with both loaders before relying on it.
- Cold identity seeding, some input and output paths, clock setup, panel and protection fixtures still depend on the lab. The 0.5 ms samples cannot observe pad excursions during startup. An asserted inhibit mask is a digital observation, not proof of RF isolation.
- No original loader was modified, no physical MCLR was driven and no device was programmed. These programs remain simulation targets. The schematic supports the 2K-FA reference only.
