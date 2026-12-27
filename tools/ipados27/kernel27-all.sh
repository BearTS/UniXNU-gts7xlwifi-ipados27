#!/bin/bash
# Build, join and convert the kernel. usage: kernel27-all.sh NAME (NAME.log and NAME-nopac.log; the end line is ALL_EXIT)
W=/path/to/ipados-tab/w27; K=$W/out/gts7xlwifi/ipados-27.0.1-24A446/gts7xlwifi_ipados27/kernel
rm -f $W/$1-nopac.log
bash $W/prelink27.sh $1.log
if grep -q '^PRELINK_EXIT=0' $W/$1.log; then
  PYTHONDONTWRITEBYTECODE=1 python3 $W/dev27/scripts/nopac-kernel.py --kernel $K/kernel.macho > $W/$1-nopac.log 2>&1 && {
    U=$(sed -n 's/^CONFIG_XNU_OWNER_DATA_VOLUME_UUID="\(.*\)"/\1/p' $W/dev27/configs/gts7xlwifi_ipados27_defconfig)
    grep -qa "$U" $K/kernel.macho && python3 -I $W/seed-uuid.py $W/seed/data27-30g.dbr | grep -q "$U" && echo "Data ID $U in kernel and seed" >> $W/$1-nopac.log; }
  echo ALL_EXIT=$? >> $W/$1-nopac.log
else echo ALL_EXIT=build-failed > $W/$1-nopac.log; fi
