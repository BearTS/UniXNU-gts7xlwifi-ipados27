"""Print the Data volume UUID inside a seed made by UniXNU's make-data-seed.py. usage: seed-uuid.py SEED.dbr"""
import os,sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(os.environ.get('T970_WORK') or Path(__file__).resolve().parents[3])/'UniXNU/drivers/DarwinBoot/Test'))
import packed_ramdisk as p
for f in sys.argv[1:]:
    L,e=p.regions(open(f,'rb').read());s=set()
    for o,d in e:
        for a in range(0,len(d),4096):
            if bytes(d[a+32:a+36])==b'APSB':s.add(str(uuid.UUID(bytes=bytes(d[a+240:a+256]))).upper())
    print(f,L,s)
