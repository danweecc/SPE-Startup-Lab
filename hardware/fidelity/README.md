# Simulator fidelity results

Offline Python reference backend. Each row in [stock](stock.csv) is one package label. The [phase log](phases.csv) records endpoint observations. See the [method and limitations](../FIDELITY.md) before interpreting these results.

45 stock pairs, 630 phase snapshots and 212,940,846 guest peripheral accesses. 283 distinct processor, offset, width and direction combinations.

| Treatment | Combinations | Accesses |
|---|---:|---:|
| configuration | 138 | 8,213,699 |
| device | 22 | 29,321,436 |
| fixed-ready | 2 | 36,097,763 |
| fixture | 7 | 24,590,873 |
| output | 22 | 6,131,173 |
| readback | 27 | 19,668,131 |
| simplified | 65 | 88,917,771 |

Inspect [all combinations](access.csv) or [the per-phase counts and first PCs](events.zip).

The direct-reference scan found 7,657 per-application access combinations. [Unobserved in these phases](unseen.csv): 963. [Execution-copy substitutions](host.csv) with no explanation: 0 groups. The [source tables](inputs.zip) include direct references and AUTO qualification inputs.

| Direct reference outside these traces | Combinations |
|---|---:|
| NVMCON | 270 |
| RSWRST | 165 |
| NVMKEY | 90 |
| NVMADDR | 90 |
| NVMDATA | 90 |
| U1TXREG | 83 |
| TMR4 | 45 |
| U2TXREG | 38 |
| IC5BUF | 32 |
| I2C1CON | 24 |
| I2C1STAT | 24 |
| I2C1RCV | 12 |

| Execution-copy hook | Instruction sites |
|---|---:|
| CP0_hook | 8087 |
| IRQ_delay | 90 |
| LATG_delay | 45 |
| I2C_delay | 14 |

| Observation | Matched | Other IDs |
|---|---:|---|
| boot | 45/45 | - |
| activity | 45/45 | - |
| lcd_reply | 45/45 | - |
| cat | 45/45 | - |
| setup | 45/45 | - |
| display | 45/45 | - |
| operate | 45/45 | - |
| keyed | 45/45 | - |
| drive_low | 45/45 | - |
| rf1_high_500 | 29/45 | 4 5 9 10 11 24 26 27 37 38 39 40 41 42 43 44 |
| rf1_high_1800 | 45/45 | - |
| released | 45/45 | - |

[Replacement checks](replacement.csv) matched on 37/37 AUTO profiles. Profiles without AUTO coverage include ID 37, 38, 39, 40, 41, 42, 43, 44.

Hardware identity fixtures compared: 99. ATU admission differences: 1. See revision.csv in the source tables.

| Profile | Identity | Stock limit | AUTO limit |
|---|---|---|---|
| 5 | 23 | 500 | 350 |

No physical hardware was tested. An unobserved register is outside this run. A classified access is not a guarantee of accuracy.
