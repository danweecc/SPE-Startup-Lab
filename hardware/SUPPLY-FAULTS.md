# CPU2 alarm input, supply failures and capture timing

[Hardware index](README.md) · [PORT survey](PORTS.md) · [Supply selection](../docs/RAILS.md) · [Stock and replacement timing](supply-study/comparison.csv)

The **most likely polarity on the 2011 2K-FA is low for power OK, high or open for alarm**. The stock application tests did not demonstrate any direct action by CPU2 on this input. These two findings concern different parts of the circuit. All trials used simulated inputs and the 37 labelled application pairs. No original non-Taurus 1K, bootloader, physical power module or amplifier was exercised.

## Electrical path

Follow PDF pages 4, 21 and 26 of the [2011 2K schematics](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). J6 pin 1 on the power control board carries AL_3KW from the supply harness. J3 pin 3 connects to CPU2 board JP3 pin 3 and U17 pin 66 (RA14/INT3). R54 is a 2.7 kΩ pull-up to 3.3 V. There is no drawn inversion. U17 pin 67 (RA15/INT4) is marked unconnected. CPU1 pins with the same numbers have unrelated functions.

The [Mean Well RSP-3000 specification, pages 6 and 10](https://www.meanwell.co.uk/assets/pdf/RSP-3000-spec.pdf#page=6) gives low for good output and high/open below its 80% boundary. Both the relay and TTL indications have this sense. The SPE six-wire harness is not numbered like the ten-position CN3 on that datasheet. The exact contact used, installed supply revision, ground return and threshold tracking under voltage programming remain unverified. Applying 80% of 48 V literally would give 38.4 V, above some normal LOW/MID settings. Do not use this as a fixed trip threshold. No smaller-board alarm connection has been confirmed.

## Does the application sense it?

* [Direction writes](supply-study/capture-loss.csv) reconstructed from reset and TRIS aliases leave RA14 and RA15 as inputs in all 37. Nineteen peer images clear 0x06FF and leave TRISA at 0xF900. The remaining 18 retain the assumed 0xFFFF reset direction. A raw read of the emulator's base TRIS shadow does not reflect those alias writes.
* [Pin and converter matrix](supply-study/fault-chain.csv) includes all four levels on RA15/RA14 under PTT. Each ran for 4.5 simulated seconds from the same keyed checkpoint. No CPU2 PORTA read, enabled INT3/4 bit or RF1/RF0/RA7/selector transition was observed.
* [Interrupt flag challenge](supply-study/flags.csv) separately put INT3, INT4, both or neither into IFS0. All injected bits remained pending at the endpoint, IEC0 bits stayed disabled there and no output reaction was seen. This checks pending flags directly, even if the emulator has no configured edge detector. The [vector scan](port-study/vectors.csv) found no stock dedicated handler on either CPU.

These results constrain the application in the states tested. They cannot exclude an independent shutdown inside the PSU, loss of control power, other hardware logic, or an untested read in another operating state.

## How the stock pair responds

CPU2 reports AN1 and AN2 in SPI type 02. CPU1 sees voltage and current measurements even when no supply alarm pin is consumed. A step to zero or full scale on voltage appeared in the transmitted ADC pair after 214.5–215 ms in this checkpoint. That includes filtering and frame phase. It is not the time to remove bias.

[259 stock trials](supply-study/rail-loss.csv) held PTT for another 5.2 s after a 450 ms keyed baseline. Each build used its own checkpoint. CPU2 voltage started at 480 counts. Current used an offset of 512 on Taurus, zero elsewhere. All values below are ADC codes. Drive remained present.

| Stimulus | CPU1 RF1 high at end |
|---|---:|
| Unchanged control | 0/37 |
| Zero voltage and current, synthetic RF readings retained | 0/37 |
| Zero voltage, current and measured RF, RA14 high | 0/37 |
| RF detectors zero, baseline current | 0/37 |
| Current offset + 250, baseline forward RF | 0/37 |
| Current offset + 250, RF detectors zero | **34/37** |
| SPI delivery interrupted | 0/37 |

The last case breaks delivery while transmitters can still generate trace words. The frames column counts generated type 02 words, not successful receipt. The zero-rail fixture deliberately leaves both logic processors powered. RF1 low is a persistent bias request. It cannot make a PA without drain voltage deliver RF.

With high current and no RF the first observed bias release occurred at 3.11–3.21 s, followed by RF0 changing 120–280 ms later. The warnings included LOW EFFICIENCY and POSSIBLE FILTER FAULT. Four builds were back on a standby screen by the endpoint. On eight builds TX still read one with OPERATE cleared. Never infer a physical bias state from TX alone.

Three builds kept RF1 low. [Extended trials](supply-study/extended.csv) repeated the combined disappearance, high dissipation and maximum current code without forward power for 15 s each. None changed the monitored outputs.

* 14_10_15_A_15s.pk2
* 17_05_11_A.pk1
* 16_03_16_A_3s.pk1

## Every converter input

The [1,628-case sweep](supply-study/fault-chain.csv) contains 44 trials per build. Each processor's AN0–15 was individually driven to 1023. Additional zero trials covered M0/2/4/5 and P0/1/2/8. Four pin trials complete the set. P0/1/2/8 ran for 4.5 s, the other ADC stimuli for 1.8 s. M denotes CPU1 and P denotes CPU2. The requests column records conversion requests in each trial. A synthetic endpoint does not represent a calibrated physical value.

| CPU | Channels requested | Single high-code cases that raised RF1 |
|---|---|---|
| CPU1, all models | 0–5 and 8 | AN5 temperature on 37, AN1 reverse on 10 |
| CPU2, six 2K | 0–5 and 8 | AN0 lower heatsink and AN8 combiner on all six |
| CPU2, 31 smaller | 0, 1, 2 and 8 | None in this window |

The smaller peers sample AN0 and AN8 too. The tests do not establish the same sensor wiring. In particular the 2K **CPU2** AN5 is an [auxiliary voltage measurement](PORTS.md#spi-message-04). Treating that input as CPU1 temperature would produce false trips.

## Capture channels

[ISR reload and store offsets](supply-study/ic-sites.csv) · [Loss and recovery tests](supply-study/capture-loss.csv)

CPU1 IC1/RD8 is FREQ on the reference drawing. Its interrupt reloads a short counter with 2 in 30 packages and 5 in seven. In June V3 pk2, M+1EB8 writes the count, M+2ACC…+2AE8 decrement it and clear the activity flag when it expires. This is separate from measuring frequency with Timer4. No CPU1 IC2–4 vector was found.

CPU2 IC1–4 map in order to RD8–11 and bits 0–3 of SPI type 07. The reference drawing shows four fan signals through U18. Each test supplied interrupt flags every 10 ms, omitted one for 1.2 s and reinstated it for 800 ms. Each omitted bit cleared alone. All four bits recovered in all trials. Bit 4 is remote sense. The low four bits, rather than the entire status byte, are compared.

| CPU2 ISR reload | Packages | First missing report after stopping | First recovered report |
|---|---:|---:|---:|
| 100 | 13 | 108–188 ms | 12–108 ms |
| 1000 | 24 | 1004–1084 ms | 12–108 ms |

The shorter group includes five pk2, three pk3, all four pk4 and the pk5. No pk1 used it. The table includes packet scheduling and phase relative to the last pulse. All four channels read ICxCON 0x8081 in these tests. These are injected capture events, not measurements of rotor RPM. See [PWM behaviour](RF-CHAIN.md#cooling-and-capture-feedback) for the nine builds with observed PWM compensation.

## Separate supervisors and timing

The original replacement [comparison](https://github.com/danweecc/SPE-Startup-Lab/blob/5b619a1/hardware/port-study/candidate-fault.csv) produced 37 false shutdowns when CPU2 RA14 fell. [The revised supervisor](../c-lab/supervisor.h) confines the drive and SWR bits to CPU1. The replacement CPU2 has a separate synthetic interlock on virtual bit 0, a latched supply fault input and an optional high-level alarm for the 2K fixture. RA15 has no alarm assignment. The diagnostic board probe has its own ADC map. It skips the legacy mirrored synthetic channels, including the inappropriate AN5 temperature test. It must never be used to enable a physical PA.

[Stock traces](supply-study/timing.csv) · [Compiled guest traces](port-study/candidate-fault.csv) · [Per-build comparison](supply-study/comparison.csv)

| Stimulus | First observed stock RF1 high | Replacement result |
|---|---|---|
| CPU1 drive pin | 90–1010 ms, 37 builds | 37 faults and zero bridge watts by 0.5 ms |
| CPU1 SWR pin | 40–1010 ms, 35 builds | 37 faults and zero bridge watts by 0.5 ms |
| RD9 low | 4010 ms, two early pk2 | No guest trip |
| CPU2 RA14 low | None | No guest trip |
| CPU2 RA14 high | None | Six armed 2K guests trip, 31 smaller profiles ignore |
| Supply failure | No release on simulated ADC collapse | 37 trips on **explicit injected failure** |

For the two supply fault sources that latched, CPU2 reported POWER by 0.5 ms, CPU1 reported PEER by 1 ms, and the virtual RF bridge reached zero by 1.5 ms. This is measured from software injection. It does **not** include detection, comparator response, RF decay or relay operation. The guest does not yet diagnose a supply collapse from the raw stock AN1/AN2 pair. Its virtual PA remains physically inhibited throughout. The rail row compares different stimuli. The two earlier pk2 RD9 and SWR differences remain open.

Stock outputs are sampled every 10 ms and warning text every 100 ms. Guest timings are sampled every 0.5 ms through 5 ms, then once at the endpoint. The guest rail and high alarm runs end at 20 ms. Stock uses the longer durations in the raw traces. Blank times mean no observed change during sampling. In timing.csv the edge digits are RF1, RF0, RA7 and the two-bit RG selector as a decimal digit. In rail-loss.csv they are RF1, RF0, TX and OPERATE. CPU2 RF0 uses opposite active levels on 2K and smaller profiles.

### Trying the alarm in the simulator

Use a replacement-only Pair or Unified instance called r. Start with a fresh virtual workspace for each latched fault. The optional input assumes a qualified supply and a specific 2K harness. It is disabled at reset. No hardware interfaces are involved.

~~~python
# Simulated 2K only, with the virtual supply already settled
r.p.port[0] &= ~(1 << 14)
r.supply_watch(expect_2k=True)
r.p.port[0] |= 1 << 14
for _ in range(12):
    r.step()
print(r.p.report()["fault"], r.m.report()["fault"])
~~~

For any replacement model, use r.supply_watch(failed=True) to inject an independent supply failure. Clearing the input does not clear the fault latch. The 2K mapping is rejected on the smaller profiles. Never use the timing estimates or these example thresholds to qualify actual protection hardware.

### Reproducing the evidence

From the lab root with the native helper built, set FW to the local package collection. Keep scratch data separate from the published reference. The timing comparison and evidence unit tests also run without the packages using the checked-in CSV files.

~~~powershell
$env:SPE_FAST = 'native'
$env:PYTHONPATH = (Get-Location).Path
$out = Join-Path $env:TEMP 'spe-supply-study'
New-Item -ItemType Directory -Force $out
python experiments/fault_chain.py "$env:FW" "$out/fault-chain.csv"
python experiments/fault_chain.py "$env:FW" "$out/flags.csv" --flags
python experiments/fault_chain.py "$env:FW" "$out/timing.csv" --timing
python experiments/rail_loss.py "$env:FW" "$out/rail-loss.csv"
python experiments/rail_loss.py "$env:FW" "$out/extended.csv" --extended
python experiments/capture_sites.py "$env:FW" "$out/ic-sites.csv"
python experiments/capture_loss.py "$env:FW" "$out/capture-loss.csv"
Push-Location c-lab
python -c "from build import build; build(watch=True,quiet=True)"
python -m unittest test_supervisor
python fault_parity.py "$out/candidate-fault.csv"
Pop-Location
python simulator/supply_compare.py "$out" "$out/candidate-fault.csv"
python -m unittest test_port_study test_supply_study
~~~
