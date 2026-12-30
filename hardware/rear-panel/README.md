# PORT, remote control and antenna routing

The two serial pairs have different jobs. CPU1 handles both. CPU2 owns the two radio CAT interfaces. A radio can update CAT while a remote client reads the LCD and an antenna controller requests frequency. We found no general CAT forwarding or VFO setter on either CPU1 parser.

| Amplifier view | UART | RX / TX SFR | Example in June 2026 V3 |
|---|---|---|---|
| PORT pins 7 TX and 8 RX, alternative to USB | CPU1 U2 | BF806230 / BF806220 | RX +026D8, TX +02870 and +0298C |
| PORT pins 2 RX and 3 TX, tunable antenna | CPU1 U1 | BF806030 / BF806020 | RX +02444, TX +0255C and +02948 |
| CAT1 | CPU2 U2 | BF806230 / BF806220 | Radio input 1 |
| CAT2 | CPU2 U1 | BF806030 / BF806020 | Radio input 2 |

Pin numbers come from the [1.3K-FA second series manual, sections 13.5 and 15](https://www.spetlc.com/images/download/1.3K-FA/User.Manual.EXPERT.1.3K-FA-EN-rev.2.1.Second.Series.pdf#page=47). Pins 1, 6 and 9 carry selection signals. Check each hardware revision independently. Executing code establishes the UART roles, without proving the physical connector layout on every board. Addresses in the [45-build trace](ports.csv) are CPU1 offsets from 0x9D000000.

## Responses by model

Counts represent firmware packages in this library. Initial FA and IF counts use a single synthetic antenna fixture. The alternate trial below accounts for every silent build.

| Model | Builds | Initial FA and IF | 80 LCD | 81 inputs | 82/83 PWM change | 90 STATUS and 99 table | 94 address reply | Bluetooth text |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2K-FA |13|0|13|12|5|5|1|1|
| 1.3K-FA |13|11|13|13|13|13|8|2|
| 1.5K-FA |14|14|14|14|14|14|7|1|
| 1.5K Taurus |4|4|4|4|4|4|4|1|
| 1K Taurus |1|1|1|1|1|1|1|1|
| Total |45|30|45|44|37|37|21|6|

### Antenna interface

Uppercase FA; queued event 0x401 and IF; queued 0x400 in every isolated parser. They return 14 and 38 bytes when enabled. At 14.250 MHz a typical reply is FA00014250000; or IF00014250000 followed by 24 spaces and a semicolon. The frequency can come from a cache or a band midpoint. The June V3 selection code begins at +19460. ID;, frequency-bearing FA and IF strings and the remote LCD request produced no antenna event. FA; produced no remote reply.

The 13 PK1 builds plus 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2 started with a mask of FF. In a separate diagnostic we changed the candidate mask to zero in temporary emulated RAM, repeated both polls and restored the byte. All 15 then replied. July 2018 uses an indexed mask. The other 14 use a direct GP-relative load. The simulator preserves the guest's decision during ordinary use. The TUN ANT PORT baud setting in June V3 writes U1BRG at BF806040 via +0A820. It does not set the speed of the remote channel.

### Remote interface and LAN-UNIT

The [isolated parser survey](dispatch.csv) offered all 256 single-byte payloads per build with a valid header and sum, stopping at event insertion. Every parser accepted the full range. Upper bytes map to event 0x200 plus the byte. Queue acceptance alone says nothing about whether the foreground handler implements the request. The CSV lists immediate constants seen in that dispatcher. Optimized conditional branches can handle adjacent values without literal constants.

* 00–7F covers context-sensitive keys and events. Arbitrary values can have side effects.
* 80 returned 371 bytes everywhere. 81 returned eight except on 17_05_11_A.pk1. With brightness seeded to 8, 83 then 82 changed OC3RS from 1600 to 0 and back to 1600 on 37 builds. It stayed at 1600 on the eight early PK1s.
* 90 returned 76 bytes on 37 builds. 99 returned an ASCII BAND table of 708, 745 or 806 bytes on those same builds.
* 94 alone and 94 2A 01 A8 C0 both gave a nine-byte reply in the same 21 fixtures. Those images contain IP ADDR. The longer request supplies a display address of 192.168.1.42. Serial-dependent reply sizes can differ. Earlier formatter tests found zero-byte truncation in April 2026 V3 and explicit nine or ten byte lengths in June V3. Six packages contain BLUETOOTH PORT ENABLED. A string does not establish working Bluetooth hardware.
* Keep service operations out of detection. June V3 compares 84–89, 91–93 and 95. Some handlers alter persistent calibration. The tests never execute these handlers. A 95 literal appears on 14 builds, including versions before the LAN accessory.

The [LAN-UNIT manual v1.4, pages 4–7](https://www.spetlc.com/images/download/LAN_UNIT/SPE-LAN-UNIT_User_Manual_v1.4.pdf) describes a straight-through connection with USB disconnected, a PORT OUT connection and TCP 7388. Its firmware requirement is newer than 08_06_26_A. The observed address feature predates that requirement. These results cover the amplifier side only. The simulator provides a raw alternative remote connection, without emulating the LAN box, its network services or accessory forwarding.

## AUX and external antenna switching

The independent second boot uses temporary varied antenna assignments, with both inputs configured for manual band changes. CPU2 I²C expander 0x21 exposes the following signals before external inversion. See the [routing study](../ROUTING.md) for GPIO, SPI and schematic details.

| Bits | Interpretation |
|---|---|
| A0–3 and A7/B0–2 | Complemented input 1 and 2 band codes |
| A4 and B3 | Selected input enables |
| A5 and B4 | PTT1 and PTT2 relay commands |
| A6, B5, B6 | Complemented three-bit PORT route |
| B7 | Unresolved |

All 45 changed from C61C to A65B on BAND+, moving band code 1 from 3 to 4 and route from 3 to 4. ANT alone left A65B unchanged in this single-choice fixture. INPUT selected CE0B on 32 and EE0B on 13. Both PTT trials asserted their corresponding bits on every build. The PTT2 words varied even with B4 asserted. Read individual bits. CPU1 RG13 is observed separately and CPU1 0x20 bits 10–15 appear in the columns ending in 20. Neither the route code nor that raw mask is a reliable substitute for the displayed antenna number. The model observes logical outputs only. Relay contacts, voltage levels and external accessory behavior remain unverified.

## Reproduction

Use the Startup Lab Python environment with the simulator and experiments directories on PYTHONPATH. Supply the local package library. The probe checks the catalog, runs two paired boots per package and saves reply sizes and prefixes. The second script uses the recorded SFR sites for isolated receive-loop replay. No amplifier, accessory or physical serial port is involved.

    python tests/port_pairs.py LIBRARY ports.csv
    python tests/port_dispatch.py LIBRARY ports.csv dispatch.csv

[Connect your software to the virtual rear panel](../../docs/REAR-PANEL.md)
