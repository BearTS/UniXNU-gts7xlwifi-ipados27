#!/bin/bash
# Boot the current 27 kernel from the 27 image in QEMU, 8 cores as on the tablet, Data in the store. usage: boot-test.sh NAME SECONDS [EXTRA ARGS]
W=/path/to/ipados-tab/w27; Q=/tmp/unixnu-w27/q; K=$W/out/gts7xlwifi/ipados-27.0.1-24A446/gts7xlwifi_ipados27
mkdir -p $Q; cd $Q
python3 -I $W/testpatch.py ${KERNEL:-$K/kernel/kernel.macho} $Q/$1.macho | tail -1
exec python3 -I $W/qemu27.py --kernel $Q/$1.macho --trust ${TRUST:-$W/seed/trust27-metal.bundle} --seed $W/seed/data27-30g.dbr --vroot $K/tree/build/sheng-source-storage/root-policies.bin --root \
  --smp ${SMP:-8} --owned 0xb0000000 --out $Q/$1 --seconds $2 --every ${EVERY:-10} --args "-v debug=0x14e use_contiguous_hint=0 sched_preemption_disable_debug_mode=0 timeouts_are_fatal=0 data-persist=2 ${RESET-data-reset=1} smp=1 armcpu-self-ipi=1 native-source-storage=1 native-ufs-root=1 native-ufs-stream=0xe0 native-ufs-stream2=0x4e0 native-ufs-diagnostics=1 aks=1 lite=1 disable-watchdogd=1 disable-jobs=com.apple.liveactivitiesd,com.apple.cryptexd,com.apple.routined slto_us=10000000 tlto_us=10000000 $3"
