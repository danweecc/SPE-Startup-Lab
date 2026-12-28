# A display-independent interface for the replacement pair

For the implemented simulator protocol, graphical panel and JSON backup including ATU memories, see [LAB3 instructions](LAB3.md). The following is the original design proposal. Its example messages and future features are illustrative.

## What the current display request carries

The [LCD protocol](https://github.com/danweecc/SPE-dash/blob/main/docs/expert-13k/README.md#character-generator) encodes 40 columns by 8 rows of character codes and 40 bytes of reverse-video bits. The 371-byte base reply includes indicators and checksum. A raw one-bit image would occupy 1,920 bytes. Term depends on the glyph definitions and layout. A changed physical display alone does not change what Term can draw.

Across all 37 CPU1 images, [alc_report.py](alc_report.py) matches a 360-byte copy from a PIC32 RAM buffer to offset 9 of the serial response. On 09_11_21_B_V3.pk2 the copy starts at +0x552C with source 0xA0000BE0 and packet base 0xA0000924. There were 23 distinct source addresses across the images. This confirms a RAM source for the reply without establishing why the original developers chose it.

[lcd_layout.py](lcd_layout.py) generates two illustrative one-bit layouts at 240 by 64 pixels. RX emphasizes operating frequency. TX emphasizes watts and ATU SWR with antenna SWR displayed separately. The samples use invented values and a 1,300 W meter scale. They do not replace the live screen. Grid alignment reduced the number of unique non-ROM 6 by 8 cells from 146 to 61 for RX and 161 to 60 for TX when inverse video is free. The TX sweep at 25 W steps from 0 to 1,300 W used 106 distinct custom patterns with other values fixed. This does not prove that every possible combination fits one static glyph bank. Confirm controller identity, available memory and mode support before relying on a bitmap plane.

## One authoritative state, multiple consumers

Keep one coherent state record for the panel, protocol encoder and configuration service. Publish a snapshot after foreground work. Capture changes in a generation counter or double-buffered snapshot to avoid mixing data from different passes. Give trips their own latched sequence. An event must survive a transmission backlog even if its input returns to normal.

* Keep existing STATUS, key commands and 0x80 unchanged for older clients. For a compatible Term view, generate a separate legacy character buffer from the same state on demand. A rasterized new display cannot be decoded reliably by the old client. Without that separate renderer, do not advertise a legacy screen.
* Start every connection in legacy mode. Use an explicitly selected replacement endpoint or LAB capability handshake before any new traffic. Do not probe unknown production amplifiers with invented opcodes. Older clients must never receive unsolicited telemetry.
* Negotiate version, model and hardware profile, supported fields, units, maximum payload, maximum rate, session ID and settings revision. Report unknown hardware explicitly. On one physical UART keep one framing mode per session. Separate endpoints or a gateway can serve both clients if needed.
* Request an initial full snapshot. Subscribe to only the fields of interest, for example power and SWR at 20 Hz, temperature at 1 Hz and antenna changes on transition. Include a periodic heartbeat and full refresh. After a sequence gap, reset or new session discard deltas, mark data stale and request another full snapshot. Do not infer zero from a missing field.
* Coalesce superseded meter updates under pressure. Send protection events and acknowledgements before the next bulk chunk. Keep parsing, formatting and JSON processing outside interrupts. Put timestamps and validity flags on readings so an unkeyed SWR can be absent.

## Worked size example

An illustrative binary frame uses 2 sync bytes, 1 version, 1 type, 2 payload length, 4 session ID, 4 sequence, 4 sample time in milliseconds and 2 CRC bytes. This is 20 bytes of overhead. A telemetry payload starts with a 4-byte field mask and a 4-byte validity mask. Send only the fields indicated in the first mask, in agreed bit order, with explicit little-endian widths. Sequence is per stream. The session changes on reset. Specify framing, CRC parameters and test vectors before implementation.

| Example at 20 updates per second | Bytes per reply | Bytes per second | Share of 115200 8N1 |
|---|---:|---:|---:|
| Existing LCD base | 371 | 7420 | 64.4% |
| Existing STATUS | 76 | 1520 | 13.2% |
| Proposed watts, ATU SWR and antenna SWR, three 16-bit values | 34 | 680 | 5.9% |
| Same values plus frequency in Hz, 16-bit state flags and two 8-bit selectors | 42 | 840 | 7.3% |

These estimates cover one direction only, excluding requests, bulk transfers and retries. Encode SWR in hundredths and watts in whole watts. Use a signed integer for temperature in tenths of a degree. Report frequency source, validity, age and resolution alongside the frequency. Encoding Hz does not imply 1 Hz measurement accuracy.

## CAT and SET

Use UTF-8 JSON for infrequent configuration transfers. Offer a small revision query, a capabilities/schema document and a read-only snapshot. Keep current values separate from allowed values. The following is a partial example with illustrative identifiers.

~~~json
{
  "schema": 1,
  "session": 82,
  "revision": 17,
  "partial": true,
  "inputs": [
    {"id": 1, "cat": {"family": "icom", "radio": "IC-7300", "civ": "94", "baud": 19200, "cable": "two_way"}},
    {"id": 2, "cat": {"family": "none", "radio": null, "civ": null, "baud": null, "cable": null}}
  ],
  "set": {"remoteAntennaSwitch": true},
  "availability": {"rxAntenna": "hidden"},
  "warnings": []
}
~~~

Use stable field identifiers and a model-specific capability list. Distinguish absent, disabled, hidden, unreadable and unsupported. Do not encode menu position as a radio identifier. Include both inputs, applicable antenna banks, dependencies and firmware-specific CI-V options. Never report a guessed model as measured.

Transfer large snapshots in chunks with revision, transfer ID, offset and total length. Start with 128-byte chunks so one transfer cannot occupy the full CPU1 transmit ring. Bound total length and check completion. Discard a partial transfer if revision changes during assembly. Send only after a revision change or explicit request. Serialize incrementally from a frozen snapshot. A desktop bridge can also produce the JSON from compact field records.

Keep writes separate. A future restore operation should require the expected revision, validate the full proposed change and disclose side effects before commit. Re-read dependent settings after commit. Never accept an arbitrary memory address or treat missing fields as instructions to erase defaults. Exclude calibration, service history and ATU memory from ordinary settings changes.
