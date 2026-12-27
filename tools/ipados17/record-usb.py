"""Record the USB log of every iPadOS start in its own folder. usage: record-usb.py OUT_DIR   (needs pyserial)"""
import subprocess, sys, time
from pathlib import Path

out = Path(sys.argv[1]).resolve()
collect = Path(__file__).resolve().parents[2] / 'drivers/QcomXnuUsbDebug/scripts/collect-xnu-usb.py'
while True:
    run = out / time.strftime('run-%Y%m%d-%H%M%S')
    (out / 'current').write_text(f'{run}\n')
    subprocess.run([sys.executable, '-B', collect, '--serial', 'QcomXnuUsbDebug', '--output', run, '--wait', '7200', '--seconds', '0', '--no-marker', '--control-socket'],
                   stdin=subprocess.DEVNULL)
    time.sleep(1)
