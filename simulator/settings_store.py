"""Build-bound private EEPROM snapshots shared by the panel and C lab."""

from durable_loader import seal, session
from flash import stock_catalog as catalog

SIZE = 262144


def integer(x, low, high):
    if type(x) is not int or not low <= x <= high:
        raise ValueError(f"expected an integer from {low} to {high}")
    return x


def save(db, i, generation, data):
    spec = catalog()[i]
    checksum = seal("watch1", str(i), spec["sha256"], str(generation), data)
    db.execute(
        "INSERT INTO watch VALUES(?,?,?,?,?)",
        (generation, i, spec["sha256"], data, checksum),
    )


def create(path, i, data):
    integer(i, 0, len(catalog()) - 1)
    if len(data) != SIZE:
        raise ValueError("expected 256 KiB")
    path.touch(exist_ok=False)
    with session(path) as db:
        db.execute(
            "CREATE TABLE watch (generation INTEGER PRIMARY KEY, build INTEGER, package TEXT, image BLOB, checksum BLOB)"
        )
        save(db, i, 0, data)


def update(path, editor=None, preview=False, original=False, *, publish_pages=False):
    with session(path) as db:
        order = "ASC" if original else "DESC"
        row = db.execute(
            "SELECT generation,build,package,image,checksum FROM watch ORDER BY generation "
            + order
            + " LIMIT 1"
        ).fetchone()
        if original and (editor or not row or row[0] != 0):
            raise ValueError("invalid original")
        if not row:
            raise ValueError("empty workspace")
        n, i, sha, data, checksum = row
        integer(i, 0, len(catalog()) - 1)
        if (
            sha != catalog()[i]["sha256"]
            or len(data) != SIZE
            or checksum != seal("watch1", str(i), sha, str(n), data)
        ):
            raise ValueError("workspace checksum or build mismatch")
        writes = []
        if editor is not None:
            if (
                db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='physical_pages'"
                ).fetchone()
                and db.execute("SELECT 1 FROM physical_pages LIMIT 1").fetchone()
            ):
                if not publish_pages:
                    raise ValueError("pending CPU1 journal, reopen Unified first")
                db.execute("DELETE FROM physical_pages")
            result, writes = editor(i, n, data)
            if len(result) != SIZE:
                raise ValueError("invalid size")
            if (
                not publish_pages
                and result[0xC000:0xE900] != data[0xC000:0xE900]
                and db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='internal_u3'"
                ).fetchone()
            ):
                raise ValueError("reserved internal journal")
            if result != data and not preview:
                n += 1
                save(db, i, n, result)
                db.execute(
                    "DELETE FROM watch WHERE generation>0 AND generation<?", (n - 1,)
                )
            data = result
        return i, n, data, writes


def checkpoint(path, build, revision, image):
    def replace(i, n, data):
        if (i, n) != (build, revision):
            raise ValueError(
                "EEPROM workspace changed. Save a separate copy before closing."
            )
        return bytes(image), []

    return update(path, replace)[1]
