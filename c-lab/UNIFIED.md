# Unified replacement CPU1 and CPU2

[Cooperative shutdown and paired warm restart in the replacement firmware](COOPERATIVE-POWER.md)

[Protection interrupts and event history](INTERRUPTS.md) | [RF model and switching interlocks](RF-PATH.md) | [Switch timing, protection lines, manual tuning and ANT persistence](SWITCH-37.md) | [Paired replay results, PA model, fault tests and protocol additions](REPLAY.md)

This experiment runs two replacement MIPS programs continuously on the simulated PIC32s. Each of the 37 profiles supplies settings, identity checks, frequency windows and memory layout. No vendor image is required. The 1K-FA uses a different architecture and is outside this experiment.

**Simulator only.** Both virtual PA permissions stay clear, even in TX. Never load the binaries onto a board. The register map, protection limits, synthetic EEPROM, relay timing, power and SWR readings are experimental. Use disposable workspaces. Keep the loopback services private to the test computer.

## Start the lab

From the Startup Lab repository root, with Python 3.12 and the [local build dependencies](../docs/PERSISTENT-SETTINGS.md), run the following once.

~~~powershell
python -m pip install -r requirements.txt
python fast_blocks.py
cd c-lab
python -m pip install --target .tools -r requirements.txt
python unified.py demo.db --new 6 --write
~~~

Profile 6 is the 08_06_26_A_T Taurus. Profile 7 is the June 2026 1.3K-FA. Print the full index from c-lab with this command.

~~~powershell
python -c "from unified import catalog; print(*enumerate(x['name'] for x in catalog()), sep='\n')"
~~~

Stop with Ctrl+C. Reopen with `python unified.py demo.db --write` to retain changes. Omit `--write` for inspection. Starting a search that can save a match requires write access. The previous standalone settings and tuner fixtures remain available.

1. Open [the simulator panel](http://127.0.0.1:17333/). Expand **Simulated inputs**. Enter 14050 kHz, clear PTT, leave detector power at zero and click **Set virtual inputs**. Wait for STANDBY.
2. Select **LAB** in SPE-dash on the same computer. For short searches set the test server configuration to `{"pollMs":{"standby":75,"tx":50}}` before starting it. The default one-second standby poll can miss the entire simulated carrier and report cancellation despite a saved match.
3. Click **Tune & save virtual memory**. The tuner supplies its own 10 W simulated stimulus and samples the changing network. Monitor the lamp, saved revision and SWR. The last SWR seen by SPE-dash depends on polling time.
4. Use **GO OPERATE** in SPE-dash. Check PTT on the panel and apply the inputs. TX is a display and protocol state only. Change frequency to 7100 kHz while keyed. HOLD keeps relay commands unchanged. Release PTT and clear detector power to let switching settle. Re-key only after OPERATE returns.
5. Return to standby. Try editing CAT or SET, then revisit 14050 kHz. The saved match survives settings changes and a restart. OFF is a logical shutdown. Reset after OFF or FAULT creates a fresh pair using the same workspace.

## What runs where

* CPU1 handles configuration, menu keys, frequency selection, relay commands, the scalar search, LCD, remote replies and interlocks. Settings reloads leave the processors running. CPU2 parses the two virtual CAT streams and sends frequency, PTT and health over SPI. The replacement peer reports health every 2.5 ms. Unified CPU1 latches a link fault after more than 10 ms without a report once synchronized. This is a simulator design choice. Loss within that detection interval can still go undetected.
* The selected input supplies CAT when the synthetic RF gate is disabled. A nonzero counter takes priority. Gate length is 8 or 4 ms according to rf-clocks.csv. Missing rows use 4 ms, with odd kHz rounded down to an even value. The host supplies edge counts. No physical divider waveform is simulated.
* For counter readings CPU1 holds a selector within its valid hysteresis interval. For CAT it selects the nominal window. Changing input or bank discards the old hold. Scope is the bank on smaller units and the input on the 2K-FA. The ATU record also depends on antenna and selector. An invalid route inhibits the search. A change of frequency, carrier loss, PTT, another TUNE, shutdown or a latched fault interrupts an active search.
* Python models the detector, load, contact delays and persistent SQLite EEPROM. The default load is approximately 82.81 + j27.41 ohms. The host checks the selected address, settled relay values, revision and unchanged bytes outside the three-byte record before checkpointing a search. Direct editing uses the host management interface. There is no physical USB device, updater or accessory power simulation in this mode.

## Serial and management interfaces

The local LAB2 TCP transport at 127.0.0.1 port 17332 carries serial bytes to the virtual UART. The client sends SPELAB2 followed by a newline and receives LAB2. Tag 1 carries UART traffic. Tags 2 and 3 record DTR and RTS. Tag 4 carries simulation timing. The control lines do not switch power. STATUS (0x90), LCD (0x80), input and serial reports, synthetic power-table export and the [front-panel command set](REPLAY.md) are supported. A key acknowledgement confirms receipt. Check the state separately. Full vendor protocol parity is untested.

Management uses separate framed JSON messages on tags 64 and 65. Disconnect SPE-dash before using this client because the server accepts one LAB client at a time. The web panel can stay open. Example for the default profile with a settled route from c-lab:

~~~python
from settings_lab import Client

with Client() as c:
    state = c.call("lab")
    print(state)
    print(c.call("show"))
    if state["mode"] == "STANDBY":
        route = {k: state[k] for k in ("scope", "antenna", "slot")}
        result = c.call("atu_read", **route)
        print(result)
        # Optional example on a disposable writable workspace only
        # c.call("atu_store", **route, generation=result["generation"], record=[15, 311, 1])
~~~

Scope is 0 or 1. Antenna is 1 through 6. Slot is a profile selector. Direct access can address dormant memories, so use the active route for a live test. Record fields are L (0..127), C (0..1023) and capacitor side (0 or 1). An unused or invalid record reads as None. Writes require current generation and idle writable standby. The commands lab, stimulus, control, atu_read and atu_store are private simulator extensions. Existing show, preview, apply, backup, verify and restore remain available. See [settings and recovery](../docs/SET-AND-RECOVERY.md).

## Reproduce the tests

~~~powershell
python -m unittest test_unified test_c test_fit test_dynamic test_standby test_supervisor
python continuous_test.py sessions.csv 12 4
python -c "from continuous_test import run; print(run((6,180)))"
~~~

The last argument of continuous_test.py is the worker count. The matrix uses synthetic EEPROMs and the same controlled load on each profile. Each session receives two Icom replies, switches inputs, tunes, saves a menu change and exercises repeated recalls, TX interlocks, retuning interruptions, a thermal trip, reset and OFF. The focused tests add carrier loss, supply and GPIO faults, SPI interruption, stale writes, invalid values and read-only operation. These runs compare replacement firmware across profiles. They do not establish equivalence with original SPE code.

For the optional Windows browser test, build the local SPE-dash server, install Playwright and Edge, create an output folder and leave port 17332 free. Run `python check_unified_ui.py ../../../server/target/debug/spe-server.exe OUTPUT_FOLDER`. It uses a temporary server configuration and exposes only LAB in the browser port list.
