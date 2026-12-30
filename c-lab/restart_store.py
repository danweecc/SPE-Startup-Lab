"""Optional offline fixture. One private file per simulated amplifier/radio pair."""
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
from pair_spi import PairSPI


class RestartStore:
    def __init__(self,path,profile,rig):
        self.path=Path(path)
        if not rig: raise ValueError('A stable virtual rig ID is required')
        self.identity=[1,profile,rig]
        self.words=[0]*8
        self.totals=(0,0,0)
        if self.path.exists():
            record,digest=json.loads(self.path.read_text())
            if record[:3]!=self.identity or self.check(record)!=digest:
                raise ValueError('Wrong virtual rig, profile or damaged checkpoint')
            if len(record) not in (11,14):
                raise ValueError('Invalid virtual checkpoint size')
            self.words=list(struct.unpack('<8I',struct.pack('<8I',*record[3:11])))
            if len(record)==14:
                self.totals=struct.unpack('<3I',struct.pack('<3I',*record[11:]))

    @staticmethod
    def check(record):
        return hashlib.sha256(json.dumps(record).encode()).hexdigest()

    def put(self,index,*values):
        words=self.words.copy()
        words[index:index+len(values)]=values
        if words==self.words: return
        self.commit(words,self.totals)

    def save_counters(self,totals):
        if totals is None or totals==self.totals:
            return
        if len(totals)!=3 or any(x<y for x,y in zip(totals,self.totals)):
            raise ValueError('Refusing counter regression')
        self.commit(self.words,totals)

    def commit(self,words,totals):
        record=self.identity+words+(list(totals) if any(totals) else [])
        with tempfile.NamedTemporaryFile(mode='w',dir=self.path.parent,delete=False) as f:
            json.dump([record,self.check(record)],f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name,self.path)
        self.words=words
        self.totals=totals

    def boot(self,image):
        data=bytearray(image)
        struct.pack_into('<8I',data,0x1f14,*self.words)
        if any(self.totals):
            struct.pack_into("<3I",data,0x1f34,*self.totals)
        return bytes(data)

    def remember(self,r):
        if r.get(132)!=1 or r.m.storage.pending or r.m.report()['fault']:
            raise ValueError('No completed tune')
        self.put(4,r.get(100),r.get(65),r.get(101),r.get(41))


class RecordingSPI(PairSPI):
    def __init__(self,store):
        super().__init__()
        self.store=store
        self.config=[None,None]

    def io(self,chip,k,read,value):
        if k==0x5a20 and not read and self.tx[int(chip.peer)] is None:
            kind=value>>26
            if not chip.peer and kind in (33,34):
                self.config[kind-33]=value&0x7ffff
            if kind in (48,49):
                side=kind-48
                ticket=value&0xffffff
                # Save before CPU2 can receive the receipt. A zero offer
                # originates only on verified return or an independent edit.
                if not chip.peer and ticket:
                    if self.config[side] is None: raise RuntimeError('Missing CAT configuration')
                    self.store.put(2*side,ticket,self.config[side])
                if chip.peer and not ticket:
                    self.store.put(2*side,0,0)
        return super().io(chip,k,read,value)
