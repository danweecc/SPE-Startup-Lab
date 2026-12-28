# Physical EEPROM evidence, recovery and power metering

This supersedes the hardware inference and single-page timing in [the first storage study](STORAGE-37.md). The compact journal is for the Unified simulator. All original code tests ran against private firmware packages and simulated inputs. No physical equipment was used.

## What is populated?

| Family | Evidence | Conclusion |
|---|---|---|
| 2K-FA, February 2011 CPU1 design | [SPE schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), PDF page 18, SCE-PE000083 M1 sheet 5/7 | Four 24LC256 devices on CPU1 I2C2. Total 128 KiB on the drawing. No fifth device shown. |
| 2K-FA later boards | PK1 applications use compatible addressing | Population on later board revisions remains unverified. |
| 1.3K-FA and 1.5K-FA | [1.3K FCC photographs](https://fccid.io/2ADK5GC324809/Internal-Photos/Bottom-Wiew-Photos-of-all-Circuit-Boards-2466881) and [1.5K FCC photographs](https://fccid.io/2ADK5GC324810/Internal-Photos/internal-photos-3431021) repeat the same board views. The markings cannot resolve memory type or population. | Compatible software, uncertain physical capacity. |
| Taurus PK4 and PK5 | Same logical driver in the tested applications | No independently readable board or parts list identified. |
| Original 1K-FA, separate architecture | [SPE 2007 drawing](https://ok1hra.nagano.cz/Expert_Schematic_diagramsII.pdf), PDF page 9, SCE-PE000066 M3 sheet 2/9 | U6, U47 and U48 are NM93C86A, each 16 Kbit [MICROWIRE](https://media.digikey.com/pdf/Data%20Sheets/Fairchild%20PDFs/NM93C86A.pdf). Their combined capacity is 6 KiB. Excluded from the 37 PIC32 builds. |

A schematic establishes the documented design. It cannot certify what was fitted to a particular unit. For the 2K drawing CPU1 pins 58 and 59 carry SCL2 and SDA2. R65 and R66 are 2.7 kOhm pull-ups. WP is grounded. Using the physical address pins in [Microchip's 24LC256 documentation](https://www.microchip.com/en-us/product/24LC256) resolves the unconventional A0/A2/A3 symbol labels.

| Ref | Pins 3,2,1 | 7-bit address | Application range | Examples |
|---|---|---|---|---|
| U2 | 000 | 0x50 | 0x00000-0x07FFF | Factory information and controls |
| U3 | 001 | 0x51 | 0x08000-0x0FFFF | Settings, calibration, assignments |
| U4 | 010 | 0x52 | 0x10000-0x17FFF | First ATU scope |
| U5 | 011 | 0x53 | 0x18000-0x1FFFF | Second ATU scope |

Do not place a journal at 0x20000 on this evidence. That would require an unverified device at 0x54. An erased range does not establish ownership. A reset can overwrite the ATU windows, and smaller addresses include calibration and service data. Keep the journal separate. A board-specific inspection needs legible component markings and address straps, independent non-destructive readback and a complete ownership map before any use of physical storage. No live probes or writes are provided here.

## Compact undo protocol

The previous format remains the fallback for large transactions. For one compiled page and at most 40 changed bytes, CPU1 saves one 64-byte record containing the profile, map size, page index, generation, original-page CRC, changed-byte bitmap, original bytes and record CRC. A separate marker page becomes active before programming the target. Each write is polled and read back. A fully erased marker commits the edit. A partially cleared marker requires rollback.

On recovery, CPU1 derives the target address from its compiled map, reconstructs the prior page and validates its CRC before writing. Unexplained damage to other bytes stops recovery. This is deliberately conservative. A CRC detects accidental corruption and is not an authentication mechanism.

The compact allocation rotates among 16 header/marker pairs at auxiliary offset 0x2100 through 0x28FF, indexed by the committed workspace generation modulo 16. CPU1 checks the original format first on boot. Storage is independent of the amplifier image. The short format adds 2,048 bytes to the reserved area, bringing the high-water requirement to 10,496 bytes within the simulated 32 KiB device. It reduces writes, not the maximum size needed for complete backups. Use this version or later to recover a pending compact transaction. Old readers do not understand its marker.

| Representative one-page change | Previous | Current |
|---|---:|---:|
| Page programs including target | 5 | 4 |
| Journal programs | 4 | 3 |
| Simulated commit time | 56 ms | 46 ms |
| Hottest marker over 32 successful alternating edits | 64 programs with one fixed marker | 4 observed |

The target page still receives 32 programs. Aborted attempts may reuse the same slot. Large transactions continue using a fixed marker. Lifetime cannot be inferred from the distribution alone.

## Original power calculation

The replay uses the original MIPS operations and compares independently calculated values with their register or RAM results. Each of 37 default 40 m standby fixtures was tested with 13 detector values from 0 to 1023, five RF multiplier edits and 13 temperature inputs. The two envelope inputs were set equal for the formula checks. This does not model the analog peak and average time constants.

With integer division truncating at every stage, the base deciwatt value is computed as follows.

```text
v = (adc * 10000) // 310
base = ((v * v) // 10000 * K) // 1000
pa_corrected = ((base * RF_percent) // 100 * temperature_per_mille) // 1000
```

K is 250 on PK1 and 178 on the other builds. The corrected power result uses a band and level RF multiplier. Changing P0 or P1 alone in the captured RAM did not change this isolated conversion. They can affect the operating point and therefore what the real detector measures. Preserve both. At temperature input 48, the 40 m fixture returned 1050 on profiles 9, 11 and 24, 1024 on 4, 5, 10, 26 and 27, and 1000 on the remaining 29. A flat response in this test does not exclude compensation on another band, level or hardware series.

The standby display uses a separate sample and display calculation. All 31 non-PK1 packages have a per-band correction table whose loader starts at EEPROM 0x0030. The replacement configuration masks exclude 0x0030-0x003B. In 08_06_26_A_V3.pk2 the loader reference is +9B30, working table 0x15B4 and standby renderer +5AD0. At 111 counts the base is 228 deciwatts. The RF LOW multiplier of 98 gives 22.3 W at unity temperature gain. The standby factor of 101 gives 23.0 W. Never substitute the PA result for RTX power.

On 17_05_11_A.pk1 a second store at +610C subtracts reflected power. At 160 forward counts and 22 reflected counts, 665 becomes 660 deciwatts. The standby renderer at +4804 applies 110 percent then 120 percent in this fixture, yielding 87.1 W instead of the forward-only 87.7 W. At 111 counts, the corresponding steady input to the peak display is 41.5 W and the initial held peak was 42.2 W. Later 2K builds use a different display path. See meter.csv for per-build values. stby_ columns exercise the forward-only renderer input, net_ includes the 2011 subtraction.

These are original firmware conversion tests. Unified retains its normalized virtual RF plant. Treat counts, displayed watts and gain factors as separate quantities. This is not a calibration procedure for a physical amplifier.

## Tests and front panel

The deterministic campaign replays each page program with no bytes, a pseudorandom nonempty prefix and the full page committed. It tests configuration-only, ATU-only and mixed writes. It interrupts recovery again at a restored target or marker when applicable, reopens the workspace and compares all 256 KiB. The seed-2027 run covered 1,665 cut cases across 37 profiles, including 888 second cuts. All recovered the expected old or new complete image. This models prefix tears only. It excludes arbitrary electrical damage and real power sequencing.

The 240 by 64 display now shows three columns for active-path watts, tuner SWR and antenna SWR. Standby transmission shows RADIO W and PA BYPASS. Operate transmission shows PA OUT W and the modeled drive setting from the lab, not a second hardware wattmeter. The footer includes frequency, L and C codes and temperature. The display is rendered in the foreground. The legacy serial interface is unchanged.

From tools/startup-lab, with its dependencies installed and sibling menu-lab on PYTHONPATH, use absolute paths to a private library and an empty private RAM directory.

```text
python experiments/meter_fixture.py LIBRARY RAM
python experiments/meter37.py LIBRARY RAM meter.csv
cd c-lab
python -c "from build import build; build(True)"
python -m unittest test_compact
python powercuts.py --rounds 1 --seed 2027
python check_cuts.py
python check_storage.py
python panel_samples.py OUTPUT_DIRECTORY
```

Use --rounds 0 for continuous campaigns with incrementing seeds. Stop with Ctrl+C. panel_samples.py requires Pillow. Keep the RAM fixtures private. None of these commands requires an amplifier.
