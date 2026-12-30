# What the stock SWR meter shows during tuning

The bottom SWR field follows CPU1’s **averaged PA meter**. It is on the transmitter side of the tuner. The search uses a separate, faster result from the same two ADC channels. The antenna-side SWR can stay steady throughout the search.

[Run the example](../docs/WEB-LAB.md#watch-the-atu-search) · [38-build results](stock-swr/comparison.csv) · [June 2026 sample traces](stock-swr/) · [RF chain and schematic evidence](RF-CHAIN.md)

![Stock browser trace with simulated network, fast tuner and mean SWR](../docs/images/stock-swr.png)

## A single relay setting explains the discrepancy

At 7.140 MHz, ANT1 and 5 simulated watts, the measured EFHW sweep through L=4, C=22, side 0 gives a model SWR of 1.9979. Compare the 540 ms samples for 08_06_26_A_V3.pk2.

| Web fixture | AN0 / AN1 | AN2 / AN3 | Fast | Mean | Lower LCD | Antenna RAM |
|---|---|---|---:|---:|---:|---:|
| [Equal scale, working codes](stock-swr/instant-efhw.csv) | 52 / 17 | 52 / 16 | 1.97 | 1.50 | 1.50 | 1.97 |
| [Equal scale, delayed contacts](stock-swr/contacts-efhw.csv) | 52 / 17 | 52 / 16 | 1.97 | 1.50 | 1.50 | 1.97 |
| [Meter compensation, delayed contacts](stock-swr/trim-efhw.csv) | 52 / 28 | 52 / 16 | 3.33 | 1.98 | 1.98 | 1.97 |

CPU1 offsets below are relative to application base 0x9D000000 for this image. RAM addresses are low offsets.

* The two expanders supply capacitance on 0x20 bits 0–9, inductance on 0x21 bits 0–6 and capacitor placement on bits 8–9. The web fixture uses [contact delays](../simulator/relay_bank.py) of 5 ms on and 3 ms off. These are estimates. An indeterminate placement suppresses the valid drive in the inserted network. The earlier web fixture used the guest's working values immediately.
* The [plant](../simulator/plant.py) calculates the transformed impedance and reflection magnitude. The forward power calibration still supplies AN0. The new model uses the same forward multiplier as the main meter to synthesize AN1, rounding to a 10-bit code. Both paths see that single ADC signal. AN2/AN3 still represent the bare antenna.
* At +0xCD34 and +0xCD48 the fast routine reads AN0 and AN1. It accumulates 32 pairs and computes a result at 0x316. The multiplier is 100% here. The 2011 and 2016 2K builds instead use 150%. A fast result can describe a preceding relay configuration.
* At +0x16584 through +0x16594 CPU1 chooses 163% in Operate and 165% in Standby. The mean path combines two scan blocks, scales forward at +0x16620 and stores the ratio at +0x166B8 in 0x344. The antenna word is 0x342. With AN0=52 the standby calculation truncates to F=85. For R=17 the integer result is 100 × (85+17) ÷ (85−17) = 150. With R=28 it truncates to 198. The fast calculation with F=52 instead gives 333. All three words use hundredths.
* The test decodes the bottom 40 cells of the simulated LCD text RAM, independently of these words. Among 13,084 readable active samples with compensation, 13,068 equalled the main word and 422 equalled the fast word. Equalities can overlap. The 16 main-word differences are consistent with asynchronous refresh. Sampling does not prove the exact cause of each difference.

## What improved and what remains uncertain

Each of 38 stock builds ran two loads under three conditions, giving 228 four-second traces. A repeat of the compensated condition reproduced the 76 CSV traces byte for byte. Values below use the active state samples only. The gap is the median across builds of each run’s median absolute difference between the LCD and the simultaneous model SWR. This includes meter lag.

| 7.140 MHz load | Median LCD span before | After | Median gap before | After |
|---|---:|---:|---:|---:|
| EFHW | 0.00 | 0.05 | 0.459 | 0.020 |
| 30 + j30 Ω | 0.62 | 1.41 | 0.108 | 0.021 |

With EFHW, five 2K images still showed a single value in the active window (May 2011, October 2017, both August 2020 images and June 2026). Even on the June 2026 1.3K-FA the compensated display spanned just 1.93–2.00. The manual load spanned 1.20–2.61. Different relay combinations can yield the same ADC code. More visible movement does not imply more frequent updates.

**This is an inferred detector model.** The inverse scale makes the steady meter agree more closely with the mathematical network. No bench measurements establish the actual bridge gains or transient response. The fast value is an internal search score and can be much larger than the network SWR. In particular, near or above equal raw forward and reverse codes the fast result can saturate. The model can change search order, duration, selected memories and protection behavior. No stock instructions, display cells or protection thresholds were patched.

In a separate run to search exit on the June 2026 1.3K-FA with delayed contacts, EFHW ended near 1.95 in both modes. The manual load ended near 1.22 with compensation and 1.24 with equal scale. The previous [EFHW benchmark](../c-lab/EFHW-6M.md) uses a separate fixture. The [follow-up comparison](efhw-bridge/README.md) reruns all 38 stock builds, tests AUTO on raw and rescaled inputs and checks complete searches at 0.5 ms resolution.

## Reproduce the comparison

From the project root, set PYTHONPATH to include the root, simulator and experiments. Use the native helper and SPE_FAST=native. Supply the extra February 2019 file separately. The report reads each adjacent log as UTF-8.

~~~text
python experiments/stock_swr.py PATH/13_02_19_B.pk3 instant 8 > instant.log
python experiments/stock_swr.py PATH/13_02_19_B.pk3 contacts 8 --contacts > contacts.log
python experiments/stock_swr.py PATH/13_02_19_B.pk3 trim 8 --contacts --trim > trim.log
python experiments/stock_swr_report.py instant contacts trim
~~~

The runner identifies paired ADC calls and the fast halfword store, checks it against the CPU1 digest map and samples every 20 simulated milliseconds. It uses PTT first where required, including May 2011. The report selects states 1–8 with forward drive and parses the numeric bottom field. LCD minima and maxima are in hundredths. The four-second window starts after both inputs have been requested. It does not measure tuning success or the total number of relay operations.
