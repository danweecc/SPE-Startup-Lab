# LAB3 serial configuration and ATU transfers

**Update** See [CPU1 journal, current timings and standby RF](JOURNAL.md) for the timed implementation and operation 6. The timing table and host checkpoint description below document the earlier baseline.

This is an experiment with the replacement CPU1 and CPU2 in Startup Lab. No physical port, vendor package, RF or firmware flashing is involved. The 37 profiles supply hardware and firmware layout data. Stock SPE firmware does not implement these commands.

## Run SPE-dash

From tools/startup-lab/c-lab with the existing development tools installed, build the server and start a disposable replacement pair.

~~~powershell
cargo build --offline --manifest-path ../../../server/Cargo.toml
python unified.py demo.db --new 6 --write --graphics
~~~

Use a new filename. For an existing workspace omit --new 6. To disable edits omit --write. Open http://127.0.0.1:17333 and set the frequency to 14050 kHz. Wait for STANDBY. In a second terminal in the same directory run

~~~powershell
$env:SPE_LAB_TELEMETRY="1"
$env:SPE_LAB_PUSH="1"
../../../server/target/debug/spe-server.exe --serial LAB --host 127.0.0.1 --port 17880
~~~

Visit http://127.0.0.1:17880/lab3.html or use the LAB3 link on the amplifier settings page. The server enables the endpoint only with LAB, LAB3 telemetry and IPv4 loopback selected. Use default virtual UART and panel ports 17332 and 17333.

1. Click **Read from CPU1**, then **Download JSON**. Store the original privately.
2. Select CAT and SET, an advanced settings patch, a single memory or a saved file. The advanced patch uses settings.py syntax. For example, {"cat2":{"baud":4800},"set":{"beep":true}} changes two settings. A raw control value of 255 can indicate an uninitialized simulated field.
3. For a memory, choose scope, antenna and slot. The displayed kHz value is the start of the first mapped range for that slot. Multiple frequencies can share a slot. L is 0 to 127, C is 0 to 1023 and the side bit is 0 or 1. These are relay codes.
4. **Compare with CPU1** reads the target again and lists changed sections, up to 20 changed setting values, affected memories and clears. **An empty source memory clears the destination.** Choose a narrower restore to retain other memories.
5. Use **Apply and verify**. The server recomputes the comparison and requires the same live session, revision, source state and desired result. It checks a fresh serial readback. After any ambiguous error read again before retrying.

The UI delegates one exclusive UART operation at a time to the local bridge over its loopback HTTP service. CPU1 performs record access. The bridge temporarily pauses push traffic, drains prior responses and serializes local configuration frames against dashboard traffic. Ordinary dashboard updates may pause. This is a simulator integration, not a standalone USB implementation.

## Direct client

Disconnect SPE-dash before using this independent client. Leave unified.py running. The CLI uses only LAB3 tag 1 UART frames and ignores tag 4 clock messages. It never uses the LAB2 host EEPROM management commands.

~~~powershell
python serial_config.py export before.json
python serial_config.py preview before.json
python serial_config.py restore before.json --confirmation TOKEN_FROM_PREVIEW
~~~

Use the same optional --selection JSON on preview and restore. Examples include {"settings":true}, {"atu":true}, {"band":20}, {"scope":0,"antenna":1} and {"scope":1,"antenna":6,"slot":74}. Scope 0 and 1 mean inputs 1 and 2 on the 2K, banks A and B elsewhere. Omit selection for the complete backup. Use only trusted files with the same profile and identity. This is not a migration tool. The [JSON schema and telemetry fields](LAB3.md) are shared with the earlier host-only utility.

## What the two ends do

* The client converts the binary stream into JSON, resolves edits through existing settings logic, checks compatibility, previews and confirms. The scratch image used by the codec contains only received data and placeholders. It is never written to the workspace.
* Replacement CPU1 parses the UART, selects the compiled record map, reads the virtual I2C bus, validates record boundaries, write masks, ATU encoding and checksums, stages data, checks standby conditions and writes changed bytes with readback. The C service processes up to eight logical bytes per foreground pass. Neither EEPROM updates nor rendering runs inside the interrupt handler.
* The emulator makes a durable checkpoint after successful guest verification. It restores the previous image on an aborted commit. The guest has no real EEPROM journal. Physical write-cycle delays, power-loss atomicity and flash recovery remain unverified. The simulator uses 6,656 bytes of staging RAM at 0xa0004400. It uses the simulated board to report write permission and physical PTT state.
* The wire protocol is trusted and local. CRC detects transmission errors. It does not authenticate a sender. The C masks isolate documented user fields, while radio choices and cross-setting semantics still rely on the trusted editor. Never use arbitrary packed bytes as a settings patch. Calibration, hardware identity, service history and reserved EEPROM are outside the intended transfer set.

## Wire format v1

All multibyte fields are little endian. After the SPELAB3 handshake, send a UART request beginning 55 55 55 B0 in hex followed by a one-byte body length including the trailing CRC. The body is 16 to 76 bytes. The response starts 53 43 01 followed by a one-byte body length. CRC-16/CCITT-FALSE covers the body excluding the final CRC itself, initial FFFF, polynomial 1021, no reflection or final XOR, low byte first.

| Body offset | Request | Response |
|---|---|---|
| 0 | operation | echoed operation |
| 1 | version 1 | result |
| 2, 3 | profile and identity | current profile and identity |
| 4 to 7 | session | session |
| 8 to 11 | destination revision | current revision |
| 12 to 13 | logical offset | echoed offset |
| 14 to 15 | start of data or CRC | total logical size |
| 16 onward | remaining data or CRC | response data then CRC |

| Operation | Meaning |
|---|---|
| 0 | Discover with zero key. Returns the user settings length as u16. |
| 1 | Read up to 60 logical bytes at offset. Pin the key for every block. |
| 2 | Begin whole upload at offset zero with no data. Alternatively specify the first aligned ATU record and a u16 length divisible by three. |
| 3 | Stage the next 1 to 60 bytes. Offsets must be consecutive. |
| 4 | Commit at the exclusive end offset with a u16 CRC over all staged bytes. Wait for the persistence result. |
| 5 | Cancel staging before commit. |

Results 0 through 6 mean success, CRC failure, stale key, denied, ordering error, invalid record and commit failure. After two simulated seconds without a staging block, start over. Disconnection or reset invalidates staged data. A lost final acknowledgement can follow a successful checkpoint. Re-read the target.

Offsets index a profile-specific logical stream. They are never physical EEPROM addresses. The stream starts with the masked bytes from serial_layout.py, then three-byte records ordered by scope, antenna 1 through 6 and sorted unique slot ID. Each record holds L, low C and a byte with high C in bits 0 and 1 and placement in bit 6. FF FF FF means empty. A single changed memory can be uploaded as three bytes. For noncontiguous ATU changes the client sends the spanning interval, preserving intervening values. A settings edit uses the full stream. Verification reads the complete stream in both cases.

## Push telemetry and display

A3 subscribes and forces a full state. A4 stops the subscription and returns a full state. Use the existing six-byte LAB3 request format. Leave SPE_LAB_PUSH unset for polling. The guest emits a full refresh at least every simulated second during an active subscription, with periodic deltas every 50 ms in TX or tuning and 100 ms otherwise. Fault or trip changes trigger an immediate foreground sample. Selected state changes are coalesced with a 10 ms minimum interval. The final tuning reading is sampled before carrier release. Sequence or CRC failures trigger resubscription. This is state telemetry, not a guaranteed event log.

The graphical LCD switches between receive, transmit, tuning, protection and menu views. Menu lines are decoded from the replacement text buffer. Legacy display requests remain available.

## Reproduce the tests

Build the replacement guests first. Stop any interactive simulator before the browser checks.

~~~powershell
python -c "from build import build;build(True)"
python check_transfer.py
python -m unittest test_transfer test_state
New-Item -ItemType Directory -Force results
python check_unified_ui.py ../../../server/target/debug/spe-server.exe results config
python check_unified_ui.py ../../../server/target/debug/spe-server.exe results serial
~~~

The 115200-baud matrix changes both CAT rates, settings, antenna assignments in both scopes and every ATU memory. The comparison checks the complete virtual EEPROM, including an unrelated byte changed after backup. An erased source memory exercises clearing. The matrix uses the simulated UART directly. Separate loopback socket and browser tests exercise the transport and UI on representative profiles.

| Layout | Count | Positions each | Read ms | Upload and full readback ms |
|---|---:|---:|---:|---:|
| 17_05_11_A.pk1 | 1 | 1608 | 739.5 | 1822.5 |
| Other 1848-position layouts | 35 | 1848 | 848 to 849.5 | 2088.5 to 2092.5 |
| 08_06_26_A_T.pk5 | 1 | 2052 | 944 | 2324.5 |

All 37 round trips passed, covering 68,340 positions. These are simulated durations. Upload timing excludes the separate preview, human confirmation, file operations and browser refresh. The dashboard test changes CAT2 and beep, writes a single memory, then restores a downloaded backup and checks byte equality. The interruption tests include malformed packets, invalid sequence, stale session, read-only mode, partial-range alignment, CRC failure and PTT during a commit.
