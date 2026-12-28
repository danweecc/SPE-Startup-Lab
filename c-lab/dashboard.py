"""Loopback-only settings page. All guest work runs on the simulation thread."""

import json
from settings import SIM, guest, update, policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue, Empty, Full
from threading import Thread
from recovery import pack, verify, restore
import base64


def request(pair, server, q):
    combined = hasattr(pair, "info")
    if combined and pair.get(137) and q.get("action") not in ("monitor", "control"):
        raise ValueError("serial commit busy")
    if (
        combined
        and pair.get(169)
        and q.get("action") in ("prefs", "explore", "restore", "apply", "stimulus")
    ):
        raise ValueError("Save or discard the LCD edit first")
    if combined and (
        q.get("action") == "lcd_edit" or (pair.get(169) and q.get("action") == "key")
    ):
        import lcd_edit
        from unified import SPANS

        if q.get("action") == "key":
            lcd_edit.action(
                pair,
                server,
                dict(q, op={12: "discard", 15: "dec", 16: "inc", 17: "next"}[q["key"]]),
                SPANS,
                request,
            )
            return []
        return lcd_edit.action(pair, server, q, SPANS, request)
    if combined and pair.get(156) and q.get("action") == "key":
        if q["key"] not in (12, 15, 16, 17):
            raise ValueError("Invalid key")
        pair.put(111, q["key"])
        pair.advance(12)
        return []
    if combined and q.get("action") == "prefs":
        if not server.write:
            raise ValueError("Read only")
        pair.save_preferences(q["prefs"])
        return True
    if combined and q.get("action") == "radio_fault":
        if q["fault"] not in ("normal", "lost", "ignore"):
            raise ValueError("Unknown radio test")
        pair.radio_fault = q["fault"]
        return True
    if combined and q.get("action") == "radio_fixture":
        if pair.mode != "STANDBY" or not pair.idle():
            raise ValueError("Use idle standby")
        if pair.loop_radio == (q["on"] is True):
            return True
        pair.loop_radio = q["on"] is True
        pair.radio_cursor = [len(pair.p.tx[1]), len(pair.p.tx[0])]
        if pair.loop_radio:
            pair.before_radio = pair.p.dispatch.baud[:]
            pair.p.dispatch.baud = [9600, 9600]
        else:
            pair.p.dispatch.baud = pair.before_radio
        return True
    if combined and q.get("action") == "explore":
        if pair.mode != "STANDBY" or not pair.idle() or pair.get(116):
            raise ValueError("Use idle standby")
        if "khz" in q:
            from unified import SPANS

            khz, scope, ant = q["khz"], q["scope"], q["ant"]
            if (
                not all(type(x) == int for x in (khz, scope, ant))
                or scope not in (1, 2)
                or not 1 <= ant <= 6
            ):
                raise ValueError("Invalid ATU address")
            slot = next(
                (
                    j
                    for j, s in enumerate(SPANS[pair.snapshot[0]])
                    if s[0] <= khz <= s[1]
                ),
                None,
            )
            if slot is None:
                raise ValueError("Frequency outside ATU table")
            pair.features_on(pair.get(133) | 1)
            pair.put(159, 12 * slot + 2 * (ant - 1) + scope - 1)
            pair.put(156, 2)
            return True
        pair.features_on(pair.get(133) | 1)
        pair.put(159, 0)
        pair.put(156, 0 if pair.get(156) else 1)
        return True
    if combined and q.get("action") == "lcd_dark":
        pair.lcd_dark(q["dark"])
        return True
    if combined and q.get("action") == "inspect":
        from unified import SPANS, catalog
        from state_backup import document
        from calibration import inspect

        i, n, data = pair.snapshot[:3]
        if n != q.get("generation"):
            raise ValueError("Reload to inspect the current generation")
        key = catalog()[i]["images"][0]["sha"]
        section = q["section"]
        if section == "cal":
            return [
                [x["field"], x["ee"], x["stored"], x["expected"], x["result"]]
                for x in inspect(key, data)["rows"]
            ]
        if section == "pc":
            if i == 24:
                return []
            step = 33 if catalog()[i]["name"].endswith("pk1") else 36
            return [
                [side + 1, band, hex(a), *data[a : a + 3]]
                for side in range(2)
                for band in range(step // 3)
                for a in [0x8200 + step * side + 3 * band]
            ]
        doc = document(pair.snapshot, SPANS)
        if section == "ant":
            return [
                [
                    x["scope"],
                    x["index"],
                    x["offset"],
                    x["selected"],
                    " / ".join(
                        str(p["port"]) + ("*" if p["flag"] else "") for p in x["slots"]
                    ),
                ]
                for x in doc["assignments"]
            ]
        if section == "atu":
            slots = doc["slots"]
            span = {t[4]: t[:2] for t in SPANS[i]}
            ant = q["ant"]
            if type(ant) != int or not 1 <= ant <= 6:
                raise ValueError("Choose antenna 1 through 6")
            rows = []
            for side, scope in enumerate(doc["scopes"]):
                start = (6 * side + ant - 1) * len(slots)
                for j, slot in enumerate(slots):
                    row = doc["atu"][start + j]
                    rows.append([scope, slot, *span[slot], *(row or ["-"] * 3)])
            return rows
        raise ValueError("Unknown inspection")
    if combined and q.get("action") == "serial_config":
        import serial_config

        return serial_config.web(pair, server, q)
    if combined and q.get("action") in ("control", "start_fit", "clear_fit"):
        return server.request(pair, q)
    if combined and q.get("action") in ("restore", "apply") and not pair.idle():
        raise ValueError("Switch to standby first")
    if q.get("action") == "monitor":
        return dict(
            lab=pair.info() if combined else None,
            bitmap=pair.lcd_bitmap().hex() if combined and pair.get(134) else None,
            lcd=[s.rstrip() for s in pair.m.screen()[:5]],
            state=pair.m.state,
            relays=pair.m.i2c.decode(),
            filter=pair.m.i2c.decode()["filter_index"]
            if pair.m.c.get(SIM + 192) >> 8 & 255 != 12
            else hex(pair.m.i2c.word(34) & 255),
            cat=[pair.m.c.get(SIM + 4 * k) for k in (35, 36)],
        )
    state = server.request(pair, {"action": "show"})
    action = q["action"]
    if action == "show":
        return dict(
            file=state["file"],
            generation=state["generation"],
            issues=pair.issues,
            write=server.write,
            protected=server.protected,
            fields=pair.fields,
            replacement=pair.job is None,
            profile=pair.snapshot[0] if combined else None,
            prefs=pair.prefs if combined else None,
            dark=bool(pair.get(152)) if combined else False,
            combined=combined,
        )
    if q["generation"] != state["generation"]:
        raise ValueError("Revision changed. Reload first.")
    if action == "stimulus":
        if combined and pair.board_status():
            raise ValueError("Restart the virtual pair before returning to manual detectors")
        if pair.job is not None:
            raise ValueError("Requires replacement CPU2")
        from math import sqrt

        from radio_frames import frame as response
        from settings import choices

        freq = q["khz"]
        if type(freq) != int or not 0 <= freq <= 75000:
            raise ValueError("Invalid kHz")
        measured = q.get("counter_khz", 0)
        if type(measured) != int or not 0 <= measured <= 60000:
            raise ValueError("Invalid counter kHz")
        volts, amps = q.get("volts", 48), q.get("amps", 0)
        loss, cooling = q.get("heat", 0), q.get("cooling", 0)
        if not (
            0 <= volts <= 70
            and 0 <= amps <= 90
            and 0 <= loss <= 1000
            and 0 <= cooling <= 1
        ):
            raise ValueError("Check voltage, current, heat and cooling")
        src = q["source"]
        if src not in ("counter", "cat1", "cat2"):
            raise ValueError("Unknown source")
        watts, swr, temp = q["watts"], q["swr"], q["temp"]
        if not (0 <= watts <= 2000 and 1 <= swr <= 99 and 0 <= temp <= 150):
            raise ValueError("Check power, SWR and temperature")
        if src != "counter":
            radio = state[src]["radio"]
            row = next(
                (
                    x
                    for x in choices(pair.snapshot[0])
                    if all(
                        (x[k] or None) == state[src].get(k)
                        for k in ("radio", "model", "option")
                    )
                ),
                None,
            )
            if (
                not row
                or radio in ("NONE", "SPE")
                or (not freq and row["model_code"] != "14")
            ):
                raise ValueError("Choose a supported radio and frequency")
            side = int(src == "cat2")
            if side and pair.m.c.get(SIM + 212):
                raise ValueError("COMBINER requires input 1")
            frame = response(row, freq)
            if row["model_code"] == "14":
                code = q.get("band_code", freq)
                if type(code) != int or not 0 <= code <= 15:
                    raise ValueError(
                        "For BAND DATA enter code 0-15 in place of frequency"
                    )
                shift = 0 if side else 4
                pair.p.port[4] = (pair.p.port.get(4, 0) & ~(15 << shift)) | (
                    code << shift
                )
            if radio == "ICOM":
                civ = state[src].get("civ", "DISABLED")
                if civ != "DISABLED":
                    frame = frame[:3] + bytes([int(civ[:-1], 16)]) + frame[4:]
            if combined and q["ptt"]:
                mode = q.get("cat_mode", "unknown")
                if mode not in ("unknown", "CW", "FM", "RTTY", "USB"):
                    raise ValueError("Invalid simulated mode")
                if mode != "unknown" and radio == "ICOM":
                    code = {"CW": 3, "FM": 5, "RTTY": 4, "USB": 1}[mode]
                    frame = frame[:4] + bytes([4, code, 1, 253]) + frame
                elif mode != "unknown" and radio == "KENWOOD":
                    frame = {"CW": b"MD3;", "FM": b"MD4;", "RTTY": b"MD6;", "USB": b"MD2;"}[mode] + frame
            pair.p.rx[1 - side].extend(frame)
            pair.m.c.put(SIM + 164, side)
        if combined:
            pair.frequency(freq if src == "counter" else measured)
        else:
            pair.m.c.put(SIM + 4, freq if src == "counter" else 0)
        f = round(sqrt(watts * 512))
        reflected = round(f * (swr - 1) / (swr + 1))
        pair.m.adc[2:6] = [f, reflected, reflected, round(temp * 3)]
        pair.m.adc[6:8] = [round(10 * volts), round(10 * amps)]
        pair.thermal = None
        if combined:
            pair.pa = None
            pair.apply_pins()
        if q.get("dynamic"):
            from plant import Plant

            plant = Plant(ambient=23)
            plant.temp = temp
            pair.thermal = (plant, loss, cooling)
        pair.p.port[5] = 0 if q["ptt"] else 4096
        return True
    if action == "backup":
        return base64.b64encode(pack(pair.snapshot)).decode()
    if action in ("verify", "restore"):
        blob = base64.b64decode(q["data"], validate=True)
        if action == "verify":
            return verify(pair.snapshot, blob)
        if not server.write:
            raise ValueError("Read only")
        result = restore(
            pair.path, blob, q["confirmation"], server.protected, preview=combined
        )
        if combined:
            pair.persist(result[2])
        else:
            pair.reload()
        return True
    if action == "key":
        key = q["key"]
        if key not in (12, 15, 16, 17):
            raise ValueError("Invalid key")
        pair.m.c.put(SIM + 8, key)
        pair.step()
        pair.m.c.put(SIM + 8, 0)
        pair.step()
        for _ in range(32):
            if not pair.m.c.get(SIM + 168):
                break
            pair.step()
        return [s.rstrip() for s in pair.m.screen()[:5]]
    if action not in ("preview", "apply"):
        raise ValueError("Unknown action")
    if action == "apply" and not server.write:
        raise ValueError("Read only")
    edits = sorted((int(key), v) for key, v in q["changes"].items())
    if not edits:
        return dict(writes=[])
    raw = bytearray([len(edits)])
    for j, v in edits:
        if (
            not 0 <= j < len(pair.fields)
            or type(v) != int
            or not 0 <= v < len(pair.fields[j]["labels"])
        ):
            raise ValueError("Invalid choice")
        raw.extend((j, v))

    def run(i, n, image):
        if (i, n, image) != pair.snapshot[:3]:
            raise ValueError("Stale preview")
        m = guest(i, image)
        for _ in range(12):
            m.step(18000)
        m.u.mem_write(0x4100, bytes(raw))
        m.c.put(SIM + 168, 13)
        for _ in range(len(edits) + 32):
            m.step(18000)
            if not m.c.get(SIM + 168):
                break
        if m.c.get(SIM + 196) != 1 or m.c.get(SIM + 168) or m.report()["fault"]:
            raise ValueError("CPU1 rejected this configuration")
        return pair.candidate(m)

    i, n, data, writes = update(pair.path, run, action == "preview" or combined)
    if action == "apply":
        if combined:
            pair.persist(data)
        else:
            pair.reload()
    return dict(writes=writes, policy=policy.state(i, data))


class Web(ThreadingHTTPServer):
    def __init__(self, port):
        self.tasks = Queue(8)
        super().__init__(("127.0.0.1", port), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        Thread(target=self.serve_forever, daemon=True).start()

    def poll(self, pair, server):
        if self.tasks.empty():
            return
        q, reply = self.tasks.get_nowait()
        try:
            reply.put({"result": request(pair, server, q)})
        except Exception as e:
            reply.put({"error": str(e)[:240]})


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_body(self, data, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host or self.path != "/":
            return self.send_error(404)
        self.send_body(
            Path(__file__).with_name("dashboard.html").read_bytes(),
            "text/html; charset=utf-8",
        )

    def do_POST(self):
        if (
            self.path != "/settings"
            or self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n <= 400000:
                raise ValueError()
            q = json.loads(self.rfile.read(n))
            answer = Queue(1)
            self.server.tasks.put_nowait((q, answer))
            result = answer.get(timeout=30)
        except (ValueError, TypeError, RecursionError, Full, Empty):
            return self.send_error(400)
        self.send_body(json.dumps(result).encode(), "application/json")
