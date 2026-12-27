"""Copy the iPadOS root image into the tablet's unixnu partition from TWRP; resumes, then checks SHA-256 on the tablet.
ERASES that partition. Push the built tablet/wipe-unixnu.c to /tmp/wipe first. usage: write-root.py STATE.json ADB_SERIAL"""
import json,subprocess,sys,time,os,hashlib
from pathlib import Path
R=str(Path(os.environ.get('T970_WORK') or Path(__file__).resolve().parents[3])/'root')+'/'; L=json.load(open(R+'layout.json')); ST=sys.argv[1]; P='/dev/block/sda37'; C=256<<20; M=1<<20
A=['adb','-s',sys.argv[2]]
def sh(c,t=900,**k): return subprocess.run(A+['shell','-T',c],capture_output=True,timeout=t,**k)
def wait():
    for _ in range(300):
        if b'uid=0' in (o:=subprocess.run(A+['shell','id; getprop ro.twrp.version'],capture_output=True,stdin=subprocess.DEVNULL).stdout) and b'3.7' in o: return
        time.sleep(1)
    sys.exit('STOPPED: tablet missing')
def target():
    o=sh('cat /sys/class/block/sda37/start /sys/class/block/sda37/size /sys/class/block/sda37/uevent; grep -c sda37 /proc/mounts',stdin=subprocess.DEVNULL).stdout.decode()
    assert o.split()[:2]==['108974080','140773376'] and 'PARTNAME=unixnu' in o and o.split()[-1]=='0',o
    assert sh('getprop twrp.all.users.decrypted',stdin=subprocess.DEVNULL).stdout.strip()!=b'true','unlocked'
wait(); target(); done=json.load(open(ST)) if os.path.exists(ST) else []
if 'wipe' not in done:
    r=sh('chmod 755 /tmp/wipe; /tmp/wipe '+P+' && echo WIPED',stdin=subprocess.DEVNULL); print(r.stdout,r.stderr,flush=True); assert b'WIPED' in r.stdout
    z=hashlib.sha256(bytes(M)).hexdigest()
    for mib in (0,1,9000,16000,20000,30000,45000,60000,68000,68736):
        o=sh(f'dd if={P} bs={M} skip={mib} count=1 2>/dev/null | sha256sum',stdin=subprocess.DEVNULL).stdout.decode()[:64]; print('blank at',mib,'MiB:',o==z,flush=True); assert o==z,'not blank'
    done.append('wipe'); json.dump(done,open(ST,'w'))
parts=L['parts']+[dict(name='manifest',offset=0,size=4096,sha256=L['manifest_sha256'],file=R+'parts/manifest')]
t0=time.time(); sent=0
for p in parts:
    assert os.path.getsize(p['file'])==p['size'] and p['offset']%M==0 and p['offset']+p['size']<=L['partition_bytes'],p['name']
    with open(p['file'],'rb') as f:
        for o in range(0,p['size'],C):
            k=f"{p['name']}:{o}"
            if k in done: continue
            f.seek(o); b=f.read(C)
            for n in range(5):
                try:
                    r=sh(f"dd of={P} bs={M} seek={(p['offset']+o)//M} conv=notrunc,fsync 2>/dev/null && echo OK",input=b,t=180)
                    if b'OK' in r.stdout: break
                except subprocess.TimeoutExpired: pass
                print('retry',k,flush=True); time.sleep(3); wait(); target()
            else: sys.exit('STOPPED at '+k)
            done.append(k); json.dump(done,open(ST,'w')); sent+=len(b); print(k,f'{sent/1e9:.1f} GB, {sent/1e6/(time.time()-t0):.0f} MB/s',flush=True)
sh('sync; blockdev --flushbufs /dev/block/sda; echo 3 > /proc/sys/vm/drop_caches',stdin=subprocess.DEVNULL); bad=0
def check(p):
    a=p['offset']//M; n=-(-p['size']//M)   # whole MiB, cut to the exact size
    return p,sh(f'dd if={P} bs={M} skip={a} count={n} 2>/dev/null | head -c {p["size"]} | sha256sum',stdin=subprocess.DEVNULL).stdout.decode()[:64]
from concurrent.futures import ThreadPoolExecutor
for p,o in ThreadPoolExecutor(4).map(check,parts):
    ok=o==p['sha256']; bad+=not ok; print('check',p['name'],'OK' if ok else 'MISMATCH '+o,flush=True)
print('ALL_VERIFIED' if not bad else 'STOPPED: mismatch')
