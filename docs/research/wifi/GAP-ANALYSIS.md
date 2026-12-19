# WiFi gap analysis (SA-03)

> Source: subagent SA-03, 2026-11-12
> Status: read-only investigation complete, conclusions recorded
> Related: `docs/research/wifi/RESEARCH.md` (①②③④⑤⑥), `patches/wifi/`

---

## 1. The full picture of Pong's WiFi source

Location: `references/pong-wifi/` (submodule repo, branch `origin/port/ios18e-native-302`, HEAD `20e1e5b`), 14 files.
**The five implementation files total 1,771 lines** (measured `wc -l` on 2026-11-14: 617+779+137+76+162; the earlier 1,919 was a miscount):

| File | Size | Lines | Role |
|---|---|---|---|
| `PongWifiPlatform.cpp` | 40,764 B | 617 | **full PCIe0 cold start** (`coldLink()` carries the complete **82-entry PHY table**; the "46-step register sequence" has no source, see the end of §1)|
| `PongWifiNet.cpp` | 47,656 B | 779 | `IO80211Controller` / `IO80211Interface` / `Pong80211UserClient` + Apple80211 ioctl |
| `PongWifiPci.cpp` | 6,010 B | 137 | read-only takeover |
| `PongWifiFirmware.cpp` | 3,984 B | 76 | PWF2 loading |
| `ath11k/PongAth11k.c` | 7,248 B | 162 | `nw_wifi_start` / `nw_wifi_step` |

The 82-entry PHY table has been extracted and converted to absolute addresses (source: K60 live FDT `qcom,phy-sequence` = 984 B, 984/12 = 82 entries, `fdt_dump.txt:16463`).

**The number "46-step register sequence" has no source**: `PongWifiPlatform.cpp` has only 14 `log(` calls in the whole file and no literal "46", and grepping `46 steps` (in either the Chinese or the English wording) across the `impl/wifi` tree gives 0 hits. Write "the register write sequence in coldLink()" and drop the step count.

## 2. Endpoint and platform addresses (measured values)

```
endpoint   17CB:1103
subsys     17CB:0108
BAR0       0x60200000 / 2 MiB
SID        root 0x1C00 / BDF100 → 0x1C01
IOVA       0xA0000000 (DT pool 256 MiB, code uses a 64 MiB arena)
MSI        Pong: PARF MSI0 (bit23) → GIC INTID 172 (SPI 140); K60 runtime: ITS-MSI 32 vectors (299-330)
```

**Provenance for each item (traced back 2026-11-14; endpoint ID / BAR0 measured on the real device)**:

- `17CB:1103` — **K60 measured**: `/sys/bus/pci/devices/0000:01:00.0/{vendor,device}` = `0x17cb`/`0x1103`, config space 0x00 = `cb 17 03 11` (`E:/k60-work/evidence/pci-id-20261114/pci-identity.txt`, `config64-attempt2.txt`). Pong side: `configs/pong-wifi-sm8475.json` (device 4355) and `PongWifiPlatform.cpp:585`'s `board={...,0x1103,...}`.
- `subsys 17CB:0108` — **K60 measured**: `subsystem_device` = `0x0108` (264), config space 0x2c = `cb 17 08 01` (same evidence). Pong side: the check value `cfg.r(0x2c)!=0x010817cb` at `PongWifiPlatform.cpp:344` (same value at `PongWifiPci.cpp:117`).
- `BAR0 0x60200000` / **2 MiB** — **K60 measured**: line 1 of `/sys/bus/pci/devices/0000:01:00.0/resource` is `0x0000000060200000 0x00000000603fffff 0x0000000000140204` (2 MiB), and `/proc/iomem` is `60200000-603fffff : 0000:01:00.0` (`E:/k60-work/evidence/pci-id-20261114/resource.txt`, `iomem-pci.txt`). Pong code: `PongWifiPlatform.cpp:354` `bar.open(0x60200000,0x200000)`. **Both base and size measured.**
- `SID 0x1C00 / 0x1C01` — live FDT `qcom,smmu-sid-base = <0x1c00>`, `iommu-map = <0x0 0x5b 0x1c00 0x1 0x100 0x5b 0x1c01 0x1>` (`fdt_dump.txt:16446-16447`).
- `IOVA 0xA0000000` — Pong `PongWifiPlatform.cpp:43`; K60 live FDT `qcom,iommu-dma-addr-pool = <0xa0000000 0x10000000>` (`fdt_dump.txt:16482`, 256 MiB pool), the code uses a 64 MiB arena (`:46`).
- `MSI SPI140 / INTID 172` — Pong `PongWifiPlatform.cpp:45` `PcieGlobalIntid=32+140, ParfMsi0=1u<<23`; K60 live FDT `interrupt-map` parses child_int 0→SPI140 (+32 = GIC 172), script `scratch/refmine/imap2.py`. **Note**: at runtime K60's `/proc/interrupts` shows this endpoint actually using ITS-MSI 524289..524306 (32 vectors) for `mhi`/`pci0_wlan_ce_*`/`pci0_wlan_grp_dp_*` (`interrupts.txt`, `msi_irqs.txt`); "PARF MSI0→SPI140" is a static DT derivation, the real MSI routing needs another check.

| Window | Base | Size |
|---|---|---|
| GCC | 0x100000 | 0xA0000 |
| TLMM | 0xF100000 | 0xD0000 |
| PARF | 0x1C00000 | 0x3000 |
| PHY | 0x1C06000 | 0x2000 |
| DBI | 0x60000000 | 0x1000 |
| ATU | 0x60001000 | 0x1000 |
| CFG | 0x60100000 | — |
| SPMI core | 0xC400000 | — |
| SPMI cfg | 0xC42D000 | — |
| SPMI obs | 0xC440000 | — |
| cmd-db | 0x80860000 | 0x20000 |

## 3. ⚠️ Major finding: we do not "not have it", we "have it and never applied it"

`patches/wifi/` already holds **10 patches, 0001-0010, totalling 211,731 B (206.8 KiB)**, containing:
- 14 PongWifi files
- the K60 profile
- 4 build scripts
- defconfig
- UFS lease/ready
- DTPlatform hooks

Evidence under `impl/wifi` shows the host side really did compile: `ATH11K_RC=0` / `BUILD_RC=0`.

**But three things make it completely ineffective**:

| Problem | Evidence | Consequence |
|---|---|---|
| **No applier script reads `patches/wifi/series`** | grep `patches/wifi` across `scripts/` gives 0 hits | the series file exists and is still **never applied automatically** |
| ~~The README says the required `0010` does not exist~~ **now added**: `0010-scripts-build-xnu-wifi-archive.patch` (1,629 B) and `patches/wifi/series` (10 lines) are both committed (commit `4fe2f52`) | `ls patches/wifi`, `git log` | still has to be applied by hand following series; the old name in the README table, `0010-scripts-build-xnu-4k-baseline-wifi.patch`, does not match the actual file name |
| `drivers/PongWifi`, `configs/mondrian-wifi-sm8475.json` and `nw_abi.h` do not exist in the work tree | `ls` | the patches never landed |

**This is the same pattern as `0403`**: the data is there, nobody references it, so it does not exist.

## 4. ⚠️ A real bug: wrong refgen index

`PongWifiPlatform.cpp:221`:

```c
gcc.w(0x7b04c, (1u << 8) | 11u);   // 11 = Pong's refgen index
```

**K60's profile puts 100 MHz at index 10** (index 11 is all zeros), and the `0009` script asserts `[10]` as well.

**The first bring-up is guaranteed to pick the wrong parent clock → link training fails.**

`gcc.w(0x7b04c, 1)` at `:335` also has to be recomputed for K60.

## 5. We do not have the firmware

`/mnt/d/Android/k60-ios/firmware/` holds only GPU firmware (`a730_sqe.fw` 74,676 B and 4 others)
+ `history/mondrian-fdt.img` 920,992 B + `pong-boot.img` 1,277,952 B. **No qca6490/amss.**

The only PWF2 on the whole machine is the 16,407 B test pack built from 23 bytes of fake firmware (`impl/wifi/work/build/wifi-native/PongWifiFirmware.bin`).
Across all of C:/D: `qca6490`, `amss.bin` and `.pwf` all give 0 hits.

**The real firmware can only be extracted read-only from the device at `/vendor/firmware_mnt/image/qca6490/`**:
```
amss.bin        5,470,128
amss20.bin      5,296,128
Data.msc          889,524
Data20.msc        916,071
bd_m11agf.elf      60,000
```

## 6. DMA: we do **not** have the interface set the official docs describe

`drivers/NativeUfs` has neither `native_ufs_extra_*` / `native_ufs_part_*`, nor exported
`dma_alloc` / `read_partition`.

Those names appear only in Sheng's `NativeUfs.cpp:299-303,1641`, **and they are global variables, not functions**.

**Pong's route does not use it**: it builds its own 64 MiB `IOBufferMemoryDescriptor` arena plus an `ArmSmmu4K` page table.
All it needs:
- `planUfsSmmu` (we **have** it at `SmmuTakeover.h:98`)
- `pong_ufs_ready` and `pong_smmu_lease_lock/unlock` (added by `patch 0004`)

`hostRead4k(lun, lba, blocks, dst)` exists but is `static`, not exported.

## 7. Minimal path: reading the endpoint ID needs no DMA/SMMU/MSI/firmware

`coldLink()` validates `cfg.r(0)` / `cfg.r(0x2C)` before `isolation()`.

**Stage one needs only**:
1. GPIO timing
2. the six power rails
3. GCC clocks / GDSC / reset
4. the 82-entry PHY table
5. DBI
6. iATU

**The two things actually in the way**:
- **RSC is gated dead by default in `0003`** (`k60_wifi_rsc=0` → `supplies()` is guaranteed to fail)
- **the refgen index 11→10**

## 8. Suggested priority

| # | What to do | Why |
|---|---|---|
| 1 | fix the refgen index and parameterise it | a one-line bug, guaranteed to fail unfixed |
| 2 | decide the RSC strategy | read-only probe or a fallback that trusts the bootloader already powered it |
| 3 | write an applier that reads `patches/wifi/series` | both series and `0010` are committed, but no script applies them |
| 4 | extract the firmware from the device and build a real PWF2 | read-only extraction, doable while the device is online |

## Conclusion

**Of the three blank areas, WiFi is the closest to usable**: the code exists (1,771 lines), the patches exist (211,731 B),
the host side compiled; all that is missing is **wiring it into the series + fixing one index + getting the firmware**.

This is the textbook "present but not wired up" case, the same pattern as the `0403` firmware patch and the `1e1a70e` ADT fix.
