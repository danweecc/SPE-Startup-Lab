# Mixed SPI compatibility and inhibition

[Per-build results](SPI-BUILDS.md) · [Raw comparisons](../evidence/spi-differential.csv) · [Request tests](../evidence/spi-guard.csv) · [Browser guide](WEB-LAB.md)

The diagnostic pair now understands the normal report families seen in the [stock queue study](../hardware/SPI-ARBITRATION.md). **It is still receive-only.** A decoded operating request is insufficient evidence of a safe route or a quiet exciter. The stock applications do not implement the replacement pair's sequence and ownership checks. Keep the original two-processor protocol for full AUTO testing.

![Stock CPU1 with AUTO radio in the browser](images/spi-guard.png)

[Stock release timer, health reporting and virtual rail tests](RELEASE-TIMER.md)

## Protocol coverage

Numbers in this table are hexadecimal. The top six bits of each 32-bit SPI word are the type. Zero is idle. The [original protocol notes](SPI2.md) give instruction offsets. The two processors exchange words simultaneously. A CPU1 reply already loaded when the CPU2 clock starts cannot acknowledge that same transfer.

| From | Type | Current mixed implementation | Limits |
|---|---|---|---|
| CPU2 | 01 | AN0 and AN8, two ten-bit fields on 2K. AUTO CPU1 monitors the module threshold on applicable revisions. | Sensor codes, no physical temperature calibration |
| CPU2 | 02 | AN1 and AN2, two ten-bit fields on all models | Raw code comparison |
| CPU2 | 03 | AN3 and AN4 on 2K | Additional supply readings |
| CPU2 | 04 | Ten-bit AN5 on 2K. Early 2015/2018 pk2 uses IC5 duty scaled to 10,000 | Other profiles did not originate this in the trial |
| CPU2 | 05, 06 | CAT frequency in kHz. Shared-location processors receive the selected input only | See [CAT tests](MIXED-SPI.md) |
| CPU2 | 07 | Recent fan captures and inverted RG15 | 100 or 1,000 ms report window. Independent 250 ms fault policy |
| CPU2 | 10 | PTT1 has priority. Release is sent before changing owners | No RF or operate request required |
| CPU1 | 21, 22 | CAT configuration accepted by AUTO radio or generated from the replacement settings | The general matrix uses separate EEPROM fixtures. CAT tests explicitly configure both sides |
| CPU1 | 23 | Selected input, operating request, power index and remote thermal demand observed. AUTO panel advertises standby and updates CAT band fields | No dynamic route grant, RF0 held at its disabled polarity on AUTO radio |
| CPU1 | 30 | Release request counted and denied | No synthetic acknowledgement or physical release |
| CPU1 | 32 | Two per-input level bytes. AUTO panel reads the fixture band row and AUTO radio records the bytes | No exciter power commands |
| CPU1 | 35 | Service type recognized and ignored | Only a zero-payload probe, no service operation |
| Either | Other | Unrecognized nonzero words counted by AUTO | No inferred action |

### What qualifies as an acknowledgement?

The earlier [queue analysis](../hardware/SPI-ARBITRATION.md) saw direct release senders in 33 CPU1 images. The September and December 2020 revisions on both pk2 and pk3 lacked those senders. The new mixed test observed two genuine release words each on eleven builds and none in the remaining 26 during this particular sequence. The observed eleven were all six 2K, both early 1.3K and the July 2019 and two April 2020 1.5K builds.

None of these observations establishes a stock acknowledgement of RF silence, relay settling or exciter power restoration. The application can repeat its periodic health and mode reports independently of any release. In particular, the stock service type shares its numeric value with a private AUTO recovery message. Mixed mode excludes that recovery decoder. No service or power restoration action is performed on the strength of a legacy word.

## What was tested

1. [Differential run](../tests/spi_compare.py) executes the original pair and both mixed pairs for each catalog entry. After startup, set AN0/8 to 82/91 and AN1/2 to 17/31. On 2K set AN3/4/5 to 890/910/930. Compare the resulting sensor fields after 450 ms. Each build matched its original sensor word set. The fields were also checked in the replacement receiver's RAM.
2. Apply PTT1, both, PTT2 alone and neither for 120 ms each. All three pairings produced 1, no new edge, 0 then 2, and 0. With AUTO CPU1 the stock radio's sampled inhibit masks followed the stock pair. AUTO CPU2 kept mask 3. RF1 was sampled high on both mixed pairings at the end of each phase. These are endpoint observations.
3. For AUTO radio only, substitute one release, one empty service-type word and one unknown type in idle receive slots. The raw release counter includes this one test request. The report subtracts it. Stop all four tach pulse streams for 320 ms. All 37 profiles latched a fan fault and set 100% demand. For AUTO CPU1 disconnect SPI instead for 475 ms and check the link fault. The two early pk2 builds also returned 2500 and 7500 from controlled IC5 capture triplets.
4. [Guard run](../tests/spi_guard.py) separately requests OPERATE and release on both inputs at three levels. A synthetic 56 °C report raised the modeled fan demand to 70%. Each of the 222 release probes left both inhibit lines asserted and RF0 at the disabled level. Removing AN3 on six 2K profiles or raising AN0 on the other 31 produced the expected latched fault and maximum cooling demand. This models sensor failure and command refusal. Rail rise, discharge, bias recovery and active amplification are outside this fixture.

The original reference uses the stock board harness. The mixed fixture drives RG15 high and supplies tach pulses only to AUTO radio. Stock health values of 16 versus 0 or 15 in the mixed pairs reflect those different stimuli. Initial CAT settings and CPU1 temperature can also differ. The report lists these differences explicitly. Stock and AUTO scheduling intervals differ. No wire-level timing equivalence is claimed.

## Reproduce locally

From the project root, [build the three applications](WEB-LAB.md#build-the-replacement-pair) and set SPE_FAST to native. The three digits select the stock reference, AUTO CPU1 and AUTO CPU2. Run the following commands with a private directory containing the original packages.

~~~sh
python tests/spi_compare.py PATH_TO_FIRMWARE evidence/spi-differential.csv 012
python tests/spi_guard.py PATH_TO_FIRMWARE evidence/spi-guard.csv
python tests/spi_report.py
python -m unittest discover -s tests -p test_web_lab.py
~~~

In the browser select **Signal path** on a mixed pair. Use **Stop tach pulses** with AUTO radio or **Disconnect SPI** with either replacement. Wait for the simulated time to advance. Restore the inputs and restart to clear latched faults. The automatic tests use isolated virtual boards. The UI provides no facility to inject release or service words.
