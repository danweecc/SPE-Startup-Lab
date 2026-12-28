# ATU carrier loss and recovery

[Hardware index](README.md) · [Original P0 controls](P0-OVERRIDES.md) · [111 traces](p0-study/timeouts.csv) · [Experiment](../experiments/atu_timeout.py)

**The roughly seven-second delay includes a retry period and a separate three-second warning.** On all 37 original images, restoring the carrier after one second allowed the search to finish. Returning after four seconds was too late on 36 images. The 2011 2K accepted the four-second return because much of that interval was spent in its startup states.

These are simulated observations. Use disposable virtual EEPROM. Do not key a physical amplifier to reproduce them.

## What the detector waits for

The fixture applies 10 W into a synthetic 50 Ω load at 7.140 MHz and removes drive 40 ms after search enable. PTT stays asserted. Time zero is the second activation action, normally PTT. The 2011 image expects PTT before TUNE. The loss remains permanent or ends after 1,000 or 4,000 ms. The time columns use a 0.5 ms sampling grid.

| Original group | Count | Weak forward reading | Retry interval | Windows through exhaustion |
|---|---:|---:|---:|---:|
| 1.3K, 1.5K and Taurus | 31 | below 26 | 47 ms | 81 |
| 2K 2016 onward | 5 | below 21 | 47 ms | 81 |
| 2K May 2011 | 1 | below 21 | 42 ms | 81 |

The cutoff is an internal integer in the measurement helper, not watts or SWR. On June V3 the helper at +CC18 decrements the byte at RAM 0x18D. On expiration it evaluates accumulated forward and reflected readings shifted right five places. At +CC6C it compares the forward result against 26. A weak reading zeroes the SWR result. If retry byte 0x18C is nonzero, the helper decrements it and reloads 47. After the 80th decrement it still waits for one more measurement window. The state handler sees the zero result on exhaustion, records the warning and enters state 13.

### Worked example for 08_06_26_A_V3.pk2

| Simulated ms | Event |
|---:|---|
| 503 | ATU enabled |
| 536 | State 4 |
| 543 | Drive removed |
| 583 | First retry decrement |
| 4,296 | 80th decrement |
| 4,343 | Final window fails. Enter state 13 |
| 7,344 | State 10 |
| 7,345 | Enable flag clears |

The first retry occurs only 40 ms after removal because the 47 ms window was already running. From state 4 to state 13 the total is 81 × 47 = 3,807 ms. The corresponding duration on the 2011 2K is 81 × 42 = 3,402 ms. The 2011 sequence also spends about 1,501 ms in state 16 before reaching state 0.

On June V3 the zero-result path at +D81C sets bit 0x100 and captures the time. The state 13 handler at +D3F8 compares against the saved value plus 0xBB8 (3,000). The inclusive comparison accounts for 3,001 observed milliseconds. It clears that warning bit, goes to state 10, then clears enable a millisecond later. Four 3,000-count timer sites were identified per image. The loss experiment exercised the state 13 branch. It does not establish that every fault follows this path. The same logic is not a global limit on the duration of a search with valid readings.

## What survives

| Return of drive | Search result | EEPROM observation |
|---|---|---|
| Never | 37 reached the loss timeout | No writes observed at or above 0x10000 |
| After 1 s | All 37 reached the successful path | Three distinct upper-memory addresses written per run |
| After 4 s | Only the May 2011 2K recovered | Three addresses on that build, none on the other 36 |

When loss persisted, 26 builds already showed the fixture's 4/22 network at flag clearance. Ten still showed 4/26 but reached 4/22 by the post-release sample. The pk5 fixture remained at 0/0 with a different capacitor side. The CSV records L, C, C_IN and C_OUT command values at the second activation action, at flag clearance and 600 ms after PTT release. The initial value can precede recall of the stored match. A relay command snapshot is not evidence of a memory write or a settled physical contact.

## Replacement drive policy

[CPU1](../c-lab/unified.c) now selects explicit normal, manual and automatic drive paths in the strict offline pair. [The matrix test](../c-lab/drive_trials.py) seeds LOW/MID/MAX as 61/109/177 at 40 m, enters manual trim, exits, starts automatic tuning and interrupts the carrier. [All 37 profiles](p0-study/drive.csv) matched the independent [stock table](p0-study/seed.csv) at manual entry and automatic arm.

| Group | Manual | Automatic |
|---|---:|---:|
| 30 fixed-code profiles | 140 | 140 |
| 2015 pk2 and five later 2K profiles | 166 | 177 |
| 2011 2K | 109 | 109 |

P1 stays at the operator-selected level. Both exits returned to the normal compensated code without modifying virtual EEPROM. The replacement does not implement the warranty editor, copy the stock warning delay or write potentiometers while external RF, PTT or a latched fault blocks selection. The restored normal code can therefore be deferred until idle. This is a replacement policy, not full timing equivalence.

## Independent processor resets

The [reset fixture](../c-lab/single_reset.py) restarts one replacement processor while preserving the peer's RAM and queue, the external inputs, PTT, expanders and potentiometers. It requires the strict pair and idle EEPROM. The [222 trials](p0-study/single-reset.csv) cover both CPUs on every profile during TX, during TX with a 25 ms pause after reset initialization while the peer runs, and at first pending relay motion on a 7.140 to 14.050 MHz change with simulated mute acknowledged.

Output was zero at the first 0.5 ms sample, including switches already silent, and remained zero for 150 ms with PTT held. Both inhibit paths were asserted by 0.5 ms except when CPU1 paused and CPU2 took 9 ms. The table shows the state with PTT held and 100 ms after release.

| Reset | TX or paused restart | During switching |
|---|---|---|
| CPU1 | FAULT throughout | HOLD then STANDBY |
| CPU2 | FAULT throughout | FAULT throughout |

This test starts at virtual reset initialization. Boot ROM, floating pins, brownouts and interrupted EEPROM transactions remain outside its scope.

## Can relay delays replace contact feedback?

The experimental strict pair with timed_relays=True waits 12 ms from the latest coil command in each group and requires at least 5 ms quiet. The [test](../c-lab/switch_interrupt.py) checks that the guest never reads simulated contact feedback slot 96 after setup. Residual RF appears on virtual ADC2. The separate board model still tracks contact position and can suppress PA output.

The [148 trials](p0-study/timed.csv) switched from 7.140 to 7.160 MHz under PTT with simulated mute acknowledged, then released and rekeyed. Each result held across all 37 profiles.

| Case | Result |
|---|---|
| Normal | HOLD then TX on rekey |
| 12 ms RF tail | FAULT before relay motion |
| 8 W returns during motion | FAULT by the next 0.5 ms sample |
| Stuck contact | Guest requested TX and released RF1 on rekey despite mismatch |

**Only the virtual PA model kept output at zero in the stuck-contact case.** A deadline cannot establish contact position. The default retains simulated feedback. These tests establish neither physical feedback wiring nor safe switching times on an amplifier.

See [contact feedback and reset assumptions](CONTACT-FEEDBACK.md) for the paired stuck-contact traces, the effect of RF1 during reset, and the replacement search deadline.

## Reproduce offline

Use the [strict build setup](STRICT-PEER.md) from c-lab. The original trace requires a private firmware collection. The replacement tests use only the generated profile tables.

~~~powershell
$env:PYTHONPATH += ";../experiments;."
python ../experiments/atu_timeout.py $firmware "$out/timeouts.csv"
python drive_trials.py "$out/drive.csv"
python reset_trials.py "$out/single-reset.csv"
python switch_interrupt.py "$out/timed.csv" --timed
~~~
