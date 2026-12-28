# SPE Startup Lab

Run both PIC32 processors of an SPE Expert amplifier on your computer. Change the radio frequency, press a front-panel key or interrupt the link between the processors. Watch the LCD, relay commands and SPI traffic respond together.

**[Download v0.19.0 ZIP](https://github.com/danweecc/SPE-Startup-Lab/releases/download/v0.19.0/SPE-Startup-Lab-v0.19.0.zip)** · [Changelog](docs/REFERENCE.md#change-history) · [Quick start](#quick-start) · [Hardware discoveries](#what-we-have-learned-about-the-hardware) · [Replacement firmware](#replacement-firmware-in-development) · [Test SPE-dash](docs/DASH-CHECK.md) · [Research library](docs/README.md)

![Simulated 1.3K-FA showing the 40 m power meter, front-panel buttons and both directions of SPI2 traffic](docs/images/live.png)

*The desktop panel is paused during a simulated transmission. The lower pane shows CPU2 reporting PTT1 and CPU1 sending a release command. Pause and step through an exchange to compare the bus with the LCD.*

> **For offline experiments only.** Keep the amplifier disconnected. Vendor firmware, bootloaders and private EEPROM images are excluded. The simulator cannot certify RF protection, relay timing or recovery after a failed update. Never flash the experimental programs to a board.

**Development branch after v0.19.0.** [Compare startup on both PIC32s](c-lab/PERIPHERAL-INIT.md) across 37 builds. [Run AUTO Full](c-lab/INTEGRATION.md) for a combined replacement pair, persistent virtual settings, ATU, CAT and graphical LCD. The guide covers model-specific CPU2 cooling and the measured fault sequence. See [WATCH and AUTO qualification](c-lab/QUALIFICATION.md) for standalone AUTO startup, SET and CAT save recovery, the graphical LCD and the new timing tests. These changes require this source checkout.

## What changed in v0.19.0

This first standalone release includes 37 profiles, an interactive tuner and the replacement CPU1 and CPU2 C sources. The ZIP includes recorded experiments so you can check the results without owning an amplifier.

| Question | What the simulator showed |
|---|---|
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
~~~

The verification command checks **42,976 recorded SPI transfers** across eight scenarios. The second runs a small MIPS program and checks 160 frequency-window comparisons. Neither needs a firmware file.

Run `python c-lab/check_stability.py` to verify the recorded results from the latest study. This checks the tables without rerunning the processors.

### Run an original amplifier application

Run `python panel.py` with Tk available, or use **Start.cmd** on Windows. Select a matching local SPE package. Keep it outside this repository. You can also pass a path directly.

~~~sh
python panel.py "D:/downloads/08_06_26_A_V3.pk2"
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

### Run the experimental pair without an SPE package

The replacement programs are compiled locally. Install the root requirements above, then use a fresh workspace. The native helper build needs a C compiler. See [build setup](c-lab/UNIFIED.md).

~~~sh
python fast_blocks.py
cd c-lab
python -m pip install --target .tools -r requirements.txt
python unified.py demo.sqlite --new 7 --graphics
~~~

Open [the local control panel](http://127.0.0.1:17333/). Profile 7 models the June 2026 1.3K-FA. To reopen it, use `python unified.py demo.sqlite --graphics`. Add `--dark` for an inverted LCD. Persistent settings edits require `--write`. Use a disposable workspace.

**Try the graphical tuner.** Stop the browser bench first. From `c-lab`, run `python compare_panel.py`. In the [comparison panel](c-lab/TR0003.md), choose **AUTO ATU**, select a profile and click **Load / reset**. Assign a preset or a local antenna sweep to ANT1. The [autonomous tuner](c-lab/AUTO-ATU.md) samples the simulated detectors as the relays change. The original firmware comparison requires your own matching package.

**Connecting SPE-dash** — Choose **LAB** on the same computer. The replacement server uses LAB2 on loopback port 17332. The browser control panel uses 17333. Run one target at a time. The original panel’s **Enable TCP 17332** button supports the LAB2 handshake and raw UART clients. The [connection guide](docs/DASH-CHECK.md) covers the matching bridge and dashboard versions. Keep physical COM, USB and AUTO selections disabled.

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
| [hardware](hardware/) | Signal maps, reference circuit analysis and per-model hardware tests |
| [docs](docs/) | User guides, research by topic, screenshots and [release history](docs/REFERENCE.md#change-history) |
| [experiments](experiments/) | Batch experiments and report generators |
| [tests](tests/) | Offline checks and separate package-dependent trials |
| [evidence](evidence/) | Recorded CSVs, JSON traces, model profiles and display resources |
| [hidden-lcd](hidden-lcd/) | Captured service and diagnostic screens |
| [studies](studies/) | Additional research datasets |

See [experiment setup](experiments/README.md) for the Python path used by batch runs. Existing release ZIPs have their own older directory layouts. [License](LICENSE)
