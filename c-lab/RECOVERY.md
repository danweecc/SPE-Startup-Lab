# Independent resets, ATU memory and frequency selection

See [the follow-up tests](STABILITY.md) for the counter fix and optional simulator checkpoint.

These tests run entirely inside Startup Lab. The reset results cover the replacement CPU1 and CPU2 applications on 37 virtual board profiles. The band and 3.552 MHz investigations execute SPE applications. No firmware, EEPROM image or antenna sweep is distributed here.

## What a single reset now does

The replacement pair returns to an **inhibited fault state**. Recovery here means opening the transfer path in sequence, preserving the inductor command and returning a verified radio override. It never authorizes a restart into OPERATE.

* Before changing exciter power, CPU2 sends CPU1 the input, protocol mode, original power and proposed override. CPU1 records the current radio configuration and echoes the record before CPU2 can issue the change. Either processor can now lose RAM once during a verified override.
* CPU1 reads MCP23017 address 0x21, OLATA register 0x14. A residual K_OUT command at startup forces lockout. The low seven bits belong to the inductors. Returning the transfer path reads the latch again and preserves those bits. The recovery path requires two agreeing reads. They confirm an electrical command only. There is no contact position feedback or complete I²C fault model.
* CPU2 reports fresh idle notices only with both PTTs released, both transmitters inhibited, zero supply request and a recent command. CPU1 looks for 30 ms quiet, rejects stale reports and requires quiet ADC and drive indications. Where still commanded, KIN opens first. The fault recovery code allows 14 ms settling after changes. Only a parked output permits radio reconciliation.
* A surviving CPU2 uses its own session. A restarted CPU2 obtains the mode, configuration and power pair from CPU1. A fresh power query must report the expected override before a return write. A second query verifies the original value. A different value is treated as an external edit. An already restored radio needs no write.
* The private SPI additions use decimal groups 48/49 for the two offers and echoes, 51 for idle notices, 52/53 for return authorization and 54 for peer lockout. The ordinary safety and pair handshakes remain separate. These frames apply only to our two replacement guests.

[Transfer interrupted](../hardware/recovery-study/paired.csv) and [already keyed](../hardware/recovery-study/keyed.csv) each cover 37 profiles × two processors. The first case resets 7 ms after requesting PTT. The second waits another 70 ms, with both transfer commands active. The fixture deliberately places 0x35 in the inductor bits, holds PTT another 100 ms, then releases it. Each trial checks the saved setting of 73, a fresh command and readback, no EEPROM change and a separate cold boot. The 0.5 ms observation interval limits timing precision. The keyed case models PTT and transfer commands without sustained RF.

[Radio variants](../hardware/recovery-study/radios.csv) exercise both inputs and both processors on profile 1 with FLEX, Kenwood, Yaesu and Icom. CI-V uses 173 on the 0–255 scale. [Negative controls](../hardware/recovery-study/negative.csv) cover an independent edit, an already restored value, silence, renewed PTT, interrupted SPI and continuing detector activity on profile 0. No return power write is allowed in these controls.

**Limits.** A shared power loss or two resets before reconciliation can erase both RAM copies. We intentionally leave factory and tuning EEPROM untouched by reset recovery. A radio swap to a unit with the same protocol, address and power cannot be distinguished with these replies. The tests do not certify real RF shutdown, bus timings, relay positions, interrupted writes to the radio or every possible reset phase. Do not use the lab firmware on an amplifier.

## 2K-FA startup cache

On profiles 4, 5, 10, 26 and 27 the stock application keeps a band, an ordered frequency index and an ATU memory selector. These are different values. For example at 5.118 MHz the index is 57 and the memory selector is 260. At 7.055 MHz they are 77 and 57. The 60 m entries occupy indices 53–72 while their memories begin at 256. Subsequent standard-band indices in these tests exceed the selector by 20.

On 13_08_20_D.pk1 the CPU1 code references EEPROM 0x8041 at offsets 0x8664 and 0xBFE4. The RAM band starts at 0x14FA and the index at 0x14FC. The other input has a 20-byte RAM stride. The [earlier RAM controls](ADMISSION.md) moved the symptom by changing the index.

The new [200 cold-start cases](../hardware/recovery-study/boot.csv) preload virtual band and index bytes at 0x8040–42 and 0x805B–5D. They exercise both inputs and ten bands on five builds. All 100 consistent controls selected correctly. In all 100 deliberately inconsistent fixtures, the reported frequency was correct while the stored band persisted when the requested index equalled the cached one. Input switching alone did not repair the second input. The earlier erased fixture booted with band 2 and index 57, explaining the 5.100–5.124 MHz symptom. This establishes a reproducible condition, not its incidence in normal field use. The 2011 PK1 has a different band map and is excluded from this inference.

Validate band, route, selector and bypass together before using a tuning memory. Repeating a frequency report cannot establish that the band hardware changed.

## Why 3.552 MHz can take seven seconds and still fail

The [37 original runs](../hardware/recovery-study/stock.csv) start at a simulated 5 W on TR0003, 3.8535 bare SWR. Twenty profiles refuse the search. The other 17 complete 97 transitions, reach a best observed 3.8206, finish at 3.8535 and actually change three erased bytes to zero in the order 0x10455, 0x10456, 0x10454. State 9 means completion here. It does not promise an improved match.

The [command trace](../hardware/recovery-study/path.csv) on 24_01_24_A_V3.pk3 shows why the starting memory matters. With an empty memory the search never exceeds L=32 or C=128. L=16 at C=0 initially makes the match worse. The algorithm reverses and probes the other axis. A much better region exists beyond the explored area. With an initial L=45, C=170 on side 1, the first increase to L=61 improves SWR from 2.0197 to 1.4915. The search reaches L=77, C=186 and 1.0374. The ideal column evaluates commands immediately. Plant columns can lag at the instant of a command. The final result is sampled after settling.

[Populated memory controls](../hardware/recovery-study/retune.csv) cover five higher-limit builds plus a lower-limit control. On each higher-limit build a poor L=4, C=22, side 0 seed was replaced by 0, 0, side 1. The good L=75, C=187, side 1 seed finished at 1.0056 with three writes but zero changed bytes. Cutting drive at 1.2 s in the two searching cases gave state 13 and zero writes, even where a better match had already been measured. This behaviour is specific to the tested termination paths.

## Detector and sweep

The [portable detector](atu_detector.h) reproduces the original forward and reflected scaling, truncation, alternate forward source, floor and saturation. The supervised AUTO probe uses the standby path with a conservative limit below 3.50. The OPERATE conversion is a reference function, not a change to all PA protection. [Bridge verification](check_bridge.py) checks 2,673 vectors derived from the 198 detector replay rows and model edge cases.

The [full sweep](../hardware/recovery-study/sweep.csv) covers all 3,348 previously catalogued profile/frequency pairs. Each pair receives one assigned detector and counter condition. Noise is 0, 0.55 or 1.25 counts on the PA bridge. Nonzero noise uses the finite-Q network and ripple model. The counter stimulus is shifted by −50, 0 or +50 ppm. These are stratified tests, not nine runs at each point. The original [baseline](../hardware/tr0003-study/comparison.csv) used different timing and detector conditions. The final reset-only interlock refinements were tested separately.

| Counter offset | Saved | Protection | No start | Cancelled |
|---|---:|---:|---:|---:|
| −50 ppm | 230 | 781 | 59 | 47 |
| 0 ppm | 318 | 796 | 0 | 0 |
| +50 ppm | 319 | 798 | 0 | 0 |

The 867 saved trials had median SWR 1.0380, worst 1.1293, median 630.5 ms and ten transitions. On those same points the archived stock median was 1.2265, 11,332 ms and 193 transitions. These are descriptive results for the matched subset. The stricter guard excluded 375 stock completions. No unsuccessful AUTO case wrote EEPROM.

The [106 offset controls](../hardware/recovery-study/control.csv) repeat the same loads and detector seeds at zero offset. 87 saved and 19 hit protection. No-start means no pulse by 200.5 ms. Cancellation records the firmware withdrawing its pulse and entering HOLD. The exact frequency comparison can cancel on a single count change. The acquisition and readiness paths deserve separate timing tests before changing any tolerance.

For the 100 saved cases at 14.050, 14.282 and 21.126 MHz we restarted with the saved virtual EEPROM and nominal counter. 96 recalled immediately. The [four exceptions](../hardware/recovery-study/edge.csv) measured 14.049 MHz under negative offset and saved slot 73 at 0x104DB. Nominal and positive offsets selected slot 74 at 0x104DE. Repeating the original offset restored all four matches. Do not silently copy one slot into its neighbour.

## Reproduction

Use the environment from [TR0003](TR0003.md). Run from c-lab with assertions enabled in a disposable checkout. Set $fw and $sweep to local inputs. Use empty output files for fresh sweeps. The runner resumes by profile and frequency, so never reuse a partial sweep after changing inputs or guest builds.

~~~powershell
$out = "../hardware/recovery-study"
python -c "from build import build; build(watch=True); build(watch=True,autonomous=True); build(watch=True,autonomous=True,page_test=True)"
foreach ($mode in "paired","keyed","negative","radios") {
    python reset_session.py "$out/$mode.csv" "--$mode"
}
python route_boot.py $fw "$out/boot.csv"
python search_writes.py $fw $sweep "$out/stock.csv"
python retune.py $fw $sweep "$out/retune.csv"
python search_path.py $fw $sweep "$out/path.csv"
python check_bridge.py
python recovery_sweep.py $sweep "$out/sweep.csv"
python recovery_sweep.py $sweep "$out/control.csv" "$out/sweep.csv"
python edge_recall.py $sweep "$out/edge.csv"
python check_recovery.py
~~~
