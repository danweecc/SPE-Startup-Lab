# Can the drive comparator prove RF silence?

**No.** On the reference circuit, U28 can still detect excessive drive when the AN4 peak branch and the counter fail separately. Ordinary RF can be present with no trip. A failure before the branches split can also blind U28.

This investigation uses replacement AUTO on 37 board profiles. The circuit interpretation comes from the [2K-FA signal map](../../INPUT-SENSING.md) and [sheet 15 component analysis](../../INPUT-OVERDRIVE.md). The shared model is an assumption for the other families. No physical threshold, relay timing or independence was verified. All power levels below are offline test stimuli.

## 1. Where independence ends

The 2K-FA drawing places TR1 after the input selector and before K3. Its sample runs through JP5 to FREQ_PW_IN. The NE592 and divider feed the counter. D11 supplies the envelope for U28 and the ALC regulator, with a separate peak path to AN4. U28 has a direct bias inhibit branch and a filtered, active-low CPU1 /PW_IN_PROT indication on RA14. The two outputs share the overdrive decision.

The [185 paired CPU trials](protection.csv) used 7.140 MHz, input 1 and a 50 Ω load. The virtual exciter ignored inhibit for 180 ms after release. The independent detector was enabled throughout. Its veto explains why no transfer command occurred. RA14 alone did not provide that protection.

| Test on 37 profiles | Observed on all 37 |
|---|---|
| Healthy sensing at 5 W | No comparator trip or mismatch warning |
| AN4 and counter failed downstream at 5 W | No comparator trip. CPU1 flagged the disagreement |
| Shared sample lost before TX at 5 W | Same result, including loss of the drive sample to ALC |
| Shared sample lost on release | No advance warning. Independent detector withheld permission |
| Downstream failures at 100 W with open ALC | Direct inhibit and RA14 asserted in the first RF sample |

A zero trip time in this table's CSV means the first nonzero RF sample. Blank timing fields mean no event. The [888 analog trials](analog.csv) isolate the detector from subsequent firmware reactions. Each uses the profile's observed P0 code, two cable states, two pickup states and six requested powers. The 85 W model reference is a proxy derived from the drawing. With the sample intact and cable open, 0.25, 5, 50 and 85 W produced no trip. At 86 W the direct inhibit appeared by 0.5 ms and the digital indication by 1.5 ms. At 100 W both appeared by 0.5 ms. Loss of the shared sample prevented both indications even at 100 W. The time step is 0.5 ms.

## 2. ALC and exciter suppression

With the selected ALC path connected, 5 W stayed at 5 W. At 100 W requested, modelled drive after 100 ms ranged from 22.85 to 47.90 W across the P0 values. With no shared sample the regulator had no error demanding reduction and drive stayed at 100 W. These are synthetic radio responses with a fixed control code. [The ALC circuit](../../ALC-FEEDTHROUGH.md) regulates level and cannot certify silence throughout contact motion.

## 3. Firmware diagnostic

[CPU1](../../../c-lab/relay_lock.c) records notice bit 16 during admitted TX in pickup mode after 25 firmware milliseconds of nonzero AN2 with AN4 zero and no counter activity. The first observation arrived 24.5–25 ms after the first RF sample. The firmware retains the notice for about 250 ms after the last alert. The web fixture also records it through the trial. There is no EEPROM write or new transfer permission. This diagnostic can miss short transmissions, a failed output bridge, retained peak values or a failure at release. A late loss leaves [identical measured PA indications](../matched.csv) with a silent or transmitting radio.

## 4. Can another relay isolate the input?

The [nine possible K3 and K15 position combinations](routes.csv) use the [2K reachability model](../../../simulator/relay_qualification.py) once. Each contact can be in either settled position or moving. The selected source reaches K3 in all nine. Opposite settled positions interrupt the ideal forward path to the antenna, but a contact must move under possible drive to get there. K15 can still see the bypass or PA branch. Antenna selection is downstream. Switching the selector first transfers the problem to a point exposed to both radios and the auxiliary path. No independently verified RF dump path was identified. These are possible routes, without estimates of current or reverse power.

## 5. Processor reset

The [185 reset replays](hold.csv) reuse [previously measured simulated inhibit delays](../retention.csv) with a hypothetical independently powered K3 latch. All 37 use the same 2.5 ms inhibit delay. PTT clears at 10 ms, the latch requires 2 ms of quiet, and observation ends at 80 ms.

| Release evidence | First modelled K3 movement |
|---|---|
| Treat inactive overdrive comparator as quiet | 19.865 ms with 5 W present |
| Independent detector sees continuous drive or reports unknown | Held through 80 ms |
| Drive ends at 20 ms | 29.865 ms with zero drive |
| Drive ends at 20 ms and returns at 25 ms | 29.865 ms with 5 W present |

The last case defeats a one-way latch. An independent indication must be paired with suppression that remains effective through travel and reset. No such hardware is established here. The web detector alone cannot keep a reset CPU's output asserted.

## Reproduce

From the project root with bundled v0.28.0 AUTO guests, run `python tests/web_input_protection.py results`. The script writes the four CSVs in this directory's format. Use [the web controls](../../../docs/WEB-LAB.md#lose-the-shared-pickup) to try the fault interactively. The analog sweep and mechanical reset replay run separately from the paired CPU test.
