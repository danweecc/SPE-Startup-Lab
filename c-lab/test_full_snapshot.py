from pathlib import Path
import tempfile, unittest, random
from full_snapshot import export,rollback,create,update,session,pack
from auto_board import board
from stock_copy import internal_clone


class FullRollback(unittest.TestCase):
    def test_every_profile(self):
        for i in range(37):
            with self.subTest(i=i),tempfile.TemporaryDirectory() as d:
                base,lab,snap,copy=[Path(d)/x for x in ('base','lab','snapshot','copy')]
                original=board(i).fixture()
                create(base,i,original)
                export(base,snap)
                internal_clone(base,lab)
                def edit(profile,generation,data):
                    b=bytearray(data)
                    for a in (1,0x809b,0x10080,0x1ffff,0x30000):b[a]^=1
                    b[0xc000:0xe900]=random.Random(i).randbytes(0x2900)
                    return bytes(b),[]
                update(lab,edit,publish_pages=True)
                before=update(lab)
                info=rollback(lab,snap,copy)
                self.assertGreater(info['journal_bytes_changed'],10000)
                self.assertEqual(update(copy)[2],bytes(original))
                self.assertEqual(before,update(lab))
                with self.assertRaises(FileExistsError):rollback(lab,snap,copy)
                with self.assertRaises(FileExistsError):export(lab,snap)

    def test_reject(self):
        with tempfile.TemporaryDirectory() as d:
            base,snap,copy=[Path(d)/x for x in ('base','snapshot','copy')]
            original=bytes(board(0).fixture())
            create(base,0,original)
            blob=pack((0,0,original))
            for invalid in (blob[:-1],blob[:-1]+bytes([blob[-1]^1]),pack((1,0,original)),
                            pack((0,0,original[:-1]+bytes([original[-1]^1])))):
                snap.write_bytes(invalid)
                with self.assertRaises(ValueError):rollback(base,snap,copy)
                self.assertFalse(copy.exists())
            with session(base) as db:
                db.execute('CREATE TABLE physical_pages (page INTEGER)')
                db.execute('INSERT INTO physical_pages VALUES (1)')
            with self.assertRaises(ValueError):export(base,copy)
            self.assertFalse(copy.exists())
