# Power level, supply selection and V PA

[Hardware reference](README.md) · [Supply protection](SUPPLY-FAULTS.md) · [Calibration](../docs/CALIBRATION.md) · [37-build command traces](power-study/power-path.csv)

## Reproduce a measured 1.3K-FA

One owner reported **36.0 V LOW, 44.1 V MID, 50.3 V MAX** in OPERATE receive with no transmission, and **0.0 V after a few seconds in STANDBY**. The voltage decays after leaving OPERATE. See the [discharge and restart tests](RAIL-SUPERVISION.md). Hardware series, stored trims and independent meter verification are unknown. The preset treats these as indicated voltages. These readings cannot establish a universal voltage specification, the actual unit's P1 codes, or the response under RF load.

1. Start a 1.3K package in Startup Lab and let boot finish.
2. In RF & I/O open the PA supply controls. Select **Example values** for the generic model, then **1.3K RX** and **Apply simulation**. The preset is restricted to identified pk2 builds. It does not write calibration bytes.
3. Use the simulated OPERATE and DISPLAY buttons to show V PA. Leave PTT released. Cycle POWER and wait for the simulated rail to settle. Cycling DISPLAY away and back refreshes a stale indication.
4. Return to STANDBY. The panel shows the CPU1 RAM voltage even when the standby LCD has no voltage field. **Release ADCs** restores manual inputs.

**Fit LCD volts** accepts other readings in LOW, MID, MAX order, or HALF, FULL for the 1K Taurus. It takes the running virtual unit's loaded P1 values and gain, then finds the lowest ADC code producing each requested indication. The supply fields show the corresponding simulated no-load voltages. For example, gain 1010 produces 36.0, 44.1 and 50.3 V from model inputs of 35.6592, 43.7138 and 49.8916 V. The extra decimals are numerical model inputs, not measurement precision. Use the editable supply fields directly for independently measured physical voltages. Fitting expects increasing P1 anchors and representable readings. It rejects duplicate commands. Subsequent trim edits affect readings normally. Fit again only to deliberately recalibrate the model. Applying a simulation recreates the virtual module.

[Replay of the reported readings](power-study/rx-repeat.csv) used the live fallback codes and the normal simulated rise and fall constants. All 65 OPERATE samples matched the requested CPU1 RAM value. All 13 STANDBY samples reached zero with RF0 high and TX clear. This checks the fit and control path. The experiment does not independently predict the original readings.

## What selects voltage

The POWER key changes the level field in CPU1 SPI type 0x23 bits 5:4. The simulator's power index is decoded from that same field. The independent checks here are the front-panel label, hardware outputs and loaded calibration values.

| Family | Builds | Observed selection |
|---|---:|---|
| 1.3K pk2 | 13 | P1 LOW/MID/MAX |
| 1.5K pk3 | 13 | P1 LOW/MID/MAX |
| 1.5K Taurus pk4 | 4 | P1 plus RA6 high at MAX |
| 1K Taurus pk5 | 1 | HALF/FULL use the first two P1 bytes. No third level reached |
| 2K pk1 | 6 | CPU2 RG1:RG0 = 11, 01, 00 in LOW, MID, MAX order |

All 31 smaller builds left CPU2 RG1:RG0 at 00 in these trials. On 2K, the 2011 relay circuit selects different supply programming resistances. The unused 10 combination was not generated. See the [selector model](../simulator/wiring.py). No 2K P1 command was observed. CPU1 RG0/RG1 are separate ALC lines.

On smaller units, CPU1 loads P1 from virtual EEPROM 0x80A3, 0x80A4 and 0x80A5. Codes 0–254 are accepted. Erased bytes select firmware fallbacks. Each package was tested at five POWER positions in each of five fixtures, for 925 samples. The fixtures were erased calibration fields, P1 = 87/159/219, voltage gain = 1100, both changes, and P1 = 160/160/160. Inapplicable fields were left untouched. Levels were sampled in OPERATE RX on 40 m. An equal-code test left P1 constant even as the LCD level changed. RA6 continued to follow MAX on all four pk4 builds. Its electrical function remains unconfirmed. P0 is logged separately and controls ALC.

| Cold-start P1 fallback | Packages |
|---|---:|
| 54 / 120 / 220 | 1 |
| 80 / 166 / 230 | 3 |
| 80 / 166 / 235 | 2 |
| 95 / 175 / 235 | 8 |
| 95 / 175 / 230 | 13 |
| 95 / 195 / 230 | 4 |

These are fixture results. Hardware identity and later loader entry can change fallback choices, including 245 for MAX. The experiment verifies the digital command selection. The smaller-board connection from the second pot channel to the supply and the analog transfer curve remain inferred. The simulator interpolates between editable command points. It does not assign an independent voltage increment to RA6.

## How voltage comes back

CPU2 AN1 → averaged 10-bit code → SPI type 02 low ten bits → CPU1 conversion → RAM in tenths of a volt → display and telemetry.

~~~text
base10 = (7820 * AN1 + 5000) // 10000
V10    = (base10 * gain) // 1000
~~~

The order of rounding matters. On 36 packages, the little-endian gain comes from 0x80DD–0x80DE with the accepted range 800–1200. Fallbacks observed were 995, 1000, 1006, 1010 and 1013. May 2011 pk1 uses the first line alone. The [executable check](power-study/voltage-check.csv) compared 147,456 outputs against the original MIPS routines, covering all 1024 ADC codes at each tested gain. Its RAM addresses are offsets. The [direct read survey](power-study/voltage-uses.csv) lists additional GP-relative uses. A direct read scan cannot rule out pointer-based uses.

At fixed AN1 = 500, changing gain from 1010 to 1100 changed the reading from 39.4 to 43.0 V without changing the selected command. In the opposite experiment stepping AN1 through 500, 400, 600, 300 and 500 left the level, P1 and selector unchanged on all 37 builds. These tests support separate command and measurement paths in receive. They do not establish that voltage is used only for display. Some builds also test below 3.0 V during shutdown. See [earlier discharge tests](../docs/RAILS.md).

## Display timing

[650 ms samples](power-study/varied.csv) · [1800 ms samples](power-study/settled.csv) · [Falling step](power-study/lag.csv) · [Synthetic fitted levels](power-study/fitted.csv)

After an AN1 step from 600 to 300, the new CPU1 reading appeared by 250 ms on all pairs, sampled every 50 ms. The LCD followed by 300 ms on all smaller builds, 1100–1150 ms on five 2K builds and 2100 ms on 16_03_16_A_3s.pk1. These are simulated observations for one step and scheduling phase.

All 31 smaller builds contain a two-count change check. For example in 08_06_26_A_V3.pk2, CPU1 +1A24C through +1A274 compares the new value with the cached value plus or minus two before calling +6400. At three seconds the 1.3K preset produced an exact LCD match in 26 of 65 samples. The remaining 39 differed by at most 0.2 V. Reopening the page gave 65 exact matches. The simulator leaves the stock redraw policy intact.

## Offline reproduction

From the lab root with native support built, FW pointing to the private collection and an existing scratch directory in OUT, use the following commands. The final unit tests use the published data without needing product images.

~~~powershell
python experiments/power_path.py "$env:FW" "$env:OUT/power-path.csv"
python experiments/power_path.py "$env:FW" "$env:OUT/fitted.csv" fit
python experiments/power_path.py "$env:FW" "$env:OUT/varied.csv" vary
python experiments/power_path.py "$env:FW" "$env:OUT/settled.csv" settled
python experiments/voltage_check.py "$env:FW" "$env:OUT/voltage-check.csv"
python experiments/voltage_uses.py "$env:FW" "$env:OUT/voltage-uses.csv"
python experiments/voltage_lag.py "$env:FW" "$env:OUT/lag.csv"
python experiments/power_rx.py "$env:FW" "$env:OUT/rx-repeat.csv"
python -m unittest test_power_path test_pa_supply
~~~

The generic fit check used illustrative indicated targets 33, 39 and 48 V, only the first two on pk5, zero rise and fall delay, and seeded P1 codes on smaller builds. All 185 CPU1 endpoints matched. The 1.3K preset replay is a separate test with standard model timing. All edits to test fixtures were in private simulated memory. No real EEPROM access, transmitter operation or firmware uploads were involved.
