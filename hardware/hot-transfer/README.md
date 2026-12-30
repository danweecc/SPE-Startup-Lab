# Can AUTO keep RF off moving transfer contacts?

[Follow-up with independent counter veto and recovery tests](../transfer-guard/README.md)

**Only under some conditions.** During ordinary unkey and a simulated RA14 trip, AUTO waited for a slow exciter. Sustained drive kept the transfer pair stationary. CPU1 reset, RF returning during travel and a false zero at the input detector defeated that protection.

[Per-profile results](matrix.csv) · [Test harness](../../c-lab/hot_transfer.py) · [RF paths](../RF-ROUTING.md) · [CPU2 qualification](../release-qualification/README.md)

## What happened

All 37 profiles showed the same pattern across 19 scenarios each. Of 703 deliberately selected trials, 185 had no movement, 185 had movement below the 1 mW comparison point, and 333 had RF at or above that point on at least one moving relay. That last group includes 296 K3 cases and 111 K15 cases, with 74 involving both. These counts describe test coverage and cannot estimate the probability of a field failure. The profiles share the same controller code and illustrative transfer hardware.

These are simulated times from the initiating event. K3 is the input transfer relay. K15 selects the filtered PA output or direct bypass. The labels and coil model come from the 2K-FA reference. Smaller models have no verified identical wiring or mechanical timings.

| Event and 10 W exciter response | Result |
|---|---|
| PTT released, RF stops immediately on inhibit | Both relays returned to bypass after RF disappeared. |
| PTT released, 12 ms latency then a 3 ms power decay constant | Input power dropped below 1 mW after about 41 ms. K3 moved around 63 ms, followed by K15 around 77 ms. |
| Same slow radio with 220 ms input peak hold | K3 waited about 1.35 seconds. The modeled detector dominated the delay. |
| PTT released, drive stays at 10 W or settles at 0.25 W | Neither relay moved during the respective 500 and 180 ms windows. |
| RA14 asserted under held PTT | With slow decay the pair returned after RF subsided. With continued drive both contacts held for 180 ms. |
| Continuous SPI loss while PTT held | Both contacts held for 180 ms with slow decay and with ignored inhibit. Link failure also prevented a confirmed mute. |
| CPU1 reset, immediate stop on inhibit | K3 moved after the source stopped. K15 retained its position. |
| CPU1 reset, slow or unresponsive exciter | Full 10 W available at K3 on release. |
| RF returns during K3 or K15 travel | The affected relay switched with 10 W available. |
| False zero on AN4 with 10 W sustained | Both relays switched with drive present, including with the RF counter enabled. |

The 1 mW comparison point is an analysis convention. No contact rating, arcing threshold or safe switching power has been established. A stationary relay under drive does not establish a safe load or safe PA dissipation.

## Why the cases differ

[CPU1 transfer sequencing](../../c-lab/relay_lock.c) waits for recent RF indications to clear, an acknowledged inhibit and CPU2's analog quiet report. It commands K3 back first and delays K15. [CPU2](../../c-lab/safety_link.h) can inhibit both transmitters but cannot hold CPU1's RD6 output through reset. The modeled reset drives RD6 low before CPU2 detects the missing renewals. Changing the interpretation of a floating pin alone cannot retain an actively low command. See [reset circuitry](../reset-retention/README.md).

In this reset fixture, CPU2 asserted both inhibits at about 2.5 ms. K3's first edge was about 7.865 ms after reset. Even a 2 ms exciter delay and 1 ms exponential power decay left roughly 0.35 W at the first edge. The same response with a 0.25 W floor left roughly 0.59 W. A different reset phase or relay changes these estimates. The [phase sweep](../release-qualification/expiry.csv) varies reset timing separately.

**A firmware gap is visible with an input detector fault.** The ADC interrupt in [local_board.h](../../c-lab/local_board.h) records activity from AN0, AN2 and AN4. Once PA bias is inhibited the forward indications fade. A false zero on AN4 then lets the transfer routine infer silence. [Route selection](../../c-lab/standby.c) checks counter activity in pickup mode, but the transfer routine has no equivalent veto. The pickup test supplies a CAT reference and continuing 7.100 MHz pulses. It checks that the final three completed counter windows contain edges.

A useful firmware change would require a quiet counter interval as well as quiet detectors before each transfer command in pickup mode. A separate response is needed when RF returns after the command. A software check before movement cannot guarantee silence throughout travel or bounce, and cannot preserve RD6 through a processor reset.

## Scope and reproduction

Run in the configured simulator environment from `c-lab` with assertions enabled.

~~~sh
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,graphics=True)"
python hot_transfer.py matrix.csv
~~~

* The [AUTO guests](../release-qualification/guests.sha256) run with independent clocks, register timing and input 1 already keyed. Each trial applies 10 W for 10 ms before the event and checks that the virtual CPU1 EEPROM finishes unchanged. The model assumes no independent CAT or ALC reduction. The first simultaneous inhibit starts the radio response.
* The [detector model](../../c-lab/auto_envelope.py) feeds the ADC scans. Most trials replace its AN4 peak hold with instantaneous quantized input voltage to expose the timing of the firmware. Only `peak` retains the peak hold. `blind` and `blind_pickup` force AN4 to zero from unkey. The latter enables counter pickup and seeds CAT via the simulated UART. Other cases use the fixture's ordinary frequency reference.
* `return` and `bypass` restore the source for 17 ms starting 1 ms after the respective release command. `reset_high` changes only the assumed level of an undriven RD6. The indication `RD6_not_high_ms` includes floating states.
* The [winding model](../../simulator/coil_driver.py) drives illustrative 3 ms mechanical release and 0.5 ms bounce. The harness samples controls every 0.5 ms and evaluates power at each modeled edge, including bounce. Decimal timestamps describe the model. The signal path uses a nominal tenfold PA power gain and a simplified bias envelope. K15 availability includes bypass drive once K3 returns. Stored energy, contact current, damage and radiation are outside the model.
* A blank edge or power field means no corresponding transition. Final contact bits 1 and 0 represent K3 and K15 respectively. A value of 3 means both stayed on the transmit path, 1 means K3 returned while K15 remained selected, and 0 means both returned. These trials cover the transfer pair, excluding antenna, filter and tuner bank contacts.
