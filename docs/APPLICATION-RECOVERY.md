# Full application recovery in the offline simulator

[Results by package](../hardware/response-study/full-update.csv) · [Update engine](../simulator/application_update.py) · [Interruption tests](../simulator/update_trials.py) · [Existing loader model](FLASH.md)

**This experiment requires an external copy of both virtual flash memories.** It cannot establish whether an actual amplifier will accept a package, restart a failed processor, permit a downgrade or recover from loss of power. The resident bootloaders and installed configuration words are unavailable. Do not use these trials to justify an installation on equipment.

## How it works

The Python Update object stages a recognized stock package against an offline flash Pair. The caller keeps this object, both full pre-update images and the verified target in host memory throughout each simulated interruption. There is no attached device, programmer, on-board recovery journal or reserved EEPROM area.

1. Check the catalog digest, package structure, page checksums, page order, capacities, declared reservations and synthetic boot sentinels.
2. Follow the package order, CPU2 then CPU1. Erase changed 4 KiB pages, program and compare their contents. Unaddressed tail bytes retain their original values.
3. At an injected power cut, block application handoff. Re-scan the actual bytes on retry so a partially written page is erased before reprogramming. Alternatively, restore both complete pre-update flash contents, including unused tails, from the host backup.
4. Require both flash arrays and boot sentinels to match the selected result. Only a verified forward commit exposes the target application pair. A rollback leaves the original pair in virtual flash.

The controller register model in [timed I/O](../hardware/DRIVE-BURSTS.md) is still confined to scratch space. Full application programming uses this separate, powered-down host experiment. It does not grant an executing application access to its own code pages. The existing panel installer is unchanged.

## Test coverage

All 38 stock package labels were tested, including the stock-only February 2019 1.5K. The runner selects the preceding package in the same file family sorted by date and filename, or reinstalls the earliest package onto itself. This choice exercises placement and does not establish hardware compatibility.

Across 1,493 page records, the runner interrupts just after erase, halfway through programming and immediately after the last word before verification. Even an unchanged page is forced through erase at its selected interruption point. Each of the 4,479 interrupted states is tested twice from the same bytes.

| Check | Passed |
|---|---:|
| Incomplete application handoff refused | 4,479 |
| Forward retry verified | 4,479 |
| Full rollback verified | 4,479 |
| Committed applications reached Standby and returned a 371-byte LCD reply | 38 |

Each target boots once after its cut matrix, using the matching virtual board setup and synthetic EEPROM. The program-memory trials do not establish EEPROM migration, processor reset-vector execution, acceptance of a mixed pair, or option-byte behavior. Interruptions use completed word prefixes. Partial-bit programming, erase damage, flash wear and simultaneous loss of the host snapshot are outside the model.

## Repeat locally

From the repository root with the [native simulator dependencies](../hardware/DRIVE-RESPONSE.md#repeat-locally) installed, run the matrix with a directory containing any packages missing from the bundled library.

~~~powershell
python simulator/update_trials.py full-update.csv --library PATH_TO_LIBRARY --workers 4
~~~

To inspect one in-memory case with the simulator directory on the Python import path, provide paths to two recognized stock packages.

~~~python
from pathlib import Path
from application_update import Update
from flash import Pair, load

pair = Pair(load(previous_path))
update = Update(pair, Path(target_path).read_bytes())
completed = update.program(cut=(0, 2048))
assert not completed
update.program()  # Or use update.program(rollback=True) to restore the backup.
cpu1, cpu2 = update.application()
~~~

After rollback, read pair.chips directly. Calling application() requests the committed target and will fail until a forward update completes. The in-memory backup disappears when the Python process exits.
