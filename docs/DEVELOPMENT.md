# Developing alternative PIC32 firmware

[Build and run](../README.md#run-the-experimental-pair-without-an-spe-package) · [C lab](../c-lab/README.md) · [Hardware evidence](../hardware/SIGNAL-CONFIDENCE.md)

The two experimental C applications run inside the virtual boards. Their purpose is to test a complete control decision, from a change at a simulated input to the resulting controller state. Both physical PA permission fields stay clear. These programs are unsuitable for installation on an amplifier.

The [strict peer bench](../hardware/STRICT-PEER.md) checks CPU2 from its first instruction and exercises CPU1 timer and supply selection.

See the [peripheral implementation audit](../hardware/PERIPHERAL-AUDIT.md) for the host dependencies, register comparisons and instructions for injecting a CPU2 fan fault.

## Follow a request through the pair

1. CPU2 handles radio input and CAT responses in [cat_peer.c](../c-lab/cat_peer.c). Compare the [original radio behavior](../c-lab/EXCITER-37.md) with the [serial implementation](../c-lab/SERIAL.md).
2. CPU1 combines measurements, settings and front-panel input in [watch.c](../c-lab/watch.c) and [unified.c](../c-lab/unified.c). [Interrupt handling](../c-lab/INTERRUPTS.md) separates time-critical work from the foreground display.
3. The [supply and inhibit protocol](../c-lab/SAFETY-LINK.md) checks the requested input, voltage qualification and message freshness. The [two-radio trials](../c-lab/dual_trials.py) deliberately send stale permission data. The [original SPI behavior](../hardware/SPI-ARBITRATION.md) explains why this matters.
4. The panel displays the result. [Binary telemetry](../c-lab/LAB3.md) and [display data](../c-lab/DISPLAY-DATA.md) allow experiments with alternative layouts.

![Replacement graphical LCD at 14.050 MHz](images/lcd-dark.png)

The top line shows the route and power setting. The large frequency is the selected operating frequency. STANDBY and INHIBIT are separate indications. The [tile renderer](../c-lab/TILE-PANEL-37.md) addresses redraw cost on the 240 × 64 display.

## Try a read-only experiment

Start the [unified pair](../c-lab/UNIFIED.md) with a fresh workspace and no write option. Open **Read-only memory inspector**, choose **ATU memories**, select antenna 1 and read the saved values. Compare the frequency ranges with the selected slot on the continuous simulator. An empty new workspace can still show the boundaries of every slot.

![ATU slots in the replacement browser interface](images/atu-inspector.png)

## What is still experimental?

| Work area | What to check |
|---|---|
| Control and protection | [RF switching tests](../c-lab/RF-PATH.md), [supply supervision](../hardware/RAIL-SUPERVISION.md) and [remaining hardware gaps](../hardware/io-gaps.csv). Simulated timing does not establish the physical margin. |
| Tuning | [C search](C-ATU.md), [paired comparison](PAIRED-ATU.md) and [scalar impedance estimation](PIC-SCALAR.md). Detector noise and assumed component values influence the result. |
| Persistent settings | [Virtual workspace](PERSISTENT-SETTINGS.md), [serial transfers](../c-lab/SERIAL-CONFIG.md), [journal](../c-lab/JOURNAL.md) and [return to standard firmware](../c-lab/REVERSIBLE-37.md). Only virtual recovery has been tested. |

For a new feature, record the original behavior and its build, change one virtual input, then compare the two applications against the same scenario. Keep private firmware and virtual EEPROM backups outside version control.
