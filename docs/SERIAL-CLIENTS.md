# Connect your own software to Startup Lab

Connect three applications to **one virtual amplifier**. Startup Lab listens on IPv4 loopback. Each interface accepts one active TCP client and carries bytes in both directions. No FTDI driver, physical radio or serial adapter is required for TCP clients. These connections are available from v0.29.0. For v0.29.1 and later, [use the same Python or C code with COM and TCP](#use-tcp-like-a-com-port-in-python-and-c).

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

## Use TCP like a COM port in Python and C

Keep the protocol parser and change where it reads and writes. Both examples below use the same device strings. Start the local web lab, load a stock or matched AUTO pair, press ON and choose **Connections → Enable TCP**. Close any other client using the same socket first.

| Device string | Connects to | Example operation |
|---|---|---|
| socket://127.0.0.1:17332 | USB | Read the LCD using the supplied programs |
| socket://127.0.0.1:17334 | CAT1 | Send a radio frequency broadcast on input 1 |
| socket://127.0.0.1:17335 | CAT2 | Send a radio frequency broadcast on input 2 |
| socket://127.0.0.1:17336 | PORT remote | Read the LCD with PORT remote selected instead of USB |
| socket://127.0.0.1:17337 | PORT antenna | Send FA; and collect ASCII through the semicolon on supported stock setups |
| COM20 or /dev/ttyUSB0 | OS serial device | Use the same calls with a separately configured serial endpoint |

The socket URL is interpreted by the client library. No URL bytes are transmitted. The last row illustrates naming only. For simulator tests use loopback or a verified virtual pair. Opening a physical device can change its control lines. Neither example scans devices or falls back to hardware.

### Python with pySerial

Install the optional package in your client environment with **python -m pip install pyserial**. If your application calls `serial.Serial(device, ...)`, replace that constructor with `serial.serial_for_url(device, ...)`. This also accepts existing COM names. Keep the same write, read and close calls.

~~~python
import serial

device = "socket://127.0.0.1:17332"
with serial.serial_for_url(device, baudrate=9600, timeout=5) as port:
    port.write(bytes.fromhex("55 55 55 55 55 01 80 80"))
    reply = port.read(371)
    if len(reply) != 371:
        raise TimeoutError("Incomplete LCD reply")
    print(reply[:8].hex(" "))
~~~

The with block closes the port. Run the [complete Python client](../examples/serial_lcd.py) from the extracted directory for checksum verification.

~~~sh
python examples/serial_lcd.py socket://127.0.0.1:17332
~~~

### C with a small byte-stream adapter

Add [port.h](../examples/port.h) and [port.c](../examples/port.c) to your application. The adapter uses Winsock and Win32 on Windows or sockets and termios on Linux and macOS. Pass the same URL or serial name to port_open. The returned Port pointer belongs to the adapter. Keep existing packet assembly and checksums above this layer.

| Existing operation | Adapter call |
|---|---|
| CreateFile or open | port_open(device, baud) |
| WriteFile or write | port_write(port, buffer, count) |
| ReadFile or read | port_read(port, buffer, count) |
| CloseHandle or close | port_close(port) |

The [complete C client](../examples/serial_lcd.c) loops until all eight request bytes have been sent and all 371 response bytes have arrived. A positive return value counts transferred bytes. Zero means timeout or EOF, and a negative value signals an error. Stop and close on either failure. For fixed-length messages advance the buffer by the returned count. For variable-length protocols retain any bytes after the terminator for the next message.

### Visual C on Windows

Install the Visual Studio 2022 **Desktop development with C++** workload or the equivalent Build Tools with a Windows SDK. Open **x64 Native Tools Command Prompt for VS 2022** in the extracted Startup Lab directory. Compile the two source files as C11 and link Winsock.

~~~bat
cl /nologo /TC /std:c11 /W4 /WX examples\serial_lcd.c examples\port.c /Fe:serial_lcd.exe /link Ws2_32.lib
serial_lcd.exe socket://127.0.0.1:17332
~~~

For an existing Visual Studio project add port.c and port.h, set **C Language Standard** to C11 or later, and add **Ws2_32.lib** under **Linker → Input → Additional Dependencies**. Compile port.c as C. Use serial_lcd.c as a standalone test program, or keep your own main function and call the adapter from your code.

### MinGW, Linux and macOS

Build and run using MinGW on Windows.

~~~powershell
gcc -std=c11 examples/serial_lcd.c examples/port.c -o serial_lcd.exe -lws2_32
.\serial_lcd.exe socket://127.0.0.1:17332
~~~

On Linux or macOS use the system C compiler.

~~~sh
cc -std=c11 examples/serial_lcd.c examples/port.c -o serial_lcd
./serial_lcd socket://127.0.0.1:17332
~~~

Both programs print **Verified LCD, first row** followed by 40 hexadecimal glyph codes. To test remote mode disable TCP, select **PORT remote instead of USB**, re-enable TCP and replace 17332 with 17336.

### Switching the same code to CAT

The connection API stays the same. Change the port and the bytes. The LCD example speaks the amplifier control protocol. A CAT client acts as a radio. With Icom selected on input 1, these examples send a 14.250 MHz CI-V broadcast. Run one at a time. A broadcast does not require a reply.

~~~python
import serial

with serial.serial_for_url("socket://127.0.0.1:17334", timeout=5) as port:
    port.write(bytes.fromhex("FE FE 00 A4 00 00 00 25 14 00 FD"))
~~~

~~~c
#include "port.h"

int main(void) {
    const unsigned char civ[] = {0xfe,0xfe,0,0xa4,0,0,0,0x25,0x14,0,0xfd};
    Port *port = port_open("socket://127.0.0.1:17334", 9600);
    if (!port) return 1;
    size_t sent = 0;
    while (sent < sizeof civ) {
        int n = port_write(port, civ + sent, sizeof civ - sent);
        if (n <= 0) break;
        sent += n;
    }
    port_close(port);
    return sent == sizeof civ ? 0 : 1;
}
~~~

For sustained tests keep the port open, read polls and supply replies as required. See the [two-radio example](../examples/three_ports.py). IO and AUX on 17338 and 17339 use [newline-delimited JSON](REAR-PANEL.md#json-lines).

**Limits** — Raw sockets carry bytes only. They ignore the example baud argument and do not transmit DTR, RTS, parity or flow control. Use [LAB2](#lab2-framing) on USB for modem lines and clock frames. The C adapter uses blocking calls with a five-second I/O timeout and 8N1 on serial devices. Use the correct device speed when working with an OS serial endpoint. A program that can only open a named COM port still needs a [virtual COM pair](#raw-tcp-and-com-only-applications).


## Automated client tests

[Serial client qualification](https://github.com/danweecc/SPE-Startup-Lab/actions/workflows/serial-clients.yml) checks the published ZIP and SHA-256 on every release starting with v0.29.2. It also tests the checkout on relevant pushes and pull requests. Python 3.12 runs alongside GCC on Linux, Apple Clang on macOS and both MinGW GCC and Visual C on Windows.

### macOS runner availability

The main check waits for a separate macOS job started by GitHub Actions. If GitHub reports that no hosted runner acquired the job, and no runner or steps were recorded, the check retries that job after 30 seconds and then 60 seconds. The limit is three attempts in total. Queue time is additional. The job summary links to each attempt. A failed test, failed build or manual cancellation does not trigger a capacity retry.

For a single final failure notice, choose **Only notify for failed workflows** in [GitHub's personal Actions notification settings](https://github.com/settings/notifications). GitHub records individual attempts in the Actions history. Other notification integrations may also report those attempts. Each push and release is a separate qualification. Fork and Dependabot pull requests use a direct read-only macOS test because dispatching a job requires write access to Actions.

### Test coverage

Each job boots the bundled 09_11_21_B_V3.pk2 firmware, verifies the Python and C LCD clients on USB and PORT remote, and checks that both CAT examples move the displayed band from 40 m to 20 m. Linux and macOS also replay fragmented LCD data through a virtual terminal. The tests allocate temporary loopback ports. They never open a physical serial device.

To repeat locally from the project root, install the simulator requirements and pySerial, then run **python tests/serial_clients.py**. Use **python tests/serial_clients.py --cc cl** in a Visual Studio developer prompt for MSVC. The optional native simulator backend speeds up these tests.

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

In Virtual connections select **ANT → Send as → ASCII**, type **FA;** and leave the line ending at **None**. On the antenna socket the three bytes **46 41 3B** request frequency. A possible reply is FA00014250000; including the final semicolon. The guest can report a cached frequency or band midpoint. A silent socket may indicate an antenna configuration that suppresses replies. [See the build matrix](../hardware/rear-panel/README.md). This channel cannot set the VFO.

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
