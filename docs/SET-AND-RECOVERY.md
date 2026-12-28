# SET dependencies, LAB2 and EEPROM recovery

Use the [workspace setup](PERSISTENT-SETTINGS.md) first. All commands below run in c-lab. This is a simulator for the [31 registered production builds](FIRMWARE-REGISTER.md). It never contacts an amplifier. Keep private images and backups out of source control.

## Editing a complete target

Run `python settings.py gui station.sqlite`. Check both CAT inputs, then SET, Policy and the assignment tabs. Save and reopen after changing a switch mode to refresh the available ports. For a single transaction, put all dependent changes into one JSON file. For example, on a fresh build 7 workspace save this as target.json.

~~~json
{
  "set": {"bank":"A","port_index":3,"fan":2,"light":8,"contrast":6},
  "policy": {
    "A":{"mode":"REMOTE","tun":{"5":true}},
    "B":{"mode":"OFF","rx":{"2":"ONLY"}}
  },
  "antennas":[{"scope":"A","index":0,"slot":1,"port":5}],
  "selected":[{"scope":"A","index":0,"slot":1}]
}
~~~

~~~powershell
python settings.py preview station.sqlite target.json
python settings.py apply station.sqlite target.json
python settings.py show station.sqlite
~~~

The simulator resolves switch mode first, then TUN and RX, then both assignment grids and finally slot selection. The host encodes the requested fields. [Replacement CPU1](../c-lab/dependencies.c) resolves the rules in C, validates every row, then writes the staged SET result over virtual I2C on a disposable guest. The Python planner independently predicts the expected result after the guest runs. The host checks each bus write and the entire result before committing. The GUI checks for intervening edits. The CLI apply command recalculates against the current image.

* OFF, REMOTE, SO2R and COMBINER are mutually exclusive. Only OFF is available on fixed profiles. Visibility and reset behavior depend on the build.
* Each TUN entry is a boolean keyed by port number. Enabling tuning removes bypass from matching assignments. A requested bypass requires an assigned, non-tunable port. Changing a port defaults to no bypass.
* RX values are RTX, ONLY or ALSO where supported. Hidden RX edits are refused. A port set to ONLY cannot be explicitly selected for transmission. If the old selection becomes unavailable and a valid alternative exists, the first eligible slot wins. A row without an eligible slot has no automatic substitute. Check unassigned rows before using the result.
* Assignment indices start at zero. Slots start at one. Port 0 clears a slot. Swaps are validated together and a duplicate port in an edited row is rejected. Hidden ANT5/6 assignments are retained so the editor does not erase them on a mode change. Stock firmware can modify other rows during later saves.
* PORT uses a stored rate index 0 through 7. Fan uses 1 or 2 and also updates the fan bit on supported banked builds. ID 11 lacks this control. Light and contrast accept raw values 0 through 15 in this model. These ranges are simulator bounds. Physical response and every possible menu combination have not been validated.

## Stock firmware observations

The [first run](../evidence/policy-a.csv) and [second run](../evidence/policy-b.csv) contain 342 rows including unavailable actions. [The survey](../experiments/policy_scan.py) starts from a seeded virtual image, compares each edited SAVE with an unchanged SAVE from the same checkpoint, and records differences below 0x8130. The second run starts on B or input 2. An empty delta does not rule out a same-value write or a later side effect.

| Profiles by build ID | Policy and observed CONFIG behavior |
| --- | --- |
| 0, 1, 2, 3, 6, 7, 8, 15, 16, 17, 18, 19, 21, 22, 23, 25, 28, 30 | Separate A/B. Activating a switching mode exposes six ports, hides RX and clears the seeded RX-only setting on the affected bank. The editor clears RX-also as well where supported. |
| 12, 13, 14, 20, 29 | Separate A/B. Same visibility change. The seeded RX mask survived the immediate CONFIG save. Check again after subsequent operations. |
| 9, 11 | Four ports, no switching mode. ID 11 has shared TUN/RX with A/B assignments. ID 9 uses A/B policy. |
| 4, 5, 10 | 2K-FA, six ports, shared TUN/RX and modes, IN1/IN2 grids. COMBINER forces input 1 when starting on input 2. ID 5 uses 0xB1 for COMBINER, the others use 0xAE. |
| 24, 26, 27 | Earlier 2K-FA, six ports and shared policy without switching modes. ID 24 has ten rows per input at 0x8001. |

Use the literal policy key `shared` on 2K-FA and ID 11. RX-also is implemented for the first group except IDs 3, 21 and 30. See [policy.py](../c-lab/policy.py) for offsets and active-low masks. This models the observed interactions and adds conservative editing rules. It cannot predict every side effect of a real panel SAVE.

## Private full-image backup and recovery

~~~powershell
python settings.py backup station.sqlite before.spebackup
python settings.py verify station.sqlite before.spebackup
python settings.py restore station.sqlite before.spebackup --confirm HASH_FROM_VERIFY
~~~

Use a fresh filename. Inspect the current and target hashes and region counts first. Verification binds the confirmation to the exact archive and workspace revision. A different build or hardware identity is rejected. Factory, reserved and upper memory differences (including ATU) require the additional restore option `--protected`. **This replaces the entire virtual image, including any calibration and tuning differences.** Keep a separate current backup first. Ordinary settings edits cannot request this access.

[SPEEEP01](../c-lab/recovery.py) stores the build ID, source revision and package digest, 262144 CPU1 EEPROM bytes and a SHA-256 integrity check. This detects accidental damage. It does not authenticate the source or validate physical calibration. Only use trusted files. CPU2, application flash and bootloader are outside the backup.

## Startup checks and recovery

Run `python settings.py audit station.sqlite` for a read-only check without the original CPU2 package. The paired lab runs the same C check at startup and after every commit. It checks CAT tags, model and cable variants, baud indices, CI-V limits, switch conflicts, overlapping receive masks, COMBINER input, bypass, duplicate ports, selected slots and basic control ranges. It accepts unset optional controls. This is a consistency check on the known settings. It cannot verify calibration accuracy or identify every possible corrupt byte.

When **CHECK SETTINGS** appears, CPU1 inhibits the paired CAT configuration link. The LCD, editor and backup remain available. No automatic factory reset occurs. Download a backup, inspect the listed problems, then correct the affected fields or verify and restore a trusted same-build image. Apply mode and radio changes before editing newly exposed choices. Review again after each save. A non-serial radio can still leave serial configuration inactive after the checks pass. A damaged SQLite checksum is handled separately by the store, which refuses to open the image.

## Connect SPE-dash or the management client

~~~powershell
python ../fast_blocks.py
python settings_lab.py station.sqlite
~~~

Choose LAB in SPE-dash and connect to 127.0.0.1 port 17332. One client at a time. The replacement C guest handles STATUS (90 hex), LCD (80), INPUT (01), DISPLAY (0C) and acknowledgement (81) over the simulated UART. This example uses replacement CPU2. Append the matching private package path for original CPU2. Status includes simulated fields. INPUT and DISPLAY are runtime controls. The pair stays in standby with no PA permission. Unsupported serial CAT configurations disable paired serial setup. No physical USB device is opened.

### Direct dashboard editor

On the same computer as the simulator, choose **LAB CPU1 SETTINGS** in the updated SPE-dash dashboard while LAB is connected, or open [the local editor](http://127.0.0.1:17333/). The link is for the replacement lab only. The stock bridge does not serve this page. Normal STATUS and LCD polling can continue on 17332. The page uses a separate loopback service with host and origin checks, served by `settings_lab.py`. Use `--web-port 0` to disable it or open the chosen port manually if changed. A remote browser's loopback points to that browser's own computer.

1. Start with read-only inspection. Restart with `--write` for edits. Download a backup first.
2. Choose the radio, cable and mode. Preview the proposed patch, resulting policy and write addresses. Apply and wait for the revision to refresh.
3. Edit the newly visible controls, including CI-V, baud, tuning, receive policy and both grids. Use a single preview for a slot swap. Reload discards pending form changes.
4. For recovery use **Verify and review** before **Restore image**. The same identity, protected-region and stale-revision checks apply as on the CLI.

### Replacement LCD menu

Use the virtual keys on this page or send simulated UART key codes. SET (0x11) opens the field list. LEFT (0x0F) and RIGHT (0x10) move between fields. SET starts editing, arrows change the value, SET opens the save prompt and another SET confirms. DISPLAY (0x0C) cancels an edit or leaves the list. This menu saves one field at a time. Use the dashboard for changes that must be made together. A successful commit restarts the pair.

This is an original editor with build-specific choices. Its layout and DISPLAY behavior differ from the stock amplifier. [CPU1](../c-lab/menu.c) builds the fields from compiled profiles, handles confirmation and writes the virtual EEPROM. The host persists the resulting image. See [the two replacement guests](REPLACEMENT-PAIR.md) for the live display and test controls. This remains simulator-only firmware.

### Python management client

Disconnect SPE-dash before using the Python client. Management defaults to read-only. Restart the server with `--write` to allow apply and restore. Only enable `--write --protected` for deliberate full recovery. Any local process can connect, so use a trusted machine. Successful changes restart the virtual pair. Restart the server if another editor changes the workspace.

~~~python
from settings_lab import Client
with Client() as c:
    original = c.backup()
    patch = {"set": {"beep": True}}
    preview = c.call("preview", patch=patch)
    print(preview["writes"])
    if input("Apply? ") == "yes":
        c.call("apply", patch=patch, generation=preview["generation"])
        info = c.upload(original)
        print(info["regions"])
        if input("Restore original? ") == "yes":
            c.call("restore", confirmation=info["confirmation"])
~~~

LAB2 transports guest UART bytes on tag 1 and simulated time on 4. Tags 64 and 65 carry continuation and final JSON fragments for the [local client](../c-lab/settings_lab.py). Backup blocks use up to 8192 bytes before base64 encoding. These extensions belong to the simulator. They are unavailable on vendor USB. The local dashboard uses the same settings transactions via HTTP.

## Reproduce

~~~powershell
python -m unittest test_settings test_policy test_cpu1 test_c test_virtual_config
python test_lab_settings.py D:/private/library
cd ..
python experiments/policy_scan.py D:/private/library new-a.csv
python experiments/policy_scan.py D:/private/library new-b.csv --bank-b
~~~

Run `python test_lab_settings.py --replacement` without any SPE package. The original-peer comparison uses native acceleration and matching private firmware. It checks STATUS and LCD checksums, preview isolation, CAT and SET changes, stale revision rejection and exact full-image recovery. The loopback test also changes BEEP and CAT2 baud with LCD keys and restores through the dashboard API. The CPU1 tests cover invalid startup images, final-row rejection before writes and complete grid replacements.
