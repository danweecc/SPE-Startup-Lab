# SPE Startup Lab

[**Download v0.29.5 for Windows, macOS and Linux**](https://github.com/danweecc/SPE-Startup-Lab/releases/download/v0.29.5/SPE-Startup-Lab-v0.29.5.zip) · [Web manual](docs/WEB-LAB.md) · [Changelog](docs/REFERENCE.md#change-history) · [Hardware guide](hardware/README.md) · [Develop AUTO](docs/AUTO-STATUS.md)

Run both PIC32 processors of a virtual SPE Expert amplifier on your computer. Try the original firmware or the experimental AUTO pair, change the antenna load, and watch the LCD, relays, fans and radio respond. You can also connect [SPE-dash](docs/DASH-CHECK.md) or [your own serial client](docs/SERIAL-CLIENTS.md).

**Project status · Maintenance mode** — v0.29.5 is the current release. Major simulator and replacement firmware development is on hold. Small UI improvements, reproducible bug fixes and compatibility updates remain in scope. [See the simulator status and limits](#simulator-status).

## Quick start

1. **Extract the ZIP** and install 64-bit Python 3.12. No amplifier, serial driver or PIC32 compiler is needed.
2. **Windows** — double-click **Start-Web.cmd**. If prompted, press **Y** to install dependencies in a per-user environment. **macOS and Linux** — use the [terminal instructions](#run-the-web-server).
3. **Choose Firmware** in the browser. Try **Experimental AUTO** or a stock package under your model. The board loads powered off. Press **ON** and wait for standby.
4. **Try a transmission** with AUTO. Keep the default 50 Ω load and 5 W drive, select 14.200 MHz, press **OP** and wait for the supply to settle. Click **Transmit**, read the meters, then click **Release**. Hold **OFF** for one second to shut down.

[![Startup Lab v0.27.0 with AUTO on a virtual 1.3K-FA at 14.200 MHz and the signal generator directly below](docs/images/web-027.png)](docs/WEB-LAB.md#first-session)

**Keep the terminal open.** Close the server with Ctrl+C. Save a stock board under **State & EEPROM** before switching images or closing the tab. The simulation clock can run slower than real time. [Check your PC's speed](#pc-requirements-and-speed).

> **Offline firmware testing only.** Keep physical equipment disconnected. The analog models are theoretical and have not been validated on physical amplifiers. Treat power, SWR, temperature, relay timing and protection levels as estimates. Never flash AUTO to an amplifier. [Limitations](hardware/README.md#how-to-interpret-the-results)

## Try the simulator

| I want to… | Start here |
|---|---|
| Test another amplifier | [Amplifier gallery](#amplifier-gallery). Auto-match follows stock firmware. Clear it to select the hardware separately. |
| Compare the new meters | Switch between Smooth LCD and Vector AUTO, or press DISP for the other panel layout. [Screenshots](docs/WEB-LAB.md#first-session) |
| Tune a measured antenna | [Try the EFHW or TR0003 sweep](#try-a-measured-antenna-and-recorded-panel-audio) or open an S1P file. |
| Test a slow or stuck exciter | [RF pickup in bundled AUTO](docs/WEB-LAB.md#rf-pickup) lets you disable both input sensors and test a [proposed independent RF interlock](hardware/transfer-guard/README.md#independent-detector-experiment). |
| Test updates or reset one CPU | [Firmware manager](docs/WEB-LAB.md#independent-cpu-images) · [Virtual recovery](docs/APPLICATION-RECOVERY.md) |
| Investigate a firmware difference | [Model and revision register](docs/FIRMWARE-REGISTER.md) · [Stock issues](hardware/STOCK-FIRMWARE-ISSUES.md) · [Research library](docs/README.md) |
| Build firmware | [Processor diagrams](#how-the-two-processors-work-together) · [AUTO feature audit](docs/AUTO-STATUS.md) |

## What changed in v0.29.5

[Send ASCII commands](docs/WEB-LAB.md) in **Connections**. Select **ANT**, choose **Send as → ASCII**, type **FA;** and press Enter to query a supported antenna port. Choose None, CR, LF or CRLF for the line ending.

## Serial monitor in v0.29.4

Use **Connections → TX display** to view each UART in Hex, ASCII or both. Read text commands directly and keep binary bytes visible. The browser remembers your selection.

## Web header in v0.29.3

The web header shows the simulator version beside **SPE Startup Lab**, even before loading a firmware image. Include this number and the selected firmware when reporting a problem.

## Visual C and client testing in v0.29.2

[Build the C client with Visual Studio](docs/SERIAL-CLIENTS.md#visual-c-on-windows) or [run the client tests locally](docs/SERIAL-CLIENTS.md#automated-client-tests). Each release now runs the Python and C examples against the downloaded ZIP on Windows, macOS and Linux. [View the four GitHub Actions results](https://github.com/danweecc/SPE-Startup-Lab/actions/workflows/serial-clients.yml).

## Python and C clients in v0.29.1

[Use TCP like a COM port in Python or C](docs/SERIAL-CLIENTS.md#use-tcp-like-a-com-port-in-python-and-c). Provide a device name or a socket URL such as **socket://127.0.0.1:17332**. The supplied clients read and verify an LCD frame. The guide also shows how to send CAT frequency data.

## Virtual rear panel in v0.29.0

**Test your software against a virtual amplifier.** Power on a stock or matched AUTO pair and open **Connections → Enable TCP**. A dashboard can read the LCD over USB while two independent radio clients exchange CAT bytes. Each socket uses 127.0.0.1 on the same computer.

[![USB and two radio clients connected to the same virtual amplifier](docs/images/web-tcp.png)](docs/SERIAL-CLIENTS.md)

For PTT, RF drive, remote lines, antenna polling and AUX feedback, select **Rear I/O** before enabling TCP. Select **PORT remote instead of USB** to test a raw remote client on the shared CPU1 UART. This screenshot shows the example radio transmitting 5 W on input 1.

[![PORT remote and virtual radio with PTT1, TX permit and 5 W of RF drive](docs/rear-panel.png)](docs/REAR-PANEL.md)

[Write a client and check your first reply](docs/SERIAL-CLIENTS.md#test-your-own-client) · [Run the virtual radio](docs/REAR-PANEL.md) · [Compare all 45 stock builds](hardware/rear-panel/README.md)

The simulator is v0.29.5. The bundled experimental firmware remains v0.28.0.

## RF pickup in v0.28.0

Choose **AUTO · RF pickup** to test a slow or unresponsive radio. Adjust delay, decay and residual power. Fail AN4 and the counter separately or remove their common sample. Watch how long CPU1 holds the transfer relays after PTT drops. [Try the guided experiment](docs/WEB-LAB.md#rf-pickup).

[![5 W still present after release with both primary sensors reading zero](docs/images/web-interlock.png)](docs/WEB-LAB.md#try-losing-both-sensors)

The [bundled AUTO pair](c-lab/bundled/v0_28_0/manifest.json) adds [power recall, band preselection and the CAT report](hardware/auto-normal/README.md), [CPU2 release qualification](hardware/release-qualification/README.md) and a warning for output without input sensing. The additional RF detector in pickup mode is a proposed design. [Comparator, ALC and reset experiments](hardware/transfer-guard/input/README.md) explain why a clear alarm cannot prove silence. These models are for offline testing only.

## Previous release · v0.27.0

- Firmware choices are grouped by amplifier, newest dates first. **How to use** walks through a first transmission. **Open file…** accepts additional recognised packages.
- The [bundled AUTO pair](c-lab/bundled/v0_27_0/manifest.json) adds numbered meter scales, a bounded 6 m search and [faster transmitter inhibition](hardware/release-expiry/README.md). Both CPUs should use the same version. Previous versions remain in Firmware manager.
- [Reset and input traces](hardware/reset-inputs/README.md) cover all 45 stock labels. The ZIP contains [37 stock packages](firmware/README.md) under SPE's usage notice. The [2019 1.5K-FA](docs/PK3-2019.md) and [seven early 2K-FA packages](hardware/early-2k/README.md) are supported separately. AUTO uses 37 profiles.

## Run the web server

In a terminal in the extracted folder, run the following on macOS or Linux. Use a Python 3.12 installation.

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python web_lab.py
~~~

On Windows, **Start-Web.cmd** checks the active environment, project .venv, per-user environment and system Python. It can install dependencies under `%LOCALAPPDATA%\SPE-Startup-Lab\venv`. Each computer needs its own environment. [Manual setup and troubleshooting](docs/WEB-LAB.md#start-locally)

The server opens a private local browser tab. If it does not open, copy the complete private link from the terminal. Keep that link private. Read [remote access](docs/WEB-LAB.md#private-remote-access) before connecting from another computer.

| [Firmware manager](docs/WEB-LAB.md#independent-cpu-images) | [Hardware monitor](docs/WEB-LAB.md#cooling-and-fan-speeds) |
|---|---|
| [![Choose CPU1, CPU2 and a virtual board](docs/images/bench-manager.png)](docs/images/bench-manager.png) | [![PA current, ADC, fans, thermal model and fault injection](docs/images/bench-monitor.png)](docs/images/bench-monitor.png) |
| Stage the two processors independently, test interrupted programming or keep a compatible EEPROM. Mixed pairs run in receive-only monitor mode. | Watch PA voltage and current, fan speeds, relay commands and fault bits. Compare airflow and cooling models or inject a virtual fault. |

Use **State & EEPROM** to resume a local stock board. **Instruments** and **Compare** help trace changes between runs. The [illustrated manual](docs/WEB-LAB.md) covers the signal generator, antenna loads, USB, CAT, protection and automation.

## Four parts of Startup Lab

| Part | What it does | Where to start |
|---|---|---|
| **1. CPU simulator** | Runs the CPU1 and CPU2 programs together. Follow instructions, interrupts and timing as the processors exchange SPI messages. | [How the processors work together](#how-the-two-processors-work-together) and [simulator source](simulator/) |
| **2. Amplifier hardware models** | Connects the simulated processors to each model's front panel, EEPROM, power supply, RF detectors, filters, ATU and cooling system. Change the load or drive and watch how the firmware responds. | [Virtual motherboards](hardware/BOARDS.md) and [amplifier gallery](#amplifier-gallery) |
| **3. Alternative firmware development** | Includes experimental CPU1 and CPU2 firmware written in C. Run AUTO on the virtual boards and compare its behavior with the original SPE applications. | [Replacement firmware](#experimental-replacement-firmware) and [C sources](c-lab/) |
| **4. Firmware and hardware research** | Documents how SPE wired the boards and how its firmware changed across models and releases. The studies distinguish schematic evidence, emulator observations and open questions. | [Revision notes by model and date](docs/HISTORY-37.md#calibration-by-family), [firmware register](docs/FIRMWARE-REGISTER.md), [hardware guide](hardware/README.md) and [research library](docs/README.md) |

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

## Simulator status

Startup Lab supports offline firmware testing and software integration. The stock test set covers **45 firmware labels across 42 distinct packages**. The [release ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/tag/v0.29.5) includes 37 labels. The [2019 1.5K-FA](docs/PK3-2019.md) and [seven early 2K-FA releases](hardware/early-2k/README.md) require separate files.

| Area | Status | What you can test and where the limits are |
|---|---|---|
| Dual PIC32 execution | Tested | Boot both applications and trace clocks, interrupts, timers and SPI traffic. Timing depends on the model and host. |
| Front panel and web interface | Tested | Operate the LCD, keys, LEDs and buzzer. View fans and hear relay changes. |
| USB, PORT, CAT1 and CAT2 | Tested | [Connect Python, C or SPE-dash clients](docs/SERIAL-CLIENTS.md) over loopback. Raw TCP omits baud mismatch errors. |
| EEPROM and settings | Tested | Save and restore virtual state, compare EEPROM contents and test interrupted writes. |
| Frequency counter and ATU | Modelled | Test band selection and tuning with [antenna sweeps](docs/WEB-LAB.md). Detector response and radio foldback are estimates. |
| GPIO, expanders and relays | Partly verified | Trace firmware commands and switching order. Some pin assignments and physical contact timings remain uncertain. |
| RF, PA supply, protection and cooling | Approximate | Exercise faults, power changes and thermal derating. Treat thresholds, readings and delays as indicative. |
| Bootloader and recovery | Simulation only | [Test interrupted updates and rollback](docs/APPLICATION-RECOVERY.md). Recovery on a physical amplifier remains unverified. |
| [Replacement AUTO firmware](docs/AUTO-STATUS.md) | Experimental | Runs on 37 simulated profiles. Some functions still depend on the host. **Do not flash AUTO to an amplifier.** |

The hardware models draw on firmware traces, available schematics and limited observations. They have not been fully validated against physical amplifiers. Do not use simulated readings to calibrate equipment or set safe operating limits.

## How much of the hardware is simulated?

### Simulator completeness chart

Across **45 stock firmware labels**, each processor pair booted, answered the LCD request, changed band over CAT, entered and exited SET, and reached keyed operation. During a sustained simulated drive fault, RF1 was high on 29 of 45 at 500 ms and all 45 at 1,800 ms. The separate [AUTO comparison](hardware/auto-45/README.md) matched on **37 of 37** replacement profiles.

The bars include the original audit and the [follow-up tests](hardware/closure-45/README.md) with both processors running. The last column counts combinations exercised only in isolated routines. Each combination counts once per firmware label, processor, register offset, access width and direction.

| Hardware function | Paired coverage | Paired / identified | Isolated only |
|---|---|---:|---:|
| GPIO | `████████████` 100.0% | 926 / 926 | 0 |
| ADC | `████████████` 100.0% | 627 / 627 | 0 |
| LCD parallel interface (PMP) | `████████████` 100.0% | 180 / 180 | 0 |
| SPI | `████████████` 100.0% | 92 / 92 | 0 |
| Interrupt control | `████████████` 100.0% | 882 / 882 | 0 |
| Clock, cache, DMA and system key | `████████████` 100.0% | 630 / 630 | 0 |
| Timers, input capture and output compare | `████████████` 100.0% | 1,269 / 1,269 | 0 |
| I2C | `███████████░` 94.5% | 1,028 / 1,088 | 60 |
| Serial ports (UART) | `███████████░` 96.4% | 1,213 / 1,258 | 45 |
| Flash programming and software reset | `░░░░░░░░░░░░` 0.0% | 0 / 705 | 705 |
| **Overall** | `███████████░` **89.4%** | **6,847 / 7,657** | **810** |

The follow-up added 77 timer and input capture combinations and 76 UART combinations to the original 6,694. The [instruction log](hardware/closure-45/resolved.csv) records how the remaining 810 were exercised in isolation, including flash programming and software reset.

The [reset and relay study](hardware/reset-retention/README.md) traces the 2K-FA input and output relays through separate control paths. It covers 45 stock application pairs, 37 AUTO profiles, serial timing, journal corruption and virtual update recovery.

**Coverage measures what the tests exercised.** Even a 100% row can include simplified responses or simulated inputs. The paired workloads skipped flash programming and software reset. Separate [recovery tests](docs/APPLICATION-RECOVERY.md) exercise the simulator’s update model. Physical recovery and analog accuracy remain unverified.

[Full fidelity report](hardware/fidelity/README.md) · [Original coverage gaps](hardware/fidelity/unseen.csv) · [Audit method and limitations](hardware/FIDELITY.md)

The [38-profile drive protection study](hardware/DRIVE-RESPONSE.md) traces the first RF1 inhibit write 81 to 1,032 ms after sustained RA14 assertion and explains the separate 2K-FA analog bias path. The [repeated pulse study](hardware/DRIVE-BURSTS.md) shows how recovery timers affect short overloads and describes optional UART, EEPROM and watchdog timing. These observations describe the simulator only.

[Closed-loop RF protection](hardware/BIAS-LOOP.md) compares 38 stock and 37 AUTO profiles, including a mismatch during gain recovery. It also covers persistent virtual comparator counters and AUTO's return to Standby. [Full application recovery](docs/APPLICATION-RECOVERY.md) tests interrupted page programming and rollback from an external simulator backup. Physical recovery remains unverified.

## Desktop and development tools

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

The [catalogue](evidence/firmware-index-37.csv) has 37 profiles and 34 distinct package hashes. The original non-Taurus 1K-FA uses a different processor family. Individual studies identify the builds they actually tested. Run `python verify.py` and `python module_lab.py` for optional offline checks.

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

**Virtual rear panel** — Open **Connections**, select **Rear I/O** and enable TCP. Connect an external radio, read AUX band and relay signals, or select PORT remote in place of USB. [Try the Icom example](docs/REAR-PANEL.md) or review the [45-build PORT traces](hardware/rear-panel/README.md).

**Connecting SPE-dash** — Choose **LAB** on the same computer. The replacement server uses LAB2 on loopback port 17332. The browser control panel uses 17333. Run one target at a time. In v0.29.0, choose **Connections → Enable TCP** in the local web panel or **Virtual serial → Enable USB + CAT TCP** on desktop. [Connect three clients simultaneously](docs/SERIAL-CLIENTS.md) using USB on 17332, CAT1 on 17334 and CAT2 on 17335. The [connection guide](docs/DASH-CHECK.md) covers the matching bridge and dashboard versions. Keep physical COM, USB and AUTO selections disabled.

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

<a id="replacement-firmware-in-development"></a>

## Experimental replacement firmware

[Current feature audit and recovery limits](docs/AUTO-STATUS.md) · [Reset experiments](hardware/reset-inputs/README.md)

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
