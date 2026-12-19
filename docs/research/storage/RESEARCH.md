# storage/RESEARCH.md — storage / UFS (K60 mondrian / SM8475)

> **Conclusion layer.** The evidence rows are in [REFERENCE-INDEX.md section 9](../REFERENCE-INDEX.md) (including 9.1 and the two-source cross-check against liuqin);
> this document states only the usable values, the values that cannot be copied, and where things are stuck.
> `fdt_dump.txt:NNNN` refers to `E:/k60-work/scratch/refmine/fdt_dump.txt` (live FDT `E:/k60-work/reports/live-6033dbec-fdt.dtb`).
> **Iron rule 4: never write a device partition, use only serial number 6033dbec, use only `fastboot boot`.** No address in this document is a licence to write to disk.

## 1. UFS controller / PHY truths (this board's live FDT)

| Block | Value | Source | Confidence |
|---|---|---|---|
| UFS PHY | **`0x1d80000 + 0x2000`** | `fdt_dump.txt:9577-9578` `/soc/ufsphy_mem@1d80000` | measured on this board |
| PHY compatible | **`qcom,ufs-phy-qmp-v4-cape`** | `:9587` | measured on this board |
| PHY power | `vdda-phy-supply=<0x232>` / `vdda-pll-supply=<0x233>`; max 0x30188 µA / 0x5c94 µA | `:9588-9591` | measured on this board |
| Controller | `0x1d84000 + 0x3000` | `:9593-9596` | measured on this board |
| ICE / HWKM | `0x1d88000 + 0x8000` / `0x1d90000 + 0x9000` | same as above, `reg=<0x1d84000 0x3000 0x1d88000 0x8000 0x1d90000 0x9000>`, `reg-names=ufs_mem,ufs_ice,ufs_ice_hwkm` | measured on this board |
| Interrupt | `interrupts=<0 0x109 4>` = **GIC SPI 265, level high** | `:9597` | measured on this board |
| Affinity / path | `prime-mask 0x70` / `silver-mask 0xf`, **lanes 2** | `:9601-9603` | measured on this board |
| APPS SMMU | `0x15000000 + 0x200000` (**2 MiB**) | `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/Library/MemoryMapLib/MemoryMapLib.c:111` | measured on this board |

**Key point 1: the PHY is `0x1d80000`, not SM8450's `0x1d87000`.** Copying SM8450 drives the PHY into the neighbour's registers.
**Key point 2: the compatible is `qmp-v4-cape`** — not `v4`, not `v4-2.0`; the PHY init sequence is chosen by this compatible.
**Key point 3: the SMMU window is 2 MiB on K60, while the Pong driver maps only 1 MiB** (`references/pong-ufs/PongUfsTransport.cpp:190`); copying it leaves out the upper half.

## 2. Two-source cross-check (liuqin, same SM8475 / Xiaomi Pad 6 Pro)

Both `0x1d80000` and `qmp-v4-cape` have a second independent confirmation on the liuqin side (`E:/hackios/UniXNU-liuqin/docs/liuqin-hardware.md:23`, also `board.toml:103` in the same repository; **note that `k60-work/references/` has no `UniXNU-liuqin` symlink**, so it can only be read through the absolute path), and they agree line by line with K60's live FDT → upgraded from a single point to two independent sources agreeing.
PHY power, interrupt number and ICE/HWKM offsets **currently have a single source, the K60 side** (live FDT); liuqin does not record them.

## 3. Porting references (what can be borrowed, what cannot)

| Source | Can borrow | Cannot borrow |
|---|---|---|
| `references/pong-ufs/PongUfsTransport.cpp:219-238` | the init sequence: QUERY power mode → SCSI `0xd0` START STOP UNIT → TEST UNIT READY polling → READ CAPACITY, **requiring blockSize==4096** or else reporting `unsupported LUN geometry` (`:157` the controller `0x01d84000` has the same value as K60) | SMMU maps only 1 MiB; the LUN0 LBA range `0x413248..0x75a40ea` (`:54-55`) is Pong's own disk |
| `references/pong-ufs/RootLayout.h:67` `:72` `:157` | GPT header validation (`EFI ` / `PART` / `128`), partition entry size `0x10000`, headerBytes ∈ [92,4096], window magic `SHNGROOT` | — |
| `references/ShengUfs/` (`NativeUfs.cpp` 148,723 B) | the complete official implementation; `RootCommands.h` (29,932 B) and the 18 files under `tests/` (13 `.cpp`/`.S` cases + 5 `.py` check scripts) are porting models | **whole-scale replacement**: it hard-codes SM8550 |

## 4. Disk facts already registered for this board (do not reinvent)

| Fact | Source |
|---|---|
| `CONFIG_XNU_NATIVE_UFS=y`; owner data volume UUID `E313398B-D70A-4EB8-9425-4B1A7BE3E1F5`; `CONFIG_XNU_PONG_RAMOOPS_CONSOLE=y` | `references/yibiya-upstream/configs/mondrian_defconfig:28` / `:46` / `:55` (reachable through the `references/` symlink) |
| the official record's `board.toml [userdata]`: first_lba **53342976** / last_lba **61731583** / lba_bytes **4096** | `references/UniXNU-upstream/docs/devices/mondrian-mzyxsl.md:45` (also `:249`); self-reported by the fork, not re-checked by this line |

## 5. Gaps (the read-only verification to do next)

| Gap | How to close it (read-only, no writes to disk) |
|---|---|
| this board's sector size / capacity not measured | read-only `READ CAPACITY(10)`; liuqin is a 1 TB SK Hynix HN8T35DZHKX079 / 4096 B logical and physical sectors (`E:/hackios/UniXNU-liuqin/docs/liuqin-hardware.md:4`), K60's disk model is unknown |
| UFS init has never run on this core | needs the three ⑦ verification kinds (static / dynamic / on device) before ⑧ can even be discussed |
| there is no XNU-side implementation of the `qmp-v4-cape` PHY init sequence | it can only be reverse-derived from the same-named compatible in Linux `ufs-qcom`, which counts as "reverse engineering/inference" and must be verified on device |
| whether ICE / HWKM must be initialised on this core | depends on whether XNU-side inline crypto is enabled; nobody has evidence yet |

## 6. Cross references

- Evidence rows: [`../REFERENCE-INDEX.md`](../REFERENCE-INDEX.md) section 9 and 9.1, section 12.2 (SMMU window)
- Memory layout and cross-board boundaries: [`memory/RESEARCH.md`](../memory/RESEARCH.md)
- Gate data source: `[subsystem.storage]` in `docs/research/SOURCES.toml`
