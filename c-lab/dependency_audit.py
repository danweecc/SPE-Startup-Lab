"""Inventory the replacement build's preprocessed simulator calls by CPU."""

import csv
import re
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import build


def sites(strict=False):
    # Use the actual watch build's source selection and preprocessor flags.
    refs = set()

    def capture(*args):
        if args[0] != "cc":
            return
        src = args[args.index("-c") + 1]
        if not src.endswith(".c"):
            return
        cpu = next(x[-1] for x in args if x.startswith("-DROLE="))
        code = subprocess.check_output(
            [build.ZIG, *args[: args.index("-c")], "-E", src], cwd=build.ROOT, text=True
        )
        file = ""
        line = 0
        for s in code.splitlines():
            marker = re.match(r'# (\d+) "([^"]+)"', s)
            if marker:
                line = int(marker[1]) - 1
                file = Path(marker[2]).name
                continue
            line += 1
            if file in ("lab.h",) or s.startswith(("u32 sim_read", "void sim_out")):
                continue
            for m in re.finditer(r"\bsim_(read|out)\(", s):
                depth = 0
                for end in range(m.end(), len(s)):
                    char = s[end]
                    if depth == 0 and char in "),":
                        break
                    depth += (char == "(") - (char == ")")
                else:
                    raise ValueError(f"Unterminated index at {file}:{line}")
                expr = s[m.end() : end].strip()
                refs.add((cpu, file, line, m.start(), m[1], expr))

    with patch.object(build, "command", capture):
        build.build(watch=True, quiet=True,strict=strict)
    return sorted(refs)


if __name__ == "__main__":
    with Path(sys.argv[1]).open("w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow("cpu file line column direction index".split())
        w.writerows(sites("--strict" in sys.argv))
