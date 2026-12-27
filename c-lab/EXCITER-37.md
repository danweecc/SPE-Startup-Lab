# CAT exciter power in the dual-PIC32 simulator

This is the initial FLEX study. See [the follow-up](CAT-PRIORITY-37.md) for original byte-handler tests, additional power profiles, optional drive coupling and the editable LCD.

The replacement CPU2 now queries, sets and restores power for the active FLEX-RADIO profile. Automatic power changes are off by default. Use a disposable simulator workspace. The PA output stays inhibited. This is an offline experiment with no hardware upload path.

## Try it

Run from tools/startup-lab/c-lab with the [C lab prerequisites](README.md) installed. Use a fresh filename for --new.

~~~text
python unified.py radio.sqlite --new 7 --write --graphics
~~~

1. Open the loopback panel printed by Unified. Apply a simulated counter frequency of 14050 kHz with zero RF and PTT released. Wait for standby.
2. Configure CAT1 for FLEX-RADIO at 9600 baud. Apply the change and return to idle standby. The test responder only answers power queries. Leave the simulated counter available for frequency.
3. Open **Replacement settings and virtual exciter**. Enable **Manage exciter power**, choose input 1, 20 m and LOW, enter 16 and save. Save MID and MAX individually if desired. Clear an override and save to return to the inherited value.
4. Start the virtual radio. Watch for a saved value of 75. Enter OPERATE, change POWER and return to standby. The virtual radio should return to 75. Repeat with CAT2 and INPUT. The radio fixture is session-only. The numbers are CAT units, with no assumed conversion to watts.
5. From idle standby open the LCD browser. Left and Right move between antenna assignments, ATU memory, effective CAT power and diagnostics. SET advances one record and DISPLAY exits. **Show ATU record on LCD** jumps to a bank or input, antenna and frequency. These pages are read-only. Use the existing configuration editor to make changes. The host supplies the memory records and CPU1 draws the pixels.
6. **Start with dark LCD** persists the default. The front-panel **Dark LCD** checkbox changes the current view. The monitor interval controls browser refresh only. The optional 5, 10 or 20 second ATU deadline aborts a still-running automatic search without requesting a save. None retains the usual search termination rules.

## What crossed the UART

In the June 2026 1.3K fixture on input 1, the recorded power sequence was `PC; PC011; PC032; PC056; PC073;`. The first command queries the radio. The next three are synthetic table entries. The last restores the radio's simulated initial value. Frequency polls can occur in between.

CPU1 sends the target through a private type-50 SPI message (0xC8 high byte, input selection at bit 17 and enable at bit 16). CPU2 tracks separate sessions and uses its transmit queues. The replacement accepts a pending PC reply with exactly three decimal digits and a semicolon, in the range 000 to 100, within 500 ms. It expires uncommitted samples 750 ms after the query. It polls even with automatic changes disabled. It requires fresh control within 100 ms to keep an override. It waits for released PTT before queuing a change or restoration. There is no guarantee about bytes already queued when PTT changes.

Power writes require active FLEX-RADIO with argument FF. Other radio profiles retain their frequency handlers. An unrelated Kenwood polling test issued IF without PC. We have not established support for power writes to other radio families. The firmware does not treat an unconfirmed CAT setting as permission to transmit.

**Restoration is best effort.** A radio can ignore a command. There is no write acknowledgement or readback verification before declaring a restore queued. Loss of the session, a reset, reconfiguration or another controller changing power can leave an unexpected radio setting. Do not connect this fixture to a transmitter.

## Stock evidence and differences

compare_pc.py executes each original CPU2 power formatter through its UART enqueue boundary, with the radio's saved reply value seeded in RAM. The replacement pair receives an actual simulated serial reply and produces its own bytes. At 14.050 MHz all 74 build/input comparisons matched the requested query, level sequence and single restoration. A second disabled call on the stock formatter returned to querying. This test compares command contents given equivalent inputs. It does not verify the original receive parser, command intervals, all stock radio selection paths or physical radio behaviour.

In the reference 08_06_26_A_V3.pk2 CPU2 image, the FLEX path at offset 0x4FFC reaches the PC formatter at 0x48E0. The stock 0x8C message carries operate and side information separately from the 0xC8 levels. Replacement SPI extensions are private to the paired replacement guests.

### Which row actually supplies the power

Three stock CPU1 cold starts per build used ascending tags, descending tags and repeating values from 4 to 42 at 0x8200. Each run made 13 BAND+ selections per input and sampled the corresponding byte of the last type-50 message. This gives 2,886 observations. After removing repeated visits there were 838 build/input/band combinations at the boot power level. Of these, 797 followed the nominal offset, 21 shared another row and 20 returned constant 40 on the 2011 2K. The verified.csv file is authoritative for this experiment. Individual tagged_source columns are only candidates.

| Stock builds | Input 1 selection | Actual source |
|---|---|---|
| Eleven 1.3K builds including 08_06_26_A_V3 | 4 m | Input 2, 160 m |
| 14_10_15_A_15s and 31_07_18_C_15s on 1.3K | 60 m and 4 m | Input 2, 160 m and 80 m respectively |
| 29_07_19_A, 17_04_20_A and 17_04_20_E on 1.5K | 60 m | Input 2, 160 m |
| 16_03_16_A_3s, 11_10_17_C_3s and 13_08_20_A on 2K | 60 m | Input 2, 160 m |

See [the OFF writeback study](REVERSIBLE-37.md) for the RAM overlap. A shared row can affect the operating target before OFF. These observations apply at the sampled power level. The replacement reads independent nominal rows and does not emulate aliasing. Its counter is limited to 60000 kHz, so 4 m is a stock observation only.

**31_07_18_C_15s.pk2** has a second effect. At CPU1 offsets 0x7FF8, 0x8030 and 0x8068 the startup checks compare against 0x33, with corresponding checks at 0x82A8, 0x82E0 and 0x8318. Values 0 through 50 pass. Higher values become 1, 2 or 3 at LOW, MID or MAX. The ascending test first exceeds 50 at 0x8232. This explains the apparent corruption through 0x8247. The low-value sweep recovered every input 2 band. The six bytes at 0x821E through 0x8223 remain a separate overlap. The replacement enforces the 50 limit for this build's targets. It can still restore an original radio value above 50.

The 2011 2K uses replacement defaults 20/40/60 without interpreting a stock EEPROM table. The 1K Taurus uses two levels, LOW and FULL. For other profiles the normal replacement range is 0 to 100. Defaults are simulation choices, not recommended drive settings.

## Reversibility and PA experiment

Preferences live in a separately checked SQLite record in the workspace. They do not consume any U2 or U3 bytes. A stock copy excludes them. Keep the original baseline and close the simulator before using stock_copy.py. An exact export restores generation zero. A compatible export reapplies supported settings and ATU data to that baseline. Neither export carries replacement power overrides. These rollback checks compare simulated files only. Stock firmware may still modify its own bytes on startup or OFF.

The optional ALC feedback model uses a 4 ms attack and 45 ms release toward 98 percent of the modeled output ceiling. The input comparator conservatively samples the unattenuated drive. The AN4 indication is synthetic. The virtual radio's PC register and the PA drive slider are independent. The 37 replacement profiles reached modeled bias on a 50 ohm load, showed drive reduction, then inhibited bias on simulated excess drive. A separate profile 7 mismatch test tripped SWR after bias. The stock biased PA response remains unverified. These constants are assumptions and cannot establish real protection performance.

## Reproduce

Use a results directory and a local 37-image library. No images are distributed with these tests. Run with assertions enabled. The graphical checks require Pillow and the browser checks use Playwright with Edge.

~~~text
python -c "from build import build; build(True)"
python compare_pc.py LIB results/pc.csv
python pc_rows.py LIB results/bands.csv
python pc_rows.py LIB results/reverse.csv --reverse
python pc_rows.py LIB results/low.csv --low
python verify_rows.py results
python check_exciter.py results
python -m unittest -v test_exciter
python check_viewer.py results
python check_viewer.py results --write
~~~

check_exciter.py tested preference persistence, the responder, inversion on all four pages, simulated PA and both stock-copy modes across 37 profiles. The seven focused controls cover malformed and late replies, other-radio polling, PTT deferral, bounds, shortened ATU cancellation and SWR. The two browser tests exercised read-only and writable sessions. The existing 104 regression tests passed separately.
