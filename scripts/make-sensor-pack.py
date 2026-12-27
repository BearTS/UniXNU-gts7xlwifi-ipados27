#!/usr/bin/env python3
"""Pack the tablet's own sensor files for the sensor hub (package/T970RpcFs.c).
usage: make-sensor-pack.py ANDROID_TREE OUT.pack   (ANDROID_TREE holds vendor/etc/sensors, mnt/vendor/persist/sensors, vendor/dsp/sdsp)"""
import struct
import sys
from pathlib import Path

# What Android's sysfs answers on this tablet; the hub picks its settings files with these.
SYSFS = {'/sys/devices/soc0/hw_platform': 'MTP', '/sys/devices/soc0/platform_subtype': 'strange', '/sys/devices/soc0/platform_subtype_id': '2',
         '/sys/devices/soc0/platform_version': '65536', '/sys/devices/soc0/soc_id': '356', '/sys/devices/soc0/revision': '2.1',
         '/sys/class/sensors/ssc_core/ssc_hw_rev': '6'}
# The other libraries in vendor/dsp/sdsp are for Wi-Fi location and Android's context hub.
LIBRARIES = {'sns_bring_to_ear.so'}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    root, entries = Path(sys.argv[1]), {}
    for part in ('vendor/etc/sensors', 'mnt/vendor/persist/sensors', 'vendor/dsp/sdsp'):
        for p in [root / part, *sorted((root / part).rglob('*'))]:
            if p.is_symlink() or part.endswith('sdsp') and p.is_file() and p.name not in LIBRARIES:
                continue
            entries['/' + p.relative_to(root).as_posix()] = (p.is_dir(), int(p.stat().st_mtime), b'' if p.is_dir() else p.read_bytes())
    for name, value in SYSFS.items():
        entries[name] = (False, 1640995200, (value + '\n').encode())
    for name in list(entries):
        for up in list(Path(name).parents)[:-1]:
            entries.setdefault(up.as_posix(), (True, 1640995200, b''))
    out = b'T970RFS1' + struct.pack('<II', len(entries), 0)
    for name in sorted(entries):
        is_dir, mtime, data = entries[name]
        raw = name.encode()
        assert len(raw) < 160, name
        out += struct.pack('<HHIq', len(raw), is_dir, len(data), mtime) + raw + data
        out += bytes(-len(out) % 8)
    Path(sys.argv[2]).write_bytes(out)
    print(f'{sys.argv[2]}: {len(entries)} entries, {len(out)} bytes')


main()
