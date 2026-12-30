# Connect your own software to Startup Lab

Connect three applications to **one virtual amplifier**. Startup Lab listens on IPv4 loopback. Each interface accepts one active TCP client and carries bytes in both directions. No FTDI driver, physical radio or serial adapter is required for TCP clients. These connections are available in v0.29.0.

| Interface | Address | Guest UART | What to connect |
|---|---|---|---|
| USB | `127.0.0.1:17332` | CPU1 UART2 | [SPE-dash in LAB mode](DASH-CHECK.md), or a raw amplifier command client |
| CAT1 | `127.0.0.1:17334` | CPU2 UART2 | Radio emulator for input 1, raw CAT |
| CAT2 | `127.0.0.1:17335` | CPU2 UART1 | Radio emulator for input 2, raw CAT |

Port 17333 is reserved for the separate development dashboard. CAT sockets have no handshake, clock frames, modem lines or TCP-specific prefix. Send the radio protocol selected on that input, with its normal terminators. Read continuously for polls or commands from CPU2. TCP reads may split or combine messages. An inactive input or CAT set to NONE may produce no traffic. The bridge does not echo, translate protocols or select an input.

For an alternative remote UART, the antenna controller, AUX band data and PTT/RF control, see the [virtual rear panel](REAR-PANEL.md). The normal TCP bridge copies UART bytes without baud negotiation, framing errors or bit timing. Select the correct CAT protocol on the amplifier. Use a virtual serial adapter's own settings when required.

## Browser quick start

1. Run **Start-Web.cmd** or `python web_lab.py` on the computer running your clients. Load a stock or matched AUTO pair and press **ON**. Leave the simulation running.
2. Open **Connections → Enable TCP**. Keep **USB attached** and **USB open** checked for USB. The three indicators change from listening to connected independently. Disconnecting USB leaves the two radio clients alone.
3. Connect each application to its address above. For example, keep SPE-dash on USB and use the two radio streams in the example below. Give each socket a single owner.
4. Press **Disable TCP** to release the ports. Turning the virtual board off, replacing the board, closing the session or losing browser activity for ten seconds also closes the listeners. Re-enable them after starting another board. Disable TCP before saving or loading a full state.

![Connections tab with USB and both CAT sockets connected](images/web-tcp.png)

Sockets are local and unauthenticated. Enable them only on a trusted host. The web control is unavailable with `--isolate`, `--origin` or a mixed processor pair. Keep the tab visible. Browser scheduling and Pause affect simulated time. Use the headless server for unattended tests.

## Test your own client

Use an ordinary TCP socket in any language. The lab is the server. Your program connects to 127.0.0.1 from the same machine. Send binary bytes on the serial sockets. Do not add HTTP headers, a WebSocket handshake, a newline or a text representation of hexadecimal bytes.

| What your program does | Port | First test |
|---|---:|---|
| Controls the amplifier over USB | 17332 | Run python examples/read_lcd.py --raw. Omit --raw for LAB2 clocks and modem lines. |
| Emulates radio 1 or 2 | 17334 or 17335 | Select Icom on that input and send the frequency broadcast below. |
| Controls the amplifier through PORT | 17336 | Choose PORT remote instead of USB and run python examples/read_lcd.py --remote. |
| Emulates a tunable antenna | 17337 | Enable Rear I/O. On a compatible stock setup send ASCII FA; and read through the semicolon. |
| Drives PTT and supplies virtual RF | 17338 | Follow the [JSON sequence](REAR-PANEL.md#json-lines). Start at zero watts and check permit. |
| Monitors AUX band outputs | 17339 | Enable Rear I/O. Send the get request below and read one line. |

### Read an LCD frame

With the simulator running, save this as lcd_test.py and run python lcd_test.py. Close any dashboard already using USB. For PORT remote change 17332 to 17336 and select the corresponding listener. Send the eight bytes exactly as shown. A single TCP read can return part of the 371-byte reply.

~~~python
import socket

with socket.create_connection(("127.0.0.1", 17332), timeout=10) as client:
    client.sendall(bytes.fromhex("55 55 55 55 55 01 80 80"))
    with client.makefile("rb") as stream:
        frame = stream.read(371)
    if len(frame) != 371 or frame[:3] != b"\xaa" * 3:
        raise ValueError("Disconnected or unexpected LCD header")
    if sum(frame[7:-2]) % 65536 != int.from_bytes(frame[-2:], "little"):
        raise ValueError("LCD checksum failed")
    print("Verified LCD, first row of glyphs", frame[9:49].hex(" "))
~~~

### Simulate a radio or antenna

On CAT1 send the eleven bytes **FE FE 00 A4 00 00 00 25 14 00 FD** to broadcast 14.250 MHz using Icom CI-V. For CAT2 try **FE FE 00 A4 00 00 00 10 07 00 FD** for 7.100 MHz. Select the matching INPUT and watch the band change. A broadcast needs no acknowledgement. Keep reading for radio polls and answer them using the protocol configured in the guest. Receiving a frequency over CAT does not itself produce RF or assert PTT.

On the antenna socket the three bytes **46 41 3B** request frequency. A possible reply is FA00014250000; including the final semicolon. The guest can report a cached frequency or band midpoint. A silent socket may indicate an antenna configuration that suppresses replies. [See the build matrix](../hardware/rear-panel/README.md). This channel cannot set the VFO.

### Monitor the virtual hardware

This read-only example works alongside a radio on 17338. Repeat the request to sample changes. An unavailable AUX expander returns null. All signal readings are simulator estimates.

~~~python
import json
import socket

with socket.create_connection(("127.0.0.1", 17339), timeout=5) as client:
    with client.makefile("rb") as stream:
        client.sendall(b'{"op":"get"}\n')
        state = json.loads(stream.readline(4096))
        print(state["ms"], state["ptt"], state["permit"], state["aux"])
~~~

**Troubleshooting** — For a refused connection check that the board is powered on and the port is listening. For a timeout check for another client, pause, an inactive browser tab, or a protocol mismatch. Reconnect after changing firmware. TCP has no baud negotiation. The standard bridge does not reproduce baud mismatch errors. For software that only opens a COM port use the [virtual pair instructions](#raw-tcp-and-com-only-applications).

## Try two radios

Choose **AUTO · RF pickup** with its default Icom configuration. In a terminal at the repository root run one command.

~~~sh
python examples/three_ports.py --seconds 30
~~~

The [standard-library example](../examples/three_ports.py) sends 14.250 MHz to CAT1 and 7.100 MHz to CAT2, while checking LCD packets on USB. Press **INPUT** on the virtual panel to switch between them. For a test with SPE-dash already connected to USB, run `python examples/three_ports.py --cat-only --seconds 30`. The example is a short broadcast source. A full radio emulator should also read and answer guest requests.

In RF pickup mode each connected CAT socket takes over from that channel's generated CI-V broadcasts. Disconnecting the client restores the fixture. The external frequency does not change the signal generator. Match its frequency separately when testing RF. In other modes a continuous frequency reference may influence band selection.

## First connection

For a **headless stock** amplifier, stop any other listeners and run from the repository root with Python 3.12.

~~~powershell
python -m pip install -r requirements.txt
python simulator/serve_lab.py firmware/1.3K-FA/09_11_21_B_V3.pk2 --cat-none
~~~

Wait for the Startup Lab listening message. The CAT seed is specific to this image. Omit `--cat-none` for radio testing or any other build. Configure CAT for both inputs in the guest. In another terminal run either test, one at a time.

~~~powershell
python examples/read_lcd.py --raw
python examples/read_lcd.py
~~~

Both should print a verified LCD packet and eight rows of 40 glyph codes. The [Python client](../examples/read_lcd.py) uses only standard library sockets. It checks packet length, header and checksum before extracting the cells. The packet contains character codes, including custom glyphs. It is not a bitmap. For more commands see the [SPE-dash protocol](https://github.com/danweecc/SPE-dash/blob/main/docs/amp-protocol.md).

For the desktop panel, use `python panel.py firmware/1.3K-FA/09_11_21_B_V3.pk2`, press **Run** and select **Virtual serial → Enable USB + CAT TCP**. Starting another simulator creates a separate guest.

### Custom ports

The headless server opens all three ports by default. To change them, run

~~~sh
python simulator/serve_lab.py firmware/1.3K-FA/09_11_21_B_V3.pk2 --port 18000 --cat1-port 18001 --cat2-port 18002 --trace
~~~

The same CAT flags work on the development servers `c-lab/unified.py`, `c-lab/settings_lab.py` and `c-lab/compare_panel.py`. Use `--cat1-port 0 --cat2-port 0` for USB alone. The browser and desktop switches use the default ports. A busy port prevents the group from opening. Stop the conflicting listener or use custom ports. Use `--trace` on the stock server to see incoming bytes tagged by interface. Its `--record` captures all three inputs for replay.

## Raw TCP and COM-only applications

Connect one client to the USB socket. Send binary bytes `55 55 55 55 55 01 80 80` to request an LCD frame. Do not send ASCII hex, newlines, Telnet negotiation or a LAB header in raw mode. Accumulate 371 bytes for this particular stock response, even if TCP splits it across reads. Other commands have different reply lengths. A stopped simulation produces no guest replies. Set a host timeout appropriate for the actual simulated speed. Reconnect after power loss.

For software that requires a COM port, create a **virtual-only** pair with your preferred null-modem driver. For example, connect the application to virtual COM20 and the adapter to virtual COM21. Configure the adapter as a TCP client of 127.0.0.1 port 17332. Use a separate virtual pair and adapter per radio, targeting 17334 and 17335. Match the application's serial framing on the virtual side, disable echo, flow control and line-ending conversion, and copy bytes in both directions. The TCP side carries no baud setting. The same approach works with paired pseudo-terminals on Unix. This adapter arrangement is illustrative. The direct TCP client was tested here.

Raw mode does not carry line states. If the application toggles modem lines, the adapter must observe the application's virtual DTR and RTS via the driver's mapped peer signals and translate them to LAB2. A physical port or a USB pass-through can operate real equipment. Use only verified virtual endpoints and disable automatic hardware discovery. The [bridge](../simulator/bridge.py) accepts one local client per interface without authentication. Keep it on loopback.

## LAB2 framing

LAB2 applies to USB only. AUTO accepts the protocol but has no remote wake circuit.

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

For a TCP client use the [three endpoints](#connect-your-own-software-to-startup-lab) above. For direct injection into the current board, use **Connections → Send** or the desktop Virtual serial panel. Avoid interleaving two writers on the same UART.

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
