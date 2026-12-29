# SPI comparison by original firmware

Each row compares the original pair with each replacement separately. Message numbers are hexadecimal. The PTT column checks the four edge sequences. Mask compares the original radio under replacement CPU1 with the original pair. Replacement CPU2 holds mask 3 throughout the sampled states.

The release site column uses the earlier [stock queue study](../hardware/SPI-ARBITRATION.md). Requests count actual release words received by AUTO radio before and during the trial, excluding the single injected release. A dash means identical sampled main words. Different initial EEPROM settings, temperatures and routing can change those payloads. Health gives decimal payloads for stock, AUTO panel and AUTO radio respectively. Only AUTO radio received periodic fan pulses. See the [experiment design](SPI-COVERAGE.md) before interpreting the differences.

| Package | ADC words | PTT | Mask | Release site | Requests | Different main words | Health | Fault stimulus | RF0 off |
|---|---|---|---|---|---|---|---|---|---|
| 08_06_26_A.pk1 | 01 02 03 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN3 loss | 0 |
| 11_10_17_C_3s.pk1 | 01 02 03 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN3 loss | 0 |
| 13_08_20_A.pk1 | 01 02 03 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN3 loss | 0 |
| 13_08_20_D.pk1 | 01 02 03 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN3 loss | 0 |
| 16_03_16_A_3s.pk1 | 01 02 03 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN3 loss | 0 |
| 17_05_11_A.pk1 | 01 02 03 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN3 loss | 0 |
| 02_12_20_C.pk2 | 02 | match | match | 0 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 08_06_26_A_V3.pk2 | 02 | match | match | 1 | 0 | 21 22 23 | 16/0/3 | AN0 heat | 1 |
| 09_03_21_A.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 09_11_21_B_V3.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 09_11_21_C_V3.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 14_10_15_A_15s.pk2 | 02 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 15_04_26_A_V3.pk2 | 02 | match | match | 1 | 0 | 21 22 23 | 16/0/3 | AN0 heat | 1 |
| 19_09_23_A_V3.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 21_09_22_A_V3.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 22_10_24_A_V3.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 26_07_24_A_V3.pk2 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 30_09_20_D.pk2 | 02 | match | match | 0 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 31_07_18_C_15s.pk2 | 02 04 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 01_07_21_A.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 02_12_20_C.pk3 | 02 | match | match | 0 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 08_06_26_A_V3.pk3 | 02 | match | match | 1 | 0 | 21 22 23 | 16/0/3 | AN0 heat | 1 |
| 09_04_21_B.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 13_05_21_A.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 17_04_20_A.pk3 | 02 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 17_04_20_E.pk3 | 02 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 18_10_21_B_V3.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 24_01_24_A_V3.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 28_09_21_A_V3.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 29_07_19_A.pk3 | 02 | match | match | 1 | 2 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 29_07_25_A_V3.pk3 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 30_09_20_D.pk3 | 02 | match | match | 0 | 0 | 21 23 | 16/0/15 | AN0 heat | 1 |
| 02_05_24_A_T.pk4 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 08_06_26_A_T.pk4 | 02 | match | match | 1 | 0 | 21 22 23 | 16/0/3 | AN0 heat | 1 |
| 28_03_25_A_T.pk4 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 29_04_25_A_T.pk4 | 02 | match | match | 1 | 0 | 21 23 | 16/0/3 | AN0 heat | 1 |
| 08_06_26_A_T.pk5 | 02 | match | match | 1 | 0 | 21 22 23 | 16/0/3 | AN0 heat | 1 |
