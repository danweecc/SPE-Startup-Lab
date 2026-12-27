"""Compare captured results without access to any firmware package."""

import csv
from pathlib import Path


def rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def verify():
    root = Path(__file__).resolve().parent
    for fixture, output, count in (
        ("radio-results.csv", "guest-radio.csv", 994),
        ("band-results.csv", "guest-band.csv", 1184),
        ("idle-families.csv", "guest-idle.csv", 222),
        ("preview-results.csv", "my-preview.csv", 37),
    ):
        expected, actual = rows(root / fixture), rows(output)
        if len(actual) != count or len(expected) != count:
            raise ValueError(f"{output} expected {count} rows, found {len(actual)}")
        for line, (a, b) in enumerate(zip(expected, actual, strict=True), 2):
            if a != b:
                raise ValueError(f"{output} line {line} expected {a}, got {b}")
        print(f"{output} matched {count} cases")
    stock, guest = [
        [row for row in rows(file) if float(row["ms"]) == 625]
        for file in (root / "stock-routes.csv", "guest-switch.csv")
    ]
    if len(stock) != 185 or len(guest) != 185:
        raise ValueError("Expected 185 route endpoints per trace")
    pairs = list(zip(stock, guest, strict=True))
    for a, b in pairs:
        if any(a[k] != b[k] for k in ("id", "action", "M20", "M21", "M22")):
            raise ValueError(f"Route mismatch {a} vs {b}")
    print("All 185 expander endpoints matched. GPIO matches follow.")
    for k in ("RF1", "RF0", "RA7", "RG14"):
        print(k, sum(a[k] == b[k] for a, b in pairs), "of 185")


if __name__ == "__main__":
    verify()
