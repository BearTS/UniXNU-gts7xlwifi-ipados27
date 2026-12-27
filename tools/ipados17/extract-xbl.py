"""Take the boot firmware drivers out of your own tablet's xbl.img, matched to package/firmware/inputs.json by GUID and section.
usage: extract-xbl.py XBL.img OUT_DIR   (needs collect-boot-firmware.py from CakeAL/UniXNU-sm-t970 in T970_CAKEAL)"""
import os, re, sys, json, struct, uuid, gzip, hashlib
from pathlib import Path
root = Path(__file__).resolve().parents[2]; out = Path(sys.argv[2])
src = (Path(os.environ['T970_CAKEAL']) / 'scripts/collect-boot-firmware.py').read_text()
code = src[src.index('def sha(data)'):src.index('def platform_config')]
ns = dict(struct=struct, uuid=uuid, gzip=gzip, hashlib=hashlib); exec(code, ns)
data = Path(sys.argv[1]).read_bytes()
found, dup = {}, set()
for entry, payloads in ns['files'](data):
    g = entry['guid']
    if g in found: dup.add(g)
    found.setdefault(g, (entry, payloads))
inputs = json.loads((root / 'package/firmware/inputs.json').read_text())['inputs']
same = diff = missing = 0; rows = []
for i in inputs:
    g, f = i['source'].split('/'); idx = int(f.split('.')[0]); kind = {'efi': 0x10, 'depex': 0x13, 'raw': 0x19}.get(f.split('.')[1])
    hit = found.get(g)
    ok = hit and idx in hit[1] and (kind is None or hit[0]['sections'][idx]['type'] == kind)
    if not ok: missing += 1; rows.append(('MISSING', i['name'], i['source'], hit and [hex(s['type']) for s in hit[0]['sections']])); continue
    b = hit[1][idx]; p = out / i['source']; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
    if hashlib.sha256(b).hexdigest() == i['sha256']: same += 1
    else: diff += 1; rows.append(('DIFF', i['name'], f, len(b)))
print('same', same, 'diff', diff, 'missing', missing, 'dup guids used', [g for g in dup if any(i['source'].startswith(g) for i in inputs)])
for r in rows: print(*r)
