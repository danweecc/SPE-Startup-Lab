# Simulator fidelity results

Offline Python reference backend. Each row in [stock](stock.csv) is one package label. The [phase log](phases.csv) records endpoint observations. See the [method and limitations](../FIDELITY.md) before interpreting these results.

38 stock pairs, 532 phase snapshots and 189,852,537 guest peripheral accesses. 283 distinct processor, offset, width and direction combinations.

| Treatment | Combinations | Accesses |
|---|---:|---:|
| configuration | 138 | 7,042,218 |
| device | 22 | 25,438,430 |
| fixed-ready | 2 | 30,861,049 |
| fixture | 7 | 23,973,214 |
| output | 22 | 5,141,700 |
| readback | 27 | 18,725,897 |
| simplified | 65 | 78,670,029 |

Inspect [all combinations](access.csv) or [the per-phase counts and first PCs](events.zip).

The direct-reference scan found 6,622 per-application access combinations. [Unobserved in these phases](unseen.csv): 800. [Execution-copy substitutions](host.csv) with no explanation: 0 groups. The [source tables](inputs.zip) include direct references and AUTO qualification inputs.

| Direct reference outside these traces | Combinations |
|---|---:|
| NVMCON | 228 |
| RSWRST | 137 |
| NVMKEY | 76 |
| NVMADDR | 76 |
| NVMDATA | 76 |
| U1TXREG | 75 |
| TMR4 | 38 |
| U2TXREG | 37 |
| IC5BUF | 32 |
| I2C1CON | 10 |
| I2C1STAT | 10 |
| I2C1RCV | 5 |

| Execution-copy hook | Instruction sites |
|---|---:|
| CP0_hook | 6862 |
| IRQ_delay | 76 |
| LATG_delay | 38 |
| I2C_delay | 2 |

| Observation | Matched | Other IDs |
|---|---:|---|
| boot | 38/38 | - |
| activity | 38/38 | - |
| lcd_reply | 38/38 | - |
| cat | 38/38 | - |
| setup | 38/38 | - |
| display | 38/38 | - |
| operate | 38/38 | - |
| keyed | 38/38 | - |
| drive_low | 38/38 | - |
| rf1_high_500 | 29/38 | 4 5 9 10 11 24 26 27 37 |
| rf1_high_1800 | 38/38 | - |
| released | 38/38 | - |

[Replacement checks](replacement.csv) matched on 37/37 AUTO profiles. Profiles without AUTO coverage include ID 37.

Hardware identity fixtures compared: 99. ATU admission differences: 1. See revision.csv in the source tables.

| Profile | Identity | Stock limit | AUTO limit |
|---|---|---|---|
| 5 | 23 | 500 | 350 |

No physical hardware was tested. An unobserved register is outside this run. A classified access is not a guarantee of accuracy.
