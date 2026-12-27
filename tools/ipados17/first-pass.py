"""Prepare the first-pass board: the display build reads a finished kernel, so the very first one is built without display, GPU and Wi-Fi.
usage: first-pass.py DEVICE FIRST_DEVICE [KERNEL_LOG]   (with the log of a failed link, adds stand-ins for the missing symbols)"""
import re, subprocess, sys
from pathlib import Path

device, first = Path(sys.argv[1]), Path(sys.argv[2])
if len(sys.argv) == 3:
    subprocess.run(['cp', '-cR', device, first], check=True)
    subprocess.run(['rm', '-rf', first / '.git'], check=True)
    board = (first / 'board.toml').read_text()
    for step in ('build-gop-legacy-display.py', 'build-adreno650.py', 'build-qcom-usb-debug.py', 'build-qcom-dwc3.py', 'build-t970-wifi.py', 'component:ShengHidInput'):
        line = f'  "{step}",\n'
        assert board.count(line) == 1, step
        board = board.replace(line, '')
    for old, new in (('"GopFramebuffer", ', ''), ('"ShengHidInput", ', ''), ('defconfig = "gts7xlwifi_defconfig"', 'defconfig = "gts7xlwifi_first_defconfig"')):
        assert old in board, old
        board = board.replace(old, new)
    (first / 'board.toml').write_text(board)
    config = (device / 'configs/gts7xlwifi_defconfig').read_text()
    for key in ('NATIVE_LEGACY_DISPLAY', 'NATIVE_ADRENO', 'QCOM_USB_DEBUG'):
        config, count = re.subn(f'CONFIG_XNU_{key}=y', f'# CONFIG_XNU_{key} is not set', config)
        assert count == 1, key
    config = re.sub(r'CONFIG_XNU_NATIVE_ADRENO_ARCHIVE=.*\n', '', config)
    config = re.sub(r'CONFIG_XNU_EXTRA_LD_ARCHIVES=.*', 'CONFIG_XNU_EXTRA_LD_ARCHIVES="{tree}/build/link-stubs/libLinkStubs.a"', config)
    (first / 'configs/gts7xlwifi_first_defconfig').write_text(config)
else:
    names = sorted(set(re.findall(r'^  "_(\w+)", referenced from:', Path(sys.argv[3]).read_text(errors='replace'), re.M)))
    assert names, 'the log names no missing symbols; the first pass failed for another reason'
    stubs = (device / 'package/LinkStubs.c').read_text() + '\n// First pass only: this kernel is read by the display build and never runs.\n'
    (first / 'package/LinkStubs.c').write_text(stubs + ''.join(f'__attribute__((weak)) char {name}[4096];\n' for name in names))
    print(len(names), 'stand-ins')
