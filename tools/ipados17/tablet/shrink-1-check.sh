# Runs in TWRP, before unlocking: unmount and check userdata, and save its index as an undo copy. Changes nothing.
cd /tmp; U=/dev/block/sda36; mkdir -p t; tar xf t.tar -C t; ln -sf fsck.f2fs t/resize.f2fs
f2() { n=$1; shift; LD_LIBRARY_PATH=/tmp/t /tmp/t/linker64 /tmp/t/$n "$@"; }
[ "$(getprop twrp.all.users.decrypted)" != true ] || { echo "UNLOCKED, stopping"; exit 1; }
sync; for m in $(awk -v u=$U '$1==u{print $2}' /proc/mounts | sort -r); do umount $m; done
grep "^$U " /proc/mounts && { echo STILL_MOUNTED; exit 1; }
sync; blockdev --flushbufs $U
f2 fsck.f2fs --dry-run $U > fsck1.log 2>&1; echo "fsck ok $(grep -c 'Ok\.\.' fsck1.log) fail $(grep -c '\[Fail\]' fsck1.log)"; grep -E 'ASSERT|FIX|\[Fail\]|checkpoint state|blocks,' fsck1.log | head
dd if=$U bs=1048576 count=460 2>/dev/null > meta.raw; sha256sum meta.raw; gzip -1 < meta.raw > meta.gz; rm meta.raw; uptime; echo LOCK1_DONE
