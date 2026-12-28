# Running CPU2 without private simulator inputs

[Peripheral audit](PERIPHERAL-AUDIT.md) · [Original frequency counter](../docs/RF-COUNTER.md) · [Power selection](POWER-PATH.md)

**Offline only.** Strict mode runs a second replacement CPU2 application. It traps guest reads of the entire 4 KiB private simulator page, starting before the first instruction. It allows ten diagnostic output words. The normal pair remains available. Both physical permission fields must stay zero.

## Try it

Complete the [local installation](../README.md#run-the-experimental-pair-without-an-spe-package). In c-lab, start with a fresh disposable workspace.

~~~sh
python unified.py strict-demo.sqlite --new 7 --graphics --strict-peer
~~~

Open [the local panel](http://127.0.0.1:17333/). Stay in standby with PTT released. Under **PA model and fault tests**, select CPU2 supply supervision and **Use PA model**. Expand **Independent CPU2 sensors and fan monitoring** and apply the normal inputs. Change AN0 to 150 and apply again. OC1 should change from 112 to 314 on profile 7. Remove IC1 feedback and the fault page should appear within roughly a quarter of a simulated second plus display latency. Restart the virtual workspace to restore normal feedback.

![Missing fan feedback shown on the guest LCD](../docs/images/fan-fault.png)

## What has moved into firmware

| Input or action | Strict implementation | Remaining assumption |
|---|---|---|
| Model and CAT variant | The loader installs a 16-byte profile at offset 0x1F00 in the replacement CPU2 image before boot. CPU2 reads program memory. | The selected workspace supplies the identity. There is no automatic physical board detection. |
| Radio mode and antenna routes | CPU1 sends replacement SPI message 0x3B. Bits 0–3 and 4–7 carry routes, bits 8–10 and 11–13 carry radio modes. Bit 24 marks the frame. | CPU1 still receives those inputs from the host. A route older than 10 ms is invalid. A keyed conflict requires release. The message is private to the replacement pair. |
| PTT and inhibition | RF12 and RD14 select the requester. CPU2 asserts both LATB inhibit bits before changing the selected side. | Pin levels are simulated. Mask 3 means both inhibited. |
| Supply supervision | The C code uses profile targets and AN1. It increments freshness only on ADC completion. A constant value with fresh completions remains valid. | The ADC normally completes within the register callback. The stall test suppresses completion on AN1 only. Oscillator, acquisition time and analog settling remain approximate. |
| Fan control | Timer3 and OC1, plus OC2 on smaller profiles. Four bounded IC queues feed the watchdog. A flag alone cannot refresh it. | Synthetic edges arrive every 10 ms. Timestamps use a nominal timer and the firmware tests presence. No calibrated RPM or fifth-channel model. |
| Frequency | CPU1 opens and closes RD0 in its half-ms interrupt. Foreground code takes the completed TMR4 count and applies the existing trim. | The host generates RF cycles. Effective division by eight follows the previous functional model. The physical factor-of-two question remains open. |
| Supply selection | CPU1 uses EEPROM 0x80A3–0x80A5 and the recorded profile fallbacks for virtual SPI1 P1. pk4 also selects RA6 at MAX. CPU2 selects RG1:RG0 on 2K. | The [virtual supply](SUPPLY-PINS.md) follows RF0 and the latched P1 or RG selector outputs. Physical transfer curves and contact timing are unverified. |

CPU2 may write slots 39, 40, 153, 154, 960, 972, 976, 980, 984 and 988. Reading any slot, including a diagnostic one, raises an error with the slot, instruction address and ELF symbol when available. Other writes also raise an error. [Negative controls](../c-lab/test_strict_peer.py) execute guest instructions to verify both traps. The policy covers the private page. It does not remove host scheduling, firmware loading, interrupt delivery, the synthetic RF plant or CPU1's other private inputs.

## Results

* [Original gate patterns](strict-study/stock.csv) and [replacement results](strict-study/gates.csv) cover 37 profiles. Seven use 8 ms open and 1 ms reset, giving 1 kHz per count. Thirty use 4 ms open and 0.5 ms reset, giving 2 kHz per count. The additional long-window image is 17_04_20_A.pk3. At 14.051 MHz the two groups reported 14.051 and 14.052 MHz respectively with the chosen phase. Test inputs also included 1.900, 7.100, 14.050, 28.500 and 50.500 MHz, signal loss and return. The test rejects reads or writes of injected-count slots 112 and 113 during the sweep.
* All 110 distinct profile and power-level combinations matched recorded stock P1 and RG1:RG0 selections. The four pk4 profiles also matched RA6. There are 36 three-level profiles and one two-level pk5. The comparison uses previously recorded fallback codes. A separate test used three non-default P1 codes in a temporary EEPROM. These tests check selection, not analog output or switching transients.
* [296 board cases](strict-study/board.csv) included 37 constant-code runs that stayed in TX and 37 frozen conversions that inhibited both transmitters in 25 simulated ms. The fan watchdog tripped 242 ms after removal, 250 ms after the last edge. Applicable thermal, supply and SWR events inhibited at the first 0.5 ms observation.
* [74 one-way SPI cuts](strict-study/link.csv) and [888 arbitration steps](strict-study/dual.csv) cover both selected inputs. Loss of the route frame alone was tested separately on profile 7. All of these are replacement tests. The original firmware supplied reference traces and profile data.

The outstanding work includes physical oscillator startup and full peripheral timing, independent CPU1 settings and route acquisition, realistic ADC and timer behavior, current and RF detector supervision, P0 compensation and ALC validation, expander transactions and contact sequencing, and verified recovery. Do not use this application on an amplifier.


## Reproduce the bench

From c-lab in PowerShell with local dependencies installed, use a new output directory. The optional final command needs the private original firmware library and verifies its package hashes.

~~~powershell
$env:PYTHONPATH = "../simulator;.tools"
$env:SPE_FAST = "native"
$out = "build/strict-results"
New-Item -ItemType Directory -Force $out
python -c "from build import build; build(watch=True); build(watch=True, strict=True)"
python strict_trials.py "$out/gates.csv"
python peer_trials.py "$out/board.csv" --strict fan heat module supply stale overlap swr constant
python link_trials.py "$out/link.csv" --strict
python dual_trials.py "$out/dual.csv" --strict
python -m unittest test_strict_peer
python stock_windows.py $firmware "$out/stock.csv"
~~~

[Evidence checks](../tests/test_strict_evidence.py) compare the checked-in results with the original traces. The optional browser test uses Playwright Chromium and runs with `python check_peer_ui.py build --strict`.
