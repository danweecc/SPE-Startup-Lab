# Cold start, charged PA reset and SPI2 recovery

[Watchdog recovery, retained RAM, power latch and final SPI timing](WATCHDOG-RECOVERY.md)

[Reset wiring and the independent PIC32 software-reset experiment](PIC32-WARM-RESET.md)

[CPU2 restart, missed PTT release and the update reset path](CPU2-RESTART.md)

[Hardware index](README.md) · [RF1 pad and schematic](RF1-RESET.md) · [Power logic](SUPPLY.md) · [Interprocessor scheduling](SPI-ARBITRATION.md)

**Resetting a processor does not discharge the PA supply.** Treat cold start, return to standby and a reset under load as separate states. A processor reporting STANDBY, a high RF1 latch and a discharged rail are three different observations.

The electrical reference is the [2011 2K-FA schematic exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). Application results cover 37 packages. The original non-Taurus 1K is excluded. Component population and the relative arrival times of the rails remain unverified on later boards. All experiments used offline simulators.

## From wake request to bias

| Dependency | Drawing pages | What it establishes |
|---|---|---|
| Standby supply | 3–4 | The 3 kW module supplies +12V_AUX via J6. This feeds K4A independently of the switched low-power module. |
| Logic power | 4, 8, 14, 19–21, 26 | WAKE_UP_ALIM reaches the ULN2003 driver. K4 switches the AC feed to the 50 W supply. The panel, local latch and remote paths are described in [SUPPLY](SUPPLY.md). |
| Auxiliary outputs | 4, 8, 15, 18–19, 23, 26 | The 50 W module provides +5 V and ±12 V. The two CPU boards have separate LM1117-3V3 regulators. U13 uses +5 V. U22 and its bias output stage require both analog rails for the intended closed-loop operation. |
| MCU release | 18, 26 | Each /MCLR has an R53 4.7 kΩ pull-up to local +3.3 V. That pull-up does not qualify the ±12 V rails. Reset thresholds, boot time and relative ramp delays were not measured. |
| Drain request | 4, 26 | CPU2 RF0 drives ON_3KW on the reference design. K3 controls the remote connection. This path is separate from K4 and the bias amplifier. |
| Bias request | 14–15, 18–19 | The CPU1 RF1 to U13 to D9 path inhibits when high with valid supplies. The reset state of U13's input remains unresolved. |

The [rail-order model](../simulator/aux_sequence.py) enumerates 40 possible orders of the five power-good events, requiring only +5 V before each derived logic rail. These are dependency checks, not probabilities or predictions of a particular unit. The cold fixture explicitly starts with zero drain voltage and both processors in reset. It cannot establish that a physical unit always starts discharged. The [order table](p0-study/rail-orders.csv) also includes 13 independent snapshots.

With valid rails, the [stock supply traces](supply-control.csv) show RF1 high at the boot and OPERATE receive endpoints and low in TX on all builds. All 37 first recorded a high RF1 in the 0.5 ms application slice. Time starts at application entry, not the mains switch. The six 2K builds ended boot with RF0 low and OPERATE with RF0 high. The 31 smaller builds did the opposite. Those endpoint polarities cannot be used to assume identical driver circuitry. The [keyed and temperature-dependent exceptions](SUPPLY.md#cpu2-supply-control) still apply.

| Snapshot with a charged drain | What can be inferred |
|---|---|
| CPU1 in reset | RF1 floats. Bias remains unknown unless a valid independent trip is present. |
| CPU2 in reset with CPU1 still requesting bias | A supply request transition does not instantly remove stored drain energy. The bias request may remain effective. |
| +5 V invalid | The U13 output and protection logic cannot be assumed valid. |
| Either analog rail invalid | The high or low digital command may still be known. U22D, Q2/Q3 and the feedback loop no longer have a verified transfer function. |
| Normal return to STANDBY | RF1 can inhibit while the drain voltage is still decaying. The reported 1.3K standby decay is consistent with this separation. |

The model reports unknown for an unqualified bias path. It makes no prediction of the sign or magnitude of the gate voltage with a rail absent. It is a diagnostic model separate from the normal healthy-rail PA plant. It does not issue a transmit permit.

## Single auxiliary detector failures

[Replay script](../experiments/partial_supply37.py) · [18 measurement traces](p0-study/partial-supply.csv)

All six original 2K applications were sampled in virtual TX with the measurements report visible. Each run started with AN3, AN4 and AN5 at 930. One channel went to zero for 1.2 seconds, then returned to 930.

| CPU2 channel | Reported supply | At zero | RF1 high samples during drop |
|---|---|---|---:|
| AN3 | +12.0 V | +0.0 V | 0 / 14,400 |
| AN4 | −12.0 V | −0.0 V | 0 / 14,400 |
| AN5 | +5.0 V | +0.0 V | 0 / 14,400 |

The display followed each change and recovery. No sampled CPU1 bias inhibition followed an isolated bad auxiliary reading. Each sample interval was 0.5 ms. Only detector values changed. The CPUs, buffers and analog plant remained powered. Actual supply removal could independently stop logic or alter the analog bias. These channels were not observed on the 31 smaller builds in the [ADC survey](adc-survey.csv).

## Framed SPI2

The [PIC32MX register map](https://ww1.microchip.com/downloads/en/DeviceDoc/61143h.pdf#page=61) and [Microchip SPI reference, section 23.3.5](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect23_SerialInterface_61106D.pdf#page=33) explain the [observed control words](p0-study/boot-controls.csv). Pages 8, 14, 18, 21 and 26 of the 2K drawing show clock, two data directions and /SS. Both PICs use RG6/SCK2, RG7/SDI2, RG8/SDO2 and RG9/SS2, pins 11, 12, 13 and 15.

| Processor | SPI2CON | Function |
|---|---|---|
| CPU1 | 0xC0008A00 | Clock input, frame input, 32-bit words |
| CPU2 | 0x80008A20 | Clock output, frame output, 32-bit words |

FRMEN is set. FRMPOL and SPIFE are clear. SS2 carries an active-low frame pulse ahead of the data. The pulse supplies a new word boundary. The May 2011 2K wrote SPI2BRG 124. All other builds wrote zero. Only the clock master's divider sets the link rate. At equal peripheral clock the ratio is 125 to one. A half-millisecond simulator slice does not resolve individual clock edges.

The optional [framed link](../simulator/framed_link.py) is enabled with rig.frame_model = FramedLink() on an original pair. Inject missing, early or truncated with the model's inject method. The early-pulse case retains the trailing 16 bits, truncation retains the leading 16, and missing sync starts no word. All three reject the affected exchange in both directions and assume that a new pulse realigns reception. This is a conservative modeling choice. It does not establish silicon behaviour for malformed pulses or what a master would sample from an unpowered peer. It leaves the ordinary transport unchanged. The replacement pair still uses its separate word-level SPI transport.

The [111 injected exchanges](p0-study/frame-replay.csv) all accepted the next complete exchange after 0.5 simulated ms at the chosen busy point. This is a scheduling observation under the stated alignment assumption. It is not a universal physical resynchronization time.

### Recovery with one original processor restarting

[74 original application resets](p0-study/sync37.csv) · [Script](../experiments/restart_sync37.py)

The fixture holds remote sense asserted, interrupts the next word after 3.3 simulated seconds and restarts one application. These are timings for this phase of the message schedule, with no vendor bootloader delay. Every build gave the same observations in this fixture.

| Restarted application | First accepted frame | Fresh tag 07 arrives | CPU1 reads fresh tag 07 | RAM first agrees after report |
|---|---:|---:|---:|---:|
| CPU1 | 1.0 ms | 11.5 ms | 140.0 ms | 140.0 ms |
| CPU2 | 752.0 ms | 1,003.0 ms | 1,003.5 ms | 1,003.0 ms |

On CPU2 restart the cached bit already matched the unchanged input before CPU1 consumed the fresh report. An equality check alone can therefore accept stale state. After a reset, invalidate prior report ages and require fresh consumption of each required control field before considering the peer qualified. A single accepted frame cannot qualify all fields.

## Watchdog and reset causes

[Register experiment](../experiments/reset_controls37.py) · [Application image boundaries](../docs/FLASH.md)

The [Microchip register table](https://ww1.microchip.com/downloads/en/DeviceDoc/61143h.pdf#page=69) distinguishes WDTCON, RCON and RSWRST. The experiment seeded RCON with 0x01 (POR) and 0x10 (WDTO) separately. Each processor was monitored for 3.1 simulated seconds after application entry. Across 148 processor traces we observed no access to WDTCON, RCON or RSWRST, including their atomic aliases. This probe seeds status only. It does not emulate an actual watchdog expiration or execute reset ROM.

A separate instruction scan found an RSWRSTSET store and RSWRST read followed by a self-loop in all 74 application images. Its CSV direct field lists the offsets as PC/register/opcode in hexadecimal on the POR rows. On June 2026 1.3K V3 these were +E214/+E218 for CPU1 and +4EC0/+4EC4 for CPU2. Presence of this software-reset sequence does not establish which paths execute it.

The packages do not provide an authoritative DEVCFG1 image. FWDTEN and FWDTPS are therefore unresolved. A short trace cannot exclude later servicing, indirect accesses, special fault branches or bootloader actions. The replacement dispatcher's 5 ms test watchdog is independent of this result.

## Meter rendering

[Replacement CPU1](../c-lab/panel.c) · [Timing data](p0-study/meters.csv) · [Run the check](../c-lab/meter_refresh.py)

TX and standby-through now track separate header, meter, bar and footer regions. Manual ATU tracks its L/C and SWR regions independently. A change of layout, inversion or protection state forces full composition. New readings never overwrite the buffer being drained by the PMP service.

Each of the 111 changes was checked against a forced full redraw after reversing polarity twice. The comparison points below use the same harness on the previous commit ccde17f for June 2026 1.3K V3, May 2011 2K and June 2026 pk5. The new measurements cover all 37 profiles.

| Stimulus | Previous three-profile check | Before bitmap optimization |
|---|---:|---:|
| Manual C step | 157.5 ms, 127.5 on 2011 | 140.5 ms, 110.5 on 2011 |
| Standby-through SWR | 144.5 ms | 113 ms |
| TX power | 142.5 ms | 116.5 ms |

Times include the matrix key or ADC stimulus and end at the simulated LCD page change. They do not measure glass response. The separate 518-screen regression retained 44–48 ms frequency updates, 1 ms alerts and zero reported scheduling overruns.

## Reproduction

From c-lab use the [compiled pair setup](STRICT-PEER.md), a private firmware directory and an empty output folder. The order model and meter test need no original package.

~~~powershell
$env:PYTHONPATH += ";../simulator;../experiments;."
python ../experiments/rail_orders.py "$out/rail-orders.csv"
$env:SPE_FAST = "python"
python ../experiments/reset_controls37.py $firmware "$out/boot-controls.csv"
$env:SPE_FAST = "native"
python ../experiments/frame_replay37.py $firmware "$out/frame-replay.csv"
python ../experiments/restart_sync37.py $firmware "$out/sync37.csv"
python ../experiments/partial_supply37.py $firmware "$out/partial-supply.csv"
$env:SPE_FAST = "python"
$env:SPE_LCD_MODULE = "LT-24064A1-603"
python meter_refresh.py "$out/meters.csv"
~~~
