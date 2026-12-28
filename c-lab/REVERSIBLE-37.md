# Reversible U3 journal and CAT power tables

See the [bounded original power-table tests](../hardware/STOCK-FIRMWARE-ISSUES.md) and [full EEPROM snapshot instructions](../hardware/SAVE-TIMING.md#full-eeprom-snapshots-and-rollback).

Simulator only. Use the original 37-build catalog. All addresses are hexadecimal unless specified. This study follows [the original U2/U3 census](INSIDE-37.md). No stock image was altered or installed on hardware.

## Try it on an offline workspace

Close other writers. Keep the source workspace independently. Run in c-lab using the existing build environment. Each output path must be new.

~~~text
python unified.py original.sqlite --new 7 --graphics
~~~

Close that simulator. An existing clean, external-journal simulator workspace can also serve as the source. The following creates a separate branch of its current state.

~~~text
python stock_copy.py original.sqlite experiment.sqlite --internal-clone
python unified.py experiment.sqlite --write --dark
~~~

Open the loopback web address printed by Unified. Toggle **Dark LCD** to switch the graphical display. The panel checkbox acts per session. [Replacement settings](EXCITER-37.md) can also store the startup preference separately. Use --graphics for a light start. CPU1 samples polarity at frame start and inverts the complete scan line after rendering. No EEPROM write is involved. In **Read-only memory inspector**, select assignments, an ATU antenna, raw CAT power rows or calibration and click **Read saved values**. Calibration shows predicted startup values, not live measurements. Unused slots may appear. The asterisk on an antenna port is the stored flag.

After making changes, close the lab and create either or both stock copies.

~~~text
python stock_copy.py experiment.sqlite exact.sqlite
python stock_copy.py experiment.sqlite compatible.sqlite --compatible
~~~

* Exact copies the verified generation-zero image from the experiment. That is the current source image as it stood when cloned. It discards all later edits.
* Compatible starts from that same baseline and reapplies the existing build-specific SET and CAT bit masks and mapped ATU records. It restores the original journal area, factory data, service bytes, unknown bytes and CAT power tables. It does not migrate between builds or promise compatibility with arbitrary invalid user settings. Both paths check identity and package and refuse pending pages. Open Unified to recover a pending transaction first.
* Both destinations are ordinary simulator workspaces without internal journal routing. The command prints the resulting image SHA-256. Preserve the source separately. An experimental workspace's current raw backup includes scratch bytes and is unsuitable as the stock baseline.

The virtual device translates journal requests into a view of C000-E8FF inside U3, 164 pages or 10,496 bytes. Ordinary target requests to that region or beyond 128 KiB are refused. The simulator file still contains a 256 KiB logical image for compatibility, with its upper half preserved. The external journal remains the default. This is a simulator bus translation, with host snapshots for undo. It provides no physical bootloader recovery or independent in-device rollback.

## Address replay

resolve299.py takes the original unresolved.csv and the private packages. It verifies the destination driver and executes MIPS slices ending at the write entry, without issuing the bus operation. Each input build and offset is accounted for once in resolved.csv.

| Sites | Data | Replay coverage |
|---:|---|---|
| 111 | ATU L, C and high bits/side | 205,020 address comparisons across all mapped slots, six antennas, both scopes and three bytes |
| 74 | P0 and RF trims | 37 of each, candidate base selection and every 8-bit index |
| 31 | Standby gain | 0030 plus every byte index |
| 30 | Additional per-band trim | 80A6 plus every byte index |
| 31 | Level trim | 80A3-80A5 |
| 19 | Maintenance | Original counted loops in profiles 9 and 27 |
| 3 | Hardware identity | 009C on 13_05_21_A, 01_07_21_A and 28_09_21_A_V3 PK3 |

For ATU, start at 10000 plus 8000 times scope. For decimal slots below 256 add 400 times antenna and three times slot. Otherwise add 2000 plus 800 times antenna and three times (slot minus decimal 256). Add 0, 1 or 2 for the byte. The legacy 2011 profile uses only the first range. The first C write saves the next address for the packed third byte.

No replay landed in C000-E8FF. For calibration editors the experiment injects each selected immediate base at the stack store. The reported ranges include deliberately excessive indices, not a list of allocated fields. This does not prove all upstream branches select a valid base. For instance, June 2026 PK2 uses a two-bit power selector and handles three normal levels. An invalid selector may skip initialization. Corrupt state, out-of-map slots, indirect calls, unmodeled peripherals, service tools and the unavailable bootloader remain outside the proof. Do not assign physical storage on this evidence.

## Persistence, interrupted writes and rollback

check_internal.py fills the entire proposed interval with a repeating 00-FF pattern before provisioning. The replacement pair commits CAT, beep and ATU edits, reopens the workspace, changes CAT2 again and reopens it a second time. Both full and rotating short records persist. The final retained differences in this fixture are CAT1, beep and one three-byte ATU record. All 37 exact copies matched the original image before boot and their untouched stock controls after boot. All 37 compatible copies reached standby on the stock pair with zero tested edits lost, and the original patterned interval intact. internal.csv records the results.

powercuts.py --internal ran 1,665 interrupted transactions with 888 additional interruptions during recovery. Every application byte outside the reserved interval matched the expected old or new image and all commit markers were blank after recovery. Stale undo data may remain inside the reserved region until stock export. Tests model prefix tears and seeded re-interruptions, not arbitrary damage or loss of the host baseline.

## The PC table and the stock shutdown hazard

CPU1 chooses one byte per input using the band and LOW/MID/MAX selector. The June PK2 loader substitutes 20, 40 or 60 decimal in working RAM for values over 100. The C8 SPI word carries input 1 in bits 0-7 and input 2 in bits 8-15. On June PK2 the CPU2 receiver stores these at offsets 23D4/23D8 and the formatters begin at 48E0/4A98. In the enabled, selected branch each input formatter generated PC followed by three decimal digits and a semicolon for all 101 values in every build. Disabled or inactive clean-state tests produced a PC query. Other paths may restore a previous value. This is a CAT command value. Physical watts and support depend on the exciter. The test stops before enqueue. It does not show every radio uses the formatter.

table_alias.py seeded distinct values 1 through 72 and performed cold start and local OFF without a power edit. Input 1 starts at 8200. Input 2 begins at 8224 on the smaller models and 8221 on the five mapped PK1 builds. Some RAM tables are closer together than the data loaded into them. The OFF writer can copy the overlapping data back into input 1.

| Observed changes | Builds |
|---|---|
| 8221-8223 | Eleven PK2 builds including 08_06_26_A_V3 |
| 821E-8223 | 14_10_15_A_15s.pk2 |
| 821E-8223 and 8232-8247 | 31_07_18_C_15s.pk2 |
| 821E-8220 | 13_08_20_A.pk1, 16_03_16_A_3s.pk1, 11_10_17_C_3s.pk1, 29_07_19_A.pk3, 17_04_20_A.pk3 and 17_04_20_E.pk3 |
| Unchanged | 17 builds with a mapped table, including 13_08_20_D.pk1 |
| No mapped 8200 table | 17_05_11_A.pk1, which still generated C8 values |

For June PK2 the two EEPROM bases are 36 bytes apart but the RAM bases 16C8 and 16E9 are only 33 bytes apart. The last input 1 triple coincides with the first input 2 triple. The 2018 outlier has additional changes beyond that simple explanation. Some slots may be unused by a particular hardware series. Do not infer user-visible corruption on every unit. alias.csv identifies each exact build. Restoring an exact pre-boot image cannot prevent the stock application from writing it again.

## Exciter detector

settled.csv separates AN4 from AN0. After settling, changing AN4 through 0, 84 and 160 counts left the standby LCD wattage unchanged on all 37 builds. The mean load ran on every build. Only the six PK1 builds hit the identified peak reader. They stored 0, 20 and 74 in the separate result cell. The June PK2 mean accumulator is summed at 165D4, stored at 165F0, halved and stored at 1665C and cleared at 167E8. No independent calibrated display was established.

drive.csv compares two runs per build requesting OPERATE and three power levels, holding analog comparator inputs independent. Across 333 paired samples, 229 had the full 0 versus 1023 peak separation at sample time. No sampled difference appeared in the pot values, ALC bits, bias bit, LEDs or LCD. The sampled bias bit never went high. This leaves biased PA operation, transient behaviour and analog protection unresolved. Do not treat AN4 as a replacement for the protection lines.

## Reproduction and files

Run from c-lab. LIB is the private firmware directory. Original RAM snapshots and firmware are excluded. Keep diagnostic data local.

~~~text
python resolve299.py LIB unresolved.csv resolved.csv
python table_alias.py LIB alias.csv
python pc_level.py LIB pc.csv
python probe_inputs.py LIB pickoff.csv settled.csv
python drive_pair.py LIB pickoff.csv drive.csv
python check_internal.py LIB internal.csv
python powercuts.py --internal
python -m unittest test_return
python check_viewer.py OUTPUT_DIRECTORY
~~~

The headless viewer test uses a local Edge browser and a disposable read-only simulator. The data archive includes the earlier unresolved.csv and pickoff.csv as inputs. Use the changed source files with their matching Startup Lab checkout.
