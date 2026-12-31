# Startup Lab reference and release history

[Quick start](../README.md) · [Research guide](README.md) · [Batch setup](../experiments/README.md)

[Latest changes](#change-history)

Earlier release notes refer to their original ZIP layouts. In this checkout prepare the batch environment before running experiment or test commands.

[SPI scheduling and stale commands](../hardware/SPI-ARBITRATION.md) · [Hardware confidence](../hardware/SIGNAL-CONFIDENCE.md) · [37-build signal matrix](../hardware/signals.csv)

[PTT overlap and SO2R](../hardware/PTT-OVERLAP.md) · [Input selection and inhibit timing](../hardware/PTT-SELECTOR.md) · [Filter writes, RA7 and cooling](../hardware/BOARD-EVENTS.md)

[Power meter calibration, verification procedure and protection thresholds across 37 builds](../hardware/POWER-CALIBRATION.md)

[Does firmware wait for RF to cease? 37-build ADC, SPI and PTT traces](../hardware/RF-GATE.md)

[RF at the relay contacts, timer mode 2 and simulated transfer interlock](../hardware/CONTACT-EXPOSURE.md)

[37-build switching audit, antenna and PTT timing, and CPU1 relay interlock](../hardware/SWITCH-AUDIT.md)

[2K-FA bias timing in 2011 and 2016, PA feedback and virtual radio transactions](../hardware/BIAS-DIFF.md)

[Analog ALC, passive RF feedthrough, fine timing and TR0003 pulsed tuning](../hardware/ALC-FEEDTHROUGH.md)

[Bias recovery, ATU shunt wiring, RF returning during travel and pulsed tuning](../hardware/BIAS-RECOVERY.md)

[2K-FA RF contacts, switching exposure, SO2R and supervised routing](../hardware/RF-ROUTING.md)

[TX inhibit across 37 builds, CAT cables and the replacement SPI handshake](../hardware/TX-INHIBIT.md)

[Analog bias circuit, SPI scheduling and CAT transmit inhibit across 37 builds](../hardware/BIAS-READINESS.md)

[PTT before PA voltage stabilises across 37 original firmware pairs](../hardware/EARLY-PTT.md)

[PA supervision, STANDBY discharge and voltage telemetry across 37 builds](../hardware/RAIL-SUPERVISION.md)

[Power levels, P1, voltage feedback and the measured 1.3K RX preset](../hardware/POWER-PATH.md)

[Supply failures, CPU2 alarm polarity, ADC and fan timing](../hardware/SUPPLY-FAULTS.md)

[PORT reads, interrupt handlers, fault tests and PA supply models](../hardware/PORTS.md)

[Analog detector, PA gain, ALC and cooling](../hardware/ANALOG.md) · [Hardware coverage dashboard • download and open locally](../hardware/coverage.html)

[RF measurement, PEP, SWR, PA protection and cooling across 37 builds](../hardware/RF-CHAIN.md) · [Read-only motherboard inspector](../hardware/RF-CHAIN.md#motherboard-inspector)

[Remote shutdown arming, ADC timing and power control](../hardware/ARMING.md) · [Per-build wiring](../hardware/wiring.csv)

[USB DTR/RTS, wake sources and PA supply control across 37 builds](../hardware/SUPPLY.md)

[RF0, supply control, protection and thermal decisions](../hardware/INTERLOCKS.md) · [Original versus replacement I/O](../hardware/io-gaps.csv)

[Keyed filter timing, thermal control and AUX outputs](../hardware/ROUTING.md) | [Interactive timeline](../hardware/route-view.html)

[Virtual motherboards, OC2 and band switching](../hardware/BOARDS.md) · [37-build comparison](../hardware/board-builds.csv)

[How stock firmware renders the LCD](../hardware/RENDERING.md) · [Cell update maps](../hardware/render-map.svg) · [37-build redraw data](../hardware/render-phases.csv)

**[Compare all 200 CPU pins by model](../hardware/PINS.md)** · [Downloadable filter](../hardware/pins.html) · [Expander pins](../hardware/expander-pins.csv)

An offline simulator for the two PIC32 processors in SPE Expert amplifiers. Explore original application behaviour with your own supported package, or compile the experimental replacement pair without vendor firmware. The simulator has its own repository. [SPE-dash](https://github.com/danweecc/SPE-dash) remains the separate dashboard and remote-control client.

**[Hardware guide](../hardware/README.md)** · [LCD bus](../hardware/LCD.md) · [Buttons, LEDs and buzzer](../hardware/PANEL.md) · [Relay inventory](../hardware/RELAYS.md) · [Warnings, control lines, pots and expanders](../hardware/CONTROL.md)

![Replacement CPU1 standby screen decoded from the virtual controller](../hardware/standby.png)

## Start here

Use Python 3.12 in a virtual environment. Open a terminal at the repository root. The evidence checks below require no amplifier or vendor package.

```sh
python -m pip install -r requirements.txt
python verify.py
python module_lab.py
```

**Run the replacement pair.** Use a fresh disposable workspace on the first run. Build dependencies install into the local C lab directory.

```sh
cd c-lab
python -m pip install --target .tools -r requirements.txt
python unified.py demo.sqlite --new 7 --graphics
```

Open [the virtual panel](http://127.0.0.1:17333/) while the process is running. Profile 7 models the June 2026 1.3K-FA V3. Omit `--new 7` to reopen the workspace. Use `--dark` for inversion. Optional `--write` enables edits to the virtual workspace. The LAB2 connection is on loopback port 17332. See [replacement pair](REPLACEMENT-PAIR.md) and [dashboard testing](DASH-CHECK.md).

**Run the original pair.** From the repository root, launch `python panel.py` with Tk available and select a local package listed in [the 37-profile catalogue](../evidence/builds-lab.json). Keep it outside this checkout. The 1K Taurus is distinct from the original 1K-FA. Older batch studies importing the Menu Lab emulator may require a separate [Menu Lab](https://github.com/danweecc/SPE-dash/tree/main/tools/menu-lab) at `../menu-lab`. The basic simulator and replacement pair run independently.

**Scope and safety.** This is an offline research tool. It cannot establish physical protection margins, safe switching delays or recoverability. No vendor application packages, bootloaders, private EEPROM dumps or hardware programmer are included. The 2 KiB display font table is the same rendering resource distributed with SPE-dash. Keep physical amplifiers disconnected from experiments.

## Research library

The initial standalone snapshot comes from the SPE-dash Startup Lab development tree at b5a5ac6. Earlier version numbers and ZIP references below refer to historical releases hosted by SPE-dash. Individual studies retain their original build counts.

[Persistent ATU tuning, admission and changing loads](ATU-DYNAMIC.md)

[PIC32 scalar tuning, virtual calibration and admission by hardware series](PIC-SCALAR.md)

[ATU retry, scalar impedance and 37-build comparison](ATU-RESTART.md)

[ATU search, noise and long tuning cycles at 14.050 MHz](ATU-STUDY.md)

[Host calibration, worker scaling, active CAT and distributed tests](FLEET.md)

[37-build calibration and hardware history](HISTORY-37.md) · [Release-by-release tables](history-timeline.md) · [Field changes](../evidence/history-changes.csv)

**Included in 0.19.0** · [Six new profiles and April 2020 A versus E](APRIL-2020.md) · [37-build execution results](../evidence/core-37.csv). The published 0.18.0 ZIP supports the previous 31 labels.

[Run both replacement PIC32s without an SPE package](REPLACEMENT-PAIR.md) and try CAT, live measurements and standby switching across all 37 profiles.

[SET dependencies, LAB2 connection and full EEPROM recovery](SET-AND-RECOVERY.md) cover the 37 catalogue entries in v0.19.0.

**Included in 0.19.0** [Open the replacement CPU1 dashboard and LCD menus](SET-AND-RECOVERY.md#direct-dashboard-editor). CPU1 now resolves SET dependencies and checks the saved configuration on startup.

[Persistent virtual EEPROM and CAT/SET editor](PERSISTENT-SETTINGS.md). Use a private workspace across panel restarts, edit both CAT inputs and antenna grids with the replacement C guest, and preview the byte changes. These additions postdate the 0.18.0 ZIP.

[All 37 firmware labels](FIRMWARE-REGISTER.md) · [April PK3 comparison and simulator tests](PK3-31.md)

**New in 0.18.0** — The ZIP includes the April 2020 and April 2021 standard 1.5K-FA profiles, the 31-package hardware matrix and [C experiments](../c-lab/README.md) for both CAT inputs, isolated virtual settings and automatic tuning. The optional near-match exit is disabled by default.

Extract the ZIP, run `python -m pip install -r requirements.txt` and then `python panel.py`. Select your own matching package locally. The [C lab](../c-lab/README.md) also offers a firmware-free demonstration. No SPE applications or bootloaders are included.

[Replacement firmware experiments across 31 packages](EXPERIMENTS-31.md) · [Development experiments with the C tuner, distributed RF tests and receive-only CPU1](C-ATU.md) · [Dashboard speed comparison](DASHBOARD-TIMING.md)

[8-bit PMP bus, timing-aware LCD simulation and rendering comparisons across 37 profiles](LCD-PMP-37.md)

[Native LCD benchmarks on four CPUs, distributed testing, ATU replay and analog trips](LCD-FLEET.md)

[Native I/O and worker benchmarks, the 2011 ATU round limit and alarm controls](IO-AND-TUNING.md)

[Native PIC32 processor loop](CORE-LOOP.md) covers the faster serial C option, threaded execution, independent amplifier workers, synchronization measurements and full tuning replays.

**Firmware research** · [29-build CAT and EEPROM guide](CAT-29.md) · [Upgrade and rollback outcomes](MIGRATION-29.md) · [Recovery LCD](CAT-29.md#spe-recovery-primer) · [Package hashes and sources](../evidence/firmware-index-31.csv)

This release includes a read-only virtual EEPROM decoder and a persistent update simulator. A successful simulated restore cannot establish recovery on hardware. Use private copies offline. Rebuild the optional native helper with `python fast_blocks.py` when upgrading.

[EEPROM migration, OFF saves and recovery across 29 builds](MIGRATION-29.md) · [Per-pair results](../evidence/migration-summary.csv)

[31-build hardware compatibility and re-upgrade study](HARDWARE-CYCLES.md) · [Offline interactive matrix](../evidence/hardware-view.html)

> [!WARNING]
> [Undocumented functions and hidden menus](UNDOCUMENTED.md) can leave persistent service flags or change calibration immediately. Accepting the warning alone can mark the unit. Use recorded screens or disposable virtual copies only.

**[Start here](GUIDE.md)** · [Switching and protection](SWITCHING.md) · [28-build startup matrix](../evidence/startup-28.csv) · [Research index](GUIDE.md#research-index) · [Change history](#change-history)

**Source update** · [Antenna detector, calibration, ATU and CAT across 29 packages](DETECTOR-29.md) · [Downgrade and bootloader evidence](DOWNGRADE.md)

**Source update** · [May 2024 vs June 2026 Taurus](TAURUS-DIFF.md) adds the 29th package label, compares the 14.050 MHz search and shows how hardware identity affects tuning and LAN-UNIT indications. The existing 28-build reports retain their original scope.

Run both PIC32 applications on a virtual board, watch SPI2 and LCD activity and compare simulated feedback. No amplifier connection is required. Supply your own supported package for the panel. Run **python module_lab.py** for an independent MIPS32 exercise without a package.

> [!WARNING]
> Offline experiments only. Supplied as is without warranty. Real equipment involves hazardous voltages and RF. Service actions, calibration changes, forced alarms and interrupted updates can damage hardware or destroy settings. See the [owner guidance](GUIDE.md#what-owners-can-compare-on-their-own-amplifier) and [recovery limits](RECOVERY.md). The panel cannot flash a real amplifier.

![Live applications and bus trace](images/live.png)

**0.16.0** · [Compile and run the dual C applications](../c-lab/README.md) · [Testing SPE-dash over LAB, USB serial and power lines](DASH-CHECK.md) · [Timer-driven guest and switching regression](TIMER-SWITCHING.md) · [28-build PA and RX experiments, oscilloscope and original guest firmware](INSTRUMENTS.md) · [Results by package](../evidence/instruments-28.csv)

### New in 0.17.0

[RF feedback across 28 builds, named states and automated tuning](PAIRED-ATU.md) explains how to resume an offline experiment, test a NanoVNA-F sweep and compare EEPROM results. Open the [interactive ATU load map](../evidence/atu-load-map.html) locally to inspect 400 synthetic trials. The [2011 2K-FA test](PAIRED-ATU.md#why-the-2011-2k-fa-looked-idle) shows why key order matters.

[Active RF performance and simulator checkpoints](RF-PERFORMANCE.md) covers the 1.62Ã— live dashboard trial, snapshot and restore API, and 28-build test suite.

[Parallel CPU execution](PARALLEL.md) covers the optional two-thread scheduler, native builds on Windows, macOS and Linux, and accuracy and timing comparisons across 29 firmware builds. Sequential execution remains the default.

[Real-time execution and deterministic replay](REALTIME.md) covers the new C peripheral callbacks, panel 1Ã— mode, headless recording, virtual RF and ATU stress test and reference comparisons. Rebuild the optional helper before using this checkout. The v0.16.0 release uses the earlier tracker.

## Change history

### 0.29.5 - Send ASCII commands

- Virtual connections accepts printable ASCII or hex bytes. Select an optional CR, LF or CRLF ending and use Enter or Send. The input format and transmit display are independent.

### 0.29.4 - ASCII serial monitor

- Choose Hex, ASCII or Hex + ASCII in Virtual connections. The browser remembers the selection and shows control bytes as escapes. Sending and TCP traffic are unchanged.

### 0.29.3 - Simulator version in the web interface

- The header displays the Startup Lab version independently of the selected firmware and PA version.
- Release checks compare the version displayed in the packaged HTML with the GitHub tag.

### 0.29.2 - Cross-platform serial client qualification

- Added [Visual C build instructions](SERIAL-CLIENTS.md#visual-c-on-windows) for the C adapter and examples.
- Added [automated release checks](SERIAL-CLIENTS.md#automated-client-tests) for Python, GCC, Clang and MSVC. The matrix verifies the published ZIP, USB and PORT remote LCD replies, and the effect of CAT1 frequency broadcasts on stock firmware.
- No simulator, example or firmware changes since v0.29.1.

### 0.29.1 - COM-style Python and C clients

- Use a serial device name or a socket URL with [pySerial or the included C adapter](SERIAL-CLIENTS.md#use-tcp-like-a-com-port-in-python-and-c). The guide includes LCD and CAT examples, compiler commands and handling for short reads.
- Simulator and bundled firmware unchanged from v0.29.0. See the [rear panel screenshots](#0290---virtual-rear-panel-and-simultaneous-software-clients) below.

### 0.29.0 - Virtual rear panel and simultaneous software clients

- [Concurrent serial connections](SERIAL-CLIENTS.md) support USB on port 17332 and raw CAT1 and CAT2 on 17334 and 17335. The local web panel shows individual client states. Headless servers support alternate ports.

- Added optional PORT remote on 17336, tunable antenna on 17337, virtual hardware control on 17338 and read-only AUX on 17339. USB and PORT remote share CPU1 UART2. Choose one.
- Added a [virtual Icom exciter](../examples/virtual_radio.py), live connection and signal indicators, and client-owned drive release on disconnect or timeout. [Try the client examples](SERIAL-CLIENTS.md#test-your-own-client).
- [Traced both PORT paths and AUX across 45 stock builds](../hardware/rear-panel/README.md). Verified the three-client and rear I/O tests across 37 AUTO profiles. The bundled v0.28.0 AUTO pair and stock packages are unchanged.

[![Three applications connected over USB and both CAT ports](images/web-tcp.png)](SERIAL-CLIENTS.md)
[![Virtual rear panel with PORT remote and a 5 W radio client](rear-panel.png)](REAR-PANEL.md)

### 0.28.0 - RF pickup, shared sensor loss and AUTO transfer supervision

- Added [interactive pickup tests](WEB-LAB.md#rf-pickup) to the bundled pair across 37 profiles. The radio can continue after Release. Stop RF ends a held carrier.
- Added independent AN4, counter and shared pickup faults, an experimental positive quiet indication, RA14 and analog inhibit status, command timing and a CPU1 mismatch warning. [Results and limits](../hardware/transfer-guard/input/README.md) include an exciter that ignores inhibit and RF returning during relay travel.
- Updated [AUTO operation](../hardware/auto-normal/README.md) with input power recall, receive band selection and CAT reporting. [CPU2](../hardware/release-qualification/README.md) checks the local PTT, supply and SPI transaction before release. Added [early 1.5K-FA timing findings](../hardware/auto-normal/RF1-DELAY.md) and [CPU2 inhibit traces](../hardware/auto-normal/CPU2-INHIBIT.md).
- Kept v0.27.0 available in Firmware manager. Pickup mode requires matching v0.28.0 or compatible local guests. No stock images were changed.

### 0.27.0 - Browser setup, AUTO meters and reset supervision

- Added seven local [early 2K-FA revisions](../hardware/early-2k/README.md), including the different ATU activation order, calibration defaults, EEPROM layout and March 2013 band table. Existing profile numbers stay fixed.
- Repeated the [fidelity audit](../hardware/FIDELITY.md) with 45 stock labels and 37 AUTO profiles. Earlier studies retain their original cohorts.
- Updated the [AUTO development source](../hardware/auto-45/README.md) with conservative detector admission, a bounded 6 m search, explicit no-match handling and verified full virtual EEPROM rollback. The ZIP now includes the updated AUTO pair.
- Grouped stock packages by model and revision date, shortened the browser guide and flagged mixed AUTO versions. Added [screenshots and an operating checklist](WEB-LAB.md#first-session).
- Added model-dependent power and SWR scale labels to both the physical LCD simulation and the independent vector view.
- Added [sequenced transmit permission expiry](../hardware/release-expiry/README.md), [early latch initialization](../hardware/reset-inputs/README.md), EEPROM identity checks for read-only boot and opt-in coil and peripheral timing models.
- Traced [all 963 outstanding register combinations](../hardware/closure-45/README.md). 153 ran with both processors and 810 in isolated routines. Read the [AUTO feature audit](AUTO-STATUS.md) for remaining gaps.

### 0.26.0 - 40 m tuning and EFHW comparisons

- Bundled the revised AUTO search for both LCD variants. The 40 m trim improved 65 of 81 paired trials and tied 16. Median network changes rose from 8 to 10.
- Corrected the [stock endpoint measurement](../hardware/efhw-response/README.md) and checked the settled network against virtual EEPROM in 34 trials.
- Added the [38-build study](../hardware/efhw-dynamic/README.md), [offline explorer and 660-load comparison](../hardware/efhw-search/README.md), five simulated radio responses and an adaptive probe experiment. The default probe stays at 5 W. Protection thresholds are unchanged.

### 0.25.0 - Detector dynamics and CPU1 metering

- Added optional stock detector noise, ripple, envelope response and radio foldback. [34 EFHW searches](../hardware/efhw-response/README.md) compare the effects at 7.025 MHz.
- Added an eight-scan AUTO display meter and tested both panel variants across 37 profiles.
- Added a [USB and COM client guide](SERIAL-CLIENTS.md) with a tested LCD reader for raw TCP and LAB2.

- Added [model-specific ATU probe calibration](../hardware/efhw-cpu1/README.md) to the replacement CPU1 and reran the EFHW comparison with raw ADC input. The v0.25.0 bundle includes graphical and text builds. CPU2 is unchanged.

- [Compared stock and AUTO on revised detector inputs](../hardware/efhw-bridge/README.md) and retained stock graph history through short RF interruptions during capacitor-side changes.

- [Traced stock ATU detector readings through the LCD across 38 builds](../hardware/STOCK-SWR.md). Added simulated relay contact timing and selectable reverse-channel compensation to the stock web fixture.
- Added a [stock SWR history plot](WEB-LAB.md#compare-stock-swr-readings) under Instruments and allowed AUTO frequency qualification before TUNE after a generator change.

### 0.24.0 - AUTO tuning on 6 m and live SWR

- Extended the experimental search to 50-54 MHz. [Repeated the EFHW comparison and checked 99 detector and admission cases](../c-lab/EFHW-6M.md). The conservative SWR cutoff remains in place.
- [Separated ANT and ATU readings](WEB-LAB.md#watch-the-atu-search). AUTO now applies generator settings before probing. Vector AUTO keeps the last valid bridge reading visible between pulses. Stock LCD pixels still come from the guest.

- [Compared the EFHW antenna on 38 stock builds and 37 AUTO profiles](../c-lab/EFHW.md), including the released graphical pair and development pair.
- Combined manual impedance, EFHW, TR0003 and file uploads in one per-antenna selector. Sweep mode disables manual R and X. Loads can be set while a loaded board is off. Reserved space for generator status so the RF and PTT checkboxes stay in place.
- A tap on the web OFF button now leaves the board on. Hold it for one second, or use the Long press option for one-click operation.

### 0.23.0 - Recorded amplifier sounds and EFHW antenna sweep

- Updated Start-Web.cmd to find an installed Python environment or offer a per-user dependency installation when Unicorn or other required modules are missing.
- Added ten short [amplifier recordings](../web/sounds) to the [web bench](WEB-LAB.md). Power, transmit, routing and ATU relays have separate pickup and release sounds. Replaced two band samples that also contained buzzer tones. Firmware controls beep timing and pitch.
- Added a saved volume setting and optional fan sound driven by simulated RPM. Fan audio defaults to off. The original recorder file stays local.
- Added a [measured EFHW example](../web/sweeps/EFHW.s1p) for any antenna port. Its 5,001 complex S11 points cover 1 to 60 MHz at 11.8 kHz intervals. Fixed the profile path in the isolated stock tuner and [compared capacitor placement at four frequencies](../README.md#try-a-measured-antenna-and-recorded-panel-audio).
- Added [peripheral fidelity checks](../hardware/FIDELITY.md), [Taurus board comparisons](../hardware/TAURUS-BOARD.md) and [protection timing studies](../hardware/PROTECTION-TIMING.md). The bundled AUTO firmware remains v0.22.2.

- Labelled the browser readings as simulated estimates and [documented the limits of the hardware models](../hardware/README.md#how-to-interpret-the-results). Qualification results describe software tests in the simulator.

- [Compared SPE-dash menu handling](DASH-MENUS.md) across seven additional releases. The report separates read-only checks from CAT choice coverage and SET save effects.

- Split the [stock firmware revision log](HISTORY-37.md#calibration-by-family) into dated entries for all 38 packages, oldest first within each model.

- Added [1.5K-FA 13 February 2019 B](FIRMWARE-REGISTER.md#15k-fa) to the stock simulator. Local discovery supplements the 37 bundled packages with recognized files from the configured library. An explicit library path remains exclusive. AUTO retains 37 profiles.
- Extended the [1.5K-FA release comparison](PK3-31.md) and [calibration timeline](history-timeline.md#15k-fa). The [February and July trials](PK3-2019.md) show faster fault detection in July, COMBINER-dependent drive timing and a new preference for Icom transmit-frequency reports. All 73 mapped calibration fields matched.
- Organized the [project overview](../README.md#four-parts-of-startup-lab) around CPU simulation, model-specific hardware, alternative firmware development and technical research.

### 0.22.2 - Experimental CPU1 LCD numerals

* Redrew the large numerals in CPU1 at approximately 14 percent less height. [Compare the actual LCD pages](WEB-LAB.md#cpu1-lcd-numerals). Restored original Vector sizing. The included CPU2 radio image is byte-identical to v0.22.0.

### 0.22.1 - Vector LCD typography (intermediate tag)

* Reduced the largest frequency and power numerals and adjusted spacing in the [three Vector layouts](WEB-LAB.md#vector-layouts). The AUTO binaries are unchanged.

### 0.22.0 - Web bench and autonomous drive feedback

* [Browser walkthrough and PC timings](WEB-LAB.md) with fresh screenshots of the running amplifier, firmware manager and hardware monitor.
* [Stock calibration and protection](../hardware/CURRENT-FEEDBACK.md) across 37 profiles, including Taurus mismatch flags and [thermal revision history](HISTORY-37.md).
* Bundled AUTO v0.22.0 implements ALC reduction and deferred managed CAT power changes with a readback check after PTT. Tests cover both inputs and operator edits.
* Adjustable efficiency, junction and heatsink simulation, local stock resume and [passive CSV analysis](../hardware/CURRENT-FEEDBACK.md#compare-with-passive-logs). Physical efficiency and fan curves remain unverified.

#### Earlier changes included in this release · Experimental AUTO v0.21.3 and Smooth LCD

* The keyed alarm qualification checks both transfer commands during PTT and measures KIN and K_OUT separately after release. See [measured timings](../c-lab/INTEGRATION.md#with-ptt-held).
* Smooth LCD respects bezel borders at fractional scales. The grille obscures more of the blades.
* [Continuous carrier and thermal results](../hardware/CARRIER-THERMAL.md) cover 37 profiles, including observed AUTO protection differences.

* Local stock pairs can save and resume both processors, the virtual EEPROM and the signal bench from **State & EEPROM**. See [how to resume](WEB-LAB.md#resume-a-local-stock-board).
* The front grille displays two fan pairs and simulated RPM. AUTO now feeds modeled fan speed into cooling and tachometer feedback.
* Fresh stock boards use firmware-specific display defaults. Backlight adjusts both LCD views. Contrast changes only its indicator.

* The compact generator below the front panel keeps Transmit and Release beside frequency and drive. On small screens the view brings the controls and LCD together.
* Power and SWR bars use 14 evenly spaced whole segments with a consistent dot grid on the LCD and Vector instrument page. DISP toggles the alternate frequency and numeric views. Keyed drive and analog SWR warnings retain metering, beep and clear after release and detector decay. Independent interlocks still latch.
* The AUTO browser generator now sequences frequency, PTT and RF by default. Uncheck **Wait for AUTO TX ready** to inject early RF. Corrected Taurus current sensor offset and the input drive reading on the numeric page.
* ON is disabled while the board is live. Restart preserves antenna loads and sweeps while releasing PTT and RF.
* Vector shows its active status and is disabled on stock CPU1. A saved Vector preference resumes with Experimental AUTO.
* Smooth LCD now computes fractional coverage of square dots at the display resolution. Anti-aliasing preserves right angles and leaves the original bitmap untouched.

### 0.21.0 · Browser panels and bundled experimental firmware

[Download ZIP and checksum](https://github.com/danweecc/SPE-Startup-Lab/releases/tag/v0.21.0) · [Panel gallery](../README.md#amplifier-gallery) · [Browser guide](WEB-LAB.md)

* Added the browser bench with five hardware models, six panel styles, 37 stock package labels and a direct Experimental AUTO option. The ZIP includes both the [SPE library](../firmware/) and hash-checked CPU1 graphical, CPU1 text and CPU2 radio simulator images. The main selector loads the graphical pair. The manager supports independent staging, programming interruptions and [mixed SPI](MIXED-SPI.md).
* Firmware selection starts powered off. Auto-match can be disabled for cross-model tests. Remote input levels persist through power cycles. Transmit and Release preserve the selected drive and PTT lines. The clock reports speed relative to real time.
* Added Smooth LCD with optional anti-aliasing, pixel and AUTO vector views, inversion, enlarged displays, buzzer playback and relay clicks enabled by default.
* Corrected standby metering and added model-specific PA choices, exciter overshoot, ALC delay, detector decay and a volatile 16-event AUTO protection history. See [input sensing](../hardware/INPUT-SENSING.md), [drive trips](../hardware/INPUT-OVERDRIVE.md) and [output levels](../hardware/OUTPUT-LEVELS.md).
* Added [RF silence qualification](../hardware/NO-ACK.md), [filter requests](../hardware/FILTER-REQUEST.md), [switching periods](../hardware/SWITCH-PERIOD.md) and [ATU save destination tests](../hardware/STALE-SAVE.md). The [AUTO workload study](AUTO-ATU-STRESS.md) covers concurrent tuning, CAT, telemetry and injected faults. Sustained workloads can still run below real time.

### 0.20.2 · Endurance and RF timeout replay

The [endurance tests](../hardware/PANEL-AND-RF.md#endurance-across-37-profiles) exercised 100 simulated cycles per profile plus a fault and cold restart. The separate stress replay traced all 37 trips to a 100 ms request timeout before routing.

### 0.20.1 · Original power-table defects and display controls

[Download the firmware-free ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/download/v0.20.1/SPE-Startup-Lab-v0.20.1.zip)

* [Memory-boundary study](../hardware/POWER-TABLE-BOUNDS.md) adds controlled evidence for input 2 corruption after OPERATE.
* [Display and RF study](../hardware/PANEL-AND-RF.md) adds PWM controls, IC5 buffer tracing, an RF observer and randomized virtual recovery tests.
* The C lab requirements now install NumPy for the scalar estimator.

### 0.20.0 · Autonomous execution, timing and stock firmware issues

[Download the firmware-free ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/download/v0.20.0/SPE-Startup-Lab-v0.20.0.zip)

* [Stock Firmware Issues](../hardware/STOCK-FIRMWARE-ISSUES.md) documents power-table overlaps, PTT selection and the evidence for each model.
* [AUTO Full](../c-lab/INTEGRATION.md) combines the replacement pair, independent clocks, graphical LCD, persistent virtual settings and model-specific cooling.
* [CPU1 timing and rollback](../hardware/SAVE-TIMING.md) covers asynchronous EEPROM, telemetry, nested protection interrupts and complete offline snapshots across 37 profiles.

### 0.19.0 · First standalone release

[Download the firmware-free ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/download/v0.19.0/SPE-Startup-Lab-v0.19.0.zip) · [Getting started](../README.md#quick-start) · [Hardware index](../hardware/README.md)

- **Simulator and tools.** Expanded the [catalogue](../evidence/firmware-index-37.csv) to 37 entries backed by 34 package hashes. Added [persistent virtual EEPROM](PERSISTENT-SETTINGS.md), CAT and SET editing, illustrated guides and separate folders for the simulator, experiments, tests and evidence. Earlier ZIPs use a different layout.
- **Hardware mapping.** The [peripheral audit](../hardware/PERIPHERAL-AUDIT.md) compares the processor pairs. [Supply sequencing](../hardware/SUPPLY-PINS.md), [RF1 during reset](../hardware/RF1-RESET.md), [relay feedback](../hardware/CONTACT-FEEDBACK.md) and [LCD transfers](../hardware/LCD.md) distinguish measured firmware commands from inferred wiring. The [P0 model](../hardware/P0.md) matched 110 normal 40 m drive codes with fallback calibration. [Service overrides](../hardware/P0-OVERRIDES.md) can change that calculation.
- **Protection and power.** In all 37 original applications a 40 ms RA14 pulse ended before fault qualification. A sustained low raised RF1. See [RA14 and RA15 timing](../hardware/PROTECTION-TIMING.md). [Shutdown trials](../hardware/SHUTDOWN.md) showed that an independent wake source can keep CPU1 in its final loop. A silent USB port alone cannot confirm a reset.
- **Replacement firmware.** Added [autonomous execution](../c-lab/AUTONOMOUS.md), [native interrupt context handling](../c-lab/NATIVE.md), [combined workload tests](../c-lab/COMBINED.md), [coordinated warm restart](../c-lab/COOPERATIVE-POWER.md) and [watchdog studies](../hardware/WATCHDOG-RECOVERY.md). CPU2 now announces a fresh pairing even when its ID repeats. A lost announcement remains a limitation.
- **Tuner.** Added a [graphical comparison panel and TR0003 study](../c-lab/TR0003.md), [original admission thresholds](../c-lab/ADMISSION.md) and [counter qualification](../c-lab/STABILITY.md). The final −50 ppm matrix recorded 370 saves and 74 SWR protection stops in 444 trials. The 3.552 MHz scalar search remains offline only.
- **Recovery.** Tested [single-processor resets](../c-lab/RECOVERY.md), torn virtual EEPROM pages, simultaneous resets and [CAT readback](../c-lab/STABILITY.md#cat-power). The optional host checkpoint preserves the original EEPROM layout. The full blackout test covers FLEX. Other radio protocols have narrower coverage.

The ZIP contains source, display assets and recorded evidence. Supply original SPE packages separately. The replacement programs are simulator experiments. Never flash them to an amplifier.

### Earlier releases on SPE-dash

- [0.18.0](https://github.com/danweecc/SPE-dash/releases/tag/startup-lab-v0.18.0) added 31 profiles, dual CAT and experimental C tuning.
- [0.17.0](https://github.com/danweecc/SPE-dash/releases/tag/startup-lab-v0.17.0) added native LCD processing, distributed testing and 29-build studies.

**0.16.0** connects the graphical dashboard through [LAB2](DASH-CHECK.md), including simulated timing and power lines. Adds [optional native acceleration](PERFORMANCE.md), the 28-build comparison, simulated [update and recovery tests](RECOVERY.md), switching and relay experiments, instruments and the [independent C development bench](../c-lab/README.md). Build spe-server from the matching SPE-dash source to use LAB. No firmware, compiled accelerator or amplifier programming utility is supplied.

**0.15.0** adds a [REMOTE ON readout and SPI2 outage study](SPI-LOSS.md). Compare CPU2 input, received value, report age and CPU1 memory. The trace flags dropped transfers. Includes [100 link trials](../evidence/spi-loss.csv), [startup fault tests](STARTUP-FAULTS.md) and [undocumented functions by model](UNDOCUMENTED.md#find-your-amplifier). This ZIP also includes the 0.14.1 alarm fix.

**0.14.1** fixes [technical alarm log access](ALARM-LOG.md) by following the firmwareâ€™s DISPLAY hold flag. Inputs now includes two virtual contact combinations for exploring the log. Tests cover all 25 builds, including the two with no technical view.

**0.14.0** adds optional radio feedback to RF & I/O, AN4 detector input, [isolated function tests](../module_lab.py), [RG14 and warning timing experiments](SWITCHING.md) and a [guided tour](GUIDE.md). Legacy drive remains the default. The full radio source is limited to profiles 1, 7 and 8. Historical screenshots below show earlier versions.

**0.13.0** adds the [RF clock and gate audit](RF-COUNTER.md), [25-build trace](../evidence/rf-clocks.csv) and [paired frequency trials](../evidence/rf-trials.csv). Enable TMR4 + IC1 for gate timing with signed trim. Effective /8 is inferred for functional testing. Pin 7 /4 retains the drawing for comparison. Direct injection now follows each firmware multiplier. Buzzer timing follows the observed peripheral divider.

**0.12.0** adds the [hidden key study](KEYS.md), [per-build comparison](../evidence/keys-builds.csv) and [searchable screen and EEPROM index](../evidence/keys-index.csv). The 25-package sweep covers all simultaneous front-panel contact subsets. Several combinations enable immediate calibration edits or erase records. Use only disposable virtual boards. The new tests are scripts, with no changes to physical interfaces.

**0.11.1** documents [what clears the service marker](CALIBRATION.md#what-clears-the-service-marker) and compares the [two ALARMS LOG operations](../evidence/cal-clearing.csv) using virtual front-panel keys. The hidden action writes calibration as well as history. The inspector remains read only.

**0.11.0** adds **Memory → Calibration inspector (read only)**. Compare the stored bytes, predicted loader result and live CPU1 RAM, inspect a separate virtual EEPROM copy, review the PA and timer gates or export a new JSON report. [Calibration and hidden settings](CALIBRATION.md) covers the service warning, saved marker, manual timer editor and fallback rules. [Builds](../evidence/cal-builds.csv) · [Field map](../evidence/cal-fields.csv) · [Service flags](../evidence/cal-gates.csv). Use only disposable emulator copies for service experiments.

**0.10.0** adds a [factory reset and service study](SERVICE.md), [per-build erase maps](../evidence/service-reset.csv), [editor keys and persistence](../evidence/service-access.csv) and [LCD captures](../evidence/service-steps.csv). The virtual keyboard supports simultaneous contacts in scripted trials. Under **RF & I/O → Heat / monitor**, enable the optional four-node thermal simulation or run the passive protection comparison independently. [Compare fault timing](../evidence/observer-edges.csv). The monitor only observes and reports. No supplied values are real amplifier setpoints. Firmware and physical interfaces are excluded from this download.

**0.9.0** adds a configurable PA supply and current sensor model for 25 paired firmware builds. Open **RF & I/O > PA rails**, review the example parameters and choose **Apply simulation**. The model follows the digital potentiometer or relay commands, models voltage rise, sag and discharge and drives CPU2 AN1/AN2. The legacy input controls remain the default. The 2015 and 2018 1.3K RD9 input now starts inactive. The 2011 2K simulator handles two I2C delay-slot stores during alarms.

[Offline comparison page](../evidence/PA-comparison.html) | [Protection and calibration report](PROTECTION.md) | [25-build matrix](../evidence/guard-builds.csv) | [Fault and recovery trials](../evidence/guard-outcomes.csv) | [Voltage study](RAILS.md)

Open the comparison page directly in a browser. It uses embedded observations and requires no firmware. To execute the amplifier applications supply your own supported packages. Voltage presets and current sensor scaling are research fixtures. No connection to physical equipment is required.

**0.8.0** — [25-build PA and calibration study](PA.md) · [Recovery prerequisites and virtual EEPROM editing](RECOVERY.md). New 256 KiB snapshots and automatic pre-install and pre-edit checkpoints. Earlier results below predate bank correction.

**New in 0.7.0** — [Power, GPIO, independent frequency counting, filters, fans, bias, ALC and analog protection](MOTHERBOARD.md). Use RF & I/O to explore the optional circuits. Legacy controls remain the default.

Offline research panel and SPI2 analyzer for 37 catalogued SPE application pairs. This is separate from SPE-dash and Menu Lab. The package contains no vendor firmware or hardware flasher. The 2 KiB spe-font.bin display table and raster layout come from the SPE-dash Menu Lab renderer. They supply the 6Ã—8 characters on the 240Ã—64 LCD.

**New in 0.6.0** — [RF source, six antenna sockets, USB, DTR, RTS, REMOTE ON and GPIO controls](BENCH.md). Open RF & I/O on the toolbar.

**Start with [Virtual updates and wrong-version tests](FLASH.md).** Use Flash → Install virtual package to replace both simulated applications while retaining the virtual EEPROM. The simulator assumes delivery and skips the missing loader. A successful startup cannot establish hardware compatibility or recovery.

![Running the simulated SET menu](images/front.png)

[NanoVNA-F, antenna loads and heat](MODELS.md) · [Interprocessor protocol and evidence](SPI2.md) · [Standby LCD](images/standby.png) · [SET LCD](images/setup.png)

## Run on Windows

Use Python 3.12 with Tcl/Tk. Extract the ZIP into a writable folder, open a terminal in that folder and install the dependencies once.

```powershell
python -m pip install -r requirements.txt
python panel.py
```

Select your own 08_06_26_A_V3.pk2. Alternatively double-click Start.cmd or drop the file on it. An explicit path works too.

```powershell
python panel.py "D:/downloads/08_06_26_A_V3.pk2"
```

The source panel recognizes [37 package labels](../evidence/builds-lab.json) by SHA-256. See [the three additional profiles](EARLY2K.md#startup-lab-integration) for model identity and coverage. The [earlier placement study](../evidence/placement.csv) covers 25. The walkthrough below uses the June V3 PK2. Other builds have experimental peripheral and keypad support. The file is read into memory. No changes are made to the input file. Wait for Standby, typically near 1,750 model ticks. Fast means unrestricted execution. See [Profiling and native acceleration](PERFORMANCE.md) for the optional compiled helper, measured speed and comparison with the Python model. Leave Fast selected for normal use.

## Try it

1. Press SET. The firmware scans the emulated switch matrix. The highlighted CONFIG line and MENU lamp should appear. Try the arrows, then DISPLAY. Allow time for each press and repaint. Most keys use 125 ticks. DISPLAY follows the scanner flag and can take 650 or 1150 ticks. OFF uses a 1,150-tick press because the firmware requires 1,000 stable scans. It can save virtual settings. Restart gives fresh processors with the current virtual EEPROM. Closing discards unsaved EEPROM state.
2. Select Inputs and send 14250 kHz on Input 1 with the startup ICOM profile. Watch for 140037AA on SPI2 and 20 m on the LCD. Switch to Input 2 in the stimulus selector to address the other CAT receiver. Use the INPUT key to change the amplifier's selected input.
3. With PTT released, select Input 1 or Input 2 from the PTT control and then release it. Look for 40000001, 40000002 and 40000000. This changes simulated inputs exclusively. Load and thermal feedback are optional.
4. In Inputs, select Main ADC channel 5 and enter 100, then 180. Allow about 550 ticks per change. In the startup fixture 32 and 58 °C appear. Enable IC1–4 to synthesize periodic capture interrupts. Peer ADC channels 1 and 2 feed the type 02 word. Toggle peer RG15 to observe type 07 bit 4.
5. Use Pause and Step to advance both CPUs by one scheduling quantum, half a nominal tick. This is a peripheral-level step, not one MIPS instruction. The three slower settings throttle host execution approximately. The clock records 36,000 modeled Count increments per nominal tick.
6. Export LCD saves the last rendered view as PNG. The Memory tab reads RAM and the virtual 256 KiB EEPROM at hex offsets. Pause to write bytes in hex. Save copy writes a raw EEPROM image. Load EEPROM restarts both CPUs with that image. Restart clears trace history and disconnects the optional bridge. Export first.

## Observe SPI2

Changes shows the last six changes by direction and type. Nonzero shows repeated active transfers. All includes idle words. M is the main LCD processor. P is the peer clock source. The monitor shows hexadecimal types. Export CSV retains up to 120,000 recent transfers including idle words and writes a companion .events.csv with stimulus times. A full capture contains both words per clock, relative store PCs, writes per slice and modeled receiver delivery. Cut link drops both deliveries while continuing to observe attempted transfers. Unread counts overwritten receive slots. The LED legend uses the five active-low bits from the LCD address latch. MENU and OPERATE were checked during the scenario runs. TX and ALARM are provisional functional labels.

## Virtual serial

The Virtual serial tab accepts 1–32 hex bytes at a time. The default request on Main UART2 retrieves the remote LCD. The output shows the most recent 371 bytes. Peer UART2 and UART1 represent CAT1 and CAT2 respectively. The peer UARTs only process input when enabled by the firmware.

**Enable USB + CAT TCP** starts three [loopback UARTs](SERIAL-CLIENTS.md), one client each, on 127.0.0.1. It is off by default. It relays raw bytes to the main application UART2, without line endings, COM device access, FTDI control or USB enumeration. It has no authentication, so leave it off on shared systems. Use a local TCP client and generous timeouts. The example below runs in a second terminal after the panel reaches Standby.

```python
import socket
with socket.create_connection(("127.0.0.1", 17332), timeout=30) as s:
    s.sendall(bytes.fromhex("55 55 55 55 55 01 80 80"))
    packet = s.makefile("rb").read(371)
    assert len(packet) == 371 and packet[:3] == b"\xaa"*3
    print(packet.hex())
```

The bridge is a byte-stream test interface. This source version of SPE-dash can connect directly using **LAB**. See [Testing SPE-dash](DASH-CHECK.md) for setup, line controls, the raw UART check and limitations of older releases. No device drivers were installed or real ports opened. The GPIO matrix and raw UART are independent, so a button can be pressed during a simulated host session.

## Reproduce the evidence

The bundled results can be checked without firmware with `python verify.py`. The following commands rerun the experiments and overwrite the local evidence files. Disable the panel bridge before the GUI test.

```powershell
$fw = "D:/downloads/08_06_26_A_V3.pk2"
python experiments/study.py $fw
python experiments/capture.py $fw
python experiments/thermal.py $fw
python experiments/frequency.py $fw
python verify.py
python experiments/keys_test.py $fw
python tests/test_panel.py $fw
```

The first four scripts produce eight paired SPI captures with input logs and JSON summaries. The GUI test uses an actual local loopback connection and checks SET echo, LCD bytes, LED mask, checksum and memory editing. The separate panel trial checks all 40 reverse-video bytes against LCD attribute memory in addition to the 320 text cells. Study scripts use multiple Python processes. The original continuous.py runner is retained for headless startup experiments. Run panel.py for the added instrumentation.

## Limits

Both applications execute from +1000 after the missing cold-boot stage. The simulator substitutes CP0 operations in RAM-backed execution copies, restores interrupted CPU contexts, and models selected vectors without nesting. The execution engine moves interrupt-controller stores ahead of JAL on both chips and a main LATG store ahead of JR at +7130 to work around a Unicorn memory-hook delay-slot exception. Foreground logic, keypad scanning, event handling and SPI payload construction run from the supplied applications.

Timing budgets are approximate. The SPI model holds one pending peer clock and one main transmit latch per slice. UART baud timing, physical EEPROM capacity, full IÂ²C expander behavior, calibration, watchdog expiry and RF protection have not been validated. With Load & heat disabled, ADC defaults are zero and EEPROM starts at FF. Invalid synthetic memory can halt the guest. Flash and reset requests stop execution. No bootloader recovery guarantee follows from a successful startup. Use only as an offline simulator.

[Detector profiles and timed ATU fine tuning](DETECTOR.md) covers the optional RF bench detector, ADC traces and separate host C experiment.

[Three-reading impedance estimation and MIPS tuner comparison](SCALAR.md) covers the optional lossy network, both virtual processors, measurement limits and test data.

See [experimental AUTO carrier limits, POWER trips and cooling controls](../hardware/AUTO-THERMAL.md).
