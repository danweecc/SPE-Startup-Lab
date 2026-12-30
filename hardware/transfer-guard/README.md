# AUTO transfer guard and reset limits

[Previous experiment](../hot-transfer/README.md) · [CPU1 transfer code](../../c-lab/relay_lock.c) · [Gate acquisition](../../c-lab/watch.c) · [Trial matrix](pickup.csv) · [Recovery](rekey.csv)

**The input counter can now stop a transfer even if the input ADC reads zero.** This applies when the counter represents an RF pickup. The two channels share the upstream sampling transformer in the 2K reference design. Independent software decisions cannot protect against failure of that common pickup.

## Results on 37 replacement profiles

The [407 trials](pickup.csv) used the [paired guest builds](guests.sha256). Each profile ran the same 11 cases. The 37 cases per row below describe agreement across profiles, not independent confirmation of the electrical assumptions.

| Trigger | Observations in simulated time |
|---|---|
| AN4 forced to zero, counter still seeing 10 W | Both contacts held on all 37. The previous implementation moved both. The disagreement flag appeared after 23–29.5 ms. |
| Counter pulses removed, AN4 still active | Both contacts held. The persistent RF indication appeared at 100.5–101 ms. |
| Unkey or RA14 trip with a radio ignoring inhibit | Neither relay moved in 180 ms. This does not establish safe dissipation under prolonged drive. |
| Unkey or RA14 trip with slow decay | K3 first moved at 65.865–75.365 ms and K15 at 79.86–89.36 ms. Both were below the 1 mW comparison level. There was no disagreement warning. |
| Drive persists until 150 ms after unkey | K3 moved at 173.865–183.365 ms. K15 followed at 187.86–197.36 ms. The warning cleared within the 500 ms trial. |
| RF returns during K3 travel | All 37 detected the event. K3 still saw 10 W. CPU1 deferred K15 until after the burst. |
| RF returns during K15 travel | All 37 flagged the event and recorded hard protection (520). K15 still saw 10 W on its bypass throw. |
| CPU1 resets with a slow or unresponsive radio | In both cases the CPU2 inhibits asserted at 2.5 ms. K3 moved at 7.865 ms with 10 W available. |

A [separate recovery run](rekey.csv) on each profile completed the same 150 ms sustained-drive scenario. With both contacts in bypass, a refreshed CAT frequency alone kept both transmitters inhibited. On fresh PTT, input 1 was released 35.5–40 ms later. CPU1 EEPROM remained unchanged.

## Operation

CPU1 checks both channels on the transfer path. An ADC indication or counter activity can veto the next command. Ordinary transmission after permission has been issued is exempt. During pre-bias the guard still applies.

* The ADC path includes the existing scan history for AN0, AN2 and AN4. The timer interrupt records Timer4 counts and IC1 activity on completed gates, including when the foreground is handling a fault. The foreground also checks ongoing activity. It requires two consecutive empty gates, a recent gate within 10 ms and the expected Timer4 enable, external clock and paired timer bits.
* After either channel blocks a transfer, the 6 ms quiet interval must elapse. CPU2 still has to confirm inhibition and a quiet supply. CPU1 waits 14 ms after each transfer command before treating the relay as settled. These are firmware policies and timing estimates.
* RF detected during that travel interval blocks subsequent movement and keeps PA bias and transmitter release withdrawn. The controller cannot retract the mechanical motion already initiated. A hard protection alarm takes display priority.
* CPU1 also checks the counter before parking the output under fault, changing the input selector or clearing a recoverable RF trip. The filter and ATU switching algorithms have separate guards. This study concerns K3 and K15.
* The simulator's continuous reference fixture, including the existing web bench, feeds a frequency even when idle. Those pulses do not represent RF. The independent veto runs on pairs provisioned with `rf_pickup=True`. The test fixture supplies CAT at 7.100 MHz for initial routing and gates RF pulses separately. A continuously injected reference must never be interpreted as evidence of physical silence.

## What users see

CPU1 stores the live warning in local supervision word 928. Bit 0 indicates persistent drive after 100 ms, bit 1 indicates two busy counter gates followed by at least 22 ms of sustained disagreement with AN4, and bit 2 indicates activity during estimated travel. The debounce affects the message only. ADC activity alone continues to inhibit even with no counts. A held detector envelope alone does not diagnose a counter failure.

The warning persists for 250 ms after the last alert. It clears automatically. The graphical LCD can lag the firmware during queued PMP transfers. On profile 0 the warning frame was visible at 1.25 s and the recovered frame at 1.55 s in the extended recovery trial. These are sample times. Use pin and gate traces for timing.

| Counter activity despite zero input ADC | Persistent drive | RF during travel |
|---|---|---|
| ![Counter disagreement](blind_pickup.png) | ![Drive held](ignore.png) | ![Travel warning](return.png) |

These captures are magnified from the virtual LCD on profile 0. The overlay reports an event. It does not certify present RF or contact position.

## Reset is a separate problem

The [reset circuit review](../reset-retention/README.md) and [CPU2 input audit](../reset-inputs/README.md) show no verified independent K3 hold or upstream RF detector on CPU2. CPU1 controls K3 through RD6. The K15 expander can retain its output. In a CPU1 reset the running transfer guard no longer controls RD6. PA current disappearing is insufficient evidence of exciter silence.

[Retention replay](retention.csv) uses the observed reset inhibit time from each profile with the same illustrative winding and 10 W source. The fixed alternative waits 20 ms before removing K3 drive. The hypothetical powered latch requires PTT inactive and a separate upstream indication below 1 mW for 2 ms. PTT clears at 10 ms. Unknown evidence holds the latch. In the return case the source stops at 20 ms and returns at 25 ms. The model covers 80 ms. It neither implements nor assumes this latch on an amplifier.

A fixed 20 ms hold still exposed K3 to 116 mW with slow decay and 10 W with persistent drive. The independent latch replay waited until the slow case fell below the comparison level and held through persistent or unknown RF. Returning RF still reached K3 at 10 W during travel. These are seven hypothetical replays for each of the 37 measured inhibit times, all identical here. No independent latch has been identified on the actual amplifier.

## Reproduce offline

In the configured simulator environment, run from `c-lab` with assertions enabled.

~~~sh
python qualify.py guard-regression --workers 5 --groups key cold supply keyed_alarm event full radio
python hot_transfer.py pickup.csv --pickup
python hot_transfer.py rekey.csv --rekey
python check_transfer_guard.py pickup.csv retention.csv
~~~

The [harness](../../c-lab/hot_transfer.py) starts keyed on input 1 with ±30 ppm simulated CPU clocks, a 10 W source and register timing enabled. A fast quantized detector and a 1 mW counter cutoff separate the two paths. The slow source has a 12 ms delay and a 3 ms power decay constant. Recovery forces RF off after 150 ms. Return tests restore drive 1 ms after the selected command for 17 ms. The [validator](../../c-lab/check_transfer_guard.py) records unavoidable exposure cases alongside successful holds. Blank power fields indicate no contact edge. The threshold is for comparison only. This is neither a measurement of contact current nor hardware qualification.
