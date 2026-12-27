# Dual boot with Android (SM-T970, 6 GB / 128 GB)

This branch keeps Android. Upstream installs iPadOS 27 over `userdata`; here it gets its own partition.

**Status: source and host tests only. Nothing from this branch has been built or booted on a tablet yet.**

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

## Still open

- **Firmware.** The UEFI that upstream used for 27 is not published. The plan is CakeAL's SM-T970 overlay for Mu-Silicium.
- **Memory handoff.** `t970-dram-window` and `t970-dram-holes` are filled in by a modified DarwinBoot that is not published either.
- **Size.** Upstream loads its files from a 512 MiB ESP. The recovery partition holds 86,888,448 bytes, firmware included.
- **Missing inputs.** The AdrenoMetal changes for 27 and the root policy files, as the README says.
- **Recovery is replaced.** TWRP is gone while this is installed; flash its backup from Download Mode to get it back.
- Splitting `userdata` can lose data. Back up Android first.
