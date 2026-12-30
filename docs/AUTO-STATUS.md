# Experimental AUTO feature audit · v0.28.0

AUTO runs two replacement C programs inside Startup Lab. It is suitable for offline development and comparison. Do not install these images on an amplifier. The host supplies a virtual board, synthetic reset vector, peripheral responses, profile and test inputs. A successful virtual restart cannot qualify a real bootloader.

## Bundled AUTO

The [normal operation comparison](../hardware/auto-normal/README.md) covers 37 paired stock and AUTO profiles, input power recall, receive band selection, the two-input CAT report, PTT timing and interrupted saves. Select **Experimental AUTO** for ordinary operation or [AUTO · RF pickup](WEB-LAB.md#rf-pickup) to inject detector failures. The extra detector is hypothetical. Read the [limits of the comparator and ALC](../hardware/transfer-guard/input/README.md).

## What to try

Select **Experimental AUTO** in Firmware and press **ON**. Keep both processors on v0.28.0. The [browser manual](WEB-LAB.md#first-session) shows the panel. The following checks distinguish demonstrated behaviour from work that remains.

| Function | Demonstrated | Remaining gap |
|---|---|---|
| Boot and identification | [37 profiles and 99 revision fixtures](../hardware/auto-45/README.md). CPU1 cross-checks an identity byte for provisioned read-only boots. | The host still narrows the candidate board. Eight additional stock labels have no separate AUTO profile. |
| Panel and display | [LCD and vector meters](WEB-LAB.md#first-session), operating pages, keys, alerts, tuning and partial redraws. | The alternative interface has its own layouts. Stock service menus and every stock key sequence have no claimed equivalent. |
| Band and input selection | [CAT, frequency counter and PTT](../hardware/FIDELITY.md) run with simulated inputs. | Validate simultaneous, stale and contradictory inputs for each radio and hardware series. |
| CAT and SET | [Qualification](../c-lab/qualify.py) covers two-input radio selection, menus and persisted settings. | A passing sample does not establish every radio, cable, baud and dependent settings combination. |
| Tuner | [40 m search](../hardware/efhw-search/README.md), [bounded 6 m search and refusal handling](../hardware/auto-45/README.md). | Profile 5 identity 23 retains a more conservative admission limit than stock. An unsuccessful search must remain distinguishable from a stored match. |
| Supply and protection | [Clocked ADC, SPI and PMP trials](../hardware/coil-study/README.md), [CPU2 release qualification and stale SPI tests](../hardware/release-qualification/README.md), [AUTO counter veto and RF warnings](../hardware/transfer-guard/README.md), [RF at moving transfer contacts](../hardware/hot-transfer/README.md), [loss of CPU1](../hardware/release-expiry/README.md). | A slow or unresponsive radio can still drive K3 during reset. There is no demonstrated independent RF detector on CPU2. |
| Persistence and recovery | [Virtual EEPROM rollback](../hardware/SAVE-TIMING.md#full-eeprom-snapshots-and-rollback), [interrupted application updates](APPLICATION-RECOVERY.md), [early GPIO writes](../hardware/reset-inputs/README.md). | Stock browser resume, editable AUTO workspaces and application rollback are distinct. Physical recovery, factory calibration and bootloader behaviour remain unverified. |
| Software clients | [Virtual serial paths](SERIAL-CLIENTS.md), [SPE-dash LAB testing](DASH-CHECK.md) and AUTO telemetry. | Mixed stock and AUTO processors are receive-only experiments. A successful simulation cannot validate the physical USB bridge or modem control timing. |

## Development checks

The prebuilt [version manifest](../c-lab/bundled/v0_28_0/manifest.json) covers graphical CPU1, text CPU1 and CPU2. For changes, follow the [build instructions](WEB-LAB.md#build-the-replacement-pair) and stage both locally built processors in Firmware manager. Use a separate disposable workspace with an independent EEPROM copy for write tests.

1. Exercise both inputs and compare the selected band, antenna and display before and after releasing PTT.
2. Repeat with a fixed load and a measured sweep. Retain the final settled network and compare stored tuning bytes after restart.
3. Compare refusal, alert, recovery and persistent settings separately. Check that calibration and unrelated memories survive.
4. Use the [reset probe](../c-lab/expiry_probe.py) for missing SPI commands. Record both the inhibit output and remaining simulated drive. A zero PA reading alone cannot establish silence.
5. Run the [offline qualification](../tests/qualify_fidelity.py) for saved evidence and [dual-guest suite](../.github/workflows/auto-qualification.yml) for fresh execution.

The [processor diagrams](../README.md#how-the-two-processors-work-together) describe ownership. Prioritize testable functional gaps and preserve simulator-only restrictions until physical hardware assumptions and recovery can be independently verified.
