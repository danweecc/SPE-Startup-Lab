# SPE Startup Lab

Run both PIC32 processors of an SPE Expert amplifier on your computer. Change the radio frequency, press a front-panel key or interrupt the link between the processors. Watch the LCD, relay commands and SPI traffic respond together.

> **For firmware testing only.** Startup Lab models the amplifier hardware using theoretical analysis of schematics, component data and firmware behavior. We have not validated these models against physical amplifiers. Treat simulated power, SWR, temperature, timing and protection thresholds as estimates. Do not use them to calibrate equipment or determine safe operating limits. [How to interpret the results](hardware/README.md#how-to-interpret-the-results)

## Four parts of Startup Lab

| Part | What it does | Where to start |
|---|---|---|
| **1. CPU simulator** | Runs the CPU1 and CPU2 programs together. Follow instructions, interrupts and timing as the processors exchange SPI messages. | [How the processors work together](#how-the-two-processors-work-together) and [simulator source](simulator/) |
| **2. Amplifier hardware models** | Connects the simulated processors to each model's front panel, EEPROM, power supply, RF detectors, filters, ATU and cooling system. Change the load or drive and watch how the firmware responds. | [Virtual motherboards](hardware/BOARDS.md) and [amplifier gallery](#amplifier-gallery) |
| **3. Alternative firmware development** | Develops and tests our experimental CPU1 and CPU2 firmware in C. Run AUTO on the virtual boards and compare its behavior with the original SPE applications. | [Replacement firmware](#replacement-firmware-in-development) and [C sources](c-lab/) |
| **4. Firmware and hardware research** | Documents how SPE wired the boards and how its firmware changed across models and releases. The studies distinguish schematic evidence, emulator observations and open questions. | [Revision notes by model and date](docs/HISTORY-37.md#calibration-by-family), [firmware register](docs/FIRMWARE-REGISTER.md), [hardware guide](hardware/README.md) and [research library](docs/README.md) |

For example, the [2019 1.5K-FA comparison](docs/PK3-2019.md) uses the same virtual fault inputs with two stock firmware versions. It shows how quickly each version responds and how COMBINER changes that response. The alternative firmware can run the same test for comparison.

[Simulator completeness chart](#how-much-of-the-hardware-is-simulated) · [Amplifier gallery](#amplifier-gallery)

## Try the simulator

**[Open the browser simulator](docs/WEB-LAB.md)** with [Start-Web.cmd](Start-Web.cmd) or `python web_lab.py` after installing the [requirements](requirements.txt). Select **Experimental AUTO · v0.26.0** or one of the [37 bundled stock firmware packages](firmware/) in **Firmware**, then press **ON**. Use **Open file…** for [13_02_19_B.pk3](docs/PK3-2019.md). The source checkout also accepts [seven local 2011 to 2013 2K-FA packages](hardware/early-2k/README.md), bringing coverage to **45 stock labels**. See the [experimental 6 m and EEPROM results](hardware/auto-45/README.md) for changes since the bundled AUTO build. AUTO covers 37 profiles. The board starts powered off. Hold **OFF** for one second to request shutdown, or select **Long press** and click **OFF**. Auto-match follows the package. Uncheck Auto-match beside Amplifier to choose a model independently. Smooth LCD is the default. **Startup Lab does not guarantee real-time execution.** Check the [speed indicator](docs/WEB-LAB.md#simulation-speed) beside the simulation clock. Use **Transmit** and **Release** to switch the selected RF drive and PTT signals together.

[![Experimental AUTO running in operate with Smooth LCD on a simulated silver 1.3K-FA](docs/images/bench-auto.png)](docs/WEB-LAB.md)

**Try our replacement firmware** by choosing Experimental AUTO and pressing **ON**. The graphical CPU1 and radio CPU2 are precompiled for the simulator. Use **Smooth LCD** for the screenshot above or **LCD 240 x 64** for integer pixels. The compact generator below the front panel keeps Transmit and Release beside frequency and drive. Solid blocks on the power and SWR bars show the reading, and dithered blocks show the remaining range. Press **DISP** to switch layouts. Leave **Wait for AUTO TX ready** checked for a normal transmission. [See the meter views and RF sequencing tests](docs/WEB-LAB.md#try-the-meters-and-protection). AUTO uses the selected amplifier model, initially the 1.3K-FA. To compare models, uncheck **Auto-match**, select another amplifier and choose **Apply hardware**. This starts a fresh virtual EEPROM. Use **Restart** to keep your settings on the same board.

The ZIP and source tree include [SPE application packages and their usage notice](firmware/README.md) and the [experimental v0.26.0 build manifest](c-lab/bundled/v0_26_0/manifest.json). SPE retains its rights in the stock firmware.

[Original firmware issues by model and build](hardware/STOCK-FIRMWARE-ISSUES.md) · [CPU1 timing, RF sensing and full EEPROM rollback](hardware/SAVE-TIMING.md)

[37-profile endurance and RF timeout results](hardware/PANEL-AND-RF.md#endurance-across-37-profiles)

**[Connect your software over virtual USB or COM](docs/SERIAL-CLIENTS.md)** · [Tested Python LCD reader](examples/read_lcd.py) · [7.025 MHz detector and foldback results](hardware/efhw-response/README.md)

**[Download v0.26.0 ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/download/v0.26.0/SPE-Startup-Lab-v0.26.0.zip)** · [Changelog](docs/REFERENCE.md#change-history) · [Quick start](#quick-start) · [CPU block diagrams](#how-the-two-processors-work-together) · [Hardware discoveries](#what-we-have-learned-about-the-hardware) · [Replacement firmware](#replacement-firmware-in-development) · [Test SPE-dash](docs/DASH-CHECK.md) · [Research library](docs/README.md)

![Simulated 1.3K-FA showing the 40 m power meter, front-panel buttons and both directions of SPI2 traffic](docs/images/live.png)

*The desktop panel is paused during a simulated transmission. The lower pane shows CPU2 reporting PTT1 and CPU1 sending a release command. Pause and step through an exchange to compare the bus with the LCD.*

> **For offline experiments only.** Keep the amplifier disconnected. The stock applications are vendor firmware. Bootloaders, service packages and private EEPROM images are excluded. The simulator cannot certify RF protection, relay timing or recovery after a failed update. Never flash the experimental programs to a board.

## Run the web server

Extract the [v0.26.0 ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/tag/v0.26.0) and open a terminal in its top-level folder. Use 64-bit Python 3.12 in a virtual environment.

~~~sh
python -m pip install -r requirements.txt
python web_lab.py
~~~

The server opens a private local browser tab. Keep the terminal open and the link private. Stop with Ctrl+C. On Windows, double-click **Start-Web.cmd**. It checks your active virtual environment, the project .venv, the per-user Startup Lab environment and system Python. If dependencies such as Unicorn are missing, press **Y** to install them under `%LOCALAPPDATA%\SPE-Startup-Lab\venv`. Each computer needs its own environment, even when the project folder is synced. No amplifier, serial driver or cloud account is required. See [private remote access](docs/WEB-LAB.md#private-remote-access) before using another computer.

| [Firmware manager](docs/WEB-LAB.md#independent-cpu-images) | [Hardware monitor](docs/WEB-LAB.md#cooling-and-fan-speeds) |
|---|---|
| [![Choose CPU1, CPU2 and a virtual board](docs/images/bench-manager.png)](docs/images/bench-manager.png) | [![PA current, ADC, fans, thermal model and fault injection](docs/images/bench-monitor.png)](docs/images/bench-monitor.png) |
| Stage the two processors independently, test interrupted programming or keep a compatible EEPROM. Mixed pairs run in receive-only monitor mode. | Watch PA voltage and current, fan speeds, relay commands and fault bits. Compare airflow and cooling models or inject a virtual fault. |

Use **State & EEPROM** to resume a local stock board. **Instruments** and **Compare** help trace changes between runs. The [illustrated manual](docs/WEB-LAB.md) covers the signal generator, antenna loads, USB, CAT, protection and automation.

## How much of the hardware is simulated?

### Simulator completeness chart

Across **45 stock firmware labels**, each processor pair booted, answered the LCD request, changed band over CAT, entered and exited SET, and reached keyed operation. During a sustained simulated drive fault, RF1 was high on 29 of 45 at 500 ms and all 45 at 1,800 ms. The separate [AUTO comparison](hardware/auto-45/README.md) matched on **37 of 37** replacement profiles.

The bars show how many register access combinations found in the stock code appeared in the original Python reference workloads. Each combination counts once per firmware label, processor, register offset, access width and direction.

| Hardware function | Observed in simulation | Seen / identified |
|---|---|---:|
| GPIO | `████████████` 100.0% | 926 / 926 |
| ADC | `████████████` 100.0% | 627 / 627 |
| LCD parallel interface (PMP) | `████████████` 100.0% | 180 / 180 |
| SPI | `████████████` 100.0% | 92 / 92 |
| Interrupt control | `████████████` 100.0% | 882 / 882 |
| Clock, cache, DMA and system key | `████████████` 100.0% | 630 / 630 |
| Timers, input capture and output compare | `███████████░` 93.9% | 1,192 / 1,269 |
| I2C | `███████████░` 94.5% | 1,028 / 1,088 |
| Serial ports (UART) | `███████████░` 90.4% | 1,137 / 1,258 |
| Flash programming and software reset | `░░░░░░░░░░░░` 0.0% | 0 / 705 |
| Overall | `██████████░░` 87.4% | 6,694 / 7,657 |

The [45-label follow-up](hardware/closure-45/README.md) reproduced **153** further combinations with both processors running, bringing paired coverage to **6,847 / 7,657 (89.4%)**. Isolated guest routines exercised the other 810, including scratch flash and software reset. The [instruction log](hardware/closure-45/resolved.csv) distinguishes the two methods.

The [reset and relay study](hardware/reset-retention/README.md) traces the 2K-FA input and output relays through separate control paths. It covers 45 stock application pairs, 37 AUTO profiles, serial timing, journal corruption and virtual update recovery.

**Coverage measures what the tests exercised.** Even a 100% row can include simplified responses or simulated inputs. The paired workloads skipped flash programming and software reset. Separate [recovery tests](docs/APPLICATION-RECOVERY.md) exercise the simulator’s update model. Physical recovery and analog accuracy remain unverified.

[Full fidelity report](hardware/fidelity/README.md) · [Original coverage gaps](hardware/fidelity/unseen.csv) · [Audit method and limitations](hardware/FIDELITY.md)

The [38-profile drive protection study](hardware/DRIVE-RESPONSE.md) traces the first RF1 inhibit write 81 to 1,032 ms after sustained RA14 assertion and explains the separate 2K-FA analog bias path. The [repeated pulse study](hardware/DRIVE-BURSTS.md) shows how recovery timers affect short overloads and describes optional UART, EEPROM and watchdog timing. These observations describe the simulator only.

[Closed-loop RF protection](hardware/BIAS-LOOP.md) compares 38 stock and 37 AUTO profiles, including a mismatch during gain recovery. It also covers persistent virtual comparator counters and AUTO's return to Standby. [Full application recovery](docs/APPLICATION-RECOVERY.md) tests interrupted page programming and rollback from an external simulator backup. Physical recovery remains unverified.

## PC requirements and speed

Speed can change during a session. At **0.50×**, a 10-second firmware countdown takes about 20 seconds on your watch. Use the simulation clock to compare boot times, ATU searches and protection delays. Use elapsed time on your computer to judge how responsive the simulator feels.

Use a recent 64-bit Windows, Linux or macOS machine and a modern browser. For one bench, a fast CPU core helps. Additional cores are useful for independent trials. The prebuilt AUTO guests require no PIC32 compiler. For higher speed, install a host C compiler (GCC, or Clang on macOS) and run `python fast_blocks.py` before starting the server.

| Windows, Ryzen 7 9700X, native helper | Standby | PTT + RF in standby |
|---|---:|---:|
| Stock 1.3K-FA, June 2026 | 0.99x | 0.99x |
| Experimental AUTO v0.22.0 | 0.86x | 0.79x |

These are six-second samples in one foreground Chromium tab. The clock shows simulated seconds per wall second. CPU load, firmware, browser and the active workload all affect speed. [Repeat the benchmark](docs/WEB-LAB.md#simulation-speed) on your PC. No minimum RAM or CPU model has been established.

## Amplifier gallery

These browser captures show five simulated amplifier models. The 1.3K-FA has two selectable faceplates. The panel style is independent of its firmware date and PA version. Open the [browser guide](docs/WEB-LAB.md) for phone layouts and controls.

| 1.3K-FA Classic | 1.3K-FA Silver |
| --- | --- |
| ![Classic dark grey panel](docs/13k-classic-panel.png) | ![Silver panel](docs/13k-silver-panel.png) |
| **1.5K-FA** | **1.5K-FA Taurus** |
| ![Standard blue trim](docs/15k-standard-panel.png) | ![Yellow Taurus trim and Dual LDMOS marking](docs/taurus-15k-panel.png) |
| **1K-FA Taurus** | **2K-FA** |
| ![Green Taurus trim](docs/taurus-1k-panel.png) | ![Four-column 2K keypad](docs/2k-fa-panel.png) |

## In development

## What changed in v0.26.0

**Try the new AUTO search on 40 m.** Select ANT1 and the EFHW sweep at 7.025 or 7.140 MHz. In standby, release external PTT and RF, then press **TUNE**. The new search improved the simulated match at both frequencies across all 37 AUTO profiles. It took longer at 7.140 MHz. Firmware manager still offers v0.25.0 for comparison.

**Explore 660 measured loads.** Open `hardware/efhw-search/index.html` from the extracted ZIP in a browser. The [study](hardware/efhw-search/README.md) compares stock with v0.25.0 across 11 bands and adds the v0.26.0 search on 40 m. Detector rounding affects the high-SWR results. These are simulator tests only.

**Correction to the 7.025 MHz study.** The earlier test sampled before the relays settled. Stock CPU1 restored a 1.0196 match in the disputed run. See the [EEPROM trace](hardware/efhw-search/restore.csv) and [38 stock replays](hardware/efhw-search/held.csv).

## What changed in v0.25.0

Select **Instruments → Stock PA detector** to explore detector response, decay, noise and radio foldback. The [7.025 MHz study](hardware/efhw-response/README.md) shows why the stock LCD can hold a reading for over four seconds. AUTO uses an eight-scan display meter with fractional precision retained until the final ratio.

The experimental v0.25.0 pair uses [CPU1 calibration for raw ATU detector samples](hardware/efhw-cpu1/README.md). Both text and graphical CPU1 builds use the revised stock detector model during tuning. The previous v0.24.0 release uses the earlier AUTO probe model.

## What changed in v0.24.0

* **Try AUTO on 6 m.** Select ANT1, EFHW and 50.100 MHz. In standby with external RF and PTT released, press **TUNE**. All 37 AUTO profiles saved a simulated 1.06 match at this frequency. [Results, protection limits and test data](c-lab/EFHW-6M.md)
* **Watch the tuner work.** Compare the bare antenna with the latest ATU reading in the [web lab](docs/WEB-LAB.md#watch-the-atu-search). Vector AUTO shows L, C and the latest valid reading between pulses. Smooth LCD still shows the guest display.
* **Set up before power-on.** Choose a sweep or manual R and X for each antenna. The generator controls stay in place during transmission. Hold **OFF** for a second to request shutdown.

## What changed in v0.23.0

* **Windows setup.** Start-Web.cmd can install missing Python dependencies into a per-user environment on first launch.

* **Hear the amplifier.** Power, transmit, band and ATU changes use [recorded relay sounds](web/sounds) with distinct pickup and release samples. CPU1 controls the timing of the recorded buzzer, including the shutdown Morse 73. Relay clicks start enabled. **Fan audio** is optional and starts off.
* **Try a real antenna sweep.** Select an antenna, choose **EFHW** under **Antenna load** and start at 7.140 MHz. The 5,001 measured points span 1 to 60 MHz, including the 6 metre band. [Compare the antenna impedance and simulated tuning results](#try-a-measured-antenna-and-recorded-panel-audio).
* **Check model coverage.** The [fidelity report](hardware/FIDELITY.md) covers 45 stock profiles. The distribution includes 37 stock packages and the same Experimental AUTO v0.22.2 images. [Full changelog](docs/REFERENCE.md#change-history)

## What changed in v0.22.2

The experimental CPU1 draws smaller digits directly into the 240 by 64 LCD. Press **DISP** to compare the meter and numeric pages. The [independent Vector layouts](docs/WEB-LAB.md#vector-layouts) retain their original sizing.

| Power and SWR | Frequency on receive |
|---|---|
| ![CPU1 meter page](docs/images/auto-exact.png) | ![CPU1 frequency page](docs/images/auto-freq.png) |

## What changed in v0.22.0

AUTO adjusts simulated ALC during TX and checks radio power ownership before changing a managed CAT target after release. [Compare drive, current and fault traces](hardware/CURRENT-FEEDBACK.md) for all 37 profiles. The [stock firmware history](docs/HISTORY-37.md) explains why a 2020 build can sit near 90 C in MID while a later one reduces power earlier.

[Resume a local stock board](docs/WEB-LAB.md#resume-a-local-stock-board), watch two fan pairs behind the grille and compare [continuous carriers across all 37 profiles](hardware/CARRIER-THERMAL.md). The offline trace viewer covers all 110 starting levels. The earlier experimental AUTO v0.21.3 differed from stock under sustained drive. See the [AUTO comparison](hardware/CARRIER-THERMAL.md#replacement-auto-comparison) before interpreting an alarm.

The [keyed alarm check](c-lab/INTEGRATION.md#with-ptt-held) now measures transfer relay commands after PTT release and verifies that both transmit inhibits remain asserted.

## What changed in v0.21.0

* The [firmware manager](docs/WEB-LAB.md) can stage each processor separately, simulate interrupted programming and run [mixed stock and replacement SPI tests](docs/MIXED-SPI.md) in receive-only mode.
* Compare the exact 240 × 64 LCD with Smooth LCD or AUTO's vector view. Use **Sound** for master mute and **Relay clicks** to silence the relays separately. Release keeps your PTT and RF selections. The remote input persists across power cycles.
* The bench now models PA gain by hardware version, key-down spikes, delayed ALC response and standby power metering. Inspect [input overdrive](hardware/INPUT-OVERDRIVE.md), [level-dependent output protection](hardware/OUTPUT-LEVELS.md) and [AUTO under sustained ATU and serial traffic](docs/AUTO-ATU-STRESS.md). Some analog parameters are estimates.

## What changed in v0.20.2

All 37 replacement profiles completed 100 simulated cycles each, followed by an injected fault and cold restart. The separate RF stress replay traced all 37 trips to the 100 ms request timeout before routing. [See the results and repeat the tests](hardware/PANEL-AND-RF.md#endurance-across-37-profiles). This release changes the tests and documentation only.

## What changed in v0.20.1

[The expanded original firmware audit](hardware/POWER-TABLE-BOUNDS.md) shows how entering OPERATE can overwrite input 2 power settings even with PTT released. The report lists the affected builds and EEPROM offsets.

[Try AUTO Full display controls and RF observation](hardware/PANEL-AND-RF.md). This update adds CPU1 contrast and illumination PWM, a read-only RF activity indicator, CPU2 IC5 capture traces and repeated recovery tests. Reinstall the C lab requirements to include NumPy and rebuild the graphical guest if upgrading.

## What changed in v0.20.0

[Compare startup on both PIC32s](c-lab/PERIPHERAL-INIT.md) across 37 builds. [Run AUTO Full](c-lab/INTEGRATION.md) for a combined replacement pair, persistent virtual settings, ATU, CAT and graphical LCD. The guide covers model-specific CPU2 cooling and the measured fault sequence. See [WATCH and AUTO qualification](c-lab/QUALIFICATION.md) for standalone AUTO startup, SET and CAT save recovery, the graphical LCD and the new timing tests. The new [Stock Firmware Issues register](hardware/STOCK-FIRMWARE-ISSUES.md) lists affected builds and explains how power settings can change during shutdown.

### First standalone release in v0.19.0

The first standalone release introduced 37 profiles, an interactive tuner and the replacement CPU1 and CPU2 C sources. The ZIP includes recorded experiments so you can check the results without owning an amplifier.

| Question | What the simulator showed |
|---|---|
| Why did MID stay near 90 C? | [Compare stock revisions, fan commands and PA current](hardware/CURRENT-COOLING.md). |
| How does AUTO respond to heat? | See [experimental AUTO carrier limits, POWER trips and cooling controls](hardware/AUTO-THERMAL.md). |
| Why did MAX drop to MID or LOW? | Compare [carrier timers, fan speeds and thermal protection](hardware/CARRIER-THERMAL.md) or open the [offline trace viewer](hardware/carrier-view.html). |
| Why did tuning stop on a steady carrier? | One counter step could cancel a search. After the [frequency stability fix](c-lab/STABILITY.md), all 106 affected cases at −50 ppm matched their zero-offset controls. |
| What happens at an ATU memory boundary? | In [111 restart trials](hardware/stability-study/edge.csv), the optional checkpoint recovered the match without writing either slot. A borrowed match blocks tuning and manual saves. |
| Can the radio recover its original power? | Across 37 profiles, the [CAT recovery tests](c-lab/STABILITY.md#cat-power) verified 74 returns and respected 37 independent edits. Recovery uses a private host file and keeps transmission inhibited. |
| How does the original firmware decide to tune? | The [initial SWR test](c-lab/ADMISSION.md) varies with hardware identity and firmware. The original applications require a reading below 3.50 or below 5.00. The replacement retains its 3.50 limit. |

## Quick start

Extract the ZIP first. Run commands from the folder containing this README with 64-bit Python 3.12 in a virtual environment.

~~~sh
python -m pip install -r requirements.txt
python verify.py
python module_lab.py
python web_lab.py
~~~

The last command opens the browser simulator. The two optional checks above it run offline. The verification command checks **42,976 recorded SPI transfers** across eight scenarios. The second runs a small MIPS program and checks 160 frequency-window comparisons. Neither needs a firmware file.

Run `python c-lab/check_stability.py` to verify the recorded results from the latest study. This checks the tables without rerunning the processors.

### Run an original amplifier application

Run `python panel.py` with Tk available, or use **Start.cmd** on Windows. Select a matching package from the firmware folder. You can also pass a path directly.

~~~sh
python panel.py "firmware/1.3K-FA/08_06_26_A_V3.pk2"
~~~

| Amplifier | Package | Catalogue entries |
|---|---|---:|
| Expert 1.3K-FA | .pk2 | 13 |
| Expert 1.5K-FA | .pk3 | 13 |
| Expert 1.5K-FA Taurus | .pk4 | 4 |
| Expert 2K-FA | .pk1 | 6 |
| Expert 1K-FA Taurus | .pk5 | 1 |

The [catalogue](evidence/firmware-index-37.csv) has 37 profiles and 34 distinct package hashes. The original non-Taurus 1K-FA uses a different processor family. Individual studies identify the builds they actually tested.

**Try a frequency change.** In the June 2026 V3 Icom fixture, open **Inputs**, select input 1 and send 14250 kHz. Look for `140037AA` in the SPI2 monitor and 20 m on the LCD. Change the stimulus to input 2. The front-panel **INPUT** key selects which radio the amplifier follows. See the [panel guide](docs/GUIDE.md) and [SPI2 decoder](docs/SPI2.md).

| RF and antennas | Power and faults |
|---|---|
| ![RF source and six antenna ports](docs/images/radio.png) | ![Virtual power supply, fans, fault inputs and SPI disconnect](docs/images/board.png) |
| Set frequency, drive and PTT separately. Assign a 50 Ω load or an S11 sweep to a port. | Change the virtual supply, inject a fan or protection fault, or interrupt SPI. |

### Try a measured antenna and recorded panel audio

Load firmware and select ANT1 in the signal generator. Under **Antenna load**, select **EFHW**, set 7.140 MHz, press **ON** if powered down and choose **Transmit**. Change frequency between transmissions to exercise the same antenna across bands. Choose **Manual R / X** to restore your last fixed impedance. The other choices are **TR0003** and **Open .s1p file...**. Sweep mode disables R and X.

The [NanoVNA-F Studio EFHW sweep](web/sweeps/EFHW.s1p) contains 5,001 complex 50 ohm S11 samples from 1 to 60 MHz, spaced 11.8 kHz apart. Startup Lab interpolates complex reflection coefficients before calculating impedance. The file describes one installation at its measurement reference plane. Narrow features between samples may be missed.

| MHz | Interpolated impedance (ohms) | Bare SWR | Tuned SWR, side 0 at source | Tuned SWR, side 0 at load |
|---:|---:|---:|---:|---:|
| 7.140 | 96.02 + j10.14 | 1.95 | 1.95 | 1.03 |
| 14.050 | 56.65 + j5.88 | 1.18 | 1.17 | 1.02 |
| 14.200 | 76.89 + j3.35 | 1.54 | 1.54 | 1.04 |
| 50.100 | 37.93 + j44.05 | 2.73 | 1.79 | 1.79 |

[Compare stock and experimental tuning across 38 stock builds](c-lab/EFHW-6M.md). The dual-processor tests use the same EFHW file at 12 selected frequencies. The study separates completed searches, protection stops and unsupported frequencies.

The final two columns are isolated stock 1.3K-FA tuner simulations using `08_06_26_A_V3.pk2` and [tuner.trial](simulator/tuner.py) with band indices 2, 4, 4 and 9, initial L=10 and C=100, and both values of `flip`. They illustrate sensitivity to the assumed capacitor wiring. Full startup, stored tuning memories and physical losses can give different results.

**Sound** controls all panel audio. **Relay clicks**, **Fan audio** and **Volume** are saved in this browser. Interact with the page to enable playback. Power, transmit, routing and ATU each have distinct recorded pickup and release sounds. Simultaneous changes use one representative sound. Fan audio is off by default. When enabled, pitch and volume follow the fastest simulated rotor. The firmware times the buzzer, including shutdown Morse. All models share these approximate [recorded effects](web/sounds). The [extraction script](experiments/panel_samples.py) lists the source intervals. The original full recording stays local.

### Run the experimental pair without an SPE package

To modify the bundled replacement programs, compile them locally. Install the root requirements above, then use a fresh workspace. The native helper build needs a C compiler. See [build setup](c-lab/UNIFIED.md).

~~~sh
python fast_blocks.py
cd c-lab
python -m pip install --target .tools -r requirements.txt
python unified.py demo.sqlite --new 7 --graphics
~~~

Open [the local control panel](http://127.0.0.1:17333/). Profile 7 models the June 2026 1.3K-FA. To reopen it, use `python unified.py demo.sqlite --graphics`. Add `--dark` for an inverted LCD. Persistent settings edits require `--write`. Use a disposable workspace.

**Try the graphical tuner.** Stop the browser bench first. From `c-lab`, run `python compare_panel.py`. In the [comparison panel](c-lab/TR0003.md), choose **AUTO ATU**, select a profile and click **Load / reset**. Assign a preset or a local antenna sweep to ANT1. The [autonomous tuner](c-lab/AUTO-ATU.md) samples the simulated detectors as the relays change. The original firmware comparison requires your own matching package.

**Connecting SPE-dash** — Choose **LAB** on the same computer. The replacement server uses LAB2 on loopback port 17332. The browser control panel uses 17333. Run one target at a time. The original panel’s **Enable TCP 17332** button supports the LAB2 handshake and raw UART clients. The [connection guide](docs/DASH-CHECK.md) covers the matching bridge and dashboard versions. Keep physical COM, USB and AUTO selections disabled.

## How the two processors work together

Start with the signal you want to follow. If the radio changes frequency, start at **CPU2**. If the frequency changes only when RF is present, start at **CPU1**. Both paths meet at CPU1's band and tuning-memory selection.

[Original SPE application](#original-spe-application) · [Replacement AUTO firmware](#replacement-auto-firmware) · [Hardware by function](#hardware-by-function)

### Original SPE application

This is a functional reconstruction from the two application images, runtime traces and 2K-FA drawings. Boxes group responsibilities and arrows show information flow. The names inside the processors are descriptive. The [pin comparison](hardware/PINS.md) shows where models differ.

```mermaid
flowchart TB
    PC["PC · USB serial / PORT"] <--> HOST
    RADIO["Transceivers · CAT1 / CAT2"] <--> CAT
    PTT["PTT1 / PTT2"] --> KEY
    RF["RF sample · external divider"] --> COUNT
    subgraph M["CPU1 · host and RF control"]
        HOST["Commands and LCD readback"] <--> STATE["Operating state and menus"]
        COUNT["Gated frequency counter"] --> BAND["Band and sub-band selection"]
        STATE <--> BAND
        BAND --> MATCH["Filters, antennas and ATU"]
        ADC["RF detectors and protection"] --> MATCH
        ADC --> BIAS["Bias request and ALC"]
        LINK1["SPI2 slave"] <--> STATE
    end
    subgraph P["CPU2 · radio and supply control"]
        CAT["Radio protocols and frequency"] <--> LINK2["SPI2 master"]
        KEY["PTT and exciter inhibits"] <--> LINK2
        LINK2 <--> PSU["Supply, temperatures and fans"]
    end
    LINK1 <-->|"32-bit words · CPU2 supplies clocks"| LINK2
    STATE <--> PANEL["Keys, LCD, LEDs and buzzer"]
    STATE <--> EE["EEPROM · settings and calibration"]
    MATCH <--> EE
    MATCH --> RELAYS["Relay outputs and I/O expanders"]
    DET["Couplers and analog warning lines"] --> ADC
```

**Example — following a radio retune.** The CAT receiver on CPU2 decodes a radio message. CPU2 reports the frequency over SPI2. CPU1 considers the selected input, the cached CAT frequency and RF counter evidence. It selects a tuning memory and commands the relays. The [CAT cache study](c-lab/CAT-CACHE-37.md) explains how the indicated band can remain unchanged after PTT release.

### Replacement AUTO firmware

The simulator runs two compiled MIPS applications. The host supplies models of the board and external devices. The C firmware makes the operating decisions. The diagram shows the development AUTO Full pair. The earlier WATCH experiments and the downloadable release have different capabilities.

```mermaid
flowchart TB
    DASH["SPE-dash · LAB loopback"] <--> UART["Simulated host UART"]
    UART <--> API
    subgraph C1["CPU1 · watch.c"]
        API["Commands and telemetry"] <--> WORK["Foreground state machine"]
        KEYS["Keys and LCD rendering"] <--> WORK
        STORE["Settings and ATU journal"] <--> WORK
        FREQ["RF counter and calibration"] --> WORK
        WORK --> TUNE["ATU search and relay sequencing"]
        TRIP["INT3 / INT4 and ADC"] --> GUARD["Protection and bias inhibit"]
        GUARD --> WORK
        WORK <--> RX["SPI2 RX interrupt queue and foreground replies"]
    end
    subgraph C2["CPU2 · cat_peer.c"]
        MASTER["SPI2 master and report schedule"] <--> PORTS["CAT parsers and exciter power"]
        MASTER <--> PTT["PTT and transmitter inhibition"]
        MASTER <--> RAIL["Supply supervision, fan PWM and tachometers"]
    end
    RX <-->|"Reports, requests and acknowledgements"| MASTER
    PORTS <--> RADIOS["Simulated radios"]
    TUNE --> PLANT["Relay contacts, antenna and RF model"]
    PLANT --> TRIP
    STORE <--> MEM["Virtual EEPROM"]
    RAIL <--> HEAT["Supply and thermal models"]
```

**Example — following a protection trip.** CPU1's interrupt handler withdraws the bias request and records the edge. Foreground code evaluates the event and updates the panel. CPU2 controls the two exciter inhibit outputs. A bias command, a transmitter inhibit and actual cessation of RF are three separate observations. See [what happens when CPU2 stops](hardware/CPU2-HANG.md).

### Hardware by function

| Function | What to follow | Evidence and replacement code |
|---|---|---|
| Frequency counter | CPU1 gates the divided RF signal and reads Timer4. The 2K drawing suggests ÷4 while the effective simulator model uses ÷8. | [Counter study](docs/RF-COUNTER.md) · [Gate](c-lab/watch.c) · [Calibration](c-lab/counter_fit.c) |
| CAT and PTT | CPU2 receives both radios, tracks PTT and controls exciter inhibits. CPU1 selects the active input and operating band. | [Frequency priority](c-lab/CAT-PRIORITY-37.md) · [Overlapping PTT](hardware/PTT-OVERLAP.md) · [CPU2](c-lab/cat_peer.c) |
| Processor link | CPU2 clocks SPI2. A valid frame can still carry an old decision. Check the age and type of each report. | [Original protocol](docs/SPI2.md) · [Stale messages](hardware/SPI-ARBITRATION.md) · [Replacement scheduling](c-lab/PHASE-STUDY.md) |
| Front panel | CPU1 scans the keys and drives the LCD, indicators and buzzer. AUTO can render graphical pages and cache reusable tiles. | [Panel](hardware/PANEL.md) · [LCD interface](hardware/LCD.md) · [Rendering](hardware/RENDERING.md) · [Tiles](c-lab/tiles.c) |
| Filters, antennas and tuner | Follow the command from CPU1 to the expanders, then distinguish the electrical command from contact movement. | [Relay map](hardware/RELAYS.md) · [Switching](hardware/SWITCH-AUDIT.md) · [ATU](c-lab/AUTO-ATU.md) |
| Power measurement and protection | Trace forward and reflected power to the ADC, independent warning inputs and the bias request. | [RF chain](hardware/RF-CHAIN.md) · [Calibration](hardware/POWER-CALIBRATION.md) · [Interrupts](c-lab/protection.c) |
| Supply and cooling | CPU2 supervises voltage, temperature and fan feedback. CPU1 coordinates permission to operate. | [Supply](hardware/SUPPLY-PINS.md) · [Alarms](hardware/SUPPLY-FAULTS.md) · [CPU2 board code](c-lab/peer_board.h) |
| ALC and I/O expanders | Trace digital potentiometer commands, expander bits and inhibit signals separately. | [Control lines](hardware/CONTROL.md) · [P0](hardware/P0.md) · [ALC path](hardware/ALC-FEEDTHROUGH.md) |
| Configuration and tuning memories | CPU1 validates edits, stages transfer records and journals changes to virtual EEPROM. | [Dependencies](c-lab/dependencies.c) · [Transfer protocol](c-lab/transfer.c) · [Journal](c-lab/journal.h) |
| Power and reset | Follow wake sources, the two clock domains, loss of the peer and restart behaviour. | [Remote power](hardware/SUPPLY.md) · [Clocks](c-lab/CLOCKS.md) · [Watchdog](hardware/WATCHDOG-RECOVERY.md) |

## What we have learned about the hardware

The [hardware guide](hardware/README.md) follows signals from the connector to the processor and back to the simulated hardware. The [pin table](hardware/PINS.md) compares the models side by side. The [evidence guide](hardware/SIGNAL-CONFIDENCE.md) separates the 2K reference drawing, observed firmware actions and inferred wiring.

| Question | Finding and evidence |
|---|---|
| How does a key reach the display? | CPU1 scans the panel and sends commands and data over a parallel LCD interface. [LCD timing and rendering](docs/LCD-PMP-37.md) · [Undocumented screens](docs/UNDOCUMENTED.md) |
| Who decides which radio can transmit? | CPU2 samples PTT. CPU1 returns operating status and release requests. An older selector can change which inhibit is released. [Paired replays](hardware/SPI-ARBITRATION.md) |
| Does the same relay map work everywhere? | The 2K uses a bank on expander 0x21 for filter selection. The 31 smaller profiles use 0x22. [Virtual motherboards](hardware/BOARDS.md) · [RF contacts](hardware/RF-ROUTING.md) |
| What changes with power level? | On the measured 1.3K-FA in OPERATE without RF, LOW, MID and MAX gave 36.0, 44.1 and 50.3 V. STANDBY decays toward zero. [Supply study](hardware/POWER-PATH.md) |
| Why can tuning take so long? | The same relay state can recur within the search. [14.050 MHz trace](docs/SEARCH-14050.md) · [ATU studies](docs/ATU-STUDY.md) |
| What causes a warning? | Raw detector, calibrated and hardware protection paths differ. [RF measurement chain](hardware/RF-CHAIN.md) · [Meter calibration](hardware/POWER-CALIBRATION.md) |

## Replacement firmware in development

[RAM and timing study](c-lab/RAM-TIMING.md) · [Linked memory layout](hardware/ram-study/layout.csv) · [Keyed fault tests](hardware/ram-study/keyed.csv)

AUTO Full now services [EEPROM transfers asynchronously](hardware/ASYNC-STORAGE.md). The [earlier journal scan fix](hardware/CPU1-BUDGET.md) removed a settings overrun. CPU1 has 1,820 bytes free before the panel buffer. Across 37 profiles, [the new timing study](hardware/SAVE-TIMING.md) measured 209.0 µs from reset entry to first idle and up to 291.8 µs per startup interval. At 100 dashboard requests per second, the settings-save peak dropped from 427.2 to 293.6 µs. Overlapping interrupts raised it to 360.3 µs in the most demanding alignment tested. [Full EEPROM rollback](hardware/SAVE-TIMING.md#full-eeprom-snapshots-and-rollback) restores the journal and unknown bytes to a separate simulator workspace. Preserve an independent baseline before editing. Physical timing remains unverified. An independent CPU1 reset can still start relay movement before simulated drive disappears. The [clock and SPI study](c-lab/PHASE-STUDY.md) explains how the processors exchange replies as their clocks drift.

**Why the simulator shows separate inhibit and relay signals.** With simulated PTT held and both warning inputs asserted, both transfer commands released after 18.5 ms. With SPI traffic interrupted, both exciter inhibits asserted within 9 ms but the transfer commands remained active at 80 ms. These are command observations with no applied RF. They do not establish when physical contacts move or RF disappears.

[RF1 at reset](hardware/RF1-RESET.md) traces the 2K bias buffer, compares startup register writes on 37 builds and documents independent resets during SPI and EEPROM operations.

[Relay fault detection and reset tests](hardware/CONTACT-FEEDBACK.md) compare the signals visible to CPU1 and CPU2 across 37 profiles. The strict dashboard now includes a read-only service P0 preview and a bounded ATU search.

[ATU carrier-loss timing](hardware/ATU-TIMEOUT.md) covers retries, single-processor resets and a timing-only relay experiment. [Drive calibration and RF switching](hardware/P0.md) compares the replacement with all 110 stock power selections and shows how the simulated pair handles a frequency change under PTT. The [LCD hardware notes](hardware/LCD.md) cover the reported Leader Time LT-24064A1-603 and its bus timing.

**[Strict CPU2 mode](hardware/STRICT-PEER.md)** runs the replacement peer with private simulator reads blocked. Add `--strict-peer` to the experimental pair command to exercise CPU1's gated frequency counter, supply selection and CPU2's independent protection logic.

The [virtual supply panel](hardware/SUPPLY-PINS.md) shows RF0, RG1/RG0, RA6 and the two potentiometer codes. Force a selector fault to test inhibition and recovery entirely offline.

The [37-build peripheral audit](hardware/PERIPHERAL-AUDIT.md) shows where the replacement still needs simulator inputs. Try the independent CPU2 fan and alarm controls and see how the LCD reports a missing tach signal.

We are writing two cooperating C programs to test how an alternative controller could behave. The virtual PA stays locked out. The display below comes directly from the replacement pair at 14.050 MHz.

| Light display | Dark display |
|---|---|
| ![Replacement LCD showing 20 m standby and inhibit](docs/images/lcd-light.png) | ![The same screen inverted](docs/images/lcd-dark.png) |

**CPU1** manages the operating state, display, configuration, ATU memories and switching interlocks. **CPU2** handles radio communication, supply supervision and local transmitter inhibition. The [dual-radio experiment](c-lab/SAFETY-LINK.md) requires a fresh permission for the current PTT request and holds both radios inhibited after a conflict until both keys clear.

![Replacement firmware bench with complex antenna load and PA fault controls](docs/images/continuous.png)

*The virtual bench accepts resistance and reactance separately. At 14.050 MHz the replacement program has selected antenna 1 and memory slot 74. It is waiting for a CAT reference.*

<details>
<summary>Inspect the saved ATU settings</summary>

![Read-only ATU memory inspector showing frequency ranges, inductance, capacitance and side selection](docs/images/atu-inspector.png)

Select an antenna and read its stored ranges. A dash marks an empty memory. The slot numbers shown here start at the lowest frequency. [Storage layout](c-lab/STORAGE-37.md) · [Power-loss journal](c-lab/JOURNAL.md) · [Reversibility](c-lab/REVERSIBLE-37.md)

</details>

[Development guide](docs/DEVELOPMENT.md) · [Graphics driver](c-lab/TILE-PANEL-37.md) · [Interrupt handling](c-lab/INTERRUPTS.md) · [Telemetry](c-lab/LAB3.md)

### How the processors recover

The [autonomous pair](c-lab/AUTONOMOUS.md) runs its own foreground loops. The [interrupt study](c-lab/NATIVE.md) and [simultaneous workload tests](c-lab/COMBINED.md) cover interrupts during serial, ADC, display and EEPROM activity. [Cooperative shutdown](c-lab/COOPERATIVE-POWER.md) and [single-processor recovery](c-lab/RECOVERY.md) explain what each side can do if its peer disappears. The [latest reset tests](c-lab/STABILITY.md#reset-timing) caught a CPU2 restart that reused the same identifier during tuning.

## Repository map

| Directory | Contents |
|---|---|
| [simulator](simulator/) | PIC32 execution, virtual peripherals, front panel and reusable analysis modules |
| [c-lab](c-lab/) | Replacement CPU1 and CPU2 C sources, build tools, browser interface and trials |
| [hardware](hardware/) | Signal maps, reference circuit analysis and per-model simulation tests |
| [docs](docs/) | User guides, research by topic, screenshots and [release history](docs/REFERENCE.md#change-history) |
| [experiments](experiments/) | Batch experiments and report generators |
| [tests](tests/) | Offline checks and separate package-dependent trials |
| [evidence](evidence/) | Recorded CSVs, JSON traces, model profiles and display resources |
| [hidden-lcd](hidden-lcd/) | Captured service and diagnostic screens |
| [studies](studies/) | Additional research datasets |

See [experiment setup](experiments/README.md) for the Python path used by batch runs. Existing release ZIPs have their own older directory layouts. [License](LICENSE)
