# RF switching qualification across 37 profiles

[RF pickup mode, expired requests and the limits of silence detection](NO-ACK.md)

[Switching requirements, synchronized traces and detector blind spots](SWITCHING-QUALIFICATION.md)

[Hardware index](README.md) · [Stock RF detector traces](RF-GATE.md) · [Inhibit decoding](TX-INHIBIT.md) · [Previous timeout diagnosis](PANEL-AND-RF.md#cpu2-confirmed-inhibition-but-the-exciter-was-absent)

All trials are offline. Stock applications, replacement AUTO and the supervised WATCH harness are three different experiments. A relay command does not prove contact movement, bias conduction or RF at a contact. Do not repeat keyed fault injection on equipment.

## Stock applications with no cooperating radio

[Per-build comparison](bounds-study/stock-route.csv) · [Original trace](rf-study/gate.csv) · [Separate inhibit replay](inhibit-study/summary.csv)

The fresh original-firmware replay used the counter with CAT disabled, PTT held and input, PA and antenna detector readings held above zero independently of relay and inhibit commands. All 73 first command records matched the archived records field for field.

| Change from 7.140 MHz | First command | Observed delay | Builds |
|---|---|---|---:|
| 7.160 MHz | L selection | 100.2–220.2 ms | 36 |
| 14.060 MHz | Filter code | 99.5–241.5 ms | 37 |

The 1K Taurus profile lacked a distinct adjacent L/C change. The original non-Taurus 1K is outside this study. CPU1 RF1 requested bias at the first command in 16 builds on each path.

The separate input 1 inhibit trial held the sampled CPU2 mask at 1 across both frequencies in 33 builds. Four held mask 3 at both frequencies (30_09_20_D and 02_12_20_C on both pk2 and pk3). Mask 1 releases the selected input and mask 3 requests both inhibited under the 2K drawing interpretation. The mask is an output, not a returned acknowledgement. The two trials are joined by filename, without claiming synchronized sampling.

These paths continued without an external acknowledgement or a zero reading. A timed fallback or independent hardware interlock remains possible. Similar delays alone cannot establish the stock algorithm. This result gives no basis to remove a replacement safety check.

## Replacement AUTO deadline

[Before](bounds-study/route.csv) · [After](bounds-study/deadline.csv) · [Source](../c-lab/standby.c) · [Foreground call](../c-lab/watch.c)

The original replacement replay had peer confirmation in all 10,162 waiting samples. No cooperative exciter supplied either source bit. Even the shortest profile maximum for a clear local detector was 46 ms. The 100 ms timeout used to be checked only inside routing. Skipping that work could delay the fault to 351 ms.

CPU1 now checks REQUEST and VERIFY on entry to each foreground pass, before storage, frequency or route validation. The in-route check remains. The unsigned subtraction handles timer wrap. This is independent of route eligibility but still depends on foreground progress. No display or route work was added to the timer interrupt. All 37 cases reported FAILED after 100 CPU milliseconds, compared with two previously. The test samples every 500 µs. This measures request to fault, not the time since the test started. No external acknowledgement is synthesized in AUTO.

## External exciter experiment

[370 supervised runs](bounds-study/exciter-matrix.csv) · [Model](../c-lab/rf_guard.py) · [Harness](../c-lab/guard_trials.py)

The supervised WATCH pair supplies a proposed source interface. The synthetic CAT timing uses eight command bytes and four reply bytes at ten bits per byte. No specific radio protocol or electrical connection is assumed. Acknowledgement does not imply silence. The modeled residual power decays exponentially and is evaluated independently.

| Virtual source | Expected response |
|---|---|
| 9600 baud, 8 ms processing, 1.5 ms decay constant | Verify, switch, hold while keyed and release after PTT |
| 1200 baud with 20 ms processing, or dropped reply | Timeout despite the mute command |
| 50 ms decay constant | Residual RF prevents qualification |
| ALC only, disconnected ALC or missing cooperation | No independent confirmation |
| False acknowledgement with continuing drive | No quiet interval |
| Lost acknowledgement or renewed drive on entry to routing | Fault before the first command |

The ALC-only and open cases at the 8 W fixture do not distinguish analog loop gain. Separate 40 W synthetic tests check connected, delayed and disconnected ALC response. None generates an acknowledgement.

[111 return trials](bounds-study/return-rf.csv) restored drive 1, 3 or 7 ms after the first command. The 4 ms travel model showed overlap in all 74 early returns and none of the 37 later returns. Every case faulted and issued no further commands after the return. Software cannot recall an already issued relay command. The 7 ms case is not a hardware timing recommendation.

## Detector limits

[Sensor records](bounds-study/sensors.csv) · [Observer](../c-lab/quiet_observer.py)

The read-only observer now checks for new conversions on AN0–4. Across all profiles, one count on each channel signalled activity. At 14.050 MHz, counter windows reported activity or unknown, never quiet. With the ADC stalled, no stale zero sample qualified as quiet and CPU1 reported fault 32. A working ADC connected to a failed detector can still convert zero repeatedly. These results establish neither a detector floor in watts nor the absence of RF between samples. The observer cannot authorize switching.

## Reproduction

From c-lab, use the native simulator and graphical module setup in [the panel study](PANEL-AND-RF.md). Use a temporary output directory in place of OUT. Only the first command needs the private stock packages.

```text
python ../simulator/rf_gate.py FIRMWARE_DIRECTORY OUT/gate.csv
python stock_qualification.py OUT/gate.csv OUT/stock-route.csv
python -c "from build import build; build(watch=True); build(watch=True,strict=True); build(watch=True,autonomous=True); build(watch=True,autonomous=True,graphics=True)"
python route_timeout.py OUT/deadline.csv
python sensor_windows.py OUT/sensors.csv
python guard_trials.py OUT/exciter-matrix.csv matrix
python guard_trials.py OUT/return-rf.csv travel
python -m unittest test_route_qualification test_bounds_study
```
