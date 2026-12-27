#!/bin/bash
# Step 4: the kernel. The first run builds it twice (see first-pass.py); later runs take about a minute. Log: WORK/logs/kernel.log
set -euo pipefail; . "$(dirname "$0")/env.sh"; HERE=$D/tools/ipados17; mkdir -p $W/logs; cd $U
build() { # LOG DEVICE CONFIG
  local log=$1 dev=$2 config=$3; shift 3
  { python3.14 ./unixnu defconfig $config -D $dev --out $T970_OUT && nice caffeinate -i python3.14 ./unixnu build kernel -D $dev --out $T970_OUT --ipsw $IPSW -j ${JOBS:-8} "$@"; } > $log 2>&1
}
if [ ! -e $OUT/kernel/kernel.macho ]; then
  F=$W/device-first; rm -rf $F; python3 $HERE/first-pass.py $D $F; LOG=$(dirname $OUT)/gts7xlwifi_first/logs/kernel.log
  echo "first pass"; build $W/logs/kernel-first.log $F gts7xlwifi_first_defconfig || { python3 $HERE/first-pass.py $D $F $LOG; build $W/logs/kernel-first.log $F gts7xlwifi_first_defconfig; }
  mkdir -p $OUT/kernel; cp $(dirname $OUT)/gts7xlwifi_first/kernel/kernel.{macho,json} $OUT/kernel/
fi
build $W/logs/kernel.log $D gts7xlwifi_defconfig "$@" || { tail -20 $W/logs/kernel.log; exit 1; }
tail -1 $W/logs/kernel.log; echo KERNEL_OK
