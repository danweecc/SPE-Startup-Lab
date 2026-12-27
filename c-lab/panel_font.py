from lcd_layout import numeral, FONT


def generate_font(path):
    with path.open("w") as f:
        f.write("static const u8 font6[]={" + ",".join(map(str, FONT[:1024])) + "};\n")
        for n in (3, 4):
            rows = []
            for i in range(10):
                dots = numeral(str(i), n)
                rows.extend(
                    sum(1 << x for x, j in dots if j == y) for y in range(7 * n)
                )
            f.write(
                "static const u32 digits%d[]={%s};\n" % (n, ",".join(map(str, rows)))
            )
