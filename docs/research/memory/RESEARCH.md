# memory/RESEARCH.md — memory layout and cross-board boundaries (K60 mondrian / SM8475)

> **Conclusion layer.** The evidence rows are in [REFERENCE-INDEX.md section 12](../REFERENCE-INDEX.md) (12.1 DDR reserved regions / 12.2 register windows / 12.3 firmware and boot configuration) and 9.1 (liuqin cross-check).
> Primary data source: `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/Library/MemoryMapLib/MemoryMapLib.c` (measured generation 2026-10-27) + the live FDT of device 6033dbec.
> Section 5 explains where those two data sources themselves come from (`uefiplat.cfg` has been deleted, `FdtBlob` is mainline-derived), **read section 5 before quoting an address**.
> **The purpose of this document is not to restate addresses but to draw the boundary of "which values can be used across boards and which collapse the moment you copy them".**

## 1. DDR reserved regions (the ones that block other people's code)

| Name | Base | Size | End | Source line |
|---|---|---|---|---|
| `video_region` | 0x85700000 | 0x00700000 | 0x85E00000 | `MemoryMapLib.c:22` |
| `SMEM` | 0x80900000 | 0x00200000 | 0x80B00000 | `:19` |
| `aop_cmd_db_region` | 0x80860000 | 0x00020000 | 0x80880000 | `:14` |
| `adsp_region` | **0x9FD00000** | **0x03100000** | 0xA2E00000 | `:34` |
| `xbl_ramdump` / `xbl_sc` | 0xA6B80000 / 0xA6E00000 | 0x00280000 / 0x00040000 | — | `:35-36` |
| `ramoops` | 0xA7000000 | 0x00400000 | 0xA7400000 | `:38` |
| `ABL Staging` | 0xA8300000 | 0x0FD00000 | 0xB8000000 | `:51` (comment `:39-50`: ABL parks the DTB here and concatenates the initrd; **without the descriptor you get a level-2 translation fault**) |
| `Display Reserved` | 0xB8000000 | 0x02B00000 | 0xBB000000 | `:52` |
| `Kernel` | 0xBB000000 | 0x0C000000 | 0xC7000000 | `:75` |
| `DXE Heap` | 0xC7000000 | 0x18000000 | 0xDF000000 | `:83` (comment `:76-82`: DarwinBoot needs **one contiguous 256 MiB**; when the heap is given 320 MiB the largest contiguous run is only 0xF0A0000) |
| `XNU High Arena` | 0x900000000 | 0x140000000 | 0xA40000000 | `:94` (comment `:85-93`: high DDR starts at >= 0x800000000, `[0x100000000,0x800000000)` is a **hole**; only the 8 GiB measured as contiguous is exposed) |

Three **back-to-back** relations you can use as a check (run through them before writing a new mapping; if one is off, the table has been corrupted):

1. `ABL Staging` end = `Display Reserved` start = `0xB8000000`;
2. `Display Reserved` end = `Kernel` start = `0xBB000000`;
3. `Kernel` end = `DXE Heap` start = `0xC7000000`.

## 2. Register window regions (MMIO ownership from the AP's view)

| Name | Base | Size | Source line | Who uses it |
|---|---|---|---|---|
| `QUP` | 0x00800000 | 0x00300000 | `:103` | the touch GENI SPI `0x990000` is inside it |
| `USB` | 0x0A600000 | 0x00200000 | `:108` | DWC3 (REFERENCE-INDEX section 10) |
| `AOSS` | 0x0B000000 | 0x04000000 | `:109` | `kAoss=0xc300000` is inside it (audio ADSP line) |
| `TLMM` | 0x0F000000 | 0x01000000 | `:110` | every GPIO (touch / panel / BT enable pins) |
| `SMMU` | 0x15000000 | **0x00200000** | `:111` | UFS / display and other DMA paths; **the Pong driver maps only 1 MiB** |
| `APSS_HM` | 0x17000000 | 0x02000000 | `:112` | RPMh RSC `0x17a00000` is inside it (the most expensive blocker on the power line, see REFERENCE-INDEX 14.1) |
| `PMIC ARB SPMI` | 0x0C400000 | 0x2800000 | `:65` | PMIC register access (REFERENCE-INDEX 3.3) |

## 3. Cross-board boundaries: what can be copied and what cannot

The reference board is **liuqin** (Xiaomi Pad 6 Pro, same SM8475); its values come from its stock firmware + live FDT, details in REFERENCE-INDEX 9.1.

| Region | Cross-board conclusion | Basis |
|---|---|---|
| `adsp_region` 0x9FD00000+0x3100000 | **copyable (same value on both boards)** | `liuqin-hardware.md:21` ↔ `MemoryMapLib.c:34` |
| `ramoops` 0xA7000000+0x400000 | **copyable (same value on both boards)** | `liuqin-hardware.md:19` ↔ `MemoryMapLib.c:38` |
| `xbl_ramdump` / `xbl_sc` | **copyable (same value on both boards)** | `liuqin-hardware.md:20` ↔ `MemoryMapLib.c:35-36` |
| `Display Reserved` 0xB8000000+0x2B00000 | **copyable (same value on both boards)** | `liuqin-hardware.md:18` ↔ `MemoryMapLib.c:52` |
| `DXE Heap` | **never copy**: K60 `0xC7000000+0x18000000` vs liuqin `0xF8000000+0x7C00000` | `MemoryMapLib.c:83` ↔ `liuqin-hardware.md:40` |
| `Kernel` 0xBB000000+0xC000000 | **never copy**: K60 `0xBB000000+0x0C000000` vs liuqin `0xA8000000+0x10000000`, a difference of 0x13000000 | `MemoryMapLib.c:75` ↔ `liuqin-hardware.md:39` |
| `UEFI FD` window | **the shape is copyable, the location is not**: K60 moved to `0xA7400000+0x300000` to avoid ramoops (`uefi-mondrian/Resources/Configs/mondrian.toml:9-13`, note **not** under `mondrianPkg/`), liuqin is `0xA7000000+0x400000` (+ Reserved `0xA7400000+0x200000`) | both boards are self-consistent, but the layouts differ |
| `SMMU` window | **the length cannot be copied**: K60 2 MiB (`MemoryMapLib.c:111`), the Pong driver maps 1 MiB | `PongUfsTransport.cpp:190` |
| ADSP base | **do not copy Pong's**: K60 `0x9FD00000`, Pong is another value (REFERENCE-INDEX 14.2) | two independent records |

**One-sentence rule**: in the DDR reserved regions, the ones "shared by firmware/coprocessor" usually have the same value across boards; the ones "allocated to the OS loader itself" (Kernel, DXE Heap, UEFI FD) **must be taken board by board**, because they depend on that board's UEFI `MemoryMapLib` and on DarwinBoot's contiguous-segment requirement.

## 4. Three hard constraints on the boot chain (read before touching the memory table)

1. **ABL Staging must exist and be contiguous**: the comment at `MemoryMapLib.c:39-50` explains that ABL parks the DTB here and concatenates the initrd, and that a missing descriptor reports a level-2 translation fault — i.e. `0xA8300000+0x0FD00000` is not "blank space", it is ABL's runtime area.
2. **The UEFI FD moved to avoid ramoops**: the verbatim comment at `Resources/Configs/mondrian.toml:9` (ramoops occupies 0xA7000000, so the FD moved to 0xA7400000), which corresponds to `UEFI FD 0xA7400000 + 0x300000` at `MemoryMapLib.c:63`. Touch either ramoops or the FD and the other must be updated in the same change.
3. **DarwinBoot needs one contiguous 256 MiB**, and high DDR starts at `0x800000000` with `[0x100000000,0x800000000)` a hole; `XNU High Arena` exposes only the measured-contiguous 8 GiB (`MemoryMapLib.c:76-94`). Read those three comment lines before any idea of "putting something else inside the DXE Heap range".

## 5. Where the memory table and the DTB come from: confirm which copy you are editing

### 5.1 The only authority for the memory table is `MemoryMapLib.c`, not `uefiplat.cfg`

`Platforms/Xiaomi/mondrianPkg/RawFiles/uefiplat.cfg` **has been deleted**: commit `43e245ea16b4dfa57c4295739b8fc1eb9d11a0a6` ("mondrian: repo hygiene (Mu patch list, dead files, panel note, gitignore)", 2026-10-28) deleted it together with `MemoryMapLib.c.pong-orig`; `RawFiles/` is now an empty directory (0 files) and `git grep uefiplat` has **zero hits** across the whole tree. `mondrian.dsc:83` compiles only `MemoryMapLib|mondrianPkg/Library/MemoryMapLib/MemoryMapLib.inf`, so **the only authority for the memory table is `MemoryMapLib.c`**.

The old snapshot can still be recovered (`git show 43e245e^:Platforms/Xiaomi/mondrianPkg/RawFiles/uefiplat.cfg`, 81 lines, `Version = 3`, `MaxMemoryRegions = 74`), but **do not quote its numbers**: it says `Kernel 0xBB000000+0x10000000` and `DXE Heap 0xCB000000+0x4000000`, whereas the current `MemoryMapLib.c:75` says `Kernel 0xBB000000+0x0C000000` and `:83` says `DXE Heap 0xC7000000+0x18000000`. It is a **historical snapshot** generated from the live FDT on 2026-10-27; the kernel window and the DXE heap were redrawn afterwards.

### 5.2 This board runs the mainline-derived DTB compiled into the firmware, not the vendor DTB

`mondrian.fdf:114` compiles `mondrianPkg/FdtBlob/sm8475-xiaomi-mondrian.dtb` (480,692 B, sha256 `d09f4f10bb84d0e5481433b61bc969ea31b793ead394da18a5363d2e9d4b655c`) into the firmware as `FILE FREEFORM = 25462CDA-221F-47DF-AC1D-259CFAA4E326` / `SECTION UI = "DeviceTreeBlob"`, where `EmbeddedPkg/Drivers/DtPlatformDxe` consumes it; `FdtBlob/Source.txt` (2 lines in total) states that it comes from the `tyalie` branch of `https://github.com/sm8450-mainline/linux` with `usb-role-switch` added to fix USB OTG Mode — note that the wording of `Source.txt:2` is `With usb-role-switch; added on line 1003 to fix USB OTG Mode`, in which **1003 is a line number in the upstream DTS, not a line number in `Source.txt`** (that file has only 2 lines, do not go and grep `Source.txt:1003`).

### 5.3 The difference between the two DTBs: reserved regions are interchangeable, panels are not

| | in-tree `FdtBlob/sm8475-xiaomi-mondrian.dtb` | device `live-6033dbec-fdt.dtb` |
|---|---|---|
| Node count | 3,034 | 4,206 |
| `/reserved-memory` regions with reg | 36 | 38 |
| `mdss@ae00000` direct child nodes | 4 | 34 |
| of which DSI panel nodes | **0** | **30** |

- **Reserved regions**: the 36 same-named regions have **identical addresses and sizes line by line**, with no "same name, different address". The live side only adds `ramoops@0xa7000000` and `splash_region` (the address is hard-wired only at runtime; the in-tree `ramoops_region` has all-0/all-F `alloc-ranges`, i.e. dynamic allocation). → for looking up reserved regions the two are interchangeable, **but if you need a hard-wired address use the live side**.
- **Panels**: the in-tree DTB's `mdss` has only 4 direct child nodes (`qcom,platform-supply-entries` and three `qcom,sde-*-blocks`), **not a single panel**; m11a's init string exists only in the live DTB or the `dispdcbx` partition. Do not count on the in-tree DTB for display work (see `display/RESEARCH.md` 1.1).
- **`/chosen`**: only `kaslr-seed` and `linux,initrd-start/end` differ, three runtime fields; the `bootargs` prefix is byte-identical on both sides.

Reproduction: `/mnt/e/k60-work/scratch/refmine/treeparse.py` (a pure-Python FDT parser; header field order magic, totalsize, **off_struct**, **off_strings**, off_rsv, version, last_comp, bootcpuid, **size_strings**, **size_struct**; both the BEGIN_NODE name and the PROP value are followed by 4-byte alignment), `resmem.py`, `dtbdiff.py`, `mdss_count.py`. **Do not use `fdt_dump.txt` for byte-by-byte comparison — it truncates long hex strings.**

## 6. Rules of use

1. Adding/modifying a region = editing `MemoryMapLib.c` + checking the three back-to-back relations in this document + adding one evidence row (with line numbers) to REFERENCE-INDEX 12.1.
2. **Cite line numbers** when referencing this table, do not write addresses alone: an address by itself carries no confidence, a line number does.
3. Always label the source board on cross-board comparisons; only the four rows marked "copyable" in the section 3 table may be used directly for a comparison outside liuqin, everything else must be re-evidenced.

## 7. Cross references

- Evidence rows and liuqin details: [`../REFERENCE-INDEX.md`](../REFERENCE-INDEX.md) section 12, 9.1, 14.2
- Display's use of `Display Reserved` / `video_region`: [`display/RESEARCH.md`](../display/RESEARCH.md) (section 6)
- The SMMU window UFS uses: [`storage/RESEARCH.md`](../storage/RESEARCH.md) (section 1)
- The 12 GiB and high-window plan (not an evidence source for this document, read before changing anything): `docs/plans/MEMORY-12G-PLAN.md`, `docs/audits/MEASURED-HIGH-WINDOW-2026-11-02.md`
- Gate data source: `[subsystem.power]` and `[subsystem.display]` in `docs/research/SOURCES.toml`
- Panel/DSI and the panel gap between the two DTBs: [`display/RESEARCH.md`](../display/RESEARCH.md) 1.1, section 8
- Cross-board `uefiplat.cfg` survey (74 copies, not one carrying this board's DXE Heap/video_region): [`REFERENCE-INDEX.md`](../REFERENCE-INDEX.md) section 15
