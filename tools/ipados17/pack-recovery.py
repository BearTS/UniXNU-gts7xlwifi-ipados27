"""Pack the iPadOS recovery image: your tablet's own recovery header, DTBO and DTB around our firmware, with the boot files in the ramdisk."""
import argparse, hashlib, os, shutil, struct, subprocess, sys
from pathlib import Path
ap = argparse.ArgumentParser(description=__doc__)
for n in ('unixnu', 'uefi', 'stock', 'menu', 'work', 'payload', 'out'): ap.add_argument('--' + n, type=Path, required=True)
a = ap.parse_args(); S = a.work; P = 4096
al = lambda n: (n + P - 1) // P * P
pad = lambda b: b.ljust(al(len(b)), b'\0')
base = a.stock.read_bytes()
fd = (a.uefi / 'Build/gts7xlwifiPkg/DEBUG_CLANGPDB/FV/SILICIUM_UEFI.fd').read_bytes()
FD, L = 0x9FC00000, '/opt/homebrew/opt/llvm/bin/'
o = S / 'shim.o'
subprocess.run([L + 'clang', '--target=aarch64-none-elf', '-c', f'-DFD_BASE={FD}', f'-DFD_SIZE={len(fd)}', '-DREQUIRES_KERNEL_HEADER=1', a.uefi / 'BootShim/BootShim.S', '-o', o], check=True)
subprocess.run([L + 'llvm-objcopy', '-O', 'binary', o, S / 'shim.bin'], check=True)
shim = bytearray((S / 'shim.bin').read_bytes())
assert len(shim) == 112 and shim[56:60] == b'ARM\x64' and struct.unpack_from('<QQ', shim, 8) == (FD, len(fd))
struct.pack_into('<Q', shim, 16, len(shim) + len(fd))   # let the bootloader load the shim and all of the firmware
kernel = bytes(shim) + fd
# The iPadOS boot files, compressed in 1 MiB chunks so that they fit; UniXNURamDiskDxe unpacks them.
sys.path.insert(0, str(a.unixnu / 'scripts'))
from unixnu import ramdisk
payload, out = a.payload, a.out; assert not out.exists(), f'{out} exists'
files = S / 'ios-files'; shutil.rmtree(files, ignore_errors=True); files.mkdir()
subprocess.run(['mcopy', '-s', '-i', payload, '::/EFI/UniXNU/Payloads', files], check=True)
fat = S / 'ios.img'; fat.write_bytes(b''); os.truncate(fat, 112 << 20)
subprocess.run(['mformat', '-i', fat, '-F', '-v', 'UNIXNU', '::'], check=True)
subprocess.run(['mmd', '-i', fat, '::/EFI', '::/EFI/UniXNU'], check=True)
subprocess.run(['mcopy', '-s', '-i', fat, files / 'Payloads', '::/EFI/UniXNU/'], check=True)
subprocess.run(['mcopy', '-i', fat, a.menu, '::/EFI/UniXNU/unixnu.toml'], check=True)
packed, back = S / 'ios.unxn', S / 'ios.back'; core = a.uefi / 'Mu_Basecore'
ramdisk.encode(fat, packed, core); ramdisk.decode(packed, back, core)
assert back.read_bytes() == fat.read_bytes(), 'compressed files do not read back'
back.unlink(); ram = packed.read_bytes(); print('boot files', fat.stat().st_size, 'compressed', len(ram))
k, _, r = struct.unpack_from('<III', base, 8)
ds, do, _, ts = struct.unpack_from('<IQII', base, 1632)
assert do == P + al(k) + al(r)
dtbo, dtb = base[do:do + ds], base[do + al(ds):do + al(ds) + ts]
assert dtb[:4] == b'\xd0\x0d\xfe\xed' and dtbo[:4] == b'\xd7\xb7\xab\x1e'
h = bytearray(base[:P])
struct.pack_into('<I', h, 8, len(kernel)); struct.pack_into('<I', h, 16, len(ram))
struct.pack_into('<Q', h, 1636, P + al(len(kernel)) + al(len(ram)))
sha = hashlib.sha1()
for part in (kernel, ram, b'', dtbo, dtb): sha.update(part + struct.pack('<I', len(part)))
h[576:608] = sha.digest().ljust(32, b'\0')
img = bytes(h) + pad(kernel) + pad(ram) + pad(dtbo) + pad(dtb) + b'SEANDROIDENFORCE'
assert len(img) <= len(base), f'{len(img)} bytes do not fit in {len(base)}'
print('used', len(img), 'of', len(base))
img = img.ljust(len(base), b'\0')
# Read it back the way a bootloader does.
k, _, r = struct.unpack_from('<III', img, 8); do, = struct.unpack_from('<Q', img, 1636)
assert img[P:P + k] == kernel and img[P + al(k):P + al(k) + r] == ram and img[do:do + ds] == dtbo and img[do + al(ds):do + al(ds) + ts] == dtb
out.write_bytes(img)
print(len(img), hashlib.sha256(img).hexdigest(), 'fd', hashlib.sha256(fd).hexdigest()[:16], 'compat', fd[:4].hex())
