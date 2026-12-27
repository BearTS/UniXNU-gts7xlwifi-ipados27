# Shared paths for the iPadOS 17 scripts. Everything sits in one work folder; this repository is WORK/device.
D=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd); export T970_WORK=${T970_WORK:-$(dirname "$D")}; W=$T970_WORK; U=$W/UniXNU
BOOT=$W/UniXNU-boot   # newer UniXNU with the tablet-key menu: boot firmware and ramdisk packing
export UNIXNU_UEFI=${UNIXNU_UEFI:-$W/mu-silicium} UNIXNU_DIR=$U
export T970_ATH12K_WIFI_DIR=$D/drivers/Ath12kWifi T970_QCA_BLUETOOTH_DIR=$D/drivers/QcaBluetooth
[ ! -d "$W/toolchain/rustup" ] || export RUSTUP_HOME=$W/toolchain/rustup CARGO_HOME=$W/toolchain/cargo PATH=$W/toolchain/cargo/bin:$PATH
export PATH=$U/.cache/mesa-tools/bin:/opt/homebrew/bin:/opt/homebrew/opt/llvm/bin:$PATH SSL_CERT_FILE=/etc/ssl/cert.pem
IPSW=$W/ipsw/iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw; POLICIES=$D/scripts/policies/ipados-17.7.11-21H461; FW=$W/tablet/vendor/firmware
T970_OUT=${T970_OUT:-$W/out}; OUT=$T970_OUT/gts7xlwifi/ipados-17.7.11-21H461/gts7xlwifi
check() { [ "$(shasum -a 256 "$1" | cut -d' ' -f1)" = "$2" ] || { echo "wrong file: $1"; exit 1; }; }
