#!/usr/bin/env python3
"""Boot the tablet's iPadOS 27 kernel in QEMU's virt machine (no PAC CPU, TCG). It has no tablet hardware: this checks early start only.
usage: qemu27.py --kernel FILE --out DIR [--seconds N] [--every N] [--cpu cortex-a76] [--smp 1] [--args "..."] [--trust F] [--seed F] [--fake-uuid]
"""
import argparse, importlib.util, json, os, shutil, socket, struct, subprocess, sys, tempfile, time, zlib
from pathlib import Path
T = Path('/path/to/ipados-tab'); W = T / 'w27'; Q = T / 'qtest2/qemu'
OLD = Q / 'run/20261226-120408/esp'
p = argparse.ArgumentParser()
p.add_argument('--kernel', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
p.add_argument('--seconds', type=int, default=120); p.add_argument('--every', type=int, default=10)
p.add_argument('--cpu', default='cortex-a76'); p.add_argument('--smp', type=int, default=1); p.add_argument('--mem', type=int, default=6144)
p.add_argument('--owned', default='0x40000000'); p.add_argument('--trust', type=Path); p.add_argument('--seed', type=Path)
p.add_argument('--args', default='-v debug=0x14e use_contiguous_hint=0 native-ufs-diagnostics=1 aks=1')
p.add_argument('--root', action='store_true', help='UFS with the iPadOS 27 image (nbd27.py); needs a testpatch.py kernel')
p.add_argument('--vroot', type=Path)
p.add_argument('--extra', nargs='*', default=[])
a = p.parse_args(); out = a.out; esp = out / 'esp'; shutil.rmtree(out, ignore_errors=True)
P = esp / 'EFI/UniXNU/Payloads'; P.mkdir(parents=True); (esp / 'EFI/BOOT').mkdir()
shutil.copyfile(OLD / 'EFI/BOOT/BOOTAA64.EFI', esp / 'EFI/BOOT/BOOTAA64.EFI')
for n in ('DarwinBoot.efi', 'QemuRamfb.efi'):
    if (OLD / 'EFI/UniXNU/Payloads' / n).is_file(): shutil.copyfile(OLD / 'EFI/UniXNU/Payloads' / n, P / n)
shutil.copyfile(a.kernel, P / 'kernel.macho')
cmd = [sys.executable, Q / 'tree/scripts/make-qemu-adt.py', '--output', P / 'kernel.macho.adt', '--dram-size', str(a.mem << 20),
       '--owned-memory-size', str(int(a.owned, 0)), '--root-match-volume-uuid', '2F8E6EED-68D5-4261-B8A3-12571BAA2DD4',
       '--unique-chip-id', '1234567890', '--chip-id', '164', '--cpu-regs', ','.join(map(str, range(a.smp)))]
if a.trust: shutil.copyfile(a.trust, P / 'kernel.macho.trustcache'); cmd.append('--trust-cache')
if a.seed: shutil.copyfile(a.seed, P / 'scratch-data.img'); cmd.append('--packed-data-ramdisk')
subprocess.run([str(c) for c in cmd], cwd=Q / 'tree', env=dict(os.environ, UNIXNU_QEMU_ACCEL='tcg'), check=True)
spec = importlib.util.spec_from_file_location('m', Q / 'tree/scripts/make-qemu-adt.py'); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
tree, _ = m.parse((P / 'kernel.macho.adt').read_bytes()); ch = m.child(tree, 'chosen')
m.put(ch, 'random-seed', os.urandom(256)); m.put(ch, 'kernel-ctrr-to-be-enabled', struct.pack('<I', 0))   # xnu-12377, as on the board
# The stand-in SMMU registers (SMMU below, mapped by the kernel as device memory) lie in the guest's RAM: the VM must never hand those pages out.
# Without this a program got one of them and the kernel panicked at its release (pmap_assert_free, 101-291 s; found 2026-12-26 with BREAK).
m.put(ch, 't970-dram-holes', struct.pack('<2Q', 0xf5000000, 0x200000))
if os.environ.get('T970_WINDOW'):   # the tablet's memory setup: DarwinBoot fills the list, the kernel grows to t970-dram-end
    m.put(ch, 't970-dram-window', struct.pack('<2Q', *(int(x, 0) for x in os.environ['T970_WINDOW'].split(':'))))
    m.put(ch, 't970-dram-holes', struct.pack('<4Q', 0xf5000000, 0x200000, 0xffc00000, 0xb100000).ljust(256, b'\0'))
# The tablet's CPU layout (dts/gts7xlwifi.dts): 4 E, 3 P, 1 P. XNU 12377 panics on a core without a cluster type.
layout = [('E', 0, i) for i in range(4)] + [('P', 1, i) for i in range(3)] + [('P', 2, 0)]
for i, c in enumerate(m.child(tree, 'cpus')[2]):
    k, cl, n = layout[i] if a.smp > 1 else ('P', 0, 0)
    for key, v in (('cluster-type', ord(k)), ('die-cluster-id', cl), ('cluster-core-id', n)): m.put(c, key, struct.pack('<I', v))
if a.vroot: shutil.copyfile(a.vroot, P / 'kernel.macho.vroot'); m.put(m.child(ch, 'memory-map'), 'RootPolicies', bytes(16))
(P / 'kernel.macho.adt').write_bytes(m.serialize(tree))
drv = ''.join(f'[[driver]]\npath = "Payloads/{n}"\n' for n in ('QemuRamfb.efi', 'DarwinBoot.efi') if (P / n).is_file())
(esp / 'EFI/UniXNU/unixnu.toml').write_text('version = 1\n[boot]\ntimeout = 0\ndefault = "xnu"\n[kits]\nautoload = false\n' + drv +
    '[[entry]]\nid = "xnu"\ntitle = "x"\ntype = "xnu"\npath = "Payloads/kernel.macho"\n' + ('initrd = "Payloads/scratch-data.img"\n' if a.seed else '') + f'args = "{a.args}"\n')
qemu = shutil.which('qemu-system-aarch64'); code = Path(qemu).resolve().parents[1] / 'share/qemu/edk2-aarch64-code.fd'
work = Path(tempfile.mkdtemp(prefix='q27-', dir='/tmp')); v = work / 'v.fd'; v.open('wb').truncate(code.stat().st_size); sock = work / 'q'
command = [qemu, '-M', 'virt,virtualization=off,secure=off,gic-version=3', '-accel', 'tcg', '-cpu', a.cpu, '-m', str(a.mem), '-smp', str(a.smp),
  '-drive', f'if=pflash,format=raw,readonly=on,file={code}', '-drive', f'if=pflash,format=raw,file={v}',
  '-drive', f'if=none,id=esp,format=raw,readonly=on,file=fat:{esp}', '-device', 'virtio-blk-pci,drive=esp', '-device', 'ramfb', '-device', 'qemu-xhci',
  '-nic', 'none', '-display', 'none', '-no-reboot', '-serial', f'file:{out / "serial.log"}', '-qmp', f'unix:{sock},server=on,wait=off',
  '-fw_cfg', 'name=opt/org.unixnu/ramfb-size,string=1600x1200', *a.extra]
if a.root:
    nbd = subprocess.Popen([sys.executable, '-I', str(W / 'nbd27.py'), str(work / 'n'), *([os.environ['DISK']] if os.environ.get('DISK') else [])], stdout=open(out / 'nbd.log', 'w'), stderr=subprocess.STDOUT)
    while not (work / 'n').exists(): assert nbd.poll() is None, 'nbd27.py failed'; time.sleep(.05)
    command += ['-blockdev', json.dumps({'driver': 'nbd', 'node-name': 'lu', 'server': {'type': 'unix', 'path': str(work / 'n')}}),
                '-device', 'ufs,id=ufs0,serial=T970', '-device', 'ufs-lu,drive=lu,bus=ufs0,lun=0', '-gdb', f'unix:{work / "g"},server=on,wait=off']
UFS, SMMU = 0x11d84000, 0xf5000000
def firmware():
    """Leave the controller and the SMMU registers as the tablet's firmware does. The debugger connection stops the machine meanwhile."""
    c = socket.socket(socket.AF_UNIX); c.settimeout(10); c.connect(str(work / 'g')); buf = b''
    def cmd(x):
        nonlocal buf
        c.sendall(b'$' + x.encode() + b'#%02x' % (sum(x.encode()) & 255))
        while True:
            m = re.search(rb'\$([^#]*)#..', buf)
            if m: buf = buf[m.end():]; c.sendall(b'+'); return m.group(1).decode()
            buf += c.recv(4096)
    cmd('?'); assert cmd('Qqemu.PhyMemMode:1') == 'OK'
    rd = lambda at: struct.unpack('<I', bytes.fromhex(cmd(f'm{at:x},4')))[0]
    def wr(at, v): assert cmd(f'M{at:x},4:{struct.pack("<I", v).hex()}') == 'OK', hex(at)
    ecam = next(0x4010000000 + (n << 15) for n in range(32) if rd(0x4010000000 + (n << 15)) == 0x00131b36)
    wr(ecam + 0x10, UFS); wr(ecam + 4, 6); lines = [f'bar {rd(ecam + 0x10):#x}']
    wr(UFS + 0x34, 1); lines.append(f'hce {rd(UFS + 0x34):#x} hcs {rd(UFS + 0x30):#x}')
    wr(UFS + 0x90, 0x16); lines.append(f'link: hcs {rd(UFS + 0x30):#x} is {rd(UFS + 0x20):#x}'); wr(UFS + 0x20, 0xffffffff)
    for off, v in ((0, 0x002f0406), (0x20, 0x40000008), (0x24, 0x20000008), (0x28, 0x1555), (0x48, 0), (0x800, 0x800000e0), (0x804, 0x800004e0), (0xc00, 0), (0xc04, 1),
                   (0x1000, 0x10000), (0x1004, 0x10000), (0x1800, 1), (0x1804, 1), (0x8000, 0), (0x9000, 0), (0x8058, 0), (0x9058, 0)): wr(SMMU + off, v)
    for i in range(2, 8): wr(SMMU + 0x800 + 4 * i, 0)
    print('firmware state:', '; '.join(lines), flush=True); cmd('D'); c.close()
def qmp(name, **k):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(10); s.connect(str(sock)); f = s.makefile('rwb', buffering=0); f.readline()
        for r in ({'execute': 'qmp_capabilities'}, {'execute': name, 'arguments': k}):
            f.write((json.dumps(r) + '\n').encode())
            while True:
                x = json.loads(f.readline())
                if 'return' in x or 'error' in x: break
        return x
def png(ppm, to):
    d = ppm.read_bytes(); h = d.split(b'\n', 3); w, y = map(int, h[1].split()); px = h[3]
    c = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    to.write_bytes(b'\x89PNG\r\n\x1a\n' + c(b'IHDR', struct.pack('>IIBBBBB', w, y, 8, 2, 0, 0, 0)) + c(b'IDAT', zlib.compress(b''.join(b'\0' + px[i * w * 3:(i + 1) * w * 3] for i in range(y)), 6)) + c(b'IEND', b''))
import re
PANIC = []
sys.argv = ['sym.py', str(a.kernel)]
spec = importlib.util.spec_from_file_location('sym', W / 'sym.py'); sym = importlib.util.module_from_spec(spec); spec.loader.exec_module(sym)
spin = [v for v, n in sym.S if n == '_panic_spin_forever']; byname = {n: v for v, n in sym.S}
def hmp(line): return qmp('human-monitor-command', **{'command-line': line}).get('return', '')
def quads(at, n): return [int(x, 16) for x in re.findall(r'0x([0-9a-f]{16})', hmp(f'x /{n}gx {at:#x}'))]
def cstr(at, n=400):
    b = bytes(int(x, 16) for x in re.findall(r'0x([0-9a-f]{2})\b', hmp(f'x /{n}bx {at:#x}'))).split(b'\0')[0]
    return b.decode(errors='replace') if len(b) > 3 and all(31 < c < 127 or c in (9, 10) for c in b) else None
def report(r):
    """The panic text, its arguments and the call chain, read from the guest's memory."""
    lines = ['== PANIC']; at = byname.get('_percpu_slot_debugger_state')
    x20 = int(re.search(r'X20=([0-9a-f]+)', r).group(1), 16)
    for base in {x20, at}:
        for i, v in enumerate(quads(base, 24) if base else []):
            t = cstr(v) if v >> 40 == 0xffffff else None
            if t: lines.append(f'  debugger_state[{i}] {v:#x} "{t}"')
    fp = int(re.search(r'X29=([0-9a-f]+)', r).group(1), 16); seen = 0
    while fp >> 40 == 0xffffff and seen < 40:
        q2 = quads(fp, 2)
        if len(q2) < 2: break
        lines.append(f'  {q2[1]:#x} {sym.name(q2[1])}'); fp, seen = q2[0], seen + 1
        for v in (quads(fp - 0x80, 16) if seen < 9 and fp >> 40 == 0xffffff else []):
            t = cstr(v, 160) if v >> 40 == 0xffffff else None
            if t: lines.append(f'      "{t}"')
    d = byname.get('_debug_buf_base'); p0 = quads(d, 1) if d else []
    if p0 and p0[0] >> 40 == 0xffffff:
        t = cstr(p0[0], 1800); lines.append('debug_buf: ' + str(t))
    print('\n'.join(lines), flush=True); PANIC.append(1); (out / 'panic.txt').write_text('\n'.join(lines))
def watch(names):
    """BREAK="_symbol ...": stop at the first hit of each, print the arguments (as text where they are text) and the call chain, then go on."""
    c = socket.socket(socket.AF_UNIX); c.connect(str(work / 'g')); buf = b''
    def cmd(x, wait=True):
        nonlocal buf
        c.sendall(b'$' + x.encode() + b'#%02x' % (sum(x.encode()) & 255))
        while wait:
            m = re.search(rb'\$([^#]*)#..', buf)
            if m: buf = buf[m.end():]; c.sendall(b'+'); return m.group(1).decode()
            buf += c.recv(65536)
    def mem(at, n):
        r = cmd(f'm{at:x},{n:x}'); return b'' if r.startswith('E') else bytes.fromhex(r)
    def txt(at):
        if at >> 40 != 0xffffff: return None
        b = (mem(at, 300) or mem(at, 40)).split(b'\0')[0]; return b.decode(errors='replace') if len(b) > 3 and all(31 < x < 127 or x in (9, 10) for x in b) else None
    cmd('?'); cmd('Qqemu.PhyMemMode:0'); at = {byname[n]: n for n in names}
    for v in at: assert cmd(f'Z1,{v:x},4') == 'OK', at[v]
    while at:
        stop = cmd('c'); th = re.search(r'thread:([^;]+)', stop); th and cmd('Hg' + th.group(1))
        g = bytes.fromhex(cmd('g')); x = struct.unpack('<33Q', g[:264]); L = [f'== HIT {time.time() - t0:.0f} s {at.get(x[32], hex(x[32]))} {stop}']
        for i in range(8): L.append(f'  x{i} {x[i]:#x} {txt(x[i]) or ""!r}')
        va = mem(x[1], 80) if '%' in (txt(x[0]) or '') else b''   # panic_trap_to_debugger(format, va_list *): the arguments
        ap = struct.unpack('<Q', va[:8])[0] if va else 0
        for i, v in enumerate(struct.unpack('<12Q', mem(ap, 96)) if ap >> 40 == 0xffffff else []):
            L.append(f'  arg{i} {v:#x} {txt(v) or ""!r} -> ' + (' '.join(f'{y:x}' for y in struct.unpack('<4Q', mem(v & ~7, 32) or bytes(32))) if v >> 40 == 0xffffff else ''))
        for n in ('_kernel_pmap', '_kernel_pmap_store'):
            if n in byname: L.append(f'  {n} {byname[n]:#x} ' + ' '.join(f'{y:x}' for y in struct.unpack('<2Q', mem(byname[n], 16))))
        L.append(f'  lr {x[30]:#x} {sym.name(x[30])}'); fp = x[29]
        for _ in range(40):
            p = mem(fp, 16) if fp >> 40 == 0xffffff else b''
            if len(p) < 16: break
            fp, lr = struct.unpack('<2Q', p); L.append(f'  {lr:#x} {sym.name(lr)}')
        print('\n'.join(L), flush=True); open(out / 'hits.txt', 'a').write('\n'.join(L) + '\n'); cmd(f'z1,{x[32]:x},4'); at.pop(x[32], None)
    cmd('D'); c.close()
q = subprocess.Popen([str(c) for c in command], stdout=open(out / 'qemu.log', 'w'), stderr=subprocess.STDOUT); t0 = time.time(); n = 0
try:
    while a.root and q.poll() is None and b'hand-off to the kernel' not in ((out / 'serial.log').read_bytes() if (out / 'serial.log').exists() else b''): time.sleep(.004)
    if a.root and q.poll() is None: firmware()
    if os.environ.get('BREAK') and q.poll() is None: __import__('threading').Thread(target=watch, args=(os.environ['BREAK'].split(),), daemon=True).start()
    while q.poll() is None and time.time() - t0 < a.seconds:
        time.sleep(a.every)
        if q.poll() is not None: break
        t = int(time.time() - t0)
        if 'return' in qmp('screendump', filename=str(work / 's')): png(work / 's', out / f'screen-{t:03d}.png')
        r = qmp('human-monitor-command', **{'command-line': 'info registers'}).get('return', '')
        (out / f'regs-{t:03d}.txt').write_text(r); print(t, r.split('\n')[0][:60], flush=True)
        show = {n: quads(v, k) for n, k in ((x.split(':')[0], int((x + ':1').split(':')[1])) for x in os.environ.get('SHOW', '').split()) if (v := next((byname[m] for m in byname if m == n or (n[0] == '*' and n[1:] in m)), None))}
        if show: print('  ', ' '.join(f'{n}=' + ','.join(f'{x:x}' for x in v) for n, v in show.items()), flush=True)
        d = byname.get('_debug_buf_base'); p0 = quads(d, 1) if d else []   # any core: the panic text is not empty
        text = cstr(p0[0], 3000) if p0 and p0[0] >> 40 == 0xffffff else None
        pc = int(re.search(r'PC=([0-9a-f]+)', r).group(1), 16)
        if not text and spin and spin[0] <= pc < spin[0] + 0x40: text = '(no text yet: the core spins in panic_spin_forever)'
        if text:
            print('== PANIC TEXT\n' + text, flush=True); every = hmp('info registers -a'); (out / 'regs-panic.txt').write_text(every)
            cores = [x for x in every.split('CPU#') if 'PC=' in x and spin and spin[0] <= int(re.search(r'PC=([0-9a-f]+)', x).group(1), 16) < spin[0] + 0x40]
            report(cores[0] if cores else r); break
    if q.poll() is None and '_msgbufp' in byname:
        # struct msgbuf: magic, size, write index, read index, text pointer. The memory is saved raw, so nothing is lost in hex printing.
        p0 = quads(byname['_msgbufp'], 1)
        if p0 and p0[0]:
            h = quads(p0[0], 4); size, wr, text = h[0] >> 32, h[1] & 0xffffffff, h[2]
            hmp(f'memsave {text:#x} {size} "{work / "log"}"')
            b = (work / 'log').read_bytes(); t = (b[wr:] + b[:wr]).replace(b'\0', b'').decode(errors='replace')
            (out / 'kernel.log').write_text(t); print('kernel log', len(t), 'bytes'); print(t[-3500:])
finally:
    print('qemu exit', q.poll()); q.terminate(); q.wait(10); a.root and (time.sleep(3), nbd.terminate(), print('nbd', (out / 'nbd.log').read_text()[-300:])); shutil.rmtree(work, ignore_errors=True)
