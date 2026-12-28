# Can CPU1 stop an exciter if CPU2 hangs?

**There is no demonstrated independent CPU1 hard mute of the transmitter.** ALC can reduce drive if the radio responds. RF1 can request PA bias removal. A transfer relay can redirect the RF. These actions have different effects. In particular, bypass can leave the tuner exposed to exciter power.

## The stock pair with CPU2 stopped

[Experiment](../experiments/exciter_hang37.py) · [Transition log](p0-study/exciter-hang.csv) · [RF contact map](RF-ROUTING.md) · [ALC feedback](ALC-FEEDTHROUGH.md)

We started from the same keyed checkpoint for each branch on each input. CPU2 stops executing with its last output latches unchanged. CPU1 still runs. No external reset, contact motion or analog decay is inferred. The fixture samples every nominal 0.5 ms and records changes. All 37 paired applications participated, giving 74 input cases per branch. Each observation lasts 1.5 s. The high detector inputs in held-drive cases are scripted independently of the output commands.

| Branch | Stimulus | Command-level result |
|---|---|---|
| Live control | Remove PTT and RF at 500 ms | All 74 returned to both inhibits asserted, RF1 high and both transfer commands off |
| CPU2 stopped | Remove PTT and RF at 500 ms | All 74 retained the original bias, transfer, input, ALC, P0, RA7 and inhibit commands through the end |
| CPU2 stopped, drive trip | Assert at 100 ms, remove RF and PTT at 500 ms | 74 withdrew bias request, 72 dropped both transfer commands |
| Drive trip held with RF | Assert at 100 ms and maintain drive | 74 withdrew bias request, 72 dropped both transfer commands, 24 disconnected both ALC outputs |
| SWR trip held with RF | Assert at 100 ms and maintain drive | 70 withdrew bias request, 68 dropped both transfer commands, 20 disconnected both ALC outputs |

In 66 of 74 starting states one radio was released. Both radios were already inhibited on 30_09_20_D and 02_12_20_C for both pk2 and pk3. Those eight trials cannot demonstrate a new inhibit. No frozen-CPU2 branch changed the mask. Neither P0 nor RD7 changed in any frozen case. With held RF, the first observed RF1 withdrawal was 81–1,004 ms after the drive-trip stimulus or 30–1,001.5 ms after SWR-trip assertion where a change occurred. These times describe software commands. Hardware comparators can act earlier.

### Hardware and revision differences

| Family | Builds | Held drive trip | Held SWR trip |
|---|---:|---|---|
| 2K-FA | 6 | All disconnected ALC and withdrew bias. May 2011 retained both transfer requests | Same endpoints |
| 1.3K-FA | 13 | All withdrew bias and transfers. Four disconnected ALC | October 2015 and July 2018 retained bias and transfer requests. September and December 2020 disconnected ALC |
| Standard 1.5K-FA | 13 | All withdrew bias and transfers. September and December 2020 disconnected ALC | Same endpoints |
| 1.5K-FA Taurus | 4 | All withdrew bias and transfers, with ALC selection unchanged | Same endpoints |
| 1K-FA Taurus | 1 | Withdrew bias and transfers, with ALC selection unchanged | Same endpoints |

The two older pk2 SWR exceptions are 14_10_15_A_15s and 31_07_18_C_15s. This test exercised the virtual SWR input with a frozen peer. It does not show that their analog protection was ineffective. In the 2K reference, comparator hardware can directly influence bias. Smaller-board protection routing remains provisional. The original non-Taurus 1K-FA is outside the collection.

### Why the commands cannot substitute for inhibit

On the [2K-FA drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), sheets 15, 18, 19, 21, 25, 26 and 31:

- CPU2 RB15/RB14 control the external CAT inhibit circuits. A frozen output can keep a transmitter released.
- CPU1 RG0/RG1 select U24's active-low ALC switches. A value of 3 disconnects both returns. This removes corrective feedback. It does not force maximum negative ALC. The P0 reference and measured input envelope regulate an ALC-compatible radio. The [analog model](ALC-FEEDTHROUGH.md) predicts a nonzero threshold even at P0 zero. It cannot silence a radio with no cable.
- CPU1 RD7 selects an input through K2. There is no neutral selection on that changeover. KIN and K_OUT control transfers between the amplified path and bypass. Changing them to stop drive risks moving contacts with RF present. RA7's destination remains unverified.
- **Treat an unresponsive peer as a reason to inhibit, stop switching and await independently confirmed quiet input.** A zero PA output indication alone is insufficient. This is a design requirement for further development. The current simulator does not certify it electrically.

## Power hold while CPU1 resets

The [PIC32MX3xx/4xx data sheet](https://ww1.microchip.com/downloads/en/devicedoc/61143h.pdf#page=70) gives TRISB15 and TRISE2 as inputs at reset. CNPUE resets to zero. RB15/AN15 defaults to an analog input at power-on. The pin is therefore not a guaranteed digital low during reset. The 2K drawings show no defined pull on the PMALL or PMD2 paths used here.

U9 pin 11 is a high-transparent latch enable according to the [74HCT373 truth table](https://assets.nexperia.com/documents/data-sheet/74HC_HCT373.pdf). A schematic slash on /PMALL does not invert the part's gate. With U9 powered, a low gate preserves Q2. A high gate passes RE2 through to ON_ALIM. A floating gate or a transparent latch with floating D2 leaves the state uncertain. Even a retained high can be overwritten by the first stock PMP address FA, which has bit 2 clear. See [reset traces and the independent wake paths](WATCHDOG-RECOVERY.md). The replacement bus tests check bit 2 only during actual transactions. Pulls, loader traffic, K4 dropout and rail hold-up remain unmeasured.

## Replacement status and recovery

The two C programs run together in the simulator. They support settings, CAT, tuning, a virtual PA, the panel and telemetry. **They are not installable amplifier firmware.** The [peripheral audit](PERIPHERAL-AUDIT.md) and [strict CPU2 study](STRICT-PEER.md) identify remaining dependencies. CPU1 still uses private services for board inputs, storage and other functions. Cold identity, reset-vector execution, physical drive suppression and real power-up sequencing have not been validated. Both hardware permission fields remain zero.

### Framed link

The optional [PairSPI](../c-lab/pair_spi.py) applies the clock budget to every replacement SPI2 word. CPU1 preloads data. CPU2 starts a simultaneous exchange. A missing slave word supplies a modeled zero. One pending transmit word per side and a single receive register are modeled. A full receive register preserves the unread word, drops subsequent data and sets SPIROV. The [guest driver](../c-lab/hal.c) drains the stale word, clears overflow and latches a link fault. The model supports delayed completion, missing frames and stopped clocks. Core replacement discards a partial transfer. CPU scheduling still observes completions in 0.5 ms steps. This is a register and frame model, not an electrical waveform simulation.

[Repeated hang campaign](p0-study/framed-watchdogs.csv) used a 32 ms timer. Each profile had CPU1 and CPU2 hung separately, with and without interrupt activity. After the first fault the same CPU was halted again. All 148 trials returned to FAULT with both inhibits asserted and unchanged virtual EEPROM. With framed timing, the results supersede the previous instantaneous queue measurements for this mode.

| Stopped processor | First modeled zero PA output | Both inhibits asserted | First local restart |
|---|---:|---:|---:|
| CPU1 | 10.5 ms | 10 ms | 32 ms |
| CPU2 | 9.5 ms | 32 ms | 32 ms |

The 22.5 ms difference for CPU2 is an observation of two simulated indicators, not a measured contact exposure interval.

### Repeated watchdog lockout

The [C reset handler](../c-lab/mx_reset.h) stores a role tag, saturating count and complement in a separate 12-byte linker section at 0xA00000A0. A watchdog event sets fault 0x80. A second event or invalid history on watchdog entry sets 0x180. Other faults may coexist. The locked CPU continues servicing the watchdog in a fault loop. A software reset cannot clear a valid repeated-trip record. A fresh initialization without WDTO or SWR establishes new history. The simulator still provides reset causes, carries SRAM through processor recreation and counts trips for observation. Tests reset the host counter between failures to check that the C decision survives independently.

Physical SRAM retention and loader behavior are unverified. This cannot prevent a reset loop if execution fails before the reset handler or the fault loop itself cannot run. No EEPROM storage is used for the count.

### Watchdog load sweep

[All 148 load tests](p0-study/watchdog-load.csv) passed for 16, 32, 64 and 128 ms across the 37 profiles. The fixture supplies timed serial traffic equivalent to dashboard polling and frequency reports on both CAT inputs. Each 700 ms measured sequence verifies 20 complete replies (4,470 bytes), changing LCD output, a committed settings transaction, ATU activity and a final injected protection fault. Storage and ATU are sequential phases because they are interlocked. It is a synthetic traffic test, not a live graphical dashboard session. The expected final state is FAULT.

The first combined test exceeded a foreground instruction slice while drawing and replying to the dashboard. CPU1 now defers scan-line composition on a large dashboard response. The PMP pump continues. The original instruction budget remains in place. The traffic generator now takes the profile-specific radio offset from the strict board description.

The maximum modeled feed interval was one 0.5 ms scheduling step on both CPUs. The smallest passing value, **16 ms**, is the smallest tested. No physical minimum follows from this fixed-step result. Keep 32 ms as the comparison baseline. Real scheduling, clock tolerance, storage recovery and fault-loop timing still need characterization.

## Reproduce offline

From c-lab with the [local environment](../c-lab/COOPERATIVE-POWER.md) configured, use a new temporary workspace. The optional framed mode leaves the old queue transport available.

```powershell
python unified.py frame-test.db --new 7 --write --strict-peer --software-reset --framed-spi --watchdog-ms 32 --graphics
python -m unittest test_pair_spi test_local_watchdog
python wdt_matrix.py framed-watchdogs.csv --framed
python wdt_load.py watchdog-load.csv
```

For the stock application campaign use the private library path in $firmware, the simulator on PYTHONPATH and native execution enabled.

```powershell
$env:SPE_FAST = "native"
python ../experiments/exciter_hang37.py $firmware exciter-hang.csv
```

No physical tests, firmware uploads or connections to a transceiver are part of this procedure.
