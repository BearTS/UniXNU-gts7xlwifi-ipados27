"""Build the boot firmware (Mu-Silicium for the SM-T970). usage: build-firmware.py   (run scripts/prepare-uefi.py first)"""
import os, sys, types
from pathlib import Path

root = Path(__file__).resolve().parents[2]
work = Path(os.environ.get('T970_WORK') or root.parent)
uefi = Path(os.environ.get('UNIXNU_UEFI') or work / 'mu-silicium')
boot = work / 'UniXNU-boot'
sys.path.insert(0, str(boot / 'scripts'))
from unixnu import firmware

# CakeAL/UniXNU-sm-t970's firmware settings; board.toml's [firmware] describes upstream's own tree.
board = {'firmware': {
    'config': 'gts7xlwifi', 'dsc': 'gts7xlwifiPkg/gts7xlwifi.dsc', 'fd': 'Build/gts7xlwifiPkg/{target}_CLANGPDB/FV/SILICIUM_UEFI.fd',
    'packages': ['{uefi}', '{uefi}/Platforms/Samsung', '{uefi}/Common/Mu', '{uefi}/Common/Mu_OEM_Sample', '{uefi}/Silicon/Qualcomm',
                 '{uefi}/Silicon/Silicium', '{tree}/package', '{tree}/drivers/DarwinBoot', '{edk2}'],
    'defines': {'DEVICE_MODEL': 'sm-t970'}}}
out = work / 'firmware'
(out / 'logs').mkdir(parents=True, exist_ok=True)
context = types.SimpleNamespace(board=board, device=root, tree=boot, work=out, logs=out / 'logs', jobs=os.cpu_count(),
                                args=types.SimpleNamespace(skip_preflight=True), option=lambda *a, **k: None)
print(firmware.build(context, [], uefi, uefi / 'Mu_Basecore'))
