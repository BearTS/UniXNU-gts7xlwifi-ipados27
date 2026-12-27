#!/bin/bash
# Step 1: system images, signed root policies, the empty Data store and Apple's trust caches, all from your own IPSW.
set -euo pipefail; . "$(dirname "$0")/env.sh"
mkdir -p $W/{images,mnt/os,mnt/sos,seed,signing/build,ipsw/tc,private}; cd $W/images
for n in 044-76040-038.dmg 044-76034-038.dmg; do [ -e $n ] || unzip -q $IPSW $n; done
check 044-76040-038.dmg 3f99b859c9728379110b66657c7b15285bcb1925ad8b5726542e2cdcf8b1028d
check 044-76034-038.dmg b4908cde41d23e6bc05e6af51a2c9eeb00cf0f863a6a18b1600c96a3fd70414f
[ -e OS.raw ] || { hdiutil convert 044-76040-038.dmg -format UDTO -o OS.tmp; mv OS.tmp.cdr OS.raw; }
mount | grep -q " $W/mnt/os " || hdiutil attach -readonly -nobrowse -owners off -noverify -mountpoint $W/mnt/os -imagekey diskimage-class=CRawDiskImage OS.raw
mount | grep -q " $W/mnt/sos " || hdiutil attach -readonly -nobrowse -owners off -noverify -mountpoint $W/mnt/sos 044-76034-038.dmg
cd $U
python3.14 scripts/make-root-policies.py --tree $W/signing --output $POLICIES --window OS=$W/images/OS.raw:04769D26-2CA0-4825-B443-E2E5F88300F2 \
  --window SystemOS=$W/images/044-76034-038.dmg:8846FE78-2910-4297-AF97-D59BB6F8FC16
# 54 GiB is the largest Data store that fits; tools/ipados17/root17.py checks it.
python3.14 scripts/make-data-seed.py $W/mnt/os $W/seed/data17-54g.dbr --gib 54 --build 21H461 --skip-setup
ID=$(python3 $D/tools/ipados17/seed-uuid.py $W/seed/data17-54g.dbr | grep -oE '[0-9A-F-]{36}'); [ ${#ID} = 36 ]
sed -i '' "s/^CONFIG_XNU_OWNER_DATA_VOLUME_UUID=.*/CONFIG_XNU_OWNER_DATA_VOLUME_UUID=\"$ID\"/" $D/configs/gts7xlwifi_defconfig
unzip -o -q -j $IPSW Firmware/044-76040-038.dmg.trustcache Firmware/044-76034-038.dmg.trustcache -d $W/ipsw/tc
python3.14 scripts/bundle-ipsw-trust.py $W/seed/trust17-apple.bundle $W/ipsw/tc/044-76040-038.dmg.trustcache $W/ipsw/tc/044-76034-038.dmg.trustcache
python3 $D/tools/ipados17/root17.py build; python3 $D/tools/ipados17/root17.py verify; echo SYSTEM_OK
