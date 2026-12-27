#!/usr/bin/env python3
"""The iPadOS 27 root image for the `unixnu` partition, without a second 15.6 GB copy.

  root27.py build    write root/parts/{manifest,OS.vroot,SystemOS.vroot} and root/layout.json
  root27.py verify   read the images again and check every hash, bounds and overlap, as drivers/ShengUfs/RootLayout.h does

Same bytes as UniXNU scripts/unixnu/userdata.py (SHNGROOT version 2): the two system images are used where they are.
Nothing is written to a device here.
"""
import hashlib, json, struct, sys, threading
from pathlib import Path
W = Path('/path/to/ipados-tab/w27'); R = W / 'root'; P = R / 'parts'; MIB = 1 << 20
H = W / 'out/gts7xlwifi/ipados-27.0.1-24A446/gts7xlwifi/tree/build'
PINS = {'OS': '8a12cdad43f8f0d33dadcf01a800a560222baf40c05f71374c460ba57ba3a739',
        'SystemOS': 'd5b4873d35c85f96eaafaa31c59602b485afe33b5067eff1af67ba31204cdb4a'}
IMAGES = {'OS': W / 'images/043-68950-668.dmg', 'SystemOS': W / 'images/043-69086-713.dmg'}
PARTITION = (31218431 - 18635520 + 1) * 4096   # drivers/ShengUfs/DualBoot.h
SEED_GIB, RESERVE, GUARD = 30, 512 * MIB, 4 * MIB   # NativeUfs.cpp kDefaultReserveMiB and native_ufs_store_open

def data_window(gib):
    # RamBlock PersistOverlay.h windowBlocks: header, one bit per page, pages.
    pages = gib << 18
    return (1 + -(-pages // 32768) + pages) * 4096

def fits(image_bytes):
    return image_bytes + GUARD + data_window(SEED_GIB) + RESERVE <= PARTITION

def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb', buffering=0) as f:
        while b := f.read(8 * MIB): h.update(b)
    return h.hexdigest()

def digests(paths):
    out = {}
    def one(p): out[p] = digest(p)
    ts = [threading.Thread(target=one, args=(p,)) for p in paths]
    [t.start() for t in ts]; [t.join() for t in ts]
    return out

def build():
    P.mkdir(parents=True, exist_ok=True)
    rows, at = [], MIB
    for n in ('OS', 'SystemOS'):
        rows.append(dict(name=n, offset=at, size=IMAGES[n].stat().st_size, block=512, flags=1, sha256=PINS[n], file=str(IMAGES[n])))
        at += -(-rows[-1]['size'] // MIB) * MIB
    for n in ('OS', 'SystemOS'):
        data = (H / f'verified-root-{n}/hashes.bin').read_bytes(); out = P / f'{n}.vroot'; out.write_bytes(data)
        rows.append(dict(name=f'{n}.vroot', offset=at, size=len(data), block=4096, flags=3, sha256=hashlib.sha256(data).hexdigest(), file=str(out)))
        at += -(-len(data) // MIB) * MIB
    if not fits(at): sys.exit(f'image of {at} bytes leaves no room for {SEED_GIB} GiB of Data')
    b = bytearray(4096); b[:8] = b'SHNGROOT'; struct.pack_into('<IIQ', b, 8, 2, len(rows), at)
    for i, r in enumerate(rows):
        struct.pack_into('<32sQQII32s40s', b, 24 + 128 * i, r['name'].encode(), r['offset'], r['size'], r['block'], r['flags'], bytes.fromhex(r['sha256']), bytes(40))
    b[4064:] = hashlib.sha256(bytes(b[:4064])).digest(); (P / 'manifest').write_bytes(b)
    json.dump(dict(partition='unixnu', partition_bytes=PARTITION, image_bytes=at, manifest_sha256=hashlib.sha256(bytes(b)).hexdigest(), parts=rows), open(R / 'layout.json', 'w'), indent=1)
    print('image', at, 'bytes;', *(f"{r['name']}@{r['offset']:#x}+{r['size']}" for r in rows))

def verify():
    b = (P / 'manifest').read_bytes(); L = json.load(open(R / 'layout.json')); ok = True
    def check(what, good):
        nonlocal ok; ok &= bool(good); print('PASS' if good else 'FAIL', what)
    ver, n, total = struct.unpack_from('<IIQ', b, 8)
    check('magic, version 2, 4 entries', b[:8] == b'SHNGROOT' and ver == 2 and n == 4 and len(b) == 4096)
    check('manifest seal', hashlib.sha256(b[:4064]).digest() == b[4064:])
    check(f'fits unixnu with {SEED_GIB} GiB of Data ({total} of {PARTITION})', fits(total) and total % 4096 == 0)
    rows = [struct.unpack_from('<32sQQII32s', b, 24 + 128 * i) for i in range(n)]; end = 4096
    for r in sorted(rows, key=lambda r: r[1]):
        check(f'{r[0].rstrip(bytes(1)).decode()} bounds, no overlap', r[1] % 4096 == 0 and r[1] >= end and r[1] + r[2] <= total); end = r[1] + -(-r[2] // 4096) * 4096
    d = digests([p['file'] for p in L['parts']])
    for r, p in zip(rows, L['parts']):
        check(f"{p['name']} content sha256 and size", d[p['file']] == r[5].hex() and Path(p['file']).stat().st_size == r[2] and p['offset'] == r[1])
    pol = W / 'dev27/scripts/policies/ipados-27.0.1-24A446'
    for i, name in enumerate(('OS', 'SystemOS')):
        h = (pol / name / 'manifest.header.bin').read_bytes(); size, count = struct.unpack_from('<QQ', h, 24)
        check(f'{name} signed header matches window and table size', size == rows[i][2] and count * 32 == rows[i + 2][2])
    print('ROOT_OK' if ok else 'ROOT_BAD'); return 0 if ok else 1
if __name__ == '__main__': sys.exit({'build': build, 'verify': verify}[sys.argv[1]]())
