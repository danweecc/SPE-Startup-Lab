"""Build constant CPU1 record maps. No EEPROM offsets come from the wire."""


def generate(path):
    from state_backup import masks, policy, routes
    from tune_tables import tables

    spans, _ = tables()
    with path.open("w") as out:
        maps = {}

        def array(values):
            values = tuple(values)
            if values not in maps:
                name = "list%d" % len(maps)
                maps[values] = name
                print(
                    "static const u32 "
                    + name
                    + "[]={"
                    + ",".join(map(str, values))
                    + "};",
                    file=out,
                )
            return maps[values]

        rows = []
        capacity = 0
        for i, ranges in enumerate(spans):
            m = masks(i)
            slots = sorted({row[4] for row in ranges})
            capacity = max(capacity, len(m) + 36 * len(slots), 2 * len(m))
            if capacity > 6656:
                raise ValueError("Transfer exceeds CPU1 staging region")
            addresses = [a for a, _ in m] + [
                k for a in routes(slots) for k in range(a, a + 3)
            ]
            groups = []
            for j, a in enumerate(addresses):
                page = a & ~63
                if not groups or groups[-1][0] != page:
                    groups.append([page, j])
            assert len(groups) == len({x[0] for x in groups}) <= 128
            rows.append(
                "{%s,%s,%d,%d,%d,%s,%d}"
                % (
                    array(a | (bits << 16) for a, bits in m),
                    array(slots),
                    len(m),
                    len(slots),
                    179 if i in policy.TWO else 156,
                    array(v for pair in groups for v in pair),
                    len(groups),
                )
            )
        print(
            "static const struct layout layouts[]={" + ",".join(rows) + "};", file=out
        )

        print(f"#define STAGE_BYTES {capacity}", file=out)

        def crc(n):
            x = n << 8
            for _ in range(8):
                x = ((x << 1) ^ (0x1021 if x & 32768 else 0)) & 65535
            return x

        print(
            "static const u32 checks[]={"
            + ",".join(str(crc(x)) for x in range(256))
            + "};",
            file=out,
        )
