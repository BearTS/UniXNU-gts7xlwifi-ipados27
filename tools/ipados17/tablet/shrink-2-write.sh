# Runs in TWRP, before unlocking: shrink userdata to 40 GiB, check it, then write the new partition table. Stops at the first surprise.
cd /tmp; U=/dev/block/sda36; D=/dev/block/sda
f2() { n=$1; shift; LD_LIBRARY_PATH=/tmp/t /tmp/t/linker64 /tmp/t/$n "$@"; }
stop() { echo "STOP: $1"; exit 1; }
h() { sha256sum | cut -d' ' -f1; }
pri() { dd if=$D bs=4096 count=6 2>/dev/null; }; bak() { dd if=$D bs=4096 skip=31218683 count=5 2>/dev/null; }
size() { dd if=$U bs=1 skip=$1 count=8 2>/dev/null | od -An -tu8 | tr -d ' '; }
# Hashes for your own tablet, from plan-gpt.py and shrink-1-check.sh: tables before (PB BB) and after (PA BA), userdata index (META), size in blocks (OLD).
. ./shrink.env
for v in "$PB" "$BB" "$PA" "$BA" "$META" "$OLD"; do [ -n "$v" ] || stop "shrink.env is incomplete"; done
[ "$(getprop twrp.all.users.decrypted)" != true ] || stop unlocked
grep -q "^$U " /proc/mounts && stop mounted
[ "$(h < gpt-primary.after)" = $PA ] && [ "$(h < gpt-backup.after)" = $BA ] || stop "bad table upload"
[ "$(pri | h)" = $PB ] && [ "$(bak | h)" = $BB ] || stop "partition table is not the expected one"
[ "$(size 1060)" = "$OLD" ] || stop "unexpected size"
[ "$(dd if=$U bs=1048576 count=460 2>/dev/null | h)" = "$META" ] || stop "index changed since the undo copy"
f2 resize.f2fs -s -t 10485760 $U > resize.log 2>&1; R=$?; sync; tail -4 resize.log; [ $R = 0 ] || stop "resize exit $R"
[ "$(size 1060)" = 10485760 ] && [ "$(size 5156)" = 10485760 ] || stop "size after resize $(size 1060) $(size 5156)"
grep -q "^$U " /proc/mounts && stop "mounted during resize"
f2 fsck.f2fs --dry-run $U > fsck2.log 2>&1; F=$(grep -c '\[Fail\]' fsck2.log); K=$(grep -c 'Ok\.\.' fsck2.log); echo "fsck ok $K fail $F"; grep 'blocks,' fsck2.log; grep -E 'ASSERT|FIX' fsck2.log | head -5
[ $F = 0 ] && [ $K = 10 ] && ! grep -qE 'ASSERT|FIX' fsck2.log || stop "file system check"
echo SHRINK_OK
dd if=gpt-backup.after of=$D bs=4096 seek=31218683 conv=notrunc,fsync 2>/dev/null; sync; blockdev --flushbufs $D
[ "$(bak | h)" = $BA ] || stop "backup table readback, do not reboot"
dd if=gpt-primary.after of=$D bs=4096 conv=notrunc,fsync 2>/dev/null; sync; blockdev --flushbufs $D
[ "$(pri | h)" = $PA ] && [ "$(bak | h)" = $BA ] || stop "primary table readback, do not reboot"
echo TABLE_OK
