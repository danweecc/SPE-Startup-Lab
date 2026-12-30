# Which settings menus can SPE-dash use?

**Early 2K-FA.** [Seven 2011 to 2013 builds](../hardware/early-2k/README.md#spe-dash-lcd-only-qualification) now support [LCD-only settings](https://github.com/danweecc/SPE-dash/blob/761c675/docs/early-2k-lcd.md) on the development server. Six use the May 2011 profile. March 2013 uses profile 44 with 60 m. The earlier v0.5.22 server required STATUS.

Start with the [45-release register](FIRMWARE-REGISTER.md). The model and version displayed on SYSTEM INFO matter because the same bytes can run different board paths. The register distinguishes the 25 built-in menu libraries, downloaded matches and laboratory observations. The additional surveys below did not change the downloadable list.

## What a successful check means

SPE-dash 0.5.20 uses the library to interpret each cursor stop, its permitted values, when an edit takes effect and what CAT choices to expect. It walks the LCD menus using panel keys. It can use an exact match, infer a match between two identical surrounding libraries or try the nearest release for the model and firmware family. A release date alone cannot establish a match.

The [production survey](https://github.com/danweecc/SPE-dash/blob/main/core/src/menu/engine.rs) checks MAIN, OTHER SETTINGS, antenna assignments, temperature and fans, tunable antennas, RX antennas and the current CAT configuration on these standard 1.5K releases. It does not navigate every possible radio, perform a restore or measure the side effects of saving. The server's `safe` result below means the active survey passed. A page can look the same while a SAVE on that page changes another setting.

## Additional stock builds

Of 17 requests, 14 completed all seven checks and three stopped at Taurus identification. All 17 recorded zero CPU1 EEPROM writes and zero changed bytes during the request.

The [LAB2 results](../evidence/menu-revisions.csv) use a fresh server configuration for every synthetic identity. We counted CPU1 EEPROM write events and compared the entire virtual CPU1 EEPROM before and after each request. Startup writes precede this interval. These tests use no physical connection.

| Firmware | Identity bytes, decimal | Selected library | What to retain in a menu profile |
|---|---|---|---|
| 13 Feb 2019 B | 15, 25 | July 2019 A | Survey and sampled saves matched. Runtime Icom behavior differs. |
| 17 Apr 2020 A | 15, 25 | July 2019 A | Survey and sampled saves matched. |
| 30 Sep 2020 D | 15, 25 | May 2021 A | Read matched. CONFIG side effects follow July 2019. |
| 2 Dec 2020 C | 15, 25 | May 2021 A | Same distinction as September. |
| 28 Mar 2025 Taurus | 61 | None | Identification stopped before the page walk. No cable selector in the independent scan. |
| 29 Apr 2025 Taurus | 61, 62 | None | Same outcome for both identities. |
| 29 Jul 2025 A V3 | 15, 25, 35, 42, 44, 46 | June 2026 A V3 | Read matched. July lacks the polling/passive choice. |

For the Taurus failures the server reported model `1.5K`. The [fallback parser](https://github.com/danweecc/SPE-dash/blob/main/core/src/menu/jobs.rs) takes the first word after EXPERT. The [library search](https://github.com/danweecc/SPE-dash/blob/main/core/src/menu/library.rs) compares with `1.5K-FA` for the Taurus entry. Resolving that name alone would still leave a different cable menu and CI-V range.

## Separate save tests on disposable boards

These tests deliberately change virtual EEPROM. They are separate from the read-only dashboard survey. Each probe restores its own simulator checkpoint.

- **February 2019.** All [86 CAT save samples](../evidence/feb19-cat.csv) across both inputs, including all eight Icom baud rates per input, matched July 2019 after excluding the build ID and filename. Six SET probes per bank also matched, including the recorded screens and EEPROM differences. See [bank A](../evidence/feb19-a.csv) and [bank B](../evidence/feb19-b.csv).
- **September and December 2020.** With the tested RX assignment, changing REMOTE ANT SWITCH, SO2R MATRIX or COMBINER individually on May 2021 also changed `0x80E2` in bank A or `0x80E3` in bank B from `FB` to `FF`. The same trials on both 2020 builds left that byte alone. Compare IDs 32 and 33 with 3 and 20 in [bank A](../evidence/policy-a.csv) and [bank B](../evidence/policy-b.csv). A restore should re-read the dependent settings.
- **2025 standard and Taurus.** All three builds match January 2024 standard PK3 in the [sampled CAT saves](../evidence/cat-saves.csv). Each has 24 distinct interface, model and option combinations per input. The corresponding June 2026 libraries describe 44 combinations with additional mode or cable choices. The 2025 Taurus CI-V ceiling is AFh, compared with BFh in June 2026. See [choice records](../evidence/cat-choices.csv). Matching CAT samples across models does not verify the whole SET tree.

## Repeat the experiment

Use the [native simulator](WEB-LAB.md) and a LAB-enabled SPE-dash server. Stop other clients of local LAB2 port 17332. Use a private directory for raw LCD reports. Run from the Startup Lab root with a new report directory.

```sh
python experiments/menu_revisions.py private-reports survey.csv --library /path/to/firmware --server /path/to/spe-server
```

To regenerate the summary from existing reports, omit both options. Add `--compare-saves /path/to/13_02_19_B.pk3` to repeat the isolated February CAT and SET experiments alongside the summary. This checks the saved records against the July 2019 baseline. No test here certifies installation or restoration on a physical amplifier.
