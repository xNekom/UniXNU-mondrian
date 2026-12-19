# ADSP firmware carrier decision (round 32, 2026-11-13)

The ADSP's PAS1 loader is already in the kernel (`bsd/dev/pong_adsp_boot.c` + `pong_adsp_pas.c` + `pong_fat.c`,
introduced by `patches/xnu/0613` and `0614`); the only thing missing is **the firmware bytes themselves**: the kernel must
have `adsp.mdt` + `adsp.b00..b25` (26 files, 23,494,284 bytes) after `bsd_init` and before the Data volume is mounted.

This document nails down "which route carries the bytes into the kernel" and records the routes already excluded,
with their evidence, so the next round does not repeat the trial and error.

## 1. Excluded

| Route | Conclusion | Evidence |
| --- | --- | --- |
| `vmd0` / `md0` boot parameter | **dead end**: the window maps, but the first read of the FAT boot sector (mapped base + 0x1FE) gives `esr: 0x96000010` — a synchronous external abort, not an address translation failure. So the address is not an AP-reachable physical address (firmware virtual address or XPU-protected region); the `vmd` branch of `mdevadd()` wants a VA that XNU has already mapped | `docs/research/audio/ADSP-MD0.md`; `usblog-20261113-124204` |
| kernel-embedded 23.5 MB blob | **not adopted**: `patches/xnu/0401-embedded-init.patch` is already strained at 1.6 MB; 23.5 MB would turn every `git diff`/`apply` of the `patches/xnu` series into minutes and grow the kernel `__DATA` by 23.5 MB outright, buying no maintainability | `patches/xnu/series` 216+ entries; measured `apply` |
| the kernel reads the `adsp_a` partition itself | **not viable today**: `hostRead4k()` in `drivers/NativeUfs/RootCommands.h:289` is `static` and visible only inside the kext; the BSD side has no exported block-device read interface. Going this way means first adding an IOKit method to `NativeUfs` or exporting a C symbol, which is a separate piece of engineering | `drivers/NativeUfs/*.h` exports no `read` |
| defer loading until after the Data mount | **not viable**: PAS1 must complete before the audio/battery consumers, and the battery driver `K60PmicGlink::open()` only builds the link when it has an `epoch != 0` lease | `drivers/PongPower/K60PmicGlink.cpp:120` |

## 2. Chosen approach: the firmware places the ADSP at a fixed physical address, the ADT carries only constants

```
boot.img
 ├─ firmware volume (FD)     ← UniXNU + DarwinBoot
 ├─ payload FAT (0x87000)    ← EFI/UniXNU/{unixnu.toml, Payloads/kernel.macho}
 │                             new EFI/UniXNU/ADSP/ ← the 26 adsp files (placed at build time)
 └─ initrd (data seed 32 MiB, already present)
```

1. **Build time**: add `EFI/UniXNU/ADSP/` to the stage directory of `unixnu build payload` (board.toml declares the
   source directory with a field like `[payload] assets = ["firmware/adsp"]`, payload.py copies it, and the 23.5 MB of
   binaries never enter git).
2. **Firmware time**: `uefi-mondrian` gains a small DXE that mounts the payload FAT, reads every file in
   `EFI/UniXNU/ADSP/` and copies them in order to the **fixed physical address** `0x8C000000` (registered as reserved
   in `MondrianBootMemoryDxe`, so XNU's usable memory excludes it), and writes the `K60_ADSP_IMAGE_BASE/BYTES` constants
   into the ADT property generated from `board.toml [adt]`.
3. **Kernel time**: `k60_adsp_md_window()` reads the ADT constant `adsp-image-base` instead (a 4- or 8-byte cell),
   maps it with `ml_io_map_unmappable(base, bytes, 0)` and parses that memory with `K60Fat` (either the firmware copies
   the BMP/FAT layout verbatim, or it copies only the files and the kernel switches to "directory entries written by the
   firmware as a TOC" — the first is preferred: copy the FAT image verbatim, nothing changes on the kernel side).

## 3. Why it has to go through the firmware

- The firmware already reads the same payload FAT (`Platforms/Xiaomi/UniXNUPkg/Library/UniXNULib/Boot.c:150-161`
  prints `boot: initrd ..., on LoadFile2 initrd media`); it owns the block device, the FAT stack and the memory allocator.
- **The ADT is not the firmware FDT**: `/tmp/good.adt` (14,672 B), `/tmp/cur.adt` and `/tmp/k60-real.adt` contain only the
  `chosen` node name, and `strings` finds no `linux,initrd-start` / `linux,initrd-end` — so DarwinBoot does not carry over
  the runtime properties the firmware set on the FDT `/chosen` when it generates the ADT (`UniXNURamDiskDxe.c:188` sets the FDT).
  That also explains why `SecureDTGetProperty(chosen, "linux,initrd-start")` on the kernel side always fails.
  Therefore **the runtime address cannot be passed through the FDT**; the only option is "a fixed constant agreed by both
  sides + written into the ADT at build time".

## 4. Acceptance criteria

- The firmware log shows `adsp-image: 26 files, 23494284 bytes at 0x8C000000`.
- The kernel log shows `K60PAS adt adsp-image base=0x8c000000 bytes=...`, then `K60PAS fat open ok`,
  `K60PAS init seg=… rc=0`, `K60PAS mem_setup ok`.
- The battery side shows `K60Battery: adopting authenticated PAS1 GLINK epoch=…`.
