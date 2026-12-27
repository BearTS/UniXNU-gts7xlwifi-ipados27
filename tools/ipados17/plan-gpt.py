"""Work out the partition table with userdata cut to 40 GiB and `unixnu` after it. Writes files only, nothing to the tablet.
usage: plan-gpt.py DIR   (DIR holds gpt-primary.before = blocks 0..5 of sda, gpt-backup.before = the last 5 blocks, 4096 bytes each)"""
import os,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(os.environ.get('T970_WORK') or Path(__file__).resolve().parents[3])/'UniXNU/scripts/dual_sys'))
import gpt
from gpt import read_gpt
_req=gpt.require
# Samsung ships eleven partitions with the same GUID; nothing else is relaxed.
gpt.require=lambda ok,msg: None if msg=='duplicate partition GUIDs' else _req(ok,msg)
N=Path(sys.argv[1]); T=31218688; p=(N/'gpt-primary.before').read_bytes(); b=(N/'gpt-backup.before').read_bytes()
def read(lba,n):
    return p[lba*4096:(lba+n)*4096] if lba<6 else b[(lba-(T-len(b)//4096))*4096:][:n*4096]
g=read_gpt(read,4096,T); u=[e for e in g.entries if e['name']=='userdata'][0]; print('userdata now',u)
P,Bk,L=g.split((31218431-13621760+1)*4096,u['index']); print(json.dumps(L,indent=1))
assert L['unixnu_start']==13621760 and L['unixnu_end']==31218431, 'layout does not match the iPadOS driver'
(N/'gpt-primary.after').write_bytes(P); (N/'gpt-backup.after').write_bytes(Bk)
def r2(lba,n): return P[lba*4096:(lba+n)*4096] if lba<6 else Bk[(lba-(T-len(Bk)//4096))*4096:][:n*4096]
a=read_gpt(r2,4096,T); old={e['name']:(e['start'],e['end']) for e in g.entries}; new={e['name']:(e['start'],e['end']) for e in a.entries}
print('changed:',{k:(old.get(k),new.get(k)) for k in old.keys()|new.keys() if old.get(k)!=new.get(k)})

def raw(t): return [t[8192+i*128:8320+i*128] for i in range(40)]
A,B=raw(p),raw(P); diff=[i+1 for i in range(40) if A[i]!=B[i]]; print('entries that differ:',diff); assert diff==[36,37]
assert A[35][:40]==B[35][:40] and A[35][48:]==B[35][48:], 'more than the end of userdata changed'
import collections
dup=lambda es: sorted(k for k,v in collections.Counter(e['guid'] for e in es).items() if v>1); assert dup(g.entries)==dup(a.entries); print('shared ids unchanged',dup(a.entries))
assert p[:4096]==P[:4096] and p[4096:4096+16]==P[4096:4096+16]
