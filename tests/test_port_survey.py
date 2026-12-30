import csv, unittest
from pathlib import Path
from board_profiles import auxiliary


class Survey(unittest.TestCase):
    def test_rear_panel(self):
        base = Path(__file__).resolve().parents[1] / "hardware" / "rear-panel"

        def read(name):
            with (base / name).open() as source:
                return list(csv.DictReader(source))

        pairs = read("ports.csv")
        dispatch = read("dispatch.csv")
        self.assertEqual(len(pairs), 45)
        self.assertEqual(len(set(x["name"] for x in pairs)), 45)
        self.assertEqual([r["name"] for r in pairs], [r["name"] for r in dispatch])
        for row, events in zip(pairs, dispatch):
            with self.subTest(name=row["name"]):
                self.assertEqual(
                    (
                        row["FA"] if row["FA"] != "0" else row["alt_FA"],
                        row["IF"] if row["IF"] != "0" else row["alt_IF"],
                    ),
                    ("14", "38"),
                )
                self.assertEqual((events["FA"], events["IF"]), ("1025", "1024"))
                self.assertEqual(
                    (events["keys"], events["upper_200_plus"]), ("128", "128")
                )
                self.assertFalse(
                    any(events[key] for key in ("FA_set", "IF_set", "ID", "lcd"))
                )
                self.assertTrue(
                    all(row[key] for key in ("U1RX", "U1TX", "U2RX", "U2TX"))
                )
                self.assertEqual(
                    (row["lcd"], row["FA_on_remote"], row["lcd_on_ant"]),
                    ("371", "0", "0"),
                )
                self.assertEqual(
                    row["status"] == "76",
                    row["off83"] == "0" and row["restore82"] == "1600",
                )
                self.assertEqual(row["announce"] == "9", row["ip_text"] == "1")

                def decode(key):
                    return auxiliary(int(row[key], 16))

                for key, code in [("aux21", 3), ("band21", 4)]:
                    self.assertEqual(
                        (decode(key)["code1"], decode(key)["route"]), (code, code)
                    )
                for i in (1, 2):
                    self.assertEqual(decode(f"ptt{i}")[f"relay{i}"], 1)
        for key, value, count in (
            ("status", "76", 37),
            ("inputs", "8", 44),
            ("announce", "9", 21),
            ("bt_text", "1", 6),
            ("FA", "14", 30),
        ):
            self.assertEqual(sum(r[key] == value for r in pairs), count)


if __name__ == "__main__":
    unittest.main()
