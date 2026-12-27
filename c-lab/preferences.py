"""Replacement-only simulator NVM. Stored outside the stock EEPROM image."""

from durable_loader import session, seal
import json

DEFAULT = dict(
    radios=[1, 1],
    couple=False,
    dark=False,
    pc=False,
    alc=False,
    counter_trim=0,
    fine_ppm=None,
    tolerance=4,
    tune_ms=0,
    refresh=500,
    levels={},
)


def validate(p, i):
    if (
        type(p) != dict
        or p.keys() != DEFAULT.keys()
        or not all(type(p[k]) == bool for k in ("dark", "pc", "alc"))
        or (
            p["fine_ppm"] is not None
            and (type(p["fine_ppm"]) != int or not -1111 <= p["fine_ppm"] <= 1111)
        )
        or type(p["counter_trim"]) != int
        or not -20 <= p["counter_trim"] <= 20
        or type(p["tolerance"]) != int
        or not 0 <= p["tolerance"] <= 10
        or type(p["tune_ms"]) != int
        or p["tune_ms"] not in (0, 5000, 10000, 20000)
        or type(p["couple"]) != bool
        or type(p["radios"]) != list
        or len(p["radios"]) != 2
        or any(type(m) != int or m not in (1, 2, 3, 4) for m in p["radios"])
        or type(p["refresh"]) != int
        or p["refresh"] not in (250, 500, 1000)
        or type(p["levels"]) != dict
    ):
        raise ValueError("Invalid replacement preferences")
    for key, v in p["levels"].items():
        if (
            key not in {str(i) for i in range(72)}
            or type(v) != int
            or not 0 <= v <= (50 if i == 9 else 100)
            or (i == 25 and int(key) % 3 == 2)
        ):
            raise ValueError("Invalid CAT power entry")
    return p


def read(path, i):
    with session(path) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='lab_preferences'"
        ).fetchone():
            return dict(DEFAULT, levels={}, radios=[1, 1])
        row = db.execute(
            "SELECT data,checksum FROM lab_preferences WHERE id=1"
        ).fetchone()
        if not row or row[1] != seal("prefs1", str(i), row[0]):
            raise ValueError("Invalid preference record")
        return validate(
            dict(
                {
                    "fine_ppm": None,
                    "counter_trim": 0,
                    "tolerance": 4,
                    "radios": [1, 1],
                    "couple": False,
                },
                **json.loads(row[0]),
            ),
            i,
        )


def save(path, i, n, p):
    data = json.dumps(validate(p, i), sort_keys=True)
    with session(path) as db:
        if db.execute(
            "SELECT build,generation FROM watch ORDER BY generation DESC LIMIT 1"
        ).fetchone() != (i, n):
            raise ValueError("Stale workspace")
        db.execute(
            "CREATE TABLE IF NOT EXISTS lab_preferences(id INTEGER PRIMARY KEY,data TEXT,checksum BLOB)"
        )
        db.execute(
            "INSERT OR REPLACE INTO lab_preferences VALUES(1,?,?)",
            (data, seal("prefs1", str(i), data)),
        )
