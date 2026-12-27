#!/bin/bash
# Write a recovery image from rooted Android and read it back. Only the recovery partition is written. usage: flash-recovery.sh IMAGE [ADB_SERIAL]
set -euo pipefail
IMG=$1; A=(adb); [ -z "${2:-}" ] || A+=(-s "$2"); NEW=$(shasum -a 256 "$IMG" | cut -d' ' -f1); T=$(mktemp)
[ "$(stat -f %z "$IMG")" = 86888448 ] || { echo "the image is not the size of the recovery partition"; exit 1; }
cat > $T <<TABLET
R=\$(readlink -f /dev/block/by-name/recovery); B=/dev/block/by-name/boot; I=/data/local/tmp/rec-new.img
h() { sha256sum "\$1" | cut -d' ' -f1; }
stop() { rm -f \$I; echo "STOPPED: \$1"; exit 1; }
[ "\$(id -u)" = 0 ] || stop "no root"
[ "\$(getprop ro.boot.em.model)" = SM-T970 ] || stop "not an SM-T970"
[ "\$R" = /dev/block/sda23 ] || stop "recovery is not where it should be"
[ "\$(blockdev --getsize64 \$R)" = 86888448 ] || stop "wrong partition size"
[ "\$(h \$I)" = $NEW ] || stop "bad upload"
BOOT=\$(h \$B); echo "recovery before \$(h \$R)"
dd if=\$I of=\$R bs=1048576 conv=fsync 2>/dev/null; sync; blockdev --flushbufs \$R; echo 3 > /proc/sys/vm/drop_caches
[ "\$(h \$R)" = $NEW ] || stop "RECOVERY DOES NOT READ BACK, flash again before restarting"
[ "\$(h \$B)" = \$BOOT ] || stop "boot changed"
rm -f \$I; echo RECOVERY_VERIFIED
TABLET
"${A[@]}" push "$IMG" /data/local/tmp/rec-new.img >/dev/null; "${A[@]}" push $T /data/local/tmp/rec-flash.sh >/dev/null; rm $T
"${A[@]}" shell 'su -c "sh /data/local/tmp/rec-flash.sh"; rm /data/local/tmp/rec-flash.sh' | tee /dev/stderr | grep -q RECOVERY_VERIFIED
