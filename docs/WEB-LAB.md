# Browser front panel

In **Connections → TX display**, select **Hex**, **ASCII** or **Hex + ASCII** for the most recent 48 transmitted bytes on each UART. ASCII shows printable characters directly. Carriage return, line feed and tab appear as \r, \n and \t. Other non-printing bytes use \xNN, and a literal backslash appears twice. The browser remembers the view. Use **Send as** independently to choose how to enter commands.

For example, load 09_11_21_B_V3.pk2, press ON, wait for standby and select ANT. Choose **Send as → ASCII**, type **FA;** including the semicolon, leave **Line ending** at **None** and press Enter or **Send**. This sends the same bytes as **46 41 3B** in Hex mode. In Hex + ASCII the reply appears in both forms. The reported frequency depends on the active band and settings.

![Sending the same frequency query in Hex and ASCII and comparing both replies](images/serial-ascii.png)

ASCII sends printable characters exactly as entered, including spaces. A typed \r is a literal backslash and r. Use the line ending selector to append CR, LF or CRLF. The 128-byte limit includes the ending. Use Hex for binary traffic such as CI-V. The browser remembers the format, keeps separate drafts while switching modes and starts each new session with no line ending.

The number beside **SPE Startup Lab** identifies the simulator. The **Firmware** selector identifies the guest application, which can have a different version.

Use **Connections → Rear I/O → Enable TCP** for the [virtual rear panel and external radio example](REAR-PANEL.md).

**Additional stock firmware.** Extract the [early 2K-FA packages](../hardware/early-2k/README.md) locally. Choose **Firmware → Open file…** and select an individual PK1, then press **ON**. IDs 38 to 44 run both stock processors. Use an existing AUTO profile for replacement testing.

Run the same two virtual processors from a browser on Windows, macOS or Linux. A Python server runs the firmware. The browser draws the LCD, sends controls and plots simulated output. No USB adapter, physical amplifier or serial port is used.

> **The meters show estimates for firmware testing.** The hardware models have not been validated on physical amplifiers. A simulated warning shows how the code responds to the modeled inputs. Its displayed wattage, SWR or temperature cannot establish a real trip point. [Model limitations](../hardware/README.md#how-to-interpret-the-results)

![Browser showing the stock 1.3K-FA standby screen and RF bench](images/web-lab.png)

## First session

[Start the local server](#start-locally), then select **Experimental AUTO** and press **ON**. For the example below, keep **Smooth LCD**, set 14.200 MHz, press **OP** and let the virtual supply settle. Use **Transmit** with the default virtual 50 ohm load. Read output and SWR, then choose **Release**. Both the simulated PTT and RF stop while the checkboxes retain the next test configuration.

![AUTO with a virtual 5 W drive, power and SWR bars and the compact signal generator](images/web-027.png)

The Firmware list groups stock packages by amplifier and puts newer dates first. Use **Open file…** for another supported package. The Firmware manager is optional. Stage both AUTO processors from the same version for normal operation. A mixed pair can lose transmit permission because older CPU1 builds renew it less often.

![The same AUTO board with the independent vector meters](images/vector-027.png)

The labels below the power bar follow the board rating, or 100 W in bypass. The antenna SWR scale runs from 1.0 to 3.0. The numeric readout can exceed the bar range. **Smooth LCD** follows the guest display. **Vector AUTO** uses telemetry, so its reading can change before the LCD redraw finishes. Press **DISP** on the panel to change the guest layout.

### Vector layouts

With AUTO running, choose **Vector** under **LCD view**. The layout selector changes the browser rendering. The firmware still draws its own 240 by 64 LCD. A dash indicates that the corresponding reading is unavailable.

**Instrument** keeps the output and antenna SWR bars together. Use **DISP** to cycle the underlying display page.

![Instrument with power and SWR bars](images/bench-modern.png)

**Classic** lines up the five measurements below the frequency.

![Classic frequency and status row](images/bench-classic.png)

**Large digits** gives the most space to frequency and watts.

![Large digits at 7.140 MHz in standby](images/bench-large.png)

### CPU1 LCD numerals

Select **Smooth LCD** or **LCD 240 x 64** to see the guest framebuffer. In AUTO v0.22.2 the power, SWR and tuning digits are 13 by 18 pixels, previously 15 by 21. The alternate receive page uses 17 by 24 pixels for the frequency, previously 20 by 28. Small labels and bar positions are unchanged. The [font generator](../c-lab/panel_font.py) samples numeral outlines at build time. [CPU1](../c-lab/panel.c) draws one scan line per foreground pass.

| Main page during TX | DISP page after release |
|---|---|
| ![Firmware showing 498 W and SWR 1.00](images/auto-exact.png) | ![Firmware showing 14.200 MHz](images/auto-freq.png) |

## Connect external software

In v0.29.0, power on a stock or AUTO pair and choose **Connections → Enable TCP**. The local browser session opens three loopback ports on the same amplifier. Connect SPE-dash to USB on 17332 and radio applications to CAT1 on 17334 and CAT2 on 17335. Use **Disable TCP** to disconnect. The [connection guide](SERIAL-CLIENTS.md#browser-quick-start) covers raw CAT, virtual COM adapters, session limits and a two-radio example.

![Three simultaneous connections](images/web-tcp.png)

## Resume a local stock board

1. Release RF, both PTTs and panel keys. Pause for an exact stopping point.
2. Choose **State & EEPROM → Save state**. Each hardware profile and exact stock CPU1/CPU2 image pair has one local slot. Saving again replaces it.
3. After reopening Startup Lab, select the same firmware and hardware. Choose **Load state** before pressing ON. Loading replaces the current session and pauses on the saved LCD. Press **Resume**.

This preserves both processors, RAM, peripherals, LCD, virtual EEPROM, comparison baseline, cable inputs, antenna sweeps and generator settings. Browser preferences and plot history remain separate. Saves are manual. The server stores checksummed files under `~/.spe-startup-lab/states` by default. Set `SPE_STATE_DIR` to change that folder. Use the same simulator version and processor backend. Keep these files private. A local slot is shared between tabs using that server account.

For AUTO, mixed pairs, isolated workers and proxy sessions, use **Export current** to keep the virtual EEPROM. **Import snapshot** sets a comparison baseline. **Restore & reboot** applies it to a compatible board. Export before changing firmware if you want a separate copy.

## Cooling and fan speeds

![Hardware tab showing supply, fault bits, ADC codes and model controls](images/bench-monitor.png)

Release PTT and RF. Under **Hardware**, choose **Output and voltage**, **Junction + heatsink** and **Apply model**. Leave **AUTO test source** unchecked to study feedback from the firmware alone. Enable the simulated ALC cable to let the exciter respond. Compare drive with delivered input, P0, current and the fault history. An open ALC cable can still result in a trip. [Read the test conditions and per-model results](../hardware/CURRENT-FEEDBACK.md). The virtual temperatures depend on the selected model and airflow.

[Compare continuous carriers and thermal trips](../hardware/CARRIER-THERMAL.md) or open the [interactive traces](../hardware/carrier-view.html) locally.

![Stock 1.3K-FA showing pair A at 893 RPM and pair B stopped](images/stock-fans.png)

The grille illustrates two simulated fan pairs. A represents tachometers 1 and 2, B represents 3 and 4. Different speeds within a pair appear separately. **Hardware** shows all four readings. Rotation runs at 1/60 of simulated speed for visibility. Pause stops motion. Reduced-motion mode retains speed labels. Physical positions, airflow and RPM are illustrative. A board without fan telemetry has no speed labels.

Stock firmware uses the existing fan model with a 4,000 RPM reference per rotor. AUTO uses CPU2 PWM, a 3,000 RPM reference and an 80 ms motor time constant. Each rotor supplies two tachometer pulses per revolution. AUTO sends the modeled temperature to CPU1 AN5 and CPU2 AN0. Both models use a single thermal mass of 500 J/K. Thermal conductance rises from 2 to 12 W/K as average normalized rotor speed rises from zero to full speed. These estimates are for simulator comparisons only.

## Stock display controls

Open **SET → DISPLAY**. L− and L+ adjust backlight on the panel and enlarged LCD. The simulated brightness ranges from 35% to 100% to keep text readable. C− and C+ move the contrast indicator without altering the rendered contrast.

Fresh synthetic boards start at backlight 16 and the firmware-specific contrast default of 108 or 113. Previously both bytes could start at 255, making the first decreases invisible. Existing EEPROM images are preserved. On an older board, **INPUT** on this screen restores both display defaults.

[Full backlight](images/stock-backlight-full.png) · [Backlight at 5](images/stock-backlight-dim.png)

## Experimental firmware

Choose **Experimental AUTO · v0.28.0** in **Firmware**, then press **ON**. This loads the bundled graphical CPU1 and radio CPU2 together. No compiler or local build is required. AUTO uses the June 2026 profile for the selected model. Uncheck **Auto-match** to pick another model. Selecting a different firmware or applying a new model replaces the virtual EEPROM. Use Firmware manager for a specific historical profile, the text guest or independent CPU selection.

![AUTO with Vector view in operate](images/experimental.png)

### Signal generator

Frequency, drive, radio input, antenna, impedance and **Transmit / Release** sit just below the amplifier. The button stays in place when its label changes. On narrow screens the first row keeps frequency, drive and the button together. [View the phone layout](images/generator-390.png). ALC timing, key-down spikes and sweep files are under **Exciter and antenna options**.

![Amplifier and compact signal generator during a simulated transmission](images/generator-panel.png)

### RF pickup

Use this bundled mode to see whether AUTO waits for the exciter to stop before changing the transfer relays. The virtual radio sends the selected frequency over Icom CI-V for initial band selection. The antenna model keeps that frequency even with the carrier off. The independent counter sees pulses only while modelled input power is at least 1 mW.

1. Extract v0.28.0 in a new folder, start its web server and reload the page. No compiler or separate firmware package is required.
2. Choose **AUTO · RF pickup** in the firmware list. To pick an exact profile, open **Firmware manager**, choose **v0.28.0 · bundled**, stage **AUTO LCD** and **AUTO radio**, select the **AUTO board profile**, check **RF pickup** and press **Program**. Start with the default EEPROM and CAT settings.
3. Press **ON**, wait for standby, then press **OP**. Select 7.140 MHz, 5 W, input 1 and ANT 1 with a 50 + j0 Ω load. Leave **RF drive**, **PTT** and **Wait for AUTO TX ready** checked.
4. Set **Residual** to 0.25 W. Press **Transmit**, wait for 5 W in, then press **Release**. PTT drops while the carrier persists. Look for **RF held** and a blank first relay command. Press **Stop RF** on the same button to end the carrier. The timing trace remains until the next transmission.

![Signal generator holding a quarter watt after PTT release](images/web-pickup.png)

**Inhibit delay** starts when CPU2 withdraws permission. After the delay, excess power above the residual falls exponentially to about 37% per decay interval. Zero decay gives a step. Residual is capped at the last delivered power. **Ignore inhibit** keeps that entire power until stopped. Change these settings between trials. Keep the tab visible during a test. Hiding it cuts the simulated drive.

**Fail AN4** forces the ADC input to zero. **Fail counter** removes pickup pulses. Both can be changed live. Watch the input watts alongside the ADC count and pickup frequency to distinguish sensor failure from actual loss of drive. **220 ms peak hold** changes AN4 to the decaying voltage envelope. It can delay the return to receive long after RF has stopped.

Times are simulated milliseconds from release or loss of transmit permission. **Below 1 mW** uses the simulated carrier even if a sensor fails. **First relay command** records the first change in transfer outputs. Physical contact motion and RF at the contacts are outside this measurement. Pickup sensitivity, delay and decay are test assumptions without hardware calibration.

#### Try losing both sensors

The current **RF pickup** fixture includes a hypothetical extra RF detector ahead of the common pickup. It has no confirmed equivalent in the amplifiers. Stock images and ordinary AUTO sessions do not get this input.

1. Select **Ignore inhibit**, **Fail AN4** and **Fail counter**. Transmit at 5 W, then release. The two primary inputs read zero. Look for **Extra detector RF present**, **No quiet permit** and no first relay command.
2. Select **Disconnect extra detector** while RF is held. Press **Stop RF**. Even at zero watts the disconnected detector cannot grant permission.
3. Reconnect the detector by clearing that box. Watch for **quiet** and a first relay command. Clear the other faults before your next trial.

![Independent detector blocking transfer with both original inputs at zero](images/web-interlock.png)

#### Lose the shared pickup

With the bundled v0.28.0 AUTO pair, clear **Fail AN4** and **Fail counter**, then select **Lose shared pickup**. Keep **Ignore inhibit** checked. At 5 W into the simulated matched load, wait for **Output without input sense** during TX. The simulated TR1 sample disappears from the counter, AN4, drive protection and ALC together. The PA can still produce output. Peak hold, if selected, takes time to decay. The separate hypothetical detector still sees the source.

![Shared pickup loss during simulated TX](images/web-shared.png)

**RA14 HIGH** means no drive trip. It does not establish that the exciter stopped. The warning uses about 25 ms of sustained output with both primary inputs absent, so a fault starting at release can escape this check. Press **Release**, observe the extra detector holding the transfer, then press **Stop RF**. Clear the fault switches before the next test. [Results and assumptions](../hardware/transfer-guard/input/README.md).

#### What the 37 profiles did

The [444 current trials](../hardware/transfer-guard/interlock.csv) use the replacement AUTO pair with 37 board profiles. Each test used 5 W at 7.140 MHz, a matched load, 12 ms delay and 3 ms decay.

| Trial | Result after Release |
| --- | --- |
| Normal decay | Power fell below 1 mW at 38.5 ms. The first command came at 55 ms on 30 profiles and 69 ms on seven. Timing varies with the sampling phase. |
| Peak hold | Power fell at the same rate. AN4 delayed the first command until 1,269 ms. |
| 0.25 W residual or ignored inhibit | No transfer command during the 180 ms observation. Transfer resumed after Stop RF. |
| Ignored inhibit and either sensor failed | The remaining sensor held the transfer through the observation. **Counter only** identifies the failed AN4 case. |
| Both failed before TX or at release | Transfer held with 5 W still present. It also held at 0.25 W residual. |
| Both failed and the radio decayed normally | First command at 46 ms with 0.084 mW remaining. |
| Extra detector disconnected at release | Transfer stayed blocked until reconnection even with RF off. |
| Extra detector falsely indicated quiet and both primary paths failed | **All 37 commanded transfer at 7 ms with 5 W present.** This deliberately injected failure is a test-only control. |

The [earlier two-sensor run](../hardware/transfer-guard/web-pickup.csv) showed the same 7 ms failure with both primary paths lost. Read the [matched measurements and limitations](../hardware/transfer-guard/README.md#independent-detector-experiment) before interpreting this result. The virtual EEPROM remained unchanged.

Run `python tests/web_pickup_trials.py results.csv` from the project root with the bundled pair. Each row records the state at 180 ms. Empty command fields mean no change had occurred yet. The final fields include recovery after waiting, stopping the carrier or reconnecting the detector. To exercise the controls in Chromium with Playwright installed, run `python tests/web_pickup_browser.py .` from the same directory. Use a separate output directory in place of `.` to keep the screenshots outside the project.

### Try the meters and protection

Choose 1.3K-FA, press ON, wait for standby, then press OP. Set 14.200 MHz, 5 W, ANT1 and a 50 Ω load. Keep **Wait for AUTO TX ready** checked. Press **Transmit**. On the simulated standard 1.3K-FA at LOW the meter reads about 498 W. The bars round to the nearest of 14 whole segments. Solid and dotted segments occupy identical spaces. Small readings can leave the entire bar dotted, so use the numbers on the right for precision. The antenna SWR scale starts at 1.00 and fills at 3.00. Press **DISP** on the main screen for the alternate layout. In receive this emphasizes frequency. During transmission it shows watts and both SWR readings.

| Default LCD | DISP during transmission |
| --- | --- |
| ![Power and antenna SWR](images/auto-meters.png) | ![Numeric power and bridge readings](images/auto-details.png) |

| Vector instrument view | 85 Ω test load |
| --- | --- |
| ![Vector meters](images/auto-power-vector.png) | ![1.70 SWR without a trip](images/auto-170.png) |

The browser feeds the new frequency to the simulated counter before keying. After the route settles it asserts PTT, then waits for transmit mode, closed contacts and bias release in OPERATE. **Release** cancels the sequence. The request expires after three simulated seconds. Uncheck the option to test immediate RF and PTT, including the switching timeout. Scripted signal commands can opt in with `sequence: true`. Stock timing is unchanged.

For a mismatch, release, set 7.140 MHz and 30 + j30 Ω, then transmit again. The PA is inhibited on a trip. The LCD continues to meter the remaining signal and the tone repeats during the warning. Press **Release**. The display returns to standby after the RF detectors decay and 50 ms of quiet. There is no automatic return to OPERATE. A simultaneous or unrelated interlock can require a restart.

| During the warning | After release |
| --- | --- |
| ![High SWR with live readings](images/auto-warning.png) | ![Automatic return to standby](images/auto-recovered.png) |

An isolated keyed overdrive warning also clears automatically. The 95 W reading below is a simulated fault injection with the PA inhibited.

![AUTO overdrive showing power and SWR](images/auto-drive.png)

**ON** starts a powered-off board. Hold **OFF** for one second until the progress bar fills, using the pointer, touch, Space or Enter. Releasing early cancels the gesture. For a single click, select **Long press** first. The web panel then sends the virtual key closure to the running firmware. The normal OFF closure lasts 1,150 simulated ms. The Long press override lasts 3,500 ms. Paused simulations must resume for the firmware to respond. The firmware controls shutdown and any Morse tones. **Restart** keeps the EEPROM, antenna impedances and uploaded sweeps. PTT and RF start released. Loading a different firmware starts a new bench.

[Replay the mismatch across the 37 AUTO profiles](../tests/web_swr_ack.py) or [check fixed loads and sweep assignments through restarts](../tests/web_load_restart.py).

## Firmware and target selection

![Firmware toolbar with Auto-match beside Amplifier](firmware-toolbar.png)

![Classic 1.3K-FA running 09_11_21_B_V3.pk2 in standby](13k-classic-panel.png)

[View the Classic phone layout](13k-classic-mobile.png).

![Silver 1.3K-FA with June 2026 firmware](13k-silver-panel.png)

The **1.3K PANEL** selector beside LCD VIEW switches between Silver and Classic. Silver is the default for all 1.3K-FA packages. The browser remembers your choice independently of firmware date, PA gain, and virtual EEPROM. [View the phone layout](13k-silver-mobile.png).

![2K-FA with four-column keypads and separate TUNE and OPERATE keys](2k-fa-panel.png)

[View the 2K-FA phone layout](2k-fa-mobile.png)

![Standard 1.5K-FA with blue trim during simulated transmission](15k-standard-panel.png)

[View the standard 1.5K-FA phone layout](15k-standard-mobile.png). The displayed readings come from the simulated load and power supply.

![1.5K-FA Taurus with gold trim and Dual LDMOS label](taurus-15k-panel.png)

[View the phone layout](taurus-15k-mobile.png)

![1K-FA Taurus with green keypad and LCD surrounds](taurus-1k-panel.png)

Select a package in **Firmware** to load it directly from the [bundled library](../firmware/). Use **Open file…** for a local package. **PA VERSION** appears after loading. The simulator leaves the board **off**. Press **ON** to start both processors. The clock remains at zero until then.

* **Auto-match** selects the model and board profile from the stock package.
* Uncheck **Auto-match** beside **Amplifier** to unlock the model selector. Select one of the five hardware models. Each uses the June 2026 reference wiring and synthetic EEPROM profile for that model. Select a package or use **Apply hardware** to move the selected package to a different model. This button appears only for a model change. Confirming replaces the virtual EEPROM with a fresh profile. Restart retains the current board and EEPROM.

For example, uncheck Auto-match, select 2K-FA and load `08_06_26_A_V3.pk2`. The faceplate follows the 2K-FA fixture while the two processors run the 1.3K-FA applications. The amber message identifies the mismatch.

Run `python web_lab.py --library "path/to/firmware"` for a different directory. Without an explicit path the local server combines the repository firmware directory with additional recognized packages from the directory named in `~/.spe-startup-lab/library.txt`. Automatic discovery is disabled with `--origin`. Only packages matching the catalogue are offered.

For [13_02_19_B.pk3](PK3-2019.md), restart the local server after adding the file to your configured library, or select **Open file**. Choose the original processors and press **ON**. The February build runs as a stock pair only. The 37 AUTO profiles and historical test matrices are unchanged.

The override also applies when programming two stock halves in Firmware manager. Both halves must belong to one firmware family. To reuse an existing board image, keep the same target profile and select **Keep EEPROM** in the manager. Mixed and AUTO pairs use their own profile rules. The target supplies the modeled wiring and synthetic EEPROM seed. The original hardware series, analog components and update loader are only partially understood. This test **assumes programming succeeded**. A working LCD or a live processor does not prove that a physical loader would accept a file or that the amplifier would be safe to operate.

## Sound and instruments

Click the page once to enable audio. **Sound** mutes or enables all panel audio. **Volume** sets the overall level. On the primary board, stock OC4 PWM or the AUTO tone output controls the pitch and timing of a recorded buzzer sample. The shutdown Morse sequence follows CPU1 events. AUTO also respects its BEEP setting. Background tabs skip missed sounds. Browser playback can lag simulation time.

* **AUTO protection history** in Hardware monitor shows the latest 16 volatile events. Keyed drive warnings clear after release and detector decay. The log survives. See [protection and detector behaviour](../hardware/OUTPUT-LEVELS.md).
* **Relay clicks** starts on. Power, transmit, routing and tuning have different recorded pickup and release sounds. The browser groups simultaneous changes into one representative click. A command does not confirm physical contact movement. If a recording is unavailable, the browser can synthesize clicks and beeps.
* **Fan audio** starts off. Enable it to hear a loop whose pitch and volume follow the fastest simulated fan. Pausing the simulation stops the loop. This browser remembers the volume and sound switches. All models share the same recordings.
* **Vector layout** selects Instrument, Classic or Large digits for replacement CPU1. The exact LCD and smooth LCD modes remain available.
* **Instruments** shows simulated forward power sampled every 0.5 ms. Sampled PEP and mean use the last 500 ms. SWR shows the current network ratio with RF present. The amber marker holds for one simulated second and then falls. This is a simulator measurement, not a calibrated RF envelope measurement.
* With two AUTO processors, press TUNE to see network SWR by probe pulse. The plot retains 256 pulses and the best observed match for the search. L and C are relay codes. The firmware can choose a different result based on its detector and acceptance rules.
* In running AUTO standby with RF and PTT released, choose SET or CAT, move to a field, select Edit, change the value and select Review. Only **Confirm save** sends the final SET key. Cancel sends DISPLAY. These controls use the guest menu and its validation.
* To view replacement telemetry, serve the updated SPE-dash public directory locally. For a standalone test from the SPE-dash directory use `python -m http.server 8080 --bind 127.0.0.1 --directory public`. With both AUTO processors running and virtual USB attached and open, choose **Open live panel**. Keep both windows visible. The popup reads CRC-checked full SP v1 frames from CPU1, requested every 250 simulated milliseconds. No physical serial port is used. The frame has no menu text or individual PTT inputs. Closing the popup stops requests.

## Start locally

From the repository root with the normal Startup Lab Python environment, run the following commands. On Windows with 64-bit Python 3.12, you can instead double-click [Start-Web.cmd](../Start-Web.cmd). If dependencies are missing, press **Y** to install them in a per-user environment. The initial install requires access to the Python packages. Repeat on each PC.

~~~sh
python -m pip install -r requirements.txt
python web_lab.py
~~~

The launcher opens a private link on 127.0.0.1 port 8765, or a free local port if 8765 is busy. After updating the simulator, launch it again and use the newly opened tab. Refreshing an older Python process can mix new scripts with an outdated API. Keep the terminal open. To change the port or copy the link yourself, use the following command.

~~~sh
python web_lab.py --port 8766 --no-open
~~~

The full printed link includes a secret that changes whenever the server starts. The page moves it to tab storage. Keep it private. Stop the server with Ctrl+C. Run python fast_blocks.py before launch to build the optional native helper. Startup Lab uses the Python backend if the helper is unavailable.

## LCD display

Smooth LCD is the default. **Anti-alias** blends only the fraction of each screen pixel covered by lit LCD squares. This preserves right angles and avoids seams between adjacent dots at fractional zoom. Switch it off to compare, or choose **LCD · 240 × 64** for exact pixels. The guest RAM, raw capture and LCD comparisons stay unchanged.

![Stock 1.3K-FA at 5 W with anti-aliasing](images/standby-aa.png)

Vector uses AUTO CPU1 telemetry. With stock CPU1 the browser disables Vector and switches a saved Vector preference to Smooth LCD until AUTO is loaded again. Look for **Vector active** when AUTO is running.

| LCD 240 × 64 | Vector with AUTO CPU1 |
| --- | --- |
| ![Original dots](images/auto-exact.png) | ![Independent vector layout](images/auto-vector.png) |

The browser remembers subsequent **LCD VIEW** selections. Switching is local to the browser and works while paused. It does not send a key, restart a processor or alter EEPROM.

| View | Source | Use |
|---|---|---|
| LCD · 240 × 64 | Emulated LCD pixels at an integer device-pixel scale | Inspect exactly what the LCD controller displays |
| Smooth LCD | Optional corner smoothing and resampling through a 1,920 × 512 canvas | Fill the available width |
| Vector · AUTO | SVG generated from replacement CPU1 state | Read the operating dashboard and menus at any size |

The browser remembers the choice. Click the main screen or **Enlarge LCD** for a live magnified view. Escape closes it. Inversion also works in the vector view. In Compare, each side independently falls back to its own LCD when vector data is unavailable. The pixel difference is always computed using the original framebuffer.

### Vector display for the replacement firmware

Stage **AUTO LCD** or **AUTO text** for CPU1 and **AUTO radio** for CPU2, then program the board. Select **Vector · AUTO**. Try SET, a selection arrow and DISPLAY, or switch back to **LCD · 240 × 64** to check the physical layout. The two renderers intentionally have different layouts.

![Vector dashboard at 7.140 MHz](images/vector-standby.png)

![Replacement settings menu rendered as SVG](images/vector-menu.png)

![Inverted vector display in OPERATE](images/vector-operate.png)

The [state reader](../web_state.py) resolves the selected guest ELF's state_now symbol at boot and reads the [Operating structure](../c-lab/state.h) from CPU1 RAM. The [SVG renderer](../web/vector.js) uses the validity mask, hertz, tenths of a volt and ampere, hundredths of an SWR unit, watts and degrees Celsius. Dashes indicate missing readings. Power bars use nominal model power as full scale. The antenna SWR bar spans 1 to 3. These visual scales do not represent protection limits. The PTT indication comes from the virtual input lines. Menu labels, instructions and fault details use the guest's separate character buffer.

The original SPE CPU1 always uses the LCD. With replacement CPU1 and original CPU2 the vector view shows the restricted monitor or menu. A guest without the expected state symbol falls back to its LCD. No serial subscription is needed. This is a browser feature and does not change the firmware image or physical LCD timing.

Run `python tests/vector_matrix.py` after building both AUTO variants. For optional Chromium checks, install Playwright, its Chromium runtime and Pillow. Run `python tests/vector_ui.py` for the live view and `python tests/lcd_pixels.py` for device-pixel sizing.

## Compare releases

1. Leave **Auto-match** checked or uncheck it to choose an amplifier. Choose a package from **Firmware**, use **Open file…** or drop one or more original .pk1 through .pk5 packages onto the page. When loading several files, the first is loaded with power off. Select another from the firmware list to try it.
2. The server matches the image against the [37 bundled profiles](../evidence/builds-lab.json) and the [additional stock catalog](../evidence/stock-only.json), checks the package records and installs both applications in virtual flash. By default a recognized image determines the model. Uncheck **Auto-match** to choose the board independently. For replacement C firmware, use Firmware manager below. Unlisted stock packages and recovery tools are excluded. Press **ON** after loading.
3. Watch the LCD through startup. On some builds the CAT NONE banner takes several simulated seconds to clear. Try SET or DISPLAY. Long press closes a key for 3.5 simulated seconds. ON and Restart reboot both processors with the current virtual EEPROM and reset the signal controls. Selecting a different image starts a fresh board. This flow skips the physical updater and bootloader and cannot establish hardware compatibility.
4. Use Pause and **+10 ms** to inspect changes. Keys pressed while paused take effect on advancing. Invert LCD affects the browser only. Panel drawings reproduce the main key groups, with a wider four-column layout for 2K and shared compact geometry for the smaller units. The 1K Taurus geometry is provisional. The older non-Taurus 1K is a different platform.
5. Click **Unload** to discard the board and clear the file list before closing the tab. Each tab gets a separate board. Use two tabs with the full link to compare releases side by side.

## Simulation speed

**Simulation time can fall behind wall-clock time.** The rate depends on the host CPU, other programs, native acceleration, firmware and workload. A board sitting in standby can run at a different speed during an ATU search. Browser and network delays also affect the displayed rate.

For a timed test, record the simulation clock at the start and end of the event. For example, a 3-second firmware timer takes about 6 seconds on your watch if the speed stays at 0.50×. An external program using its own clock may time out while the simulated amplifier is still processing a request.

The figure beside the simulation clock divides elapsed simulated time by elapsed browser time over a rolling three-second window. Pause, restart and backgrounding reset the window. Manual steps do not count.

### Measure your computer

See [PC recommendations and results](../README.md#pc-requirements-and-speed). Use the same native helper, one visible foreground tab and an idle machine for comparisons. The optional automated check requires Playwright and Chromium.

~~~sh
python -m pip install playwright
python -m playwright install chromium
python tests/web_realtime.py --stock
python tests/web_realtime.py
~~~

The test starts a local server, uses a 1440 by 1024 Chromium viewport and samples six seconds per stage. The second command for the simulator selects the bundled AUTO pair. Use `--current` for local development builds. On Windows with Python 3.12.9 and a Ryzen 7 9700X, stock advanced 5,937 and 5,969 simulated milliseconds in 6,007 and 6,009 ms. AUTO advanced 5,185 and 4,760 in 6,015 and 6,012 ms. The Vector view after release measured 0.82x. These samples cover standby and simulated 5 W pass-through. Tuning, amplified TX, multiple tabs and slower Python-only runs can have different costs.

### AUTO execution profile

The [browser speed test](../tests/web_realtime.py) samples six seconds in Chromium with one visible board, a 7.140 MHz carrier, 50 Ω and the June 2026 1.3K-FA profile. One run on the development PC gave the following ratios. Times include browser polling and the isolated worker. Other machines and workloads will differ.

| Application | Standby | Standby with 5 W and PTT | Vector standby |
|---|---:|---:|---:|
| Stock | 1.002× | 0.992× | — |
| AUTO LCD | 0.983× | 0.945× | 0.986× |

The old adapter waited 85 ms after each response and advanced AUTO by at most 40 ms per request. Even instantaneous processing would have limited a polling-only session to about 0.47×. The new polling interval includes processing time, carries fractional milliseconds forward and bounds catch-up. The guest still advances in 500 µs slices.

A 400 ms AUTO standby profile made 8,475 Unicorn execution calls and 110,602 host memory reads. ADC scan interrupts accounted for much of the dispatch work. Stock already had a native path. AUTO now shares mapped memory, reads split ADC results directly, handles simple flag clears and digital inputs on the mapped page, and uses the native CP0 and block accounting helpers when available. The native budget guard stops at basic block boundaries. Instruction profiling and injected breakpoints retain the reference execution path. No ADC groups, interrupt dispatches or guest foreground cycles are deliberately omitted.

Build the optional helper with `python fast_blocks.py`. With the AUTO guests built, set `SPE_FAST=native` and run `python tests/web_auto_speed.py --all` to compare both paths. For a reference-only web session set `SPE_AUTO_IO=python` before launch. A single 500 ms standby run rose from 0.329× to 1.164× without browser pacing. Five concurrent workers achieved a median 3.21× speedup per profile. These parallel timings are throughput tests, not a single open browser.

All 37 profiles matched at nine checkpoints through startup, standby, SET, navigation, cancel, TUNE, PTT with 5 W, drive trip and release. Comparisons include RAM, SFR memory, CP0, interrupt counts and recent traces, scan counts, UART output, EEPROM, LCD and modeled outputs. This is sampled equivalence. It does not establish identical behavior at every instruction or guaranteed real-time operation. See the [per-profile results](../evidence/web-meter-speed.csv).

### Interpreting stock power readings

The RF source specifies watts. Stock CPU1 reads ADC counts and converts them back to watts using its own calibration. The web bench now inverts the [40 m reference detector curve](../simulator/power_pickoff.py) for the running stock CPU1. In the June 2026 1.3K-FA build a 5 W carrier formerly produced 112 counts and 23.4 W on the standby display. With the reference curve it produces 52 counts and 5.0 W. The source power and firmware settings stay unchanged. The fixture does not infer the factory trim of an individual amplifier. Other bands still use this reference curve. During internal ATU probes, AUTO from v0.25.0 onward accepts the same modeled standby ADC inputs as stock. [CPU1 converts the samples](../hardware/efhw-cpu1/README.md) after acquisition. External transmit metering and earlier AUTO versions retain their separate detector convention.

35 stock builds displayed 5.0 W. The October 2015 and July 2018 1.3K-FA builds displayed 5.1 W. Run `python tests/web_standby.py` to repeat the 7.140 MHz, 50 Ω standby sweep. The June 2026 1.3K-FA [browser check](../tests/web_lcd_aa.py) also compares the LCD capture before and after anti-aliasing.

## Try a pass-through test

In Standby select input 1, 7.140 MHz, 5 W and a 50 + j0 Ω load on the selected antenna. Leave RF drive and PTT selected, then click **Transmit**. Confirm the route, watch the output chart and click **Release**. Release turns off both signals and retains both checkboxes for the next transmission. RF and PTT are separate controls. A mismatched radio input or missing sweep sample can prevent output. Changing an antenna load does not move the amplifier antenna selector.

Once firmware is loaded you can set up the generator and load an antenna sweep even with the amplifier off. Use **Antenna load** beside the selected antenna. Each port remembers its own choice. **Manual R / X** enables the impedance fields. Select **EFHW** (1 to 60 MHz), **TR0003** (1 to 30 MHz) or **Open .s1p file...** for a sweep. The R and X fields turn grey and show Auto. Switching back to manual restores the previous values. Release transmission before changing the load.

![EFHW selected on ANT1 with manual impedance fields disabled](images/generator-efhw.png)

To try EFHW, select it on ANT1. Set 7.140 MHz, power on the virtual board and press **Transmit**. Press **Release**, switch to 14.200 MHz and transmit again. The interpolated bare SWR changes from about 1.95 to 1.54. The active ATU can change the displayed SWR. [See the sweep and tuner comparison](../README.md#try-a-measured-antenna-and-recorded-panel-audio).

### Watch the ATU search

1. Select **Experimental AUTO**, the 1.3K-FA and **Vector AUTO**. Choose ANT1 and EFHW. Set 50.100 MHz and 5 W.
2. Press **ON** and allow startup to finish in standby. Leave the generator released. **TUNE** applies the selected load and frequency before AUTO sends its own short probes. You do not need to press Transmit.
3. Watch the simulated readings. **ANT SWR** stays near 2.73 because the antenna impedance is fixed at this frequency. **ATU SWR** shows the match seen through the network. The number after # identifies the latest probe during tuning. Browser refresh can skip short steps.
4. Compare the vector view with **Smooth LCD**. Vector holds the last valid CPU1 reading between pulses. Smooth and 240 x 64 show the firmware pixels, including any gaps. The simulator calculates its own network SWR independently of the firmware detector, so the readings can differ.

### Compare stock SWR readings

Release RF and PTT before changing **Stock PA detector**. **Response and decay** enables delayed envelopes. **Response, noise and ripple** adds independent ADC noise and correlated amplitude changes. **Radio foldback only** reduces simulated standby drive above SWR 2.0. The two combined presets include detector dynamics and begin reducing drive at 2.0 or 1.67. These are illustrative curves. [Results and settings](../hardware/efhw-response/README.md)

For external clients see [USB, COM and CAT connections](SERIAL-CLIENTS.md).

Select **08_06_26_A_V3.pk2** and set ANT1 to **Manual R / X** with R = 30 and X = +30 at 7.140 MHz. Open **Instruments**. Press TUNE and supply 5 simulated watts with PTT and RF enabled when the guest requests drive. Release after the test.

![Network, fast and meter SWR during stock tuning](images/stock-swr.png)

The **ATU search** plot retains the last four simulated seconds in 20 ms samples. Network is the impedance model, Fast is CPU1's search value and Meter is the averaged CPU1 result used for the bottom LCD field. The antenna-side reading can stay constant. The web simulator now waits for simulated relay contacts and uses **Meter compensation** by default for new stock sessions. Select **Equal scale (legacy)** with RF and PTT released to compare the earlier ADC scaling. This also changes what the search measures, so the two runs may select different settings.

In the first four seconds the manual example ranged from 1.20 to 2.61. With EFHW, the same stock LCD ranged from 1.93 to 2.00. See the [38-build trace and model limitations](../hardware/STOCK-SWR.md). For AUTO, the web lab allows 150 ms of simulated settling after a generator frequency change before applying TUNE.


Load a 50 Ω Touchstone S11 sweep for each desired antenna using **Open .s1p file...**. Interpolation uses complex reflection coefficients between passive samples. Frequencies outside the sweep or next to an invalid sample are rejected before keying. TR0003 has 23 non-passive points. Choose **PA VERSION** on the amplifier while powered off. Gain applies in OPERATE. Use **Key-down spike** for a brief peak at the start of a transmission. [Gain assumptions, input protection and the 37-profile AUTO stress tests](AUTO-ATU-STRESS.md) explain how to interpret the results. The [input protection study](../hardware/INPUT-OVERDRIVE.md) explains the PA saturation and ALC models. Select **ALC cable** and set the response delay before transmitting. The input and ALC readouts show the simulated response. Full-scale detector channels can limit the guest meter at high output. The graph is a rolling sample history. L and C are relay codes and the filter field is the raw expander selection. SWR, temperature and watts are simulated quantities. No power or safety conclusion about a real amplifier follows from these readings.

## Independent CPU images

![Firmware manager with graphical CPU1 and AUTO radio CPU2 staged](images/bench-manager.png)

Check the selected profile and both image names before choosing **Program**. Save any important state first. The interruption controls affect only virtual flash.

![Graphical AUTO replacement firmware and separate CPU slots in the browser](images/web-manager.png)

Open **Firmware manager**. The summary identifies the running applications. Each slot shows the staged application name, page count and SHA-256 of its application bytes. The digest excludes package framing, ELF metadata and the simulator's per-boot identity and session fields. Staging has no effect on the live board. **Revert staging** puts the running selections back into both slots.

| Test | CPU1 | CPU2 |
|---|---|---|
| Original release | Select a stock package | Select the same package |
| Different stock revisions | Select one release | Select another for the same amplifier family |
| Replacement graphics | AUTO LCD | AUTO radio |
| Replacement text | AUTO text | AUTO radio |
| Monitor stock radio | AUTO LCD | Original package |
| Monitor stock panel | Original package | AUTO radio |

**Upload CPU1** and **Upload CPU2** extract just the selected processor from an original package. Raw stock halves must match that processor's catalog digest. When a raw half has several release labels, the first catalog match is used. Supply the whole package to retain its specific label. Mixed stock revisions are experimental. The CPU1 build defines the virtual hardware and initial EEPROM profile. Reaching Standby alone does not establish compatibility.

Two replacements use the private paired protocol. With one replacement the stock package selects the board profile and the replacement enters [stock SPI monitoring](MIXED-SPI.md). Keep RF off. Try SET, PTT1 and release, then inspect Signal path. Mixed operation excludes PA enable, tuning and CAT power control. The two replacement slots accept the corresponding locally built ELF or the exact flat application bytes. Only a byte match with a trusted host build is accepted. The server does not parse or run arbitrary uploaded executables. To test a new local revision, build it on the host and stage it again before programming.

### Build the replacement pair

The current source bundle is **v0_28_0**. Firmware manager also offers **v0_27_0**, **v0_26_0**, **v0_25_0** and **v0_24_0**. To compare 40 m tuning, use the same profile, fresh EEPROM and EFHW load at 7.140 MHz with external RF and PTT released. Press **TUNE** in standby. Compare the settled SWR and elapsed simulated time. Open `hardware/efhw-search/index.html` locally for [reference results](../hardware/efhw-search/README.md).  To develop a new pair, install the root requirements, then run the following from the repository root. Select **current** in Firmware manager to stage your local builds. The first build makes the text variant and the second makes the graphical variant. Both build the radio processor.

~~~sh
cd c-lab
python -m pip install --target .tools -r requirements.txt
python -c "import build; build.build(watch=True, autonomous=True)"
python -c "import build; build.build(watch=True, autonomous=True, graphics=True)"
cd ..
python web_lab.py
~~~

Look for cpu1graphic.elf, cpu1auto.elf and cpu2auto.elf under c-lab/build. These files are simulator guests. Never use a hardware programmer with them.

1. Select **AUTO LCD** and **AUTO radio**. Choose one of the 37 board profiles.
2. Leave the cut control at zero and choose **Program**, then press **ON**. On the tested build, the graphical pair used 50 CPU1 pages and nine CPU2 pages in spi_monitor_04. The first graphical frame took about 0.4–0.45 simulated seconds. Wait for the LCD before using SET.
3. To change only the main processor, stage **AUTO text**. Select **Keep EEPROM** if desired. Only the changed application's pages are programmed. Press ON to start both processors together. Keeping memory requires the same CPU1 board profile and the same stock or AUTO firmware type. Loading a package through the top toolbar always starts fresh.
4. To test a reset without programming anything, release RF and both PTTs. Choose **Reset CPU1** or **Reset CPU2**. The peer keeps running. A protection or link fault after the reset is an observable test outcome. **Restart** reboots the pair.
5. To interrupt an update, set a one-based page number in **Cut after erase**. A new pair programs CPU2 first and then CPU1. Updating only one side counts pages on that side. Reprogramming two unchanged images requests a full reinstall. The simulator stops after erasing the chosen page on a temporary copy, reports the processor, byte offset and verified page count, and leaves the active board intact. Select **Probe interrupted flash** to start each damaged or intact application from its entry on a disposable CPU. Inspect the program counters and differing pages. **Repair interrupted update** uses the retained target images to repair the scratch pair and replace the active board. Alternatively set zero to retry the install.

The flash experiment simulates 4096-byte erase, program and verification operations. The boot areas are synthetic sentinels. Each probe runs up to 4,096 instructions per processor with passive peripheral registers. A running probe does not establish a successful boot. The experiment omits the vendor bootloader. AUTO profile data is provisioned separately at virtual startup. This test cannot predict hardware recovery or downgrade acceptance.

### Keep several AUTO revisions

After building all three ELFs, run `python web_builds.py candidate_01` on the host. Use a new label for each snapshot. Restart the web service and select a revision before staging each AUTO slot. Each slot retains its own revision. The server checks archived file hashes against its local manifest. The current build follows the local build directory. Older binaries need the stock monitor implementation to work in mixed mode.

## Secondary bench panels

**Signal path** draws the commanded RF route, relay codes, voltage and bias state. In mixed mode it also lists SPI word counts and last payloads by source and type. Use **Disconnect SPI** or, with AUTO radio, **Stop tach pulses** to exercise [link loss and supervision](SPI-COVERAGE.md). Relay indicators show commands, not measured contact positions.

**Independent virtual supply** is available on mixed boards in Signal path. Select a level and apply it. Observe AN1 feedback over SPI, then select Supply alarm or Standby to watch the voltage decay. The [qualification notes](RELEASE-TIMER.md) explain which conditions block transmission and which timings are assumed.

**Compare** uses a second session. Record a script in Automation. Start A at a known point and choose a fresh stock package or graphical AUTO pair for B. Check both time counters and initial settings. Replay sends the same actions to both boards and divides waits into intervals of at most 25 ms. Compare the LCD pixel count and the first 80 differing samples of filter, L, C, RF1, additional EEPROM writes and watts. Differences can reflect the starting state. Replaying continues from the current boards.

![Comparing two simulated LCDs](images/web-compare.png)


### Connections

Apply USB attached/open, DTR, RTS, REMOTE ON, CAT2 ON and independent PTT1/PTT2 levels. The stock wake circuit is active from the first instruction. REMOTE starts released. Applied cable levels persist across OFF, ON and Restart in this tab. PTT and RF drive reset on restart. An asserted wake source can keep the amplifier on. The virtual USB optocoupler is asserted with an open connection, RTS asserted and DTR deasserted. Remote lines provide separate wake sources. These are modeled assumptions across hardware series. AUTO currently accepts UART traffic and PTT but lacks the external wake circuit.

The serial box accepts 1–128 hexadecimal bytes per submission. USB uses CPU1 UART2, CAT1 uses CPU2 UART2 and CAT2 uses CPU2 UART1. The panel shows the latest 48 transmitted bytes per channel. Actual responses depend on firmware, input selection and configured CAT mode. No host serial port is opened. Applying the signal generator replaces the PTT mask with the selected radio or release. Use Connections afterwards for simultaneous PTT.

### Hardware

Inspect expander words, individual L/C command bits, antenna mask, capacitor placement, KIN, K_OUT, RF0, RA7, RF1, potentiometers and CPU2 ADC samples. The alarm selector drives virtual protection inputs. Clear injected faults after each test. RD9 low is available on stock boards only. Latched firmware faults may outlast the external stimulus.

Stock starts with a fixed supply fixture. Select **Use PA model** with RF and PTT released to follow the modeled voltage selection and discharge. The 1.3K reference levels are 36.0, 44.1 and 50.3 V. The 500 ms decay constant is illustrative. AUTO uses the replacement selector fixture. Current, ALC and fan RPM are unavailable in the AUTO adapter. AUTO uses a continuous frequency fixture and synthetic tuning pulses. The Drive setting scales those pulses independently of the manual RF switch. RF1 and the expander outputs are commanded states. Physical bias and contact positions remain unmeasured.

### EEPROM

**Take snapshot** saves a baseline in the current session. Make a change, release RF and PTT, and choose **Compare**. The count covers all 262,144 backing bytes. The first 128 differences show addresses and before/after values in hex. This backing size makes no claim about physical EEPROM population. Export writes a JSON file with the profile, firmware type and base64 data. Import replaces the comparison baseline after size and profile checks. Restore requires confirmation and reboots from the baseline. Boot code may subsequently write new data. Use only disposable simulator snapshots and keep exported files private.

### Automation

Record events on the running board, then choose Stop. Edit or export the JSON sequence. Supported events are key, signal, release, pins, serial, fault, supply and wait. Wait durations are in simulated milliseconds. Replay starts at the current state, pauses ordinary polling, advances waits in bounded steps, and releases PTT and RF at the end. Stop cancels between steps. Keep the tab visible. The limit is 500 actions and 120 simulated seconds of waits per run.

**Run firmware list** starts each package from the top selector with a fresh stock fixture. It waits 10.5 simulated seconds for startup and records the final text screen, output and write count per package. Batch uses constant loads. Imported sweeps, EEPROM snapshots, resets, firmware uploads and UI navigation are outside the recorded sequence. A run completing is evidence of execution. Check the recorded results against your expected behaviour.

## Verification

The [web matrix](../tests/web_matrix.py) stages both original applications, tests a page interruption and a clean install, checks the 5 W pass-through fixture, then runs the graphical AUTO pair with the same board profile and checks LCD activity and SET. All 37 profiles passed. A separate browser run covered the 1.3K and 2011 2K stock packages and the graphical AUTO pair. For the full matrix, use a local firmware directory containing the catalog filenames and build the native helper first.

~~~sh
python -m unittest discover -s tests -p test_web_lab.py
python tests/web_matrix.py PATH_TO_PRIVATE_FIRMWARE_DIRECTORY
~~~

Set SPE_FAST to native for faster stock execution. The optional SPE_WEB_IMAGE variable enables additional HTTP isolation and EEPROM tests with one package.

## Private remote access

The service binds to loopback only. A static site alone cannot run this version. For a trusted group, place an authenticated TLS reverse proxy on the same host. Example for a dedicated origin with no path prefix follows.

~~~sh
python web_lab.py --origin https://lab.example.org --no-open
~~~

Proxy the entire origin to http://127.0.0.1:8765 and preserve Origin, Authorization, X-Image, X-CPU, X-Power, X-Target and X-Lab. Use an access gate that leaves the application bearer header intact. Disable caching, request body logging and disk buffering of uploads. Limit request size to 1 MiB, enforce rate limits and restrict the host to trusted users. Avoid unrelated services on that origin. A private VPN or SSH tunnel to localhost is another option. Keep the generated link out of logs and tickets.

The server receives the selected firmware and sweep data in memory. Upload only files you are entitled to send to that host. There is no endpoint to list server directories or download firmware. Up to four sessions share a startup secret. Use `python web_lab.py --isolate` for separate simulator processes. An explicit HTTPS origin enables this automatically. A worker has a 25-second request timeout. Separate processes provide fault isolation without an OS security sandbox. The server discards inactive boards after 15 minutes. A hidden tab stops advancing and requests release. Three seconds without a request clears virtual drive and PTT.

This is a private lab service. For an anonymous public site, sandbox each worker, impose per-user CPU and memory quotas, add individual authentication and audit the upload handling before deployment. The current server has no public hosting configuration or user accounts.

Under Hardware monitor, choose PA efficiency and select **Apply model** after releasing PTT and RF. AUTO also offers a virtual source ramp. See the [current and cooling study](../hardware/CURRENT-COOLING.md) for how it changes the actual stimulus.

See [experimental AUTO carrier limits, POWER trips and cooling controls](../hardware/AUTO-THERMAL.md).
