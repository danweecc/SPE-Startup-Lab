"""Opt-in persistence for the replacement pair's simulated EEPROM only."""
from hashlib import sha256
from pathlib import Path
import sqlite3
from contextlib import closing
from settings import SIZE


class Workspace:
    def __init__(self,folder,index,name):
        folder=Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        self.path=folder/f'auto-{index:02d}.sqlite3'
        self.name=name
        self.stamp=None
        self.last=None
        self.image=None
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS auto_v1 (id INTEGER PRIMARY KEY CHECK(id=1), build TEXT, digest TEXT, image BLOB)')
            row=db.execute('SELECT build,digest,image FROM auto_v1 WHERE id=1').fetchone()
            if row:
                label,self.stamp,self.image=row
                if label!=name or len(self.image)!=SIZE or self.digest(self.image)!=self.stamp:
                    raise ValueError('Wrong profile or damaged virtual EEPROM')

    def digest(self,data):
        return sha256(self.name.encode()+data).hexdigest()

    def checkpoint(self,m):
        key=(m,len(m.changes))
        if self.last==key:
            return
        data=bytes(m.ee)
        if len(data)!=SIZE:
            raise ValueError('Invalid EEPROM size')
        stamp=self.digest(data)
        if stamp!=self.stamp:
            with closing(sqlite3.connect(self.path)) as db,db:
                if self.stamp is None:
                    db.execute('INSERT INTO auto_v1 VALUES(1,?,?,?)',(self.name,stamp,data))
                elif db.execute('UPDATE auto_v1 SET digest=?,image=? WHERE id=1 AND digest=?',
                                (stamp,data,self.stamp)).rowcount!=1:
                    raise RuntimeError('Virtual EEPROM changed in another session')
            self.stamp=stamp
        self.last=key
