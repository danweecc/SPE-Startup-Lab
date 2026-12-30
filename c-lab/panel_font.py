from lcd_layout import numeral, FONT


def generate_font(path):
    with path.open("w") as f:
        f.write("static const u8 font6[]={" + ",".join(map(str, FONT[:1024])) + "};\n")
        for n, width, height in ((3, 13, 18), (4, 17, 24)):
            f.write(f"enum {{ D{n}_W={width}, D{n}_H={height} }};\n")
            rows = []
            for i in range(10):
                dots = numeral(str(i), n, width=width, height=height)
                rows.extend(
                    sum(1 << x for x, j in dots if j == y) for y in range(height)
                )
            f.write(
                "static const u32 digits%d[]={%s};\n" % (n, ",".join(map(str, rows)))
            )
