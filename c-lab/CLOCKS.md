# Independent PIC32 clocks

[Follow-up study of complete slot drift and foreground SPI replies](PHASE-STUDY.md)

Offline experiments only. No physical connection, fuse image, updater or bootloader is involved. AUTO runs one replacement pair with different board profiles. Stock runs both original applications from each verified package. The non-Taurus 1K is outside this set.

## Try it

After [building the C guests](README.md), run from c-lab with the normal simulator environment.

```
python compare_panel.py --full --profile 7 --clocks -30 30
```

The arguments are signed parts per million for CPU1 and CPU2 in AUTO modes. Without this option the panel keeps its previous shared time base. WATCH and the panel's Original mode retain their previous timing. For original firmware use stock_clocks.py or Rig.set_clocks before the first step. Use sequential execution.

```python
from autonomous import Pair
from oscillator import PLL

r = Pair(7, clocks=(PLL(ppm=-30, ppm_per_c=0.2),
                    PLL(ppm=30, start_us=3000, lock_us=1000)))
r.advance(400, quantum_us=50)  # 400 half-millisecond intervals
for d in r.clocks:
    print(d.state, d.count, d.count_hz, d.pb_hz)
r.clocks[0].temperature = 45
r.advance(100)
r.clocks[1].present = False
r.advance(100)
print(r.p.dispatch.watchdog, r.m.report()['fault'])
r.clocks[1].present = True
r.advance(12, recover=True)
```

## Evidence and model

The 2K schematic shows separate 8 MHz, 30 ppm crystals. The supplied Y1 detail shows OSC1 pin 63, OSC2 pin 64 and two 22 pF capacitors. Applying this specification to smaller models is a working assumption. The [startup audit](PERIPHERAL-INIT.md) found PBCLK divided by two in all 74 applications. The assumed PLL divides by two, multiplies by 18 and divides by one. This gives 72 MHz SYSCLK and 36 MHz each for Count and PBCLK. Other PLL ratios are selectable per CPU. Package application code does not establish the installed configuration words or physical lock time.

The 2 ms oscillator start and 1 ms PLL lock are configurable test delays. Both local counters pause until ready. A 36 MHz virtual wall clock drives independent fractional accumulators. The phase option is a fraction of one Count tick. At opposite 30 ppm offsets the two Counts separate by 2,160 ticks per second of simultaneous running. Temperature drift is linear relative to 25 °C and defaults to zero. The offset property adds signed ppm at runtime. Removing a clock stops that CPU, invalidates SPI traffic and leaves the AUTO watchdog on wall time. Restoration repeats the delays. A relock does not establish safe automatic resumption of operation.

AUTO starts guest code after lock. It suspends DMA, sets CHECON and BMXCON, uses SYSKEY around the peripheral divider change, relocks, clears interrupt masks, flags and priorities, then configures multivector operation and device priorities. The simulator checks protected divider writes in clocked AUTO. The PLL is a board input. Lock state lives in the Python domain. Boot ROM, crystal analog behavior, dynamic oscillator switching, fail-safe clock fallback and exact flash stalls are outside this model.

## Bus and pin behavior

* GPIO tracks TRIS, LAT, ODC, analog selection, high impedance and unknown latch values. The keypad has pull-ups and open-drain column scanning. CPU2 PWM can own RD0/RD1. External levels still come from the board fixture. This is partial pin multiplexing and contention coverage.
* The original CPU2 SPI2BRG readback at 3 s is 0 on 36 builds and 124 on 17_05_11_A.pk1. At 36 MHz PBCLK the implied rates are 18 MHz and 144 kHz. Budgeting one framing clock and 32 data clocks gives 1.833 and 229.167 µs. The reason for the older divider remains unknown. AUTO retains BRG 8, giving 2 MHz and 16.5 µs, comfortably inside a 500 µs slot. Stock delivery remains slice based. AUTO counts master PBCLK ticks and delivers at scheduling boundaries. These are calculated durations, without measured wire edges or proof of a hardware speed limit.
* With opposite offsets a polling slave could encounter an unread word on the next arrival. AUTO CPU1 now services SPI2 RX on vector 31, using a four-slot ring with three usable entries. Parsing stays in the foreground. Hardware overrun or a full ring raises LINK. See the [PIC32MX interrupt registers](https://ww1.microchip.com/downloads/en/devicedoc/pic32mx_datasheet_v2_61143b.pdf#page=127).
* AUTO CPU1 U2 runs at nominal 115200. CPU2 U2 handles CAT1 and U1 handles CAT2. The timed fixture derives rate from PBCLK, BRGH and BRG. Use r.send(data) or r.p.serial[1].send(data, 9600). Direct deque injection bypasses timing. The fixture counts ten bits per byte, discards and counts frames outside a 4% rate window, and models an eight-byte receive FIFO and sticky overrun until cleared. The mismatch cutoff is synthetic. It does not simulate electrical levels, bit sampling or per-byte FERR reporting.

## Repeat the study

```
python stock_clocks.py PATH_TO_FIRMWARE ../hardware/clock-study/original.csv
python clock_matrix.py ../hardware/clock-study/auto.csv
python init_soak.py ../hardware/clock-study/endurance.csv --clocks
python -m unittest test_clocks
```

Run with assertions enabled. The original study needs the private packages. The other runs use compiled replacement guests.

* [Original applications](../hardware/clock-study/original.csv) — 37 pairs × three scenarios. Nominal, opposite offsets and staggered readiness. All 111 reached the EXPERT splash, serviced both timer interrupts and exchanged 4,488–4,493 enabled frames by 3 s. This measures early startup only.
* [AUTO](../hardware/clock-study/auto.csv) — 37 profiles × two drift directions. Both CAT inputs and a LAB request, a +5 ppm drift step on CPU1, then loss of one oscillator. All 74 passed the pre-loss checks without SPI receive overflow. CPU1 loss produced CPU2 fault mask 1. CPU2 loss produced CPU1 mask 65. Both scenarios checked watchdog expiry, inhibited outputs and the second lock. Counts are sampled at 240 ms, frame totals after recovery.
* [Mixed workload](../hardware/clock-study/endurance.csv) — five representative models, four cycles each, about 9.1–9.5 virtual seconds per profile. Seeded frequency changes, dual CAT, menu edits, ATU, PTT, heating and cooling, fan stall, then cold restart. All five preserved EEPROM byte for byte. The final faults are intentional. This short stress test does not establish long-term reliability.
* Focused tests — profile 7 exercises both CAT ports at all eight baud rates, Kenwood passive and polling configurations, bad frame rates, receive overrun recovery, individual CPU resets and a torn save. After programming just two bytes of the pending settings page, a fresh boot restored the pre-save image outside the journal (0xC000 through 0xE8FF). A separate uninterrupted save changed the settings as expected. This is one cut point on one profile.
