# SPE application packages

Startup Lab checks all 37 bundled release labels against the [catalogue](../evidence/firmware-index-37.csv). Some labels share identical bytes. The files are unmodified. SPE retains its rights in these files. The simulator's source licence does not grant rights to the vendor firmware.

| Hardware | Package labels |
|---|---:|
| 1.3K-FA | 13 |
| 1.5K-FA | 13 |
| 1.5K-FA Taurus | 4 |
| 2K-FA | 6 |
| 1K-FA Taurus | 1 |

The development version also recognizes [13_02_19_B.pk3](../docs/PK3-2019.md) as a 14th standard 1.5K-FA label. Supply this package locally. It is excluded from the bundled counts above and from AUTO.

Run the [browser simulator](../docs/WEB-LAB.md), select a package under **Firmware** or use **Open file** for a local copy, then press **ON**. These files are for offline study. A successful simulated boot does not establish hardware compatibility. The collection excludes recovery utilities, physical bootloaders, EEPROM dumps and the original non-Taurus 1K-FA.
