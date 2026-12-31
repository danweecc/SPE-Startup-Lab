"""Run the published client examples against stock firmware on loopback only."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from bridge import SerialBridges
from timeline import fresh

PACKAGE = ROOT / "firmware/1.3K-FA/09_11_21_B_V3.pk2"
EXAMPLES = ROOT / "examples"
LCD = bytes.fromhex("55 55 55 55 55 01 80 80")
CIV = bytes.fromhex("fe fe 00 a4 00 00 00 25 14 00 fd")


def build(cc, source, folder):
    target = folder / (source.stem + (".exe" if os.name == "nt" else ""))
    sources = [str(source), str(EXAMPLES / "port.c")]
    if cc == "cl":
        args = [
            cc,
            "/nologo",
            "/TC",
            "/std:c11",
            "/W4",
            "/WX",
            "/I" + str(EXAMPLES),
            *sources,
            "/Fe:" + str(target),
            "/link",
            "Ws2_32.lib",
        ]
    else:
        args = [
            cc,
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(EXAMPLES),
            *sources,
            "-o",
            str(target),
        ]
        if os.name == "nt":
            args.append("-lws2_32")
    subprocess.run(args, cwd=folder, check=True, timeout=60)
    return [str(target)]


@contextmanager
def client(cmd):
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
    try:
        yield proc
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()


def verified(proc):
    output, _ = proc.communicate(timeout=10)
    if proc.returncode or not re.fullmatch(
        r"Verified LCD, first row( [\da-f]{2}){40}\s*", output
    ):
        raise RuntimeError(f"{proc.args} failed ({proc.returncode}): {output}")
    return output.strip()


def run_guest(rig, cmd, name, expected):
    received = bytearray()

    send = rig.send

    def trace(data, *args, **kwargs):
        received.extend(data)
        send(data, *args, **kwargs)

    links = SerialBridges({name: 0})
    rig.send = trace
    url = f"socket://127.0.0.1:{links.addresses()[name]}"
    try:
        with client([*cmd, url]) as proc:
            deadline = time.monotonic() + 15
            while proc.poll() is None or len(received) < len(expected):
                if time.monotonic() > deadline or proc.poll() not in (None, 0):
                    raise RuntimeError(
                        f"{cmd} failed on {name}, received {received.hex()}"
                    )
                links.poll(rig)
                rig.step()
            if proc.wait(timeout=2) != 0:
                raise RuntimeError(f"{cmd} failed on {name}")
            if received != expected:
                raise ValueError(f"Wrong {name} bytes {received.hex()}")
            if name != "CAT1":
                return verified(proc)
    finally:
        rig.send = send
        links.close()


def test_language(lang, lcd, cat):
    rig = fresh(PACKAGE, {})
    rig.advance(3200)
    for name in ("USB", "REMOTE"):
        if name == "REMOTE":
            rig.io.set(0, False)
        start = len(rig.m.tx[1])
        row = run_guest(rig, lcd, name, LCD)
        frame = bytes(rig.m.tx[1][start:])
        if len(frame) != 371 or row != "Verified LCD, first row " + frame[9:49].hex(
            " "
        ):
            raise ValueError(f"LCD mismatch on {name}")
        print(f"PASS {lang} {name} LCD")
    if "40m" not in rig.m.screen()[-1]:
        raise ValueError(rig.m.screen())
    run_guest(rig, cat, "CAT1", CIV)
    rig.advance(rig.time + 1200)
    if "20m" not in rig.m.screen()[-1]:
        raise ValueError(rig.m.screen())
    print(f"PASS {lang} CAT1 14.250 MHz, 40m to 20m")
    return frame


def test_pty(cmd, frame):
    import pty
    import select

    master, slave = pty.openpty()
    try:
        with client([*cmd, os.ttyname(slave)]) as proc:
            query = bytearray()
            while len(query) < len(LCD):
                if not select.select([master], [], [], 5)[0]:
                    raise TimeoutError("No LCD query on virtual terminal")
                query.extend(os.read(master, len(LCD) - len(query)))
            if query != LCD:
                raise ValueError(query.hex())
            for pos in range(0, len(frame), 13):
                os.write(master, frame[pos : pos + 13])
                time.sleep(0.002)
            if verified(proc) != "Verified LCD, first row " + frame[9:49].hex(" "):
                raise ValueError("Fragmented reply mismatch")
            print("PASS C serial terminal, fragmented LCD reply")
    finally:
        os.close(master)
        os.close(slave)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default="gcc" if os.name == "nt" else "cc")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        guide = (ROOT / "docs/SERIAL-CLIENTS.md").read_text(encoding="utf8")
        cat = guide.split("### Switching the same code to CAT\n", 1)[1]
        # Run the actual guide snippets, substituting the ephemeral socket URL.
        for language in ("python", "c"):
            code = cat.split("~~~" + language + "\n", 1)[1].split("\n~~~", 1)[0]
            if code.count('"socket://127.0.0.1:17334"') != 1:
                raise ValueError("Missing CAT1 example URL")
            if language == "python":
                source = folder / "cat.py"
                source.write_text(
                    "import sys\n"
                    + code.replace('"socket://127.0.0.1:17334"', "sys.argv[1]")
                )
                test_language(
                    language,
                    [sys.executable, str(EXAMPLES / "serial_lcd.py")],
                    [sys.executable, str(source)],
                )
            else:
                source = folder / "cat.c"
                source.write_text(
                    code.replace(
                        "int main(void) {",
                        "int main(int argc, char **argv) {\n    if (argc != 2) return 1;",
                    ).replace('"socket://127.0.0.1:17334"', "argv[1]")
                )
                lcd = build(args.cc, EXAMPLES / "serial_lcd.c", folder)
                frame = test_language(language, lcd, build(args.cc, source, folder))
                if os.name == "posix":
                    test_pty(lcd, frame)


if __name__ == "__main__":
    main()
