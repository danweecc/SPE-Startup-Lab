# One original PIC32 and one replacement

The [web bench](WEB-LAB.md#independent-cpu-images) can run a stock CPU1 with AUTO radio, or AUTO LCD with stock CPU2. Use this to test the panel, configuration words, radio reporting and link failure **in the simulator only**. Mixed firmware stays in receive-only diagnostic mode. A TX indication during the PTT test means the application saw the keying request.

![Mixed processor monitor and SPI traffic](images/spi-monitor.png)

[Expanded SPI coverage and limits](SPI-COVERAGE.md) · [Results by build](SPI-BUILDS.md)

## Try it

1. Build the [replacement pair](WEB-LAB.md#build-the-replacement-pair) and launch the web bench. Load an original package and open Firmware manager.
2. Keep the original CPU1 and stage AUTO radio for CPU2. Program and boot with a fresh virtual EEPROM. Wait for Standby. Some releases show a CAT banner first.
3. Open Signal path. Check that both processors send words, that the overrun count stays zero and that the AUTO fault field is zero. Leave the RF generator off. Assert PTT1, release it, then try SET.
4. Restore the original CPU2 from the same package, stage AUTO LCD for CPU1 and repeat. The replacement panel is a monitor. It can receive a CAT frequency without tuning the filter or displaying that frequency. The signal path diagram indicates commanded outputs only.

## How the link works

[MixedRig](../mixed_spi.py) runs the selected application on each processor. CPU2 initiates each exchange. The simulator takes its pending word and the reply latched by CPU1, delivers them at a 500 µs scheduling boundary and signals the receivers. There is no third processor or generated acknowledgement. This tests application messages, with no claim about electrical timing, interrupt latency on a real board or physical startup.

| Source | Type | Observed or implemented use |
|---|---|---|
| CPU1 | 33, 34 | Radio configuration for the two inputs |
| CPU1 | 35 | Mode including selected input in bit zero |
| CPU2 | 2, 7 | ADC and status reports |
| CPU2 | 5, 6 | Frequency in kHz. Some families only send type 5 |
| CPU2 | 16 | PTT transitions |

The [initial run](../evidence/mixed-pilot.csv) exposed startup overruns and an AUTO switching timeout. AUTO radio now allows 750 ms for the original slave to initialize. AUTO CPU1 monitors PTT without requesting a PA route. The normal AUTO pair keeps its separate handshake. No legacy word substitutes for a transmitter inhibition acknowledgement. The tests do not establish interoperability of remote power, exciter power restoration, protection trips, PA sequencing or transmit operation.

## Matrix and interpretation

The [SPI trial](../evidence/mixed-spi.csv) uses each original package twice. Replacement 1 means graphical AUTO CPU1. Replacement 2 means AUTO CPU2. Each row records traffic, the PTT1 press and release, the SET screen change and AUTO fault bits. The final 475 ms intentionally disconnects SPI. A link fault of 1 is expected at that point. RF1 is sampled at the end. This does not prove continuous RF suppression.

The [CAT trial](../evidence/mixed-cat.csv) configures both inputs as ICOM ALL at 9600 baud. The fixture sets CI-V address 0x64 where the editor permits it and leaves older layouts alone. It injects 14.250 and 7.100 MHz through separate virtual UARTs and reads CPU1 memory independently of the LCD.

| Profiles | Stock CPU1 with AUTO CPU2 | AUTO CPU1 with stock CPU2 |
|---|---|---|
| 29 separate-frequency builds | Two distinct CPU1 locations | Both reports received |
| All six 2K builds and 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2 | Shared location. Type 5 changes from 14250 to 7100 after INPUT | Selected input changes from 14250 to 7100 after INPUT |

On these eight profiles, emitting both reports originally left 7100 in the shared location while input 1 was selected. AUTO radio now selects the source from word 35 and suppresses type 6. Both RAM columns point to the same address when shared is 1. A blank CAT column means no such message was observed. Both pairings were tested with INPUT on all eight profiles. The selected value reached CPU1 RAM in all 16 trials. This does not imply two independent caches.

## Reproduce

Build the native simulator helper and AUTO guests first. Use a local directory containing the 37 original catalog files. From the project root run the following commands with SPE_FAST set to native.

~~~sh
python tests/mixed_matrix.py PATH_TO_FIRMWARE spi.csv
python tests/mixed_cat.py PATH_TO_FIRMWARE cat.csv
python -m unittest discover -s tests -p test_web_lab.py
~~~

The first two commands execute the guests. The unit tests also check the saved evidence without requiring redistribution of any proprietary firmware.
