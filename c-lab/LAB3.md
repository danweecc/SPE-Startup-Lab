# Replacement CPU1 state, graphics and configuration

For the CPU1 serial configuration protocol, subscriptions, dashboard and test timings see [Serial configuration and ATU transfers](SERIAL-CONFIG.md). The older host-only backup tool below remains available.

This experiment runs on the local dual-PIC32 simulator. No physical port, amplifier firmware upload or vendor package is required. Use the replacement pair and the SPE-dash server from the same checkout. The commands below assume an existing Startup Lab C development environment. Start in tools/startup-lab/c-lab.

## Try the graphical panel and SPE-dash

~~~powershell
cargo build --offline --manifest-path ../../../server/Cargo.toml
python unified.py example.db --new 6 --write --graphics
~~~

Use a fresh file for --new. Omit --new 6 to reopen it. Profile 6 is the 1.5K-FA Taurus 08_06_26_A_T profile. Omit --write to disable edits. Open http://127.0.0.1:17333 and set the simulated counter to 14050 kHz. Wait for STANDBY. The canvas displays completed CPU1 frames. The text panel below it still supports menu navigation.

Start the server from a second terminal in the same directory.

~~~powershell
$env:SPE_LAB_TELEMETRY = "1"
../../../server/target/debug/spe-server.exe --serial LAB
~~~

Open the dashboard URL printed by the server. For legacy LAB2, start the server with SPE_LAB_TELEMETRY set to 0. Only the LAB transport opts into LAB3. An incompatible bridge fails the handshake. There is no automatic probe of a USB or COM port.

The C renderer freezes a copy of Operating and draws one scan line per foreground pass. A complete frame takes 64 passes, nominally 32 simulated milliseconds. Two 1,920-byte buffers hold 240 by 64 pixels each, MSB first. Only the completed buffer is displayed. Local canvas refresh is slower. The legacy text view and 371-byte LCD response remain available independently of the graphical panel. This compatibility view does not replicate every vendor screen or glyph. The old Term app has not been tested.

## Export and restore all modeled user settings

Disconnect the SPE-dash server first. The simulated bridge accepts one client. Leave unified.py running. Use a separate terminal in c-lab.

~~~powershell
python state_backup.py export before.json
python state_backup.py preview before.json
python state_backup.py restore before.json --confirmation TOKEN_FROM_PREVIEW
~~~

Export refuses to overwrite an existing file. Store it privately. Make changes with the lab's normal settings controls or by tuning, then run preview again. Check the source and destination generations, changed sections, atu_changed and atu_cleared. A null entry in the source **clears the corresponding memory**. To keep current tuning, use the existing partial settings editor instead of a complete restore.

Restore requires a writable simulator, clear PTT, idle STANDBY, no pending EEPROM changes, the same build and hardware identity and a confirmation bound to both the snapshot and the current destination. A stale preview fails. The management service assembles the entire target before checkpointing a single version of the virtual EEPROM, reloads and compares the complete result. Readback detects a mismatch after commit. It does not automatically roll back a committed version. Keep a separate backup first.

The local management channel uses LAB2 tags 64 and 65 and JSON with base64 chunks of at most 8192 decoded bytes. It runs on the host and never sends EEPROM addresses over the guest UART. Use config_export and read, or begin, append, config_preview and config_restore. The existing show, choices, preview and apply operations support targeted CAT and SET edits. atu_read and atu_store use scope (0 or 1), antenna (1 through 6) and the **slot ID**, with generation and record for store. The checksum is an integrity check, not authentication. Only restore trusted unmodified files.

### lab-settings-1

* The document identifies the profile, firmware digest, hardware identity byte and source generation. cat1 and cat2 include the radio, model, option, baud and CI-V where applicable. flags, controls, bank, assignments and policy describe the profile-specific SET state.
* packed carries masked settings bytes, including inactive choices and values that cannot be represented by the visible controls. The destination derives its own masks. It reconstructs the document to check consistency. This is an exact same-profile round trip, not a cross-version migration or a validator for arbitrary hand-edited combinations.
* atu is ordered by scopes, then antenna 1 through 6, then ascending unique slots. For zero-based scope g and antenna a numbered from 1, the array index is ((g * 6 + a - 1) * len(slots)) + slots.index(slot_id). Scope means IN1 and IN2 for 2K profiles, A and B elsewhere. Hidden ports are retained. Multiple frequencies can share a slot.
* Each record is null for erased memory or [inductance code 0..127, capacitance code 0..1023, capacitor placement bit 0..1]. These are relay codes. An unrecognized encoding aborts export instead of silently erasing it.
* Factory calibration, service history, identity, unknown bytes and unrelated upper memory are outside this write set. A full virtual EEPROM recovery image remains a separate operation.

## Binary UART protocol v1

The loopback bridge negotiates SPELAB3 followed by LF, with LAB3 as the reply and the same clock framing as LAB2. The simulator enables the guest telemetry and graphics switches. Send one request at a time using 55 55 55 01 OP OP in hex.

| OP | Requested fields |
|---|---|
| A0 | Force a complete 22-field snapshot |
| A1 | Changes to the full set since the previous sample |
| A2 | Changes to preset mask 0x38c874 |

The first request, a preset change or at least 1000 simulated ms since the last full response forces a complete response for the selected set. A0 through A2 are polled. A3 and A4 start and stop an optional subscription. Consult the simulator protection history for transient events between samples.

All integers use little endian. Bytes 0..1 are ASCII SP, byte 2 version 1, byte 3 kind 1 full or 2 delta, bytes 4..5 payload length. Three unsigned 32-bit words follow for nonzero session, sequence and sample ms. Payload begins at byte 18 with 32-bit present and valid masks, followed by present values in increasing bit order. Validity applies even to omitted fields. End with CRC-16/CCITT-FALSE over all preceding bytes, polynomial 0x1021, initial 0xffff, no reflection or final XOR, low byte first.

| Bits | Width each | Ordered values |
|---|---|---|
| 0-3 | 4 | Hz from kHz source, model ASCII packed low first, faults, virtual generation |
| 4-10 | 2 | W, ATU SWR x100, antenna SWR x100, decivolts, deciamps, degrees C, capacitor code |
| 11-21 | 1 | mode, band code plus one (0 unknown), antenna, input, bank, power index, ATU enabled, protection bits, inductor code, mute, profile ID |

Modes in order from zero are STARTING, STANDBY, OPERATE, TX, TUNING, OFF, FAULT, HOLD and MENU. Input is 1 or 2. Power is 0 LOW, 1 MID or 2 MAX. Trip bit 0 is input drive and bit 1 is SWR. SWR is invalid without output power. Full frames are 69 bytes and unchanged replies are 28 bytes before bridge framing.

The Rust LAB adapter replaces STATUS requests with A0 or A1, validates sequence and CRC, then translates the common fields into the existing dashboard STATUS model. It requests a full sample on the next poll after a gap, corrupt frame or reset. Other commands still use the legacy path. The separate LAB3 settings page implements the serial backup and restore flow.

## Reproduction

~~~powershell
python -c "from build import build;build(True)"
python check_state.py
python -m unittest test_state
cargo test --offline --manifest-path ../../../core/Cargo.toml --lib
$env:SPE_LAB_TELEMETRY = "1"
New-Item -ItemType Directory -Force results
python check_unified_ui.py ../../../server/target/debug/spe-server.exe results serial
~~~

Stop the interactive bridge before the graphical test. It uses a temporary workspace, Edge and Playwright. Repeat with the environment switch set to 0 for the legacy baseline.

The profile matrix runs replacement code against 37 layouts, not 37 unmodified SPE programs. It changes both CAT rates, beep, light and contrast, seeds alternate antenna assignments directly in the test image, changes every mapped ATU position and verifies the complete restored image including an unrelated byte deliberately changed after export. This exercises the restore path independently of whether a menu permits a particular antenna assignment. Thirty-five layouts have 1,848 positions, profile 24 has 1,608 and profile 25 has 2,052. The graphical run uses profile 6 with concurrent CAT traffic, tuning, transmit and injected faults. Timing depends on the host and is not a real-time guarantee.
