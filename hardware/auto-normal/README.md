# Normal operation on 37 stock and AUTO profiles

This is an offline comparison of the replacement C pair with the corresponding original applications. Each stock package supplies two processors. AUTO uses one replacement pair configured for 37 board profiles. The eight additional stock labels in the larger archive are outside this comparison. No physical equipment was used.

## Try the comparison

Select **Experimental AUTO** in v0.28.0 and use a disposable EEPROM. To test local changes, [build both guests](../../docs/WEB-LAB.md#build-the-replacement-pair) and stage **current** for both processors.

* **PWR** steps LOW → MID → MAX → MID → LOW. The 1K Taurus alternates HALF and FULL. In Standby, choose a different level on each input and switch back with INPUT. The levels are held in CPU1 RAM for this session. Switching during Operate or asserting PTT does not trigger automatic level recall. Recalled changes still need a quiet, settled route.
* **CAT** in Standby shows both radio names. Press CAT again or use an arrow for baud and CI-V where applicable. DISP closes the report. CAT then SET enters the selected input's radio editor. Simply viewing either report leaves the EEPROM unchanged.
* **BAND±** can preselect the receive path when there is no frequency source. The displayed centre is nominal. HOLD is expected. OP alone cannot qualify the PA from this selection. A live CAT or counter reading supersedes it. Ten-band profiles skip 60 m.
* **ANT** on the test image switches from antenna 1 to 2. Unlike the volatile power selections, the active antenna slot is journalled on a writable image.

## What matched

The [paired replay](operations.csv) records 18 checkpoints per profile, 666 in total. Input, band, antenna and power matched every comparable operating row. All 37 pairs reached the same sampled K_OUT, K_IN and RF1 states on no-drive PTT and release. The test compares stock LCD fields against AUTO operating state. It does not compare graphical pixels, prove contact motion or measure RF power.

Each replay uses a synthetic Icom configuration and two eligible antennas. The stock fixture starts in Operate, so the runner first returns it to Standby. It feeds both CAT ports, selects ANT2 on 7.140 MHz, presses PWR five times, switches to input 2, moves it to 14.200 MHz, returns to input 1, enters Operate, keys and releases PTT without RF, returns to Standby and exercises SET, DISPLAY, CAT and DISPLAY. The stock scanner sees 75 ms closures. AUTO receives framed serial keys. The simulated supplies use separate stock and AUTO ADC fixtures. Most stock samples are at 400 ms and AUTO samples at 170 ms, with another 20 ms for AUTO supply commands. PTT is held for 1 s on stock and 170 ms on AUTO. These are functional checkpoints with different settling windows.

## Where stock differs

**PTT timing.** At a 400 ms delay from the OP key closure to PTT, 34 stock builds first drove CPU1 RF1 low after 2.5–7 ms. Three 1.5K-FA builds took 757 ms. AUTO took 33 ms on 36 profiles and 35 ms on the 2011 2K-FA. The [delay sweep](delays.csv) varies only the stock OP-to-PTT interval, with 0.5 ms sampling.

| Stock package | Tested waits from 200 to 650 ms | Tested waits from 700 to 1,400 ms |
|---|---:|---:|
| 29_07_19_A.pk3 | 757 ms | 7 ms |
| 17_04_20_A.pk3 | 757 ms | 7 ms |
| 17_04_20_E.pk3 | 757 ms | 7 ms |
| 09_11_21_B_V3.pk2 control | 6.5–7 ms | 6.5–7 ms |

The measured change lies between the two tested waits of 650 and 700 ms. The [CPU1 instruction trace and controlled replays](RF1-DELAY.md) explain the extra 750 ms. The pending selector flag and the time since the previous route update determine which path runs. The apparent OP boundary moves with the input sequence. RF1 is a digital command. Actual bias, RF silence and safe relay timing cannot be inferred from this edge alone. AUTO retains its own supply and switching checks.

**Menu exit.** On 26 builds DISPLAY returned from SET and CAT then showed the stock report. Eleven remained on SETUP through all three following keys. These were all six 2K profiles, the 2015 and 2018 1.3K profiles and the three 1.5K profiles above. This sequence never reached a standalone CAT page on those eleven. AUTO keeps a non-writing exit. The CSV marks each retained menu checkpoint and flags stock RF1 edges beyond the original 400 ms sample. Unflagged rows can still differ in latency or layout.

## Independence and recovery

After the graphical AUTO session the test boots the text pair on the resulting EEPROM, tries BAND+, BAND+, BAND− and OP without a source, reads both CAT pages, then supplies 7.140 MHz. All 37 returned to Standby on ANT2 with the transfer outputs open and the entire image unchanged from before restart. Relative to the initial image, only the active slot byte outside the journal changed, at 0x8006 for the 2011 profile or 0x8105 otherwise. This is a byte comparison on a fixture, not an endurance test or a physical rollback guarantee.

The following checks use AUTO fixtures independently of the paired stock LCD replay.

| Check | Result |
|---|---|
| [WATCH comparison](parity.csv) and [memory trace](private.csv) | 111 matching state snapshots at boot, band change and input selection. Neither AUTO core touched the monitored private simulator range during these trials. The host still supplies profile selection, reset and the peripheral models. |
| [CAT](cat.csv) and [PTT](key.csv) | 37 dual-input CAT trials and 74 keyed trials covering both inputs, drive remaining after release, quiet return and a protection trip. |
| [Graphical AUTO](full.csv) | All 37 reopened the saved workspace, received CAT, produced telemetry and updated the meter display with zero recorded panel overruns. A simulated protection input produced a fault within one 0.5 ms observation interval. |
| [Menu writes](menu.csv) | Every profile saved a flag and both radios, then restored the prior state from a torn flag write and retained the completed image after a clean restart. |
| [Power cycling](cold.csv) and [interruption tests](event.csv) | 37 cold cycles, 37 torn ATU writes and 37 resets during shutdown. Interrupted writes recovered the original contents outside the journal. Shutdown resets ended with open transfer outputs and fault flags set. This tests containment, not automatic return to service. |

The exact guest hashes are recorded for [text and peer guests](guests.sha256) and [graphical CPU1](display.sha256). These checks do not demonstrate safe hardware switching during a processor reset or restoration of an unresponsive exciter.

## Reproduce

Use the repository's Python environment and local stock packages. Run from c-lab after installing the build dependencies. Use a fresh output folder for each build.

~~~sh
python qualify.py results/normal --groups audit cat menu key cold event full
python normal_ops.py results/normal/operations.csv
python normal_ops.py results/normal/delays.csv --timing
~~~

Use --profile 0 to run a single profile. The timing sweep defaults to the three outliers and the control. In operations.csv the contact mask is K_OUT + 2 × K_IN. RF1 is the pin level. Band indices 4 and 6 mean 40 and 20 m. AUTO modes 1, 2, 3 and 8 mean Standby, Operate, TX and menu. Boot fields repeat the final recovery outcome for each profile.
