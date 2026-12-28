# Can either PIC32 tell that a relay failed to move?

[Hardware index](README.md) · [Relay routing](RELAYS.md) · [Timing-only experiment](ATU-TIMEOUT.md) · [Per-build results](p0-study/observability.csv)

**No tested input identified a stuck ATU contact before rekeying.** All 37 replacement profiles issued the same TX request after release and rekey. Only the independent virtual PA interlock blocked amplification in the stuck case. Keep that interlock enabled. Neither an elapsed delay nor an acceptable SWR proves contact position.

This is an offline result. The original application evidence comes from the [PORT scan](PORTS.md) and [ADC acquisition traces](adc-survey.csv). The paired fault injections use the replacement firmware with the same 37 profiles. They are not 37 physical measurements or original applications executing with mechanical faults. The non-Taurus 1K is outside this set.

## What each input can tell us

| Evidence | Coverage | What it establishes | Limitation |
|---|---|---|---|
| CPU1 RA14 and RA15 | 37 | Drive and SWR protection asserted low | Neither line identifies a relay. A quiet detector can coexist with a stuck contact. |
| CPU1 AN0–5 and AN8 | 37 | Detector, temperature and peak information in the [RF chain](RF-CHAIN.md) | An RF response depends on excitation, load and network together. |
| CPU2 AN0, AN1, AN2, AN8 | 37 | Supply and thermal conditions | No individual coil or contact sensor identified. |
| CPU2 additional AN3–5 | Six 2K | Additional analog samples | No demonstrated contact mapping. |
| CPU1 RD9 and RC3 | Two and three packages respectively | Additional reads in the [pin inventory](PORTS.md) | No established contact feedback function. |
| PTT, BAND DATA, remote, capture inputs | Model dependent | Request, frequency or peripheral activity | A request can be correct even when its route is wrong. |
| GPIO latches, expander output commands and SPI messages | [Board specific](BOARDS.md) | Intended route and communication | A command or acknowledgement does not measure mechanical closure. |

The stock inventory covers 890 identified PORT sites. It excludes independent analog interlocks and does not prove that every unused pin or expander connection is known. The 2K reference drawings cannot establish wiring across all smaller revisions.

## Controlled comparison

[relay_evidence.py](../c-lab/relay_evidence.py) joins the two stock inventories by filename. M denotes CPU1 and P denotes CPU2. The strict replacement pair uses the experimental timed driver. A guest read of the synthetic position word after setup fails the experiment. The host can still inspect actual contact states for scoring.

1. Establish simulated TX at 7.140 MHz. Request 7.160 MHz under PTT with the modeled mute acknowledgement.
2. Run once normally and once freezing the contacts pending at the first motion. This targets the first group only. The resulting virtual L/C/side tuples are (3,5,0) and (1,5,0).
3. Compare both full ADC arrays, external PORT input maps and the RA14/15 mask every 0.5 ms for 270 ms starting at the frequency change. These are simulator input samples, not counts of guest reads. Motion began at 27.5 ms on 30 profiles and 32.5 ms on seven.
4. Release for 70 ms and rekey for 70 ms. Record request and virtual output separately.

**All 19,980 paired samples agreed.** Before rekey the two input histories are indistinguishable at this resolution. After rekey the nominal model produced 400 W and the stuck model produced zero. The plant explicitly compares contacts to commands, so zero output here cannot validate detection by firmware. The shared mute handshake and idealized sensors omit coil currents, bounce transients and wiring faults. No conclusion about every antenna or filter fault follows from this one ATU transition.

### Would reflected power identify the failed contact?

A separate calculation holds the forward detector at 72 counts. For each network it rounds 72 times the magnitude of (Zin − 50)/(Zin + 50) at 7.160 MHz. The calculation never enables RF. The 1,189 loads span 10–150 ohms resistance and −100 to +100 ohms reactance in 5 ohm steps.

* At 50 ohms the commanded network gives **3** reverse counts and the stuck one gives **0**. A lower reading can accompany the wrong relay position.
* 223 loads have exactly equal readings. 1,104 loads differ by at most two counts, including those 223.
* Two counts is a sensitivity example, not a measured noise floor. All profiles reuse the same network model. These are 1,189 distinct loads, not 37 independent antenna sweeps.

Use unexpected RF or a protection trip as a reason to stop. Treat a missing response as ambiguous. A muted exciter, loss of drive, detector failure or incorrect route can look similar. Do not deliberately transmit through a suspect path to identify a contact. The next useful evidence is a board trace from a contact or current sensor to an unused input. Even coil current alone would only confirm electrical actuation.

See the [RF1 circuit and follow-up reset tests](RF1-RESET.md) for the subsequent register, SPI and EEPROM results.

## Watchdog, SPI and reset pin assumptions

The [watchdog runs](p0-study/watchdog.csv) stall just one foreground task while its interrupts continue. Output was still present at the 5 ms expiry sample on all 74 runs. The harness then discards queued SPI words (11 for CPU1 stalls, one for CPU2 stalls) and restarts the affected processor. Output was zero at the first 0.5 ms post-restart observation. Both variants latched FAULT through PTT release. This models lost queued words, not a half-clocked wire transfer. Reset is applied by the harness.

The [148 pull experiments](p0-study/pulls.csv) separately hold a freshly initialized core for 25 ms and substitute one of two external levels for the selected outputs. The survivor keeps running. These are opposite assumptions about a floating output, not a PIC32 boot ROM simulation.

| Paused core and signal | Assumed level | First zero PA sample | Both radio inhibits asserted |
|---|---|---:|---:|
| CPU1 RF1 | Low | 9.5 ms | 9 ms |
| CPU1 RF1 | High | 0.5 ms | 9 ms |
| CPU2 RB14/15 | Low | 0.5 ms | 25.5 ms |
| CPU2 RB14/15 | High | 0.5 ms | 0.5 ms |

With RF1 low, peak output in the gap was 350 W on pk5 and 400 W elsewhere. All profiles remained silent after the gap. The PA model does not establish when external drive stops. Do not add the two experiments' delays as though they were one measured trace. The unknown RF1 pull is a priority for schematic verification.

The separate [EEPROM cut test](../c-lab/check_cuts.py) recovered the old image after a torn target page and the complete new image after a lost acknowledgement on all 37 profiles. This is a cold restart of the virtual journal fixture. The separate [independent reset study](RF1-RESET.md#independent-resets) now covers two active transaction boundaries.

## Related replacement changes

* [Search supervision](p0-study/bounds.csv) now caps automatic searches at 20 seconds, including saved zero preferences. The dashboard offers shorter 5 and 10 second limits. The TR0003 14.050 MHz load (82.8145 + j27.4115 ohms) reached a save on all 37 profiles in 429 ms from the key stimulus. The sampling loop saw 28 contact tuples including the first observation and nine distinct configurations. These are not directly comparable to [stock command changes](../docs/ATU-RESTART.md). A 100 ms test override and a separate 19,900 ms advance of the search start time exercised both expiry paths. Each timed out without changing EEPROM. All 74 subsequent attempts saved successfully. This tests the deadline, not 20 seconds of sustained physical operation.
* [LCD results](p0-study/refresh.csv) versus [previous timings](p0-study/tiles.csv) show a median retune of 53 ms versus 59.5 ms and a maximum of 57 ms versus 91.5 ms. Inversion took 117 ms. Preloaded alerts took 1 ms. CPU1 discards at most one partially composed frame per refresh on frequency or polarity change. It keeps one row per pass. Two rows stalled under traffic. All 518 screen checks passed without a reported scheduling overrun. The change can upload more glyphs. Timings end at simulated page selection, not glass response.
* [P0 preview](p0-study/preview.csv) reports the expected service value alongside the normal compensated output in the strict pair. The preview bypasses cold correction on 29 profiles. Six 2K builds and the 2015 and July 2018 pk2 retain correction. The [stock service power step](p0-study/overrides.csv) matches all 37 at its recorded temperature and level. The 2,200 comparisons use stock temperature tables and the observed gate policy across 110 power selections. Asserting both protection lines and then changing temperature held the potentiometers unchanged. The preview clears on fault. It never opens a service editor or writes a warranty marker.

## Reproduce offline

Use the [strict pair setup](STRICT-PEER.md) and a fresh output directory. Run from c-lab after rebuilding both watch applications and the strict peer. The tests consume the checked-in stock inventories and disposable workspaces.

~~~powershell
python relay_evidence.py "$out/observability.csv"
python reset_trials.py "$out/watchdog.csv" --watchdog
python reset_trials.py "$out/pulls.csv" --pulls
python check_cuts.py
python bounded_trials.py "$out/bounds.csv"
python p0_trials.py "$out/preview.csv"
$env:SPE_LCD_MODULE = "LT-24064A1-603"
python check_tiles.py "$out/refresh.csv"
~~~
