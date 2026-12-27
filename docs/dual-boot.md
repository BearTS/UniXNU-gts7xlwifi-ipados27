# Dual boot with Android (SM-T970, 6 GB / 128 GB)

This branch keeps Android. Upstream installs iPadOS 27 over `userdata`; here it gets its own partition.

**Status: the boot menu works on a real SM-T970, and "Restart to Android" and Power work in it. iPadOS itself has not been built or booted from this branch.**

| Part | Where it lives |
| --- | --- |
| Android | unchanged; `userdata` shrinks to LBA 3136000..18635519 (about 59 GiB) |
| iPadOS | new partition `unixnu`, LBA 18635520..31218431 (48 GiB) |
| Boot menu and kernel | the `recovery` partition, so a normal boot is always Android |

Inside `unixnu`: the system image first, 30 GiB of Data near the end, then a 512 MiB reserve that holds the boot log.

## What protects Android

- The driver opens only a partition named `unixnu` with exactly these bounds (`drivers/ShengUfs/DualBoot.h`).
- Its one disk write function refuses every block outside that partition, and every write until the partition is found.
- `docs/menu/unixnu-dualboot.toml` has no entry that erases Data.

`python3 -m unittest discover tests` checks all of this on a Mac.

## Getting back to Android

Entering recovery makes Samsung's bootloader repeat it on every restart. `RestartReasonDxe` (in `package/firmware`) stores Samsung's normal boot code, 0x14, in the PM8150 restart register before each restart, and the bootloader then forgets recovery. Nothing on storage is written.

Open the menu with Volume Up + Power. **Do not use `adb reboot recovery`:** it also leaves a note in `misc` that only TWRP or Android can clear, so the tablet loops.

`docs/host-patches/unixnu-tablet-keys.patch` applies to UniXNU. It makes Power select an entry (scan code 0x80), and starts a highlighted entry after 5 idle seconds.

## Testing the kernel in QEMU

`tools/ipados27/qemu27.py` starts the finished kernel on a Mac. The files it expects under `qtest2/qemu` come from the public [UniXNU-qemu](https://github.com/xVanTuring/UniXNU-qemu) (`make-qemu-adt.py`, `QemuRamfb`) and a UniXNU build. `T970_WINDOW=0x10AD00000:0x1C0000000` with `--owned 0x28000000` and `t970-dram-end=0x1C0000000` copies the tablet's memory setup.

On 2026-12-27 the kernel reached "Waiting on root device" with 1 core, 8 cores and the tablet's memory setup. Starting from the system disk (`--root`) still needs `testpatch.py` and `nbd27.py`, which are not published.

## Still open

- **Firmware.** The UEFI that upstream used for 27 is not published. The plan is CakeAL's SM-T970 overlay for Mu-Silicium.
- **Memory handoff.** `docs/host-patches/darwinboot-dram-holes.patch` adds `t970-dram-window` and `t970-dram-holes` to DarwinBoot (5243c68). Tested in QEMU, not on the tablet.
- **Size.** Upstream loads its files from a 512 MiB ESP. The recovery partition holds 86,888,448 bytes, firmware included.
- **Missing inputs.** The AdrenoMetal changes for 27 and the root policy files, as the README says.
- **Recovery is replaced.** TWRP is gone while this is installed; flash its backup from Download Mode to get it back.
- Splitting `userdata` can lose data. Back up Android first.
