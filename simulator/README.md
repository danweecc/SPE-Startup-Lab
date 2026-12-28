# Simulator source

For normal operation use [the root launchers](../README.md). For batch work follow the [experiment setup](../experiments/README.md).

| Start with | Follow into |
|---|---|
| [Desktop panel](panel.py) | [Dual-processor rig and SPI2](lab.py), [host scheduling](host_scheduler.py), [loopback bridge](bridge.py) |
| [Simulated application placement](flash.py) | [CPU execution](continuous.py), [native helper](fast_blocks.py), [checkpointing](checkpoint.py) |
| [Virtual board](motherboard.py) | [Profiles](board_profiles.py), [I/O expanders](expander.py), [contacts](relay_bank.py) |
| [Supply](pa_supply.py) | [Supply control](supply_logic.py), [alarms](observer.py), [calibration](calibration.py) |
| [RF behavior](plant.py) | [Sweep data](sweep.py), [tuner](tuner.py), [reference detector](reference_tune.py) |
| [Firmware matrix](core_matrix.py) | [SPI queue traces](spi_arbitration.py), [signal summary](signal_matrix.py), [thermal study](peer_thermal.py) |

The C files in this folder run on the host. The [replacement firmware](../c-lab/) runs on the virtual processors. The [hardware guide](../hardware/README.md) describes the evidence behind the models.
