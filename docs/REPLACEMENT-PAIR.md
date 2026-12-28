# Two replacement PIC32 guests

This development version runs two original, freestanding MIPS32 applications on virtual boards. Both stay receive-only. There is no firmware download, amplifier connection, flash tool, physical RF output or bootloader involved. The C images target the emulator's registers. Do not install them on hardware.

## Try the pair without an SPE package

Follow the [Python and compiler setup](PERSISTENT-SETTINGS.md). In c-lab, initialize a new private workspace once. Build ID 7 selects the June 2026 1.3K-FA profile. For other builds use the [inventory](FIRMWARE-REGISTER.md).

~~~powershell
python ../fast_blocks.py
python settings.py init station.sqlite 7
python settings_lab.py station.sqlite
~~~

Choose LAB in SPE-dash on the same computer. The dashboard uses 127.0.0.1 port 17332. Open **LAB CPU1 SETTINGS** or [the local editor](http://127.0.0.1:17333/). Restart the server with `--write` for persistent edits. The virtual test inputs work in read-only mode. Supplying the matching private package as a second positional argument selects the original simulated CPU2 for comparison. The new standby input controls are only offered with the replacement peer.

1. Open **Standby test inputs**. Set CAT1 to 14055 kHz, detector power to zero and PTT off. A new workspace has both inputs set to Icom at 9600. Apply the inputs. Wait for READY and observe the antenna mask and filter.
2. Apply 50 W and SWR 1.50. The two virtual detectors now see RF. Move to 7100 kHz while RF is present. Compare the requested frequency with the held relay commands. Return power to zero and release PTT to complete the change. The detector value is injected independently of the inhibited PA.
3. Select Counter to inject a measured frequency directly in kHz. Set it to zero to fall back to the selected CAT input. This path begins after frequency measurement and does not simulate individual divider edges.
4. Set the temperature directly or enable the thermal model. The model starts at the chosen temperature with 23 C ambient and uses the supplied heat load and cooling fraction. Applying the inputs again resets the starting temperature. A latched fault needs a simulated restart. Settings commits also restart the pair.
5. Open SET to edit the LCD fields, or use the [direct editor and recovery controls](SET-AND-RECOVERY.md). Apply a radio or mode change before selecting dependent options. The LCD commits one field at a time. Use a dashboard preview to swap multiple slots together.

![Replacement guests with the CAT1 input and simulated RF hold](../c-lab/replacement-bench.png)

## Configuration ownership

[profiles.py](../c-lab/profiles.py) compiles the public CAT and ATU tables into CPU1 flash at build time. The simulator supplies the profile ID, virtual EEPROM, bus, keys and write permission. On the first timer ticks CPU1 determines the layout, checks configuration, builds the visible field list and generates receive configuration words. [menu.c](../c-lab/menu.c) reads saved values and handles navigation, confirmation and cancellation. [dependencies.c](../c-lab/dependencies.c) stages both CAT selections and SET changes before the first write and checks each virtual I2C readback. No menu labels, EEPROM addresses or computed writes have to be injected to complete a key-driven save.

The browser uses its own labels and sends field indices and values to a disposable CPU1. Python still hosts the emulator, checks protected regions, saves complete SQLite revisions, and implements backup and recovery. The JSON CLI and older Tk editor keep their independent Python prediction as a cross-check. SQLite commits are atomic. The emulated EEPROM byte writes are sequential and there is no claim of power-failure atomicity on a physical chip.

## Serial comparison

[cat_peer.c](../c-lab/cat_peer.c) receives configuration in SPI classes 33 and 34 and input selection in 35. It returns input frequencies in classes 5 and 6, plus peer, detector and PTT reports. CAT1 uses the second virtual UART. CAT2 uses the first. The harness delivers serial bytes directly, without baud-dependent wire delays.

[April A and E](APRIL-2020.md) also differ when CPU2 receives an explicit Icom address directly. The normal CPU1 path uses FF in both.

The earlier [124 comparisons](../c-lab/cat-parity.csv) cover four cases for each of 31 builds at 9600 baud. The same replacement CPU1 was connected first to original CPU2 and then to replacement CPU2. In that revision the recorded response frequency and outgoing poll bytes matched for every row. Each trial selects the input, waits 325 simulated ms, captures one second of outgoing UART bytes, injects the response and reads CPU1's SPI result after 450 ms.

| Test | Result |
| --- | --- |
| Icom CI-V broadcast, both inputs | 14050 and 7100 kHz. No poll with address disabled. |
| Kenwood on input 1 | Eleven decimal Hz digits after FA. 14050 kHz. |
| Yaesu on input 2 | Eight decimal Hz digits after FA for the selected ASCII model. 7100 kHz. |
| ASCII polling | Four `IF;` queries per one-second sample except ID 24, where no queries were captured. |

### Extended radio tests

The [994 configuration results](../c-lab/radio-results.csv) use [direct CPU2 replay](../c-lab/radio_matrix.py). The harness supplies both configuration words, selects input 1, waits 1.3 seconds, captures 1.1 seconds of outgoing bytes and gives each serial receiver 350 ms to decode a 14.050 MHz reply. The replacement matched the original poll byte streams and the reported frequency in all rows. The CSV records the common result. This compares bytes in a window, leaving exact poll phase and wire delays untested.

| Input type | Cases | Observed response |
|---|---:|---|
| Yaesu serial | 588 | Binary or ASCII profile returned 14050 kHz |
| Ten-Tec | 168 | Binary frequency reply returned 14050 kHz |
| Kenwood and Elecraft | 84 | 42 each, 14050 kHz |
| FlexRadio and Icom | 74 | 37 each, 14050 kHz |
| BAND DATA | 37 | Initial zero code returned the profile default |
| NONE and SPE | 43 | No fixture response or frequency. SPE control remains unimplemented. |

The [earlier width sweep](../c-lab/yaesu-widths.csv) covered model code 12. That profile uses eight digits after FA. Code 13 uses nine except on ID 24, which takes eight. The replacement rejects unsupported widths. The directly clocked ID 24 did poll, so the current replacement permits polling on that profile. The difference from the paired sample requires further timing work. [Fixtures](../c-lab/radio_frames.py) represent individual frequency messages. They do not cover every IF field, address, cable or malformed frame.

For a dashboard test, save a compatible CAT profile before injecting its frequency. CAT2 works with CAT1 set to NONE on the replacement pair. For BAND DATA enter the **code from 0 to 15** in the frequency box. The simulator drives RE7–4 for input 1 and RE3–0 for input 2. The [1184 results](../c-lab/band-results.csv) matched for all 16 codes on both inputs. Codes 1–10 give 1845, 3710, 7063, 10125, 14175, 18125, 21275, 24950, 28550 and 50375 kHz. Zero gives 5250 except on ID 24. ID 24 zero and codes 11–15 return 1501, outside the routable bands.

**A one-shot CAT frequency can disappear.** In [222 idle trials](../c-lab/idle-families.csv) the first active profile for each of six serial families gave the same result within each build. IDs 0–2, 6–8, 15–19, 22–23, 25, 28 and 34–36 cleared the reported frequency by 1250 ms after injection. On the other 19 builds it remained present through 5500 ms. Blank clear times denote the observation limit. The replacement uses a 1245 ms timer after a valid decode on the first group and holds the other group until a new reading or configuration change. This matched every 10 ms observation bin. A partial frame expires after 100 ms in the replacement. The dashboard sends one reply per application of the controls. Use the counter source for a steady stimulus.

## Display and switching limits

[standby.c](../c-lab/standby.c) updates LCD and STATUS from the selected CAT or counter reading and synthetic ADC inputs. Detector amplitude squared divided by 512 gives watts. Forward and reflected amplitudes give SWR. The page injects the same ratio into both reflected channels. Voltage and current use tenths and temperature uses three counts per degree. These are fixture conventions, not measured SPE calibration. The LCD reports frequency, L/C, antenna, SWR, power, voltage, current and temperature. STATUS retains the existing fixed-width protocol and some fixed fields.

CPU1 looks up the per-build ATU window and holds the selected memory inside its inclusive hold range. It reads the selected slot, bank or input, antenna and three-byte record. Erased, zero, invalid or bypassed records select bypass. Special ranges are excluded. Candidate ranges inherit the uncertainty of the source tables. The standby fixture covers conventional HF and 6 m rows and 60 m where available. No 4 m routing is claimed.

A changed route starts a four millisecond guard. A band change clears the filter, waits 21 ms and selects the new filter. Antenna, inductance and capacitance commands follow, with 11 ms from L to C on 2K and 1 ms elsewhere, then 20 ms settling. These are experimental simulator delays. The band boundaries, filter grouping and antenna selection are simplified. A contact's electrical position cannot be inferred from these commands. PTT or forward detector activity defers further switching. A latched protection or link fault stops it. The replacement never requests transmit or writes an ATU record.

### End states and timing

[Original](../c-lab/stock-routes.csv) and [replacement](../c-lab/guest-routes.csv) start with identical virtual EEPROM bytes per profile. The fixture seeds ANT1 memory selectors 50–89, then injects 7140, 7160, 14200, 7140 kHz and a 75 ms ANT press. Each action gets a 625 ms window. Rows show changes visible at the end of a 0.5 ms step. Multiple writes within a step can disappear. The first action includes different startup histories.

* **All three expander words matched at all 185 endpoints.** Raw antenna masks for ANT1–6 are 0, 3, 5, 9, 17 and 33. Zero selects ANT1. The replacement ANT key cycles eligible slots in RAM and loses its override on a band or input change. This test does not characterize temporary receive routing or original EEPROM writes.
* On the 2011 2K-FA, two candidate ranges include 14200. A fresh entry from 40 m selected 77. The replacement prefers the range starting there on a fresh lookup. A previously held row retains priority within its hold range. Only this shared endpoint was checked directly against the original.
* First observed changes ranged from 5 to 140.5 ms on the original and 5.5 to 28 ms on the replacement. At the 185 endpoints CPU1 RF1 matched 185 times, CPU2 RF0 matched 5 times, RA7 matched 115 times and RG14 matched 145 times. The replacement retains its fixed inhibit policy. These differences rule out using the simulator to validate live switching safety.

### ATU preview and fault tests

[preview_atu.py](../c-lab/preview_atu.py) runs the C search on a disposable pair. It loads the route and reports the original L/C first, then searches from zero on both capacitor placements. No tuning result is committed. A synthetic bridge supplies scalar samples twice per simulated millisecond while the PA stays inhibited. The default [TR0003 point](../evidence/tr0003-14050.csv) is 82.8145 + j27.4115 ohms. With nominal seeded detector noise, [all 37 previews](../c-lab/preview-results.csv) finished in 3361–3925 simulated ms with calculated final SWR 1.0334–1.0360. This is one load and one circuit convention. The search time excludes startup. A supplied S1P file is interpolated at the requested frequency.

[The supervisor](../c-lab/supervisor.h) checks both virtual processors and latches faults until restart. The first 25 thermal limits follow [the firmware table](../evidence/guard-builds.csv). The [additional calibration and protection profiles](../evidence/extra-profiles.json) contain the newer sweeps. IDs 32 and 33 reuse the same CPU images as 12 and 13. The extended virtual limits are 28–55 V inclusive, current below 60 A, drive no greater than 100 W in mailbox 62, and reflected amplitude at most one third of forward when forward reaches 26 counts. These are experimental guards. They do not model SPE calibration, trip delays, foldback or actual hardware limits. The two guests share synthetic ADC values and have separate protection pins. CPU2 flags a missing configuration stream after 400 ms when enabled. Its fault travels in a private class 7 bit, interpreted only with a replacement peer. A tune also aborts on PTT, external forward power or a counter change. No PA grant is generated.

## Reproduce

Run in c-lab. Each suite that compiles guests uses the same build directory, so run them in sequence.

~~~powershell
python -m unittest test_cpu1 test_settings test_policy test_c test_virtual_config test_standby test_supervisor
python radio_matrix.py - guest-radio.csv --guest
python radio_matrix.py - guest-band.csv --guest --bands
python radio_idle.py - --guest --all > guest-idle.csv
python compare_routes.py - guest-switch.csv
python preview_atu.py > my-preview.csv
python verify_pair.py
# Optional existing workspace and a private sweep
python preview_atu.py --workspace lab.sqlite --s1p TR0003.s1p --khz 14050
python test_lab_settings.py --replacement
python cat_compare.py - guest.csv --replacement
~~~

With the private firmware library, use fresh output filenames.

~~~powershell
python radio_matrix.py D:/private/library stock-radio.csv
python radio_matrix.py D:/private/library stock-band.csv --bands
python radio_idle.py D:/private/library --all > stock-idle.csv
python compare_routes.py D:/private/library stock-switch.csv
python test_lab_settings.py D:/private/library
python cat_compare.py D:/private/library stock.csv
python cat_compare.py D:/private/library widths.csv --widths
~~~

[The route tests](../c-lab/test_standby.py) also check a seeded 301-count capacitor, placement, L, hysteresis, RF and PTT holds, protection during transfer, LCD and STATUS checksums, unchanged EEPROM and a CPU1 key save without a host menu callback.
