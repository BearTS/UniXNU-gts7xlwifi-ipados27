#!/bin/bash
# Step 5: pack boot menu, firmware and kernel into one recovery image. usage: 5-recovery.sh OUT.img
set -euo pipefail; . "$(dirname "$0")/env.sh"; mkdir -p $W/logs $W/pack
IMG=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); [ ! -e "$IMG" ] || { echo "$IMG exists"; exit 1; }; cd $U
UNIXNU_UNIQUE_CHIP_ID="$(tr -d '\n' < $W/private/chip-id)" python3.14 ./unixnu build payload -D $D --out $T970_OUT --ipsw $IPSW --owner-trust-cache $W/seed/trust17.bundle \
  --data-ramdisk $W/seed/data17-54g.dbr > $W/logs/payload.log 2>&1 || { tail -20 $W/logs/payload.log; exit 1; }
python3 $D/tools/ipados17/pack-recovery.py --unixnu $BOOT --uefi $UNIXNU_UEFI --stock $W/backup/recovery.img --menu $D/docs/menu/unixnu-ipados17.toml \
  --work $W/pack --payload $OUT/payload/payload.img --out "$IMG"
shasum -a 256 "$IMG"
