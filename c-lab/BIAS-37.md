# Bias, input switching and analog protection

[Follow-up on CPU1 scheduling, RF monitoring and interrupt capability](RF-PATH.md) | [Previous 37-build study](SWITCH-37.md) | [Board model](../docs/MOTHERBOARD.md) | [Bias and levels](../docs/BIAS.md)

These are simulator results for 37 catalog entries. The 1K Taurus is included, the original 1K-FA is excluded. All timing is relative to the beginning of each stimulus. A firmware command is not a measurement of coil motion, RF power, transistor gate voltage or PA current. Do not use these timings to sequence hardware.

## The previously missing input relay signal

On the [2011 2K-FA schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), PDF pages 18, 19 and 31, follow the bends around ENVREG and Vcap. CPU1 **RD6, pin 83**, drives KIN_ through U13 to KIN. RD7, pin 84, drives /IN1_2. The input board ULN2004 drives K3A. K3B steers the signal after the input detector toward bypass or the PA. K_OUT controls the separate output relay. Every control run had RD6 low before keying, high by the end of the key-down stage and low again after release. Mapping this pin onto the smaller boards is an inference.

### Bias and ALC are separate

* CPU1 RF1, pin 88, goes via U13 and /ON_BIAS to D9 and R24 on page 15. U28 and U27 feed the U22C/D bias controller via D7 and D6. The Q2/Q3 output is BIAS at TP11. A high RF1 can inhibit bias and a low RF1 cannot prove that bias exists.
* U28 compares the rectified FREQ_PW_IN path against the TP15 reference. U27 compares PR1 with a reference derived from forward power. Each comparator also has a separate diode, RC and Schmitt path to CPU1. The pin and the analog gate need not have identical timing.
* The two paths share input sensing with the ALC system only on the drive side. U12 P0 feeds ALC_LEVEL. U31, U22A/B and the U24 switches form the feedback path to the radio. RG0 and RG1 select /ALC1 and /ALC2. The 2K drawing leaves P1 disconnected. Smaller boards may differ.
* The emulator test test_bias_before_cpu_pin starts from nonzero simulated output, inserts an artificial 4 ms digital delay and crosses the drive limit. The first 0.5 ms update drops bias and output with the input pin still high. The replacement CPU then latches the trip. This validates model ordering only.

## Counter-driven switching

Fresh CPU pairs with marked tuning records, disabled CAT and continuous PTT1. After 160 ms the emulator applies constant AN0 and AN2 samples of 250 and starts the frequency counter at 14.060 MHz. After 750 ms it changes to 7.140 MHz for 800 ms, followed by 7.160 MHz. The control holds this last step for 800 ms. Each fault trial holds it for 1900 ms. Release is observed for a further 500 ms. The ADC samples are intentionally independent of the outputs.

The windows span the first to last changed filter or ATU word, excluding K_OUT. Numbers are builds with the indicated logic levels throughout that window.

| RD6 KIN | CPU1 RF1 | CPU2 RF0 | Interband | Adjacent memory |
|---|---|---|---:|---:|
| high | high | high | 12 | 12 |
| low | low | low | 9 | 9 |
| high | low | high | 7 | 7 |
| high | high | low | 5 | 6 |
| low | high | low | 3 | 3 |
| high | low | low | 1 | 0 |

**Twelve builds dropped KIN on each transition.** Nine of those had RF1 low during the writes. In 30_09_20_D.pk2, KIN fell at 97.5 ms, routing changed at 103.5-104 ms and RF1 rose at 121 ms. Thus a check of RF1 alone misses an earlier change to the input path. The 6 ms command separation does not establish actual isolation.

On 08_06_26_A_V3.pk2, KIN and K_OUT stayed high. RF1 rose and RA7 fell at 92 ms. RF0 rose at 92.5 ms, P0 changed from 51 to 49 at 166 ms and the routing commands occurred at 222-244 ms. RF1 fell at 337 ms, RA7 rose at 342 ms and RF0 fell at 359 ms. On the adjacent step P0 stayed at 49.

Across the 37 controls P0 changed in every interband case and no adjacent case. No ALC select or P1 change appeared on either transition. RA7 toggled on 14 builds. Only 28_09_21_A_V3.pk3 toggled RG14. There is no evidence of a universal ALC mute here. Neither RF0 polarity nor the external destinations of RA7 and RG14 are established for all boards.

### Phase-dependent exception

For 21_09_22_A_V3.pk2 the baseline RF1 high interval lasted from 97 to 167 ms. RA7 returned high at 172 ms. Routing changed at 192-193 ms with RD6 and K_OUT high and RF0 low. Varying only the 14.060 MHz dwell from 638 through 878 ms in 16 ms increments reproduced this pattern at offsets -96, 0 and +96 ms. In the other 13 trials RF1 was high during the writes. The June 2026 PK2 kept RF1 high during all 16 windows. These are sampled phases, not event probabilities. The 2022 case merits further investigation of the scheduling path. There is no basis here to conclude that physical relays switched under power.

## Protection qualification

At +50 ms on the adjacent step inject one low pin, either continuously until release or for 50 ms. The emulated CPU input is sampled every 0.5 ms. The LCD is checked every 5 ms. These tests deliberately bypass the analog comparator model to isolate the firmware.

| Input | Held warning | Pulse warning |
|---|---:|---:|
| RA14 /PW_IN_PROT | 37 | 0 |
| RA15 /SWR1_PROT | 35 | 8 |

In 18 held drive trials and 17 held SWR trials, at least one routing command still occurred while the pin was asserted. The 2011 2K displayed both warnings in separate trials at 1115 ms with KIN and K_OUT still high and RF1 high at the end of the step. In the other 36 drive trials both relay commands were low by the end. All eight pulse SWR warnings ended the stage with both relay commands low and RF1 high. These are snapshots before PTT release.

The eight short SWR warnings appeared at 160 or 175 ms from step start, after the pin recovered. They occurred on 30_09_20_D and 02_12_20_C for both 1.3K and 1.5K, 21_09_22_A_V3.pk2, 29_07_19_A.pk3 and both 17_04_20_A and E PK3 revisions. A blank warning field says only that no sampled warning was visible. The two sustained SWR exceptions are the 2015 and 2018 PK2 profiles.

For the replacement keep the independent comparator gate, retain a fault cause through transient recovery and require a valid settled route before simulated output. Avoid relying on an ALC cable, one GPIO, an LCD message or a single fixed timer as evidence that RF has disappeared. No physical PA permission is enabled.

## Reproduce

From the [lab environment](UNIFIED.md), create an empty output directory and run the following with the private firmware folder. The generated viewer works offline. Timing columns ending in _edges list all sampled changes in ms. Columns ending in _window show distinct levels between the first and last routing commands. Blank windows have no routing change. CPU2 RF0 high throughout a window may represent a static level.

```text
python bias_probe.py IMAGES OUT/routes.jsonl 5 control drive swr drivepulse swrpulse
python bias_phase.py IMAGES OUT/offsets.jsonl
python bias_report.py OUT
python -m unittest test_interlocks
```

Raw tuples are elapsed ms, CPU1 RF1, CPU2 RF0, CPU1 RA7, CPU1 RG14, K_OUT, expander words 0x20, 0x21 with bit 7 masked, 0x22, CPU1 RG1:RG0, P0, P1, RA15:RA14, CPU2 RG1:RG0, CPU1 RD6 and CPU1 RD7. Traces capture changed levels only. Simultaneous edges cannot be ordered more finely than the sample period.
