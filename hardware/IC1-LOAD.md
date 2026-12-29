# IC1 under sustained RF

[Replacement first-edge capture and 37-build validation](FIRST-EDGE.md)

[Hardware index](README.md) · [Counter and activity logic](IC1-ACTIVITY.md) · [Input circuit](INPUT-SENSING.md)

**Use a first edge to wake the measurement task. Keep checking for ongoing activity and loss separately.** A single edge cannot certify a frequency, prove that RF has stopped or authorize relay movement. This study leaves replacement firmware protection and the normal simulator interrupt schedule unchanged.

## What the original CPU1 executes

[296 replay records](bounds-study/ic1-execution.csv) · [Register map](bounds-study/ic1.csv) · [Replay code](../c-lab/capture_load.py)

All 37 builds used vector 5 at priority 1 with IC1CON 0x80E1. The core timer runs at priority 7 and SPI2 and UART1 at 2. The path through the vector stub and handler spans 29 instructions including the trapped ERET. Instruction 18 clears the interrupt flag. Instruction 19 reloads the activity countdown, with 2 for the 30 short-gate builds and 5 for the seven long-gate builds. The handler never drains the FIFO. Timer4 supplies the frequency count.

Each paired-processor replay used 18 ms of sustained simulated RF after keying with CAT disabled. The gates were open for 16 ms. At 7.14 MHz the divider observer counted 28,560 transitions. All builds gave the following dispatch counts at that frequency.

| Scheduler slice | IC1 services |
|---:|---:|
| 500 µs | 64 |
| 100 µs | 192 |
| 50 µs | 352 |

At 100 µs all six frequencies gave 192 services, even at 50.5 MHz with 202,000 transitions. The scheduler combines events before CPU1 sees them. These counts demonstrate the handler path but cannot measure physical CPU utilisation.

## FIFO and pending interrupts

Enable the optional observer with `rig.board.divider.observe_ic1()`. It retains four virtual timestamps, counts lost captures separately and tracks one pending flag. Clearing the flag leaves the FIFO intact. An edge arriving after the clear can request service again before the handler returns. The observer uses virtual clock timestamps and sampled flag clears. It does not emulate individual guest reads of a hardware capture timer.

Microchip documents continuing edge-mode interrupts during overrun in [revision C, section 15.6](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect15_InputCap_61122C.pdf#page=22). [Revision B, sections 15.5.3 and 15.6](https://ww1.microchip.com/downloads/en/DeviceDoc/61122B.pdf#page=20) gives conflicting indications about ICOV visibility. The [fixture](../simulator/ic1_model.py) allows either indication with `show_overflow`. Neither setting suppresses edge requests. The observed handler does not inspect ICOV.

## Estimated CPU time

[All 1,332 scenarios](bounds-study/ic1-budget.csv) · [Event model](../c-lab/capture_budget.py)

The model uses 72 MHz, an effective divide by eight and both edge polarities. An edge arrives every four RF cycles during an open gate. The physical divider interpretation remains unresolved against the older divide-by-four drawing. At 50.5 MHz this assumption gives 12.625 million transitions per open second. The 70.2 MHz point tests load only.

IC1 share of 18 ms for 08_06_26_A_V3.pk2, rounded to one decimal place

| MHz | 29 cycles | 45 cycles | 45 cycles with 10% reserved |
|---:|---:|---:|---:|
| 1.85 | 16.6% | 25.7% | 23.2% |
| 7.14 | 63.9% | 82.6% | 74.4% |
| 14.05 | 83.8% | 88.7% | 79.8% |
| 28.5 | 88.9% | 88.9% | 80.0% |
| 50.5 | 88.9% | 88.9% | 80.0% |
| 70.2 | 88.9% | 88.9% | 80.0% |

The first scenario charges one cycle per instruction and clears at cycle 18. The second adds 16 illustrative cycles and clears at 26. The third reserves the first 3,600 cycles of each 36,000 for higher priorities. Additional edges merge while the flag is pending. The plateau reflects near-continuous service during the open gates. Unallocated cycles also have to support other work. These scenarios do not establish silicon timing or prove foreground starvation.

At 50.5 MHz and 45 cycles without reservation, 25,600 of 25,604 services were requested again before the preceding return. Limiting notifications to one per gate gives four services per 18 ms for 4 ms gates (0.0139%) or two for 8 ms gates (0.0069%). This excludes rearming, polling and qualification work.

## How quickly can we notice a burst?

[Phase sweep](bounds-study/ic1-latency.csv) · [Timing calculation](../c-lab/edge_compare.py)

The comparison shifts a 7.14 MHz burst by 1 µs at a time across a gate and its reset gap. It assumes four RF cycles to first transition and 45 CPU cycles without preemption. Results for a 24 ms carrier follow.

| Gate and gap | Median first service | Worst first service | Median 500 µs poll | Median completed nonzero window |
|---|---:|---:|---:|---:|
| 4 + 0.5 ms | 1.185 µs | 501.185 µs | 282 µs | 2,250.5 µs |
| 8 + 1 ms | 1.185 µs | 1,001.185 µs | 282 µs | 4,500.5 µs |

For 200 µs bursts, the first service finished during RF in 4,198 of 4,500 short-gate phases and 8,198 of 9,000 long-gate phases. Polling saw movement during RF in 1,600 and 3,200 phases respectively. A poll before reset can still detect a past burst. Bursts wholly inside the gap can escape both methods. A completed nonzero window may contain only part of a burst.

For loss detection, keep tracking count movement and the detector envelope. A first-edge latch remains set after RF disappears. IC1 and Timer4 also share the same upstream signal, so agreement cannot exclude a failed pickup. The subsequent [AUTO implementation](FIRST-EDGE.md) uses a single service per gate.

## Using RF diagnostics

From [c-lab](../c-lab/INTEGRATION.md) with rebuilt AUTO Full images and the usual [lab environment](RF-QUALIFICATION.md#reproduction), run `python compare_panel.py --full --profile 7 --sensors` or select **RF diagnostics** in AUTO. The rolling second shows AN4 in teal, a nominal 220 ms decay guide in gold, Timer4 movement in blue and unavailable observations in grey. The guide is illustrative. Inspect the raw values and the last five events for counter-only, envelope-only and paired activity.

The [view](../c-lab/sensor_window.py) samples every simulated 500 µs and requests CRC-checked replacement telemetry every 100 ms while open. During LAB bridge use, serial requests pause. Pin samples continue and the report timestamp identifies stale information. The [37-profile exercise](bounds-study/ic1-panel.csv) ran 460 steps per profile and asserted bridge ownership after 300 steps. It tested the ownership signal without an external dashboard connection.

To regenerate, run the following from c-lab with local stock packages and built replacement images available.

```text
python capture_load.py <firmware-directory>
python capture_budget.py
python edge_compare.py
python sensor_panel_trials.py
python -m unittest test_capture_load test_ic1
```
