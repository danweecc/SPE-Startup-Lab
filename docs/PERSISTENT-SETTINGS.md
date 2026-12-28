# Persistent EEPROM and replacement CPU1 settings

[Run both replacement PIC32s without an SPE package](REPLACEMENT-PAIR.md) and try CAT, live measurements and standby switching across all 31 profiles.

[SET dependencies, LAB2 connection and full EEPROM recovery](SET-AND-RECOVERY.md) cover the 31 production builds in the development branch.

The panel and replacement CPU1 can share a private SQLite workspace. This is an offline simulator feature. No cable, amplifier or SPE-dash server is needed. There is no serial writer, hardware updater or vendor firmware in the workspace.

## Start with the graphical editor

Run from the Startup Lab folder with Python 3.12 and Tk. Use the [build ID from the inventory](FIRMWARE-REGISTER.md). ID 7 is the June 2026 1.3K-FA. The compiler runs locally.

~~~powershell
python -m pip install -r requirements.txt
cd c-lab
python -m pip install --target .tools -r requirements.txt
python settings.py init station.sqlite 7
python settings.py gui station.sqlite
~~~

The first command that initializes a workspace creates a synthetic 256 KiB EEPROM with two Icom inputs at 9600 baud. For an existing full simulation image, use `python settings.py init copy.sqlite 7 --seed station.eep` instead. Choose the same ID that generated the image. A raw dump cannot establish its build. The seed is read only and initialization refuses an existing workspace.

1. In CAT, each input has its own radio, model, cable or polling option, baud and CI-V controls. Select a complete combination from that build's options. An unavailable selector is disabled. CI-V accepts DISABLED or 01h through the build's maximum of AFh or BFh where supported.
2. SET exposes BEEP, START and temperature bits. Banked units offer bank A/B. SET also includes PORT, light, contrast and fan where supported. The editor shows stored bits rather than inferring a physical operating mode. START never grants PA permission in replacement CPU1.
3. The assignment tabs show zero-based table indices, not universal band names. Slots are numbered from one. Banked profiles have two slots per row. The 2K-FA has three slots per input and uses a different grid in the 2011 build. A star marks bypass. These controls edit the encoded port and bypass bits. Use Policy for switch mode and per-port TUN and RX options. Preview includes dependent changes and rejects conflicting selections.
4. Preview the proposed byte changes and confirm to save. Cancel leaves the workspace alone. Reopen the editor with the same filename. No initialization is needed on restart.

## Stock panel and replacement peer test

From c-lab, with a matching local firmware package, run one program at a time.

~~~powershell
python ../fast_blocks.py
python settings.py run station.sqlite "D:/private/08_06_26_A_V3.pk2"
python ../panel.py "D:/private/08_06_26_A_V3.pk2" --eeprom station.sqlite
~~~

The **run** command connects replacement CPU1 to an unmodified virtual CPU2. CPU1 derives the two configuration words from saved EEPROM and sends them with a standby selection. This harness injects Icom CI-V broadcasts on the two simulated UARTs, checks PTT and deliberately interrupts SPI. With the default fixture expect 14250 and 7100 kHz, initial fault 0 and latched fault 1 after interruption. Other radios may ignore CI-V. The harness requires two supported serial choices. NONE, SPE and BAND DATA can be stored but cannot use this serial test. Reported frequencies do not verify physical baud timing.

**The panel runs both original applications.** It resumes the EEPROM on startup. Memory > Commit EEPROM records a snapshot. Normal close also saves. A new filename starts with the panel's ordinary fixture. Omit --eeprom for the original disposable behaviour. The panel does not resume processor RAM or synthesize a front-panel OFF command. Use Save state for a full simulator checkpoint.

Original firmware may itself write settings, calibration or tuning memories during startup, OFF and tuning. The replacement editor's write restrictions apply only to editor transactions. Use a separate copy for stock experiments. Stock panel commits include the whole current CPU1 EEPROM, including manual changes and loads. A concurrent update to a workspace prevents a stale editor or panel from overwriting it. A persistent session is bound to one build. Use a separate workspace for another firmware.

## Repeatable edits

Use `python settings.py choices station.sqlite` for exact model and option strings and `python settings.py show station.sqlite` for current settings. Save this example for build 7 as changes.json.

~~~json
{
  "cat1": {"radio":"ICOM","baud":9600,"civ":"DISABLED"},
  "cat2": {"radio":"ICOM","baud":19200,"civ":75},
  "set": {"beep":true,"bank":"B"},
  "antennas": [{"scope":"B","index":1,"slot":1,"port":4,"bypass":false}]
}
~~~

Numeric CI-V values are decimal. 75 means 4Bh. For 2K use IN1 or IN2 instead of A or B and omit bank. Omitting bypass preserves the bit on an unchanged non-tunable port. Reassignment or enabling tuning clears it. Use true or false for beep, start_bit, temperature_bit and fan_bit. The JSON preview and apply commands each read the latest workspace. The GUI additionally checks that the revision still matches its preview.

~~~powershell
python settings.py preview station.sqlite changes.json
python settings.py apply station.sqlite changes.json
python settings.py export station.sqlite current.eep
python settings.py export station.sqlite initial.eep --original
~~~

Export refuses to replace a file. The original is the first workspace snapshot, which may be an erased fixture if the panel created it. Use a new workspace seeded from an export to branch a test.

## Preservation and checks

[settings.c](../c-lab/settings.c) runs in the MIPS guest and writes through the virtual I2C bus. CPU1 resolves SET dependencies in C. The host validates selections from the per-build CAT catalogue, checks every logged write against the requested bit masks and compares the entire candidate image against its independent prediction. Inactive model and rate bytes are preserved. The factory, calibration and ATU regions are excluded from the guest editor. No-op saves produce no EEPROM writes. Only the final validated image enters the SQLite transaction. The store retains generation zero, the latest and its predecessor. Checksums detect damage but do not authenticate a workspace. Keep private backups.

[216 SPI word comparisons](../c-lab/settings-words.csv) matched the original CPU1 using identical saved CAT blocks across 31 builds. The five 2026 cable-mode profiles produced 0x0300FF for explicitly saved Icom defaults instead of the prior erased-startup fixture's 0x0380FF. [All 31 paired trials](../c-lab/settings-pair.csv) returned both frequencies. These are simulation observations, not hardware certification.

Run `python -m unittest test_settings test_policy test_c test_virtual_config` in c-lab. For the paired tests, build native acceleration and supply a private library with the matching 31 package filenames. Use new output names.

~~~powershell
python check_saved.py D:/private/library my-words.csv
python watch_pair.py D:/private/library my-pairs.csv
~~~

The older 48-byte journal in virtual_config.py remains a historical test. The new persistent snapshots store the full CPU1 image. The standalone two-demo-CPU program in run.py still uses its own synthetic scratch EEPROM.
