# Startup Lab research library

[Run the lab](../README.md) · [Hardware guide](../hardware/README.md) · [Replacement firmware](DEVELOPMENT.md) · [Full reference and release history](REFERENCE.md)

The [firmware register](FIRMWARE-REGISTER.md) covers 38 stock labels, including the [February 2019 1.5K-FA comparison](PK3-2019.md). Most investigations use subsets of the [37-profile catalogue](../evidence/firmware-index-37.csv). Read the cohort and stimulus for each study before applying its conclusions to another revision. The older 1K-FA and the 1K Taurus are different designs.

| Follow a question | Read in this order |
|---|---|
| How do I operate the simulator? | [Field guide](GUIDE.md) → [Display and controls](INSTRUMENTS.md) → [Test SPE-dash](DASH-CHECK.md) |
| How do the two applications boot? | [Boot and flash](FLASH.md) → [Simulated updates](UPLOAD.md) → [Recovery](RECOVERY.md) → [Startup faults](STARTUP-FAULTS.md) |
| Which revisions belong together? | [Firmware register](FIRMWARE-REGISTER.md) and [SPE-dash menu checks](DASH-MENUS.md) → [Model history](HISTORY-37.md) → [Hardware cycles](HARDWARE-CYCLES.md) → [Migration trials](MIGRATION-29.md) |
| How do I trace a front-panel action? | [Buttons, LEDs and buzzer](../hardware/PANEL.md) → [Display rendering](../hardware/RENDERING.md) → [SPI2](SPI2.md) → [Undocumented functions](UNDOCUMENTED.md) |
| How is an RF measurement used? | [Detectors](../hardware/RF-CHAIN.md) → [Meter calibration](../hardware/POWER-CALIBRATION.md) → [Protection](PROTECTION.md) → [Switching audit](../hardware/SWITCH-AUDIT.md) |
| How does the tuner search? | [Antenna models](MODELS.md) → [ATU behavior](ATU-STUDY.md) → [14.050 MHz search](SEARCH-14050.md) → [Scalar estimation](SCALAR.md) |
| What is happening on the radio ports? | [CAT settings](CAT-29.md) → [Power control](../c-lab/EXCITER-37.md) → [Frequency arbitration](../c-lab/CAT-PRIORITY-37.md) → [SO2R overlap](../hardware/PTT-OVERLAP.md) |
| What limits execution speed? | [Native execution](CORE-LOOP.md) → [Parallelism](PARALLEL.md) → [RF workload](RF-PERFORMANCE.md) → [Real-time pacing](REALTIME.md) |

Run the [offline checks](../tests/README.md) or [reproduce an experiment](../experiments/README.md). Historical reports retain their original scope. Earlier ZIP releases and the old SPE-dash checkout use different directories.
