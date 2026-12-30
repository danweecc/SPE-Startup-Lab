# Connect your own software to Startup Lab

Use the simulator as a test double for an amplifier. The USB connection carries **serial payload bytes** over loopback TCP. Your application can use the same amplifier command encoder and reply parser as its serial transport. Startup Lab does not register a USB device, provide FTDI driver emulation or create a Windows COM port.

| Client | Connection |
|---|---|
| Software with a byte-stream interface | Raw TCP to 127.0.0.1 port 17332 |
| Software that needs DTR, RTS or simulation time | Framed LAB2 on the same socket |
| Application limited to a COM name or tty | A virtual null-modem pair and a local serial-to-TCP adapter in raw mode |
| Radio emulator sending frequency or CAT replies | CPU2 CAT1 or CAT2 via the panel or in-process API below |
| SPE-dash | [LAB transport and clock handshake](DASH-CHECK.md) |

## First connection

From the repository root with Python 3.12, run

~~~powershell
python -m pip install -r requirements.txt
python simulator/serve_lab.py firmware/1.3K-FA/09_11_21_B_V3.pk2 --cat-none
~~~

Wait for the Startup Lab listening message. The CAT seed is specific to this image. For other builds omit --cat-none. In another terminal run either test, one at a time.

~~~powershell
python examples/read_lcd.py --raw
python examples/read_lcd.py
~~~

Both should print a verified LCD packet and eight rows of 40 glyph codes. The [Python client](../examples/read_lcd.py) uses only standard library sockets. It checks packet length, header and checksum before extracting the cells. The packet contains character codes, including custom glyphs. It is not a bitmap. For more commands see the [SPE-dash protocol](https://github.com/danweecc/SPE-dash/blob/main/docs/amp-protocol.md).

To see the same guest in a graphical panel, use `python panel.py firmware/1.3K-FA/09_11_21_B_V3.pk2` instead of the headless server. Press Run, clear startup prompts, enable USB attached and open, then select **Virtual serial → Enable TCP 17332**. Keep the simulator running. **Start-Web.cmd alone does not open this TCP listener.** Starting a second simulator creates a separate amplifier.

## Raw TCP and COM-only applications

Connect one client. Send binary bytes `55 55 55 55 55 01 80 80` to request an LCD frame. Do not send ASCII hex, newlines, Telnet negotiation or a LAB header in raw mode. Accumulate 371 bytes for this particular stock response, even if TCP splits it across reads. Other commands have different reply lengths. A stopped simulation produces no guest replies. Set a host timeout appropriate for the actual simulated speed. Reconnect after power loss.

For software that requires a COM port, create a **virtual-only** pair with your preferred null-modem driver. For example, connect the application to virtual COM20 and the adapter to virtual COM21. Configure the adapter as a TCP client of 127.0.0.1 port 17332. Match the application's serial framing on the virtual side, disable echo, flow control and line-ending conversion, and copy bytes in both directions. The TCP side carries no baud setting. The same approach works with paired pseudo-terminals on Unix. This adapter arrangement is illustrative. The direct TCP client was tested here.

Raw mode does not carry line states. If the application toggles modem lines, the adapter must observe the application's virtual DTR and RTS via the driver's mapped peer signals and translate them to LAB2. A physical port or a USB pass-through can operate real equipment. Use only verified virtual endpoints and disable automatic hardware discovery. The [bridge](../simulator/bridge.py) accepts one local client without authentication. Keep it on loopback.

## LAB2 framing

1. Send the eight bytes `SPELAB2\n` (ASCII with LF). Read exactly four ASCII bytes `LAB2`.
2. Read the initial clock frame. Every subsequent frame is one tag byte, one unsigned length byte and that many payload bytes. Reassemble UART payloads separately from the frame stream.
3. On an LCD request, send `01 08 55 55 55 55 55 01 80 80`. Never pass clock frames to the amplifier parser.

| Tag | Direction | Payload |
|---|---|---|
| 01 | Both | Up to 255 UART bytes per frame. Packets can cross frame boundaries. |
| 02 | Client → lab | DTR, one byte 00 or 01 |
| 03 | Client → lab | RTS, one byte 00 or 01 |
| 04 | Lab → client | Eight-byte unsigned little-endian simulated microseconds |

A DTR assertion is `02 01 01`, and release is `02 01 00`. A logical assertion does not establish the polarity or wake behavior of a particular physical amplifier. Use --power or --start-off for the modeled wake path. Framed disconnect releases both lines. Read continuously to drain clock traffic. Use clock deltas for guest deadlines plus a wall-clock limit for a stalled simulator. Check the guest state before retrying a key that toggles a setting.

## CAT1, CAT2 and in-process tests

USB is CPU1 UART2. CAT1 and CAT2 are CPU2 UART2 and UART1 respectively. The TCP bridge above only carries USB. There are no separate CAT TCP listeners. Configure the corresponding input and radio protocol in the guest first. Feed the radio-side bytes through Virtual serial or the browser serial controls. CAT frequency messages are distinct from USB panel commands.

For an automated test using the Python web lab object in your own process, start from a running stock `lab` with the intended radio selected. This example injects an illustrative Kenwood-style frequency response for 7.025 MHz. Use the message appropriate to the selected radio. No response is guaranteed for unsolicited data.

~~~python
port = "CAT1"
chip, channel = {
    "USB": (lab.r.m, 1),
    "CAT1": (lab.r.p, 1),
    "CAT2": (lab.r.p, 0),
}[port]
offset = len(chip.tx[channel])
payload = b"FA00007025000;"
lab.command(dict(op="serial", port=port, hex=payload.hex()))
lab.advance(200)
outgoing = bytes(chip.tx[channel][offset:])
~~~

The command takes 1–128 bytes with a 512-byte receive queue limit. Release or drain the queue before more injection. Read the new TX bytes after advancing simulated time. For a server session the browser uses authenticated commands with per-session state. The Python example operates locally and does not attach to an already running browser session.
