# iPadOS 17.7.11 beside Android on the SM-T970

For one exact tablet: **Galaxy Tab S7+ Wi-Fi, SM-T970, 6 GB / 128 GB**, bootloader unlocked, Android rooted. The partition numbers and
firmware hashes are fixed to it, and the scripts stop when they do not match. Work through the steps in order.

You supply your own iPadOS file (IPSW) and your own tablet's firmware. This repository holds no Apple, Samsung or Qualcomm files, and
no ready-made image, because the finished image contains all three.

> The scripts below are the commands that built the working tablet, tidied up afterwards. Kernel, firmware, graphics driver and image
> packing were run again
> from these scripts, and every patch was checked against a clean copy of its source. `3-addon.sh` and `1-system.sh` as a whole, the
> partition steps and an install on a second tablet were not.

## Risks

- Splitting `userdata` can lose everything in Android. Back up first.
- The boot menu replaces TWRP in the `recovery` partition. Keep a copy of your old recovery.
- **Never run `adb reboot recovery` with the menu installed.** The tablet then loops until TWRP or Android clears a note in `misc`.
- Stuck or black screen: hold **Volume Down + Power** for up to 20 seconds.

## What goes where

| Partition | Content |
| --- | --- |
| `userdata` | Android, cut to 40 GiB (blocks 3136000 to 13621759) |
| `unixnu` (sda37) | iPadOS, about 67 GiB (blocks 13621760 to 31218431): system, then 54 GiB for apps and files |
| `recovery` (sda23) | Boot menu, firmware and iPadOS kernel. A normal start is always Android |

## 1. Work folder

Mac with Xcode, Homebrew (`llvm`, `mtools`, `python@3.14`, `ninja`, `meson`) and about 60 GB free. Clone each at the version shown:

| Folder | Source | Version | Patches (`docs/host-patches/`) |
| --- | --- | --- | --- |
| `device` | this branch | | |
| `device/drivers/Ath12kWifi` | UniXNU/Ath12kWifi | `61c3fac` | |
| `device/drivers/QcaBluetooth` | UniXNU/QcaBluetooth | `986d631` | none for iPadOS 17 |
| `UniXNU` (kernel) | UniXNU/UniXNU | `62be7bc` | `unixnu-main/0001` to `0004` |
| `UniXNU/drivers/AdrenoMetal` | submodule | parent of the patch | `adreno-metal-main/` |
| `UniXNU/drivers/GopFramebuffer` | submodule | parent of the patch | `gop-framebuffer-main/` |
| `UniXNU-boot` (menu, packing) | UniXNU/UniXNU | `e839161` | `unixnu-tablet-keys.patch` |
| `UniXNU-boot/drivers/DarwinBoot` | submodule | `e27fa7b` | `darwinboot-dram-holes-e27fa7b.patch` |
| `mu-silicium` | Project-Silicium/Mu-Silicium | `4bd8ae83` | applied by `scripts/prepare-uefi.py` |
| `metal/NativeMetal` | wh1stl3/NativeMetal, `feat/enuma-a650` | `02a3377` | `nativemetal/0001` |
| `metal/mesa` | Mesa | see `tools/ipados17/metal/build.py` | |

After patching AdrenoMetal and GopFramebuffer, commit in each and commit the new versions in `UniXNU`; the kernel build resets
submodules to what is committed.

Also needed:

- `ipsw/`: `iPad_Pro_HFR_17.7.11_21H461_Restore.ipsw`, from the address in `board.toml`
- `private/chip-id`: your tablet's chip ID, for UniXNU's `--unique-chip-id`. Keep it out of every repository.
- `backup/recovery.img`: your own recovery partition
- `tablet/`: from your own Android, `vendor/firmware`, `vendor/firmware_mnt`, `vendor/etc/sensors`, `vendor/dsp/sdsp`, `mnt/vendor/persist/sensors`
- the files in `proprietary-files.txt`, in `device/.cache/firmware/`

## 2. Boot firmware

```sh
export T970_CAKEAL=<checkout of CakeAL/UniXNU-sm-t970>
python3 tools/ipados17/extract-xbl.py xbl.img OUT     # xbl.img from your own tablet
python3 scripts/prepare-uefi.py --help                # stage OUT into mu-silicium
tools/ipados17/0-firmware.sh
```

`package/firmware/inputs.json` holds the driver hashes of the firmware version on this tablet. Another version needs its own hashes.

## 3. Build

```sh
tools/ipados17/1-system.sh      # system images, policies, empty Data store
tools/ipados17/2-metal.sh       # native Metal driver
python3 scripts/gen-gpu-firmware-a650.py
tools/ipados17/3-addon.sh       # drivers and firmware iPadOS loads after start
tools/ipados17/4-kernel.sh
tools/ipados17/5-recovery.sh recovery-ipados17.img
```

The add-on step compiles for several minutes with no output. The first kernel build runs twice: the display driver is built against a
finished kernel, so a reduced one comes first.

`1-system.sh` makes a new Data store with a new ID and writes the ID to `configs/gts7xlwifi_defconfig`. Running it again after
installing means doing the first-time setup again.

## 4. Split the storage (once, from TWRP, before unlocking Android)

1. Save the first 6 and the last 5 blocks (4096 bytes each) of `/dev/block/sda` as `gpt-primary.before` and `gpt-backup.before`. Keep copies.
2. `plan-gpt.py DIR` writes the `.after` tables and shows what changes. Only `userdata` and the new `unixnu` may differ.
3. TWRP has no usable `resize.f2fs`. Copy `fsck.f2fs`, `linker64` and the libraries it needs from your Android into `t.tar`.
4. Run `tablet/shrink-1-check.sh`. It changes nothing and saves the file system index. Copy that off the tablet.
5. Fill in `shrink.env` with your hashes, then run `tablet/shrink-2-write.sh`. It must end with `TABLE_OK`. If it stops, do not restart; find out why.
6. Start Android and check it before going on.

## 5. Install

1. From TWRP, with a static build of `tablet/wipe-unixnu.c` at `/tmp/wipe`: `python3 tools/ipados17/write-root.py state.json <adb serial>`.
   It erases `unixnu`, copies the system and checks it. Wait for `ALL_VERIFIED`.
2. From rooted Android: `tools/ipados17/flash-recovery.sh recovery-ipados17.img`. Wait for `RECOVERY_VERIFIED`.
3. Turn the tablet off, then hold **Volume Up + Power** for the menu. Volume keys move, Power selects.
4. Pick **First-time setup** once and let it reach the Home Screen. Restart and pick **iPadOS 17** from then on.

The menu restarts to Android after 60 seconds. "Safe mode" starts without graphics, Wi-Fi or sound if something breaks.

## Updating

A new kernel or menu needs only steps `4-kernel.sh`, `5-recovery.sh` and `flash-recovery.sh`. Apps and files stay.
