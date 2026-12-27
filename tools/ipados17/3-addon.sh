#!/bin/bash
# Step 3: the add-on (both graphics drivers, Wi-Fi, Bluetooth, sound, wallpaper, sensor hub files) and the trust bundle that lets them run.
set -euo pipefail; . "$(dirname "$0")/env.sh"; cd $U
G=$D/.cache/firmware/gpu; T=$W/addon; rm -rf $T; mkdir -p $T/{fw/qca6390,fw/adsp,bt,slpi,b}; HERE=$D/tools/ipados17
python3.14 scripts/build-adreno-metal-plugin.py --target ios --no-replay
ADRENO_PLUGIN_DIR=$U/build/adreno-metal-plugin python3.14 scripts/make-gpu-addon.py --publish $T/1.addon
python3.14 $D/scripts/build-t970-audio-hal.py; python3.14 $D/scripts/build-t970-wifi-service.py --os-root $W/mnt/os
S=$D/build/t970-wifi-service
for n in amss20.bin m3.bin bdwlan.elf bdwlan.e05 regdb.bin; do
  check $FW/qca6390/$n $(grep "wifi/qca6390/$n |" $D/proprietary-files.txt | cut -d'|' -f3 | tr -d ' '); cp $FW/qca6390/$n $T/fw/qca6390/; done
check $D/.cache/firmware/adsp/adsp.mbn 7c613e3fa196ef87c9389f61578dbb6e2c110ff69057adf8733109b5682c1f6f; cp $D/.cache/firmware/adsp/adsp.mbn $T/fw/adsp/
python3.14 scripts/addon-add-dir.py $T/1.addon $T/2.addon audio $D/.cache/audio-hal/stage wifi-bin $S/wifi-bin etc/wifi $S/etc/wifi wifi-xpc $S/xpc \
  firmware/adsp $T/fw/adsp firmware/qca6390 $T/fw/qca6390
HASHES=$(python3 $HERE/cdhashes.py $U/build/adreno-metal-plugin/trust.json $D/.cache/audio-hal/trust.json $S/report.json)
python3.14 scripts/trust-append-module.py $W/seed/trust17-apple.bundle $T/2.trust $HASHES
cp $FW/htbtfw20.tlv $FW/htnv20.bin $T/bt/; cp $W/mnt/os/usr/sbin/bluetoothd $T/bluetoothd; chmod -R u+w $T
python3.14 $D/scripts/build-t970-bluetool.py --cache-in $S/xpc/launchd.plist --out $D/.cache/bluetool --firmware $T/bt --bluetoothd $T/bluetoothd \
  --addon $T/2.addon --addon-out $T/3.addon --trust $T/2.trust --trust-out $T/3.trust
# iPadOS 17 cannot decode its HEIC wallpaper here, so give it a PNG made from the same system image.
[ -d $W/wallpaper ] || python3 scripts/make-wallpaper-overlay.py $W/mnt/os $W/wallpaper
python3 $D/scripts/squash-mdt.py $W/tablet/vendor/firmware_mnt/image/slpi.mdt $T/slpi/slpi.mbn
python3 $D/scripts/make-sensor-pack.py $W/tablet $T/slpi/sensors.pack
cp -R $W/metal/out/NativeMetalDirect.bundle $T/b/; codesign --verify --strict $T/b/NativeMetalDirect.bundle
H=$(codesign -dvvv $T/b/NativeMetalDirect.bundle 2>&1 | sed -n 's/^CDHash=//p'); [ ${#H} = 40 ]
python3.14 scripts/addon-add-dir.py $T/3.addon $T/gpu.addon addons $T/b wallpaper $W/wallpaper firmware/slpi $T/slpi
python3.14 scripts/trust-append-module.py $T/3.trust $T/trust17.bundle $H
python3 $HERE/addon-ls.py $T/gpu.addon | awk '{print $3}' | sort | uniq -d | grep . && { echo "duplicate names"; exit 1; }
cp $T/gpu.addon $G/gpu.addon; cp $T/trust17.bundle $W/seed/trust17.bundle; echo ADDON_OK
