# Virtual rear panel

[Connect with a COM-style API in Python or C](SERIAL-CLIENTS.md#use-tcp-like-a-com-port-in-python-and-c). Both clients accept the same socket URLs.

Open **Connections** on a running stock or matched AUTO pair in the local web interface. Select **Rear I/O** before **Enable TCP**. Choose **PORT remote instead of USB** if you want a raw remote client. Disable TCP to change listeners. The panel represents logical connections. Green means a connected client, amber means listening and grey means closed. The two PORT labels represent circuits on one physical connector.

![Virtual radio supplying 5 W with PTT1 and transmit permission on the Connections tab](rear-panel.png)

| Loopback TCP port | Endpoint | Traffic |
|---|---|---|
| 17332 | USB | Raw or [LAB framing](SERIAL-CLIENTS.md) |
| 17334 / 17335 | CAT1 / CAT2 | Raw radio protocol, bidirectional |
| 17336 | PORT remote | Raw CPU1 U2, replaces USB. No DTR or RTS |
| 17337 | PORT antenna | Raw CPU1 U1. Try ASCII FA; or IF; on compatible stock settings |
| 17338 | IO | JSON requests for PTT, drive, remote lines and feedback |
| 17339 | AUX | Read-only JSON requests for the same live signals |

Each listener accepts one local client. The normal three listeners are unchanged unless options are selected. The isolated web server disables TCP. No hardware drivers or physical devices are involved. The unauthenticated listeners must stay on loopback. Keep the page visible and the simulation running. Reconnect after shutdown, reload or timeout. Disable TCP before using checkpoints.

For the headless stock server use the following command from the project root. Omit --remote-port to retain USB. The JSON endpoints require the local web bench.

    python simulator/serve_lab.py PACKAGE --remote-port 17336 --antenna-port 17337

## Try a simulated Icom radio

1. Load a matched experimental AUTO profile with RF pickup enabled. Press ON and choose input 1 and OPERATE. Leave the browser signal generator released.
2. Enable Rear I/O and TCP. Leave USB selected if SPE-dash is connected.
3. In a terminal run the [example](../examples/virtual_radio.py) with Python 3.

       python examples/virtual_radio.py --radio 1 --hz 7140000 --watts 5 --seconds 2

The example sends Icom CI-V frequency broadcasts, drains incoming CAT bytes, asserts PTT at zero drive, waits for permission, then requests 5 W with simulated ALC. It stops on loss of permission and releases in a finally block. Use --open-alc to disconnect the modelled ALC response. For radio 2 also select INPUT 2 on the amplifier. The example implements a broadcasting exciter only. It does not answer arbitrary radio queries. Its timer uses host seconds. Firmware sees simulation time.

**Baud rate** — TCP transports bytes. The browser and normal headless bridges deliver them to queues, so the client has no baud setting and mismatches do not corrupt characters. Radio selection, addressing, message order and guest timeouts still matter. A virtual COM adapter may impose its own framing. The separate [timed UART fixture](../simulator/timed_io.py) models character pacing and FIFO depth for a selected UART. A successful TCP test cannot validate physical serial timing.

## JSON lines

Send one UTF-8 JSON object followed by LF, at most 4096 bytes including LF. Wait for one JSON reply per line. There is no unsolicited stream. Either endpoint accepts get. Use the following sequence on 17338, checking the returned permit before applying power.

    {"op":"get"}
    {"op":"set","radio":1,"frequency_hz":7140000,"power_w":0,"ptt":true,"alc":true}
    {"op":"get"}
    {"op":"set","radio":1,"frequency_hz":7140000,"power_w":5,"ptt":true,"alc":true}
    {"op":"release"}

Radio is 1 or 2. Frequency is an integer from 1000000 to 60000000 Hz. The simulated generator accepts 0–400 W. These are software input bounds only. ALC defaults on. Release before changing input or frequency. An IO client controls one generator. A low-level set can request RF without permission for fault testing. The example waits for permission. A set reply acknowledges the requested state, and subsequent get replies show the response as the simulation advances.

On a powered stock pair, send {"op":"remote","radio":1,"on":true} to hold REMOTE ON. Radio 2 addresses the experimental CAT2 ON line. Release restores the prior remote levels. These sockets cannot wake a powered-off board. AUTO lacks this wake circuit.

Poll at least once per second while controlling the rig. Two host seconds without a valid request expire the control lease on the next simulator poll. Disconnect, malformed commands, release and disabling TCP relinquish client-owned PTT and drive and restore held remote lines. A get on AUX does not renew the IO lease. Check for an error field before using a response.

| Reading | Interpretation |
|---|---|
| ms, live | Simulated milliseconds and logic power |
| ptt, remote_on | PTT bit mask and two remote levels |
| permit, rb15_14 | Permitted input 1 or 2, otherwise zero. Raw CPU2 RB15:14 is also supplied |
| alc_enabled, alc_v, drive_w | Active-low RG0/RG1 decoded to an enable mask, modelled radio feedback voltage and delivered input watts |
| antenna, rg13 | Load route and separate CPU1 RG13 level |
| aux | CPU2 expander word, code1/2, enable1/2, relay1/2, route and b7. Null if the guest has no configured output expander |

The [stock firmware study](../hardware/rear-panel/README.md) explains why antenna polling can be silent and why PORT cannot replace CAT. AUTO may leave U1 and AUX unused. The bridge never synthesizes replies. Feedback values are simulated estimates and provide no assurance about real hardware.
