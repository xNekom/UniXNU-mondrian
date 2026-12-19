# REFERENCE-INDEX.md — fact index of the reference repositories

> Established 2026-11-14, branch `feat/research-refindex`. Read-only output: this file contains no code copied from the reference repositories, only "fact + provenance (file:line)" and a confidence level.
> Purpose: distil the **same-model / same-SoC facts** scattered across 42 reference repositories into a searchable index, so every hardware conclusion can be traced back to "this file, this line" instead of "someone remembers".

---

## 0. Why this file is needed

The fact check on 2026-11-12 had already caught it once: the `wave12c-electrical.md` from the same-SoC sibling port sat locally for two days and nobody opened it,
and instead somebody copied a driver for a different machine (POCO X5 Pro) from the same repository. The root cause is not "didn't know it had to be read", it is **no checklist + no enforcement**.
`SOURCES.toml` settled "which files each subsystem must read", but it did not settle "which repository and which line a register address lives in" —
the latter is what actually blocked the power/audio/WiFi lines. This file fills in the latter.

Three usage principles:

1. **Look here first, then dig through the repositories.** Only what is not here goes to the repositories; once found, add an entry back here.
2. **Every fact carries a confidence level.** "Same SoC, different board" is not "this board"; read the cross-validation matrix in section 4 before copying an address.
3. **Read-only.** The reference repositories are evidence, not a code source. Do not copy their `.cpp` into our tree.

---

## 1. How to read

### 1.1 Path mapping (important, miss it and the run is wasted)

The paths in this index carry three prefixes, with completely different meanings:

| Form | Actual location | Notes |
|---|---|---|
| `references/...` | `/mnt/e/k60-work/references/...` (Windows: `E:/k60-work/references/...`) | Reference repository snapshot. **There is no `references/` directory inside this repository tree**; `research-gate.py` only finds it through the fallback `alt = os.path.join('/mnt/e/k60-work', path)` |
| `E:/hackios/...` | Main workspace repositories | Only appears in this file's body; **cannot be written into `path` of `SOURCES.toml`** (neither fallback covers it, the gate reports the file missing) |
| `docs/...`, `scripts/...` | This repository | Our own tree |

The device pages (`docs/devices/*.md`, section 13 of this index) are **not in this repository**, and not in `/mnt/e/hackios/UniXNU` either: they live in `references/UniXNU-upstream/docs/devices/` (upstream documentation tree, generated from each fork's `porting.toml`). `/mnt/e/hackios/UniXNU` only has `devices.toml` and `kits/`.

Two sources of first-hand data for this board, at fixed paths:

- `E:/k60-work/reports/live-6033dbec-fdt.dtb` — the **live merged FDT** device 6033dbec exported over adb on 2026-11-02 (already contains the nodes after dtbo was applied), 919,210 B, SHA-256 `95c02052b773a1b8df8ec20f6368ba80c87717206ed40682046e2ad6f29fdac8`.
- `E:/k60-work/scratch/refmine/fdt_dump.txt` — the parse of that DTB (30,596 lines); every line number quoted in this index refers to this file. The parser is `E:/k60-work/scratch/refmine/fdt_dump.py` (this machine has no dtc and no Python libfdt, so the FDT structure had to be decoded by hand).

### 1.2 Confidence levels

| Level | Meaning | Acceptance rule |
|---|---|---|
| **measured on this board** | exported/measured directly from machine 6033dbec (live FDT, the measured comments in uefi-mondrian's MemoryMapLib, console logs) | usable directly |
| **official** | formal records from UniXNU / UniXNU-docs / the uefi upstream | usable, but note that most device pages in the official records are self-reported by each fork, not officially verified |
| **same SoC, other board · on device** | phk110-port, UniXNU-zizhan and their kind: same SM8475 and already booted on that machine | the address is a strong candidate, **must** be checked against this board's DT |
| **same SoC, other board** | pong-*, ShengUfs, UniXNU-sheng and other SM8475 sibling ports | candidate only; at least three addresses have been found wrong on this board (see 14.1, 14.3, 14.4) |
| **decompiled/inferred** | derived from a `.ko`, a binary, or another board | must be verified on device, must not go straight into code |

### 1.3 How to search

```bash
cd /mnt/e/hackios/k60-refmine
grep -n '0x17a20000' docs/research/REFERENCE-INDEX.md     # search by address
grep -n 'RPMh\|RSC' docs/research/REFERENCE-INDEX.md       # search by topic
grep -n 'PongWifiPlatform' docs/research/REFERENCE-INDEX.md # search by file
```

When a search comes up empty, find the corresponding repository from the repository inventory in section 2, run `grep -rn`, and come back to add an entry.

### 1.4 Division of labour with the other documents (do not repeat someone else's content here)

| If you want to know | Go to | What this file covers |
|---|---|---|
| Which files each subsystem must read, and whether they were read | [`SOURCES.toml`](SOURCES.toml) | Only adds "which line a given fact is on"; the 18 new required entries in this file are the table in section 16 |
| How far the eight-step process has got, and whether it builds | [`EIGHT-STEPS.toml`](EIGHT-STEPS.toml), `scripts/eight-step-gate.py` | Supplies the hardware facts each step needs, does not judge process state |
| Which commits from the 13 upstream branches were taken, and why not | [`UPSTREAM-TRIAGE.toml`](UPSTREAM-TRIAGE.toml), [`../reference/BRANCHES.md`](../reference/BRANCHES.md) | Only writes "which value in this branch is usable on this board" |
| What each subagent delivered, and which commit it landed in | [`SUBAGENT-DELIVERABLES.md`](SUBAGENT-DELIVERABLES.md) | Only writes "the provenance of this fact" |
| The conclusions each subsystem has already reached | [`wifi/RESEARCH.md`](wifi/RESEARCH.md), [`audio/RESEARCH.md`](audio/RESEARCH.md), [`battery/RESEARCH.md`](battery/RESEARCH.md) | Supplies the original provenance of the line behind a conclusion |
| Pitfalls already hit, iron rules, tool usage | [`../engineering/PITFALLS.md`](../engineering/PITFALLS.md), [`../engineering/HARD-RULES.md`](../engineering/HARD-RULES.md), [`../engineering/TOOLBOX.md`](../engineering/TOOLBOX.md) | Section 14 records only "where a reference repository contradicts this board", it does not repeat generic pitfalls |
| Which assets already exist locally (drivers, firmware, disassembly) | [`../engineering/LOCAL-ASSETS.md`](../engineering/LOCAL-ASSETS.md) | Section 15 records only "what is missing from the reference repositories" |

**Writing rule**: this file only writes "repository + branch + file:line + fact + confidence". Anything that needs judgement, a decision or a plan does not belong here; write it in the files above.

---

## 2. Reference repository inventory (measured 2026-11-14)

The task brief said 23; **measured: 42 unique repository names** (15 under `/mnt/e/hackios` + 31 under `/mnt/e/k60-work/references`, of which 5 have a snapshot in both places and 1 is an empty repository).
The difference exists because the list itself is out of date: the K60-only assets `yibiya-*`, `ios-sweet-k60`, `phk110-port` only entered the workspace after 11-10.

Keyword hits are counted with `git ls-files | grep -c` (mondrian / sm8475+taro / k60), to judge "does this repository mention this board at all".

### 2.1 /mnt/e/hackios — main workspace

| Repository | Branch | HEAD | Files | Dirty | Hits (mondrian/sm8475/k60) | Purpose |
|---|---|---|---|---|---|---|
| Device-Binaries | main | d3f7cb72 | 22004 | 3172 | — | Binary assets (firmware, panel XML, bootloader pieces). **Surveyed (see section 15)**: all 78 model directories map to `Build/<Family>`, **nothing for SM8475/taro**; not one of the 74 `uefiplat.cfg` carries this board's DXE Heap/video_region; zero aw88/bdwlan/amss/.pwf |
| QcaBluetooth | main | 986d631 | 46 | 0 | 0/0/0 | Complete Bluetooth GENI/tty transport implementation (`src/qbt_*`). **The only copy, it is not in the workspace** |
| QcomGeniSpi | main | eac47ba | 6 | 0 | 0/0/0 | GENI SPI driver reference (`GeniSpi.c` 15,536 B) |
| UniXNU | main | e3982fc | 1485 | 13 | 13/0/1 | Official component system; `devices.toml:1585-1598` is the official record for mondrian |
| UniXNU-docs | detached HEAD | 066c8d8 | 1080 | 0 | — | Official documentation site source |
| UniXNU-liuqin | main | 907b8e9 | 105 | 0 | — | **Xiaomi Pad 6 Pro / liuqin / SM8475 (cape)**, derived from sheng, does not build. `docs/liuqin-hardware.md` is board-level ground truth verified against stock firmware, cross-checked value by value against the K60 (see 9.1) |
| UniXNU-mondrian | feat/touch-power | b18fe3b | 890 | 0 | 5/1/213 | **This board's main checkout, owned by touch-agent**, not a reference repository |
| UniXNU-pong | main | e0ee6df | 406 | 9 | 0/7/0 | Pong board support; `configs/pong-wifi-sm8475.json` has the PCI parameters |
| UniXNU-sheng | main | a68ee4e | 435 | 0 | 0/0/0 | Sheng board support; 7 items in `drivers/`, 100+ Probes in `package/` |
| UniXNU-sm8475-common | main | c5b50c3 | 8 | 7 | 0/2/0 | **The only shared SoC-layer package**: `dts/sm8475.dtsi`, `soc.toml` |
| UniXNU-zizhan | main | 034a0b0 | 615 | 0 | 0/9/0 | A same-SoC board that already booted with GPU+WiFi on device, the best comparison |
| pong-power | main | c37179e | 36 | 0 | — | **Old snapshot** (see 2.3) |
| pong-wifi | main | d2e33ca | 13 | 0 | — | **Old snapshot** (see 2.3) |
| uefi-mondrian | main | 9b79562 | 1063 | 6 | 25/1/6 | **This board's firmware**; `MemoryMapLib.c` is the reserved-region table measured on 2026-10-27 |
| uefi-pong | main | 997ae23 | 1046 | 12 | 0/1/0 | Pong firmware; `Platforms/Nothing/pongPkg` has only 11 files, it is the template for mondrianPkg |

### 2.2 /mnt/e/k60-work/references — reference snapshots

| Repository | Branch | HEAD | Files | Purpose |
|---|---|---|---|---|
| AdrenoMetal | main | 73d582f | 110 | Metal backend + Adreno plugin |
| ShengUfs | main | b6fe07b | 35 | Official UFS implementation (`NativeUfs.cpp` 148,723 B) + 12 tests |
| UniXNU | feat/ipados27-gpu-parity | c93e965 | 1077 | Official components (GPU parity branch) |
| UniXNU-pong | latest | e0ee6df | 406 | Same as 2.1 |
| UniXNU-pong-upstream | main | 08c1f94 | 508 | The upstream-ised Pong |
| UniXNU-sheng | main | 1108068 | 521 | Sheng board support (newer than the hackios copy) |
| UniXNU-sheng-upstream | main | 1108068 | 521 | Same as above, same HEAD |
| UniXNU-sm8550-common | main | 2dc650c | 29 | SM8550 shared package; `ShengGmu.c` and friends can be compared for GPU/GMU |
| UniXNU-upstream | main | 7d85ede | 2140 | Official latest; 18 mondrian hits, but **no K60 hardware implementation** |
| darwin-xnu-build | main | 6639065 | 43 | XNU build scripts |
| ios-sweet | main | 45263be | 141 | sweet (SM7325) port baseline |
| ios-sweet-k60 | main | 886101c | 358 | **K60-only**: `xnu/patches/0091-0107`, the touch test bench, `k60install` |
| phk110-port | phk110-port | a7d4575 | 2100 | **Same SoC, other board (OnePlus Ace 2 / PHK110, on device)**, 59 wave documents, the highest density |
| pong-adreno | port/ios18e-native-302 | 5bc6f4c | 118 | Complete Adreno 7-series GPU implementation |
| pong-adreno-metal | main | 418c550 | 106 | The Metal side |
| pong-arm-cpu | main | ac65513 | 6 | CPU bring-up |
| pong-arm-dt-platform | main | 09ecfcf | 5 | ADT platform |
| pong-boot-capture | main | af2c5ca | 4 | Boot capture |
| pong-darwin-boot24 | main | 86d300d | 20 | DarwinBoot24 |
| pong-metal | port/ios18e-native-302 | 0b3b34a | 27 | `NativeBridgeMetalFrontend.mm` 225,616 B |
| pong-power | port/ios18e-native-302 | c117a67 | 38 | **New snapshot**: ADSP/Audio/WCD938x/Backlight/RPMh |
| pong-ram-block | main | eebcdb6 | 8 | RAM disk |
| pong-ufs | port/ios18e-native-302 | 138a9fb | 14 | UFS transport + GPT/three-window |
| pong-unixnu-upstream | main | 1a01c2a | 673 | Upstream-ised |
| pong-usb | port/ios18e-native-302 | 37e0ed4 | 8 | DWC3 register table |
| pong-wifi | port/ios18e-native-302 | 20e1e5b | 14 | **New snapshot**: QCA6490 PCIe/CNSS |
| uefi-pong | main | 997ae23 | 1046 | Same as 2.1 |
| yibiya-uefi-upstream | main | 4a6966b | 1063 | yibiya's uefi upstream |
| yibiya-unixnu-upstream | main | 982e41f | 1486 | yibiya's unixnu upstream; the only K60-related material is device-records and `mondrian_defconfig` |
| yibiya-upstream | upstream-fix | 522c6ea | 732 | **The densest concentration of K60-only assets**: 164 mondrian hits, including `K60-TOUCH-PARAMS.md`, patches `0210-0250` |
| UniXNU-ruby | — | — | **0** | ⚠ **Not a git repository**: the directory holds a single `porting.toml` (246 lines / 15,547 B, `soc = "MT6877"`, `os_profile = "ios-16.7.16-20H392"`, self-described *selects no UniXNU components and does not claim a UniXNU UEFI or format-2 build*). The old wording "empty repository" is wrong: **it has content**, it is just not a build tree and cannot be quoted as a catalog entry |

### 2.3 Two places, same name, different snapshots (confirm which one before quoting)

`pong-power` and `pong-wifi` exist both under `/mnt/e/hackios` and under `/mnt/e/k60-work/references`, **the contents differ, and the references copy is more complete**:

| File | hackios version | references version |
|---|---|---|
| `PongAdsp.cpp` | 33,318 B | 34,547 B |
| `PongAudio.cpp` | 28,254 B | 29,263 B |
| `PongIOAudio2.h` | 22,298 B | 23,857 B |
| `PongWcd938.h` | absent | 6,262 B |
| `PongWifiFirmware.cpp` | absent | 3,984 B |

**This index always quotes the `references/` copy** (branch `port/ios18e-native-302`). Line numbers are valid for that copy only.

## 3. Power / RPMh / SPMI / PMIC

The highest-priority line: touch, audio, WiFi and battery all stall on "does the vote go through".

### 3.1 RPMh RSC and TCS

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-power | `PongPlatformResources.cpp:68` | `IODeviceMemory::withRange(0x17a20000, 0x10000)` — the RSC mapping base | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:79` | `constexpr unsigned ActiveTcs=0xd00+4*0x2a0;` — **uses DRV slot 4**, not 2 | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:123` | `constexpr unsigned b = 0xd00 + 4 * 0x2a0, other = 0xd00 + 3 * 0x2a0;` | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:129-131` | capability check: `caps=rd(0xc); count=(caps>>12)&63; ncpt=(caps>>27)&31;` criterion `((rd(0)>>16)&255)>=3 \|\| count<8 \|\| ncpt<1 \|\| !rd(b+0x18)` → `fail("active TCS4 unavailable")` | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:136` | `return fail("conflicting RPMh transaction");` — submit again before the previous one retired, refused outright | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:138` | `wr(0xd00, rd(0xd00) & ~(1u << 4));` clears the trigger | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:139-143` | **original comment**: `Hardware requirement: clear trigger, read it back, then clear AMC enable and read it back. Clearing both in one posted write violates Nothing's __tcs_set_trigger ordering and can lose the next trigger.` Code: `control=rd(b+0x14)&~(1u<<24); if(!controlWrite(control)\|\|!controlWrite(control&~(1u<<16))) return fail("TCS4 trigger/enable clear not acknowledged");` | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:144-149` | `wr(b+0x1c, 0); wr(0xd08, 1u<<4);` then `while(rd(0xd04)&(1u<<4))` waits for completion | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:150` | writes the vote payload: `wr(b+0x30,0x10108); wr(b+0x34,addr); wr(b+0x38,value);` | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:151-154` | `wr(b+0x10,1); wr(b+0x1c,1);` → read back and verify → `wr(b+0x14,(1u<<16)\|(1u<<24));` trigger | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:96-108` | retireVote completion criterion: `status=rd(ActiveTcs+0x3c)`, `idle=rd(ActiveTcs+0x18)`, `rd(ActiveTcs+0x1c)==1 && rd(ActiveTcs+0x34)==addr && rd(ActiveTcs+0x38)==value`, plus `pendingVote.progressed \|\| (rd(0xd04)&(1u<<4))`; wrap-up `wr(ActiveTcs+0x1c,0); wr(0xd08,1u<<4);` | same SoC, other board |
| pong-power | `PongPlatformResources.cpp:159-169` | exports `extern "C" void pong_rpmh_init(void)` / `extern "C" bool pong_rpmh_vote(uint32_t address, uint32_t value)`; :170-173 `pong_qup5_lock/unlock`; :174 `pong_smmu_lease_lock` | same SoC, other board |
| live FDT | `fdt_dump.txt:4698` | `rsc@17a00000`: `reg=<0x17a00000 0x10000 0x17a10000 0x10000 0x17a20000 0x10000 0x17a30000 0x10000>`, `reg-names=drv-0..drv-3`, **`qcom,drv-id=<2>`** → APPS RSC = **0x17a20000** | measured on this board |
| phk110-port | `wave12-touch-buttons.md:67` | same conclusion: apps_rsc 0x17a00000 + drv-id 2 → 0x17a20000, tcs-offset 0xd00 | same SoC, other board · on device |

⚠ **The most expensive lesson on the K60 side**: the comment in `references/ios-sweet-k60/xnu/patches/0246-k60-touch-skip-rpmh.patch` says
"on this machine not one RSC register can be read: the first TCS read kills the whole machine", and `0248-k60-rsc-address-probe.patch` therefore only does a read-only probe.

**Re-check measured on this board (2026-11-14, full scan of 582 boot directories, script `E:/k60-work/scratch/refmine/rsc_audit3.py`)** —
the "one read kills it" above **holds only for drv-0 (`0x17a00000`)**; drv-2 has long been readable and writable:

| Fact | Evidence (under `E:/k60-work/evidence/`) | Count |
|---|---|---|
| `goodix: RPMh caps=0x800c8104 count=8 ncpt=16 ver=0x20700 tcs4_idle=1` | from `usblog-20261110-191312/console.log:627,629` | **49 boots** |
| `goodix: rails written iovdd=0x42c00 avdd=0x40f00 (ldoc3)` + `rails on (ldoc2=0x42c00, AVDD gpio71=1)` — the TCS4 vote really is issued and accepted | same file `:630-631` | **48 / 49** |
| `RPMh: timeout waiting for the request` | only `usblog-20261110-190459/console.log` (the P-87 round, completion criterion misused IRQ_STATUS) | **1 time** |
| `goodix: chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255` | read in every boot that has the caps line (mutually corroborated by the 71-occurrence statistic in 6.0) | **49 / 49** |
| non-empty panicMarker | `usblog-20261112-204720`, `usblog-20261113-keepctrl`, `-nometal`, `-normalize2`, `-normalize3` (stopReason is `budget` in every one) | **5 / 49**, and the panic comes 50–100 lines after the caps line, `normalize*` are GPU/display experiments |
| `Pong touch: DIAG mapped … rsc=0xfffffff188f59000` | earliest `usblog-20261109-174913` | 142 boots |

**So "RSC is inaccessible" can no longer be treated as a blanket blocker**: APPS RSC (drv-2) has been able to read and write
ACTIVE TCS4 on every boot since 2026-11-10 19:13. The three things still open are in 14.1; **the operational conclusion for the other lines is: only use drv-2's `+0xd00 + 4*0x2a0`,
do not touch drv-0 (`0x17a00000`) or drv-3 (`0x17a30000`)**.

⚠ **Quoting caution**: `goodix: I/O supply on (1.8 V)` appears **not once** in this board's 49 boots — that is the text of the phk110 driver
(`forks-review/hakios-xnu-kernel/drivers/input/hakios.goodix.c:268`), we rewrote it as `rails written …` + `rails on …`.
**Do not treat phk110's log lines as evidence for the K60.**

### 3.2 cmd-db (RPMh resource name → address)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| live FDT | `fdt_dump.txt:58` | `aop_cmd_db_region@80860000`, `compatible=qcom,cmd-db`, `reg=<0 0x80860000 0 0x20000>` | measured on this board |
| uefi-mondrian | `MemoryMapLib.c:14` | `{"aop_cmd_db_region", 0x80860000, 0x00020000, AddMem, MEM_RES, SYS_MEM_CAP, Reserv, WRITE_BACK_XN}` (the header comment at :7 states it was generated by measurement on 2026-10-27) | measured on this board |
| pong-power | `PongAdsp.cpp:44` | `kCmdDb=0x80860000, kCmdDbSize=0x20000` | same SoC, other board |
| pong-power | `PongWcd938.h:34` | `qcom_cmd_db_find(db,0x20000,"smpb10",&resource)` — looks up the B rail by resource name (the WCD's 1.8 V) | same SoC, other board |

⚠ On the K60 side **cmd-db has never been read at runtime** (open item ⑤ in `K60-TOUCH-PARAMS.md`), neither the magic nor the entry layout is verified.

### 3.3 SPMI arbiter (PMIC register access)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| live FDT | `fdt_dump.txt:8106` | `qcom,spmi@c42d000`, `reg-names=cnfg,core,chnls,obsrvr,intr`, `reg=<0xc42d000 0x4000 0xc400000 0x3000 0xc500000 0x400000 0xc440000 0x80000 0xc4c0000 0x10000>` | measured on this board |
| ios-sweet-k60 | `xnu/patches/0101-k60-spmi-arbiter-addresses.patch:7-9` | the old sweet values that were replaced: `KEYS_CORE_PA 0x0c440000` / `KEYS_OBS_PA 0x0e600000` / `KEYS_CNFG_PA 0x0c40a000` | decompiled/inferred |
| ios-sweet-k60 | same file `:12` | the comment quotes the reg table above verbatim and explains that "sweet's constants point at unrelated blocks on this machine, and the keys driver reads garbage or hangs the bus" | measured on this board (quoting live FDT) |
| ios-sweet-k60 | same file `:16-19` | new values: `KEYS_CORE_PA 0x0c400000` / `KEYS_OBS_PA 0x0c440000` / `KEYS_CNFG_PA 0xc42d000` / `KEYS_PON_RT 0x0810` | measured on this board |
| uefi-mondrian | `MemoryMapLib.c:65` | `{"PMIC ARB SPMI", 0x0C400000, 0x2800000, AddDev, MMAP_IO, UNCACHEABLE, MmIO, UNCACHED_UNBUFFERED_XN}` | measured on this board |
| phk110-port | `wave12-touch-buttons.md:80` | taro's SPMI table: cnfg/core/chnls/obsrvr/intr = 0xc42d000 / 0xc400000 / 0xc500000 / 0xc440000 / 0xc4c0000 | same SoC, other board · on device |
| phk110-port | `wave12-touch-buttons.md:175` | on-device log line `buttons_core=0xc400000 buttons_cnfg=0xc42d000 buttons_obs=0xc440000` | same SoC, other board · on device |

**This is the hardest cross-validated entry in the index**: the K60's live FDT, the sweet-k60 patch and the phk110 on-device log agree independently.
But note the other half of the warning in `phk110 wave12:81`: redwood's `core=0xc440000` is **exactly the base of obsrvr** on taro — copying another board lands you in somebody else's block.

### 3.4 PMIC keys / PON

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| live FDT | `fdt_dump.txt:8121` `:8127` `:8133` `:8138` | `pmk8350@0` → `pon_hlos@1300` → `pwrkey` / `resin` | measured on this board |
| phk110-port | `wave12-touch-buttons.md:74-76` | power key = PMK8350 PON (slave 0, peripheral 0x13) KPDPWR_N bit 0x80; volume up = same block RESIN_N bit 0x40; volume down = PM8350 GPIO6 (slave 1, pinctrl@8800, peripheral 0x18d) active low | same SoC, other board · on device |
| ios-sweet-k60 | `0101-...patch:19` | `KEYS_PON_RT 0x0810`, `KEYS_GPIO_RT 0xc110`, `KEYS_NO_APID 0xffff` | measured on this board |

---

## 4. Audio (ADSP / PAS / GLINK / AudioReach / WCD938x / AW882xx)

### 4.1 ADSP PAS and reserved memory

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-power | `PongAdsp.cpp:43` | `kSmem=0x80900000, kSmemSize=0x200000, kMutex=0x1f40000+3*0x1000, kAoss=0xc300000` | same SoC, other board |
| pong-power | `PongAdsp.cpp:44` | `kRscDrv=0x17a20000, kRscTcs=0xd00, kCmdDb=0x80860000, kCmdDbSize=0x20000` | same SoC, other board |
| pong-power | `PongAdsp.cpp:45` | **`kAdspBase=0x85700000, kAdspSize=0x2800000`**, `kDtbBase=0x9e980000, kDtbSize=0x80000` | same SoC, other board |
| pong-power | `PongAdsp.cpp:46` | `kPasAdsp=1, kPasDtb=36, kRemotePid=2, kItemIn=443, kItemOut=429, kItemCrash=423` | same SoC, other board |
| pong-power | `PongAdsp.cpp:319` | `scm(QCOM_SCM_PAS_INIT_IMAGE, qcom_scm_args(2, QCOM_SCM_VAL, QCOM_SCM_RW, 0), pas, phys, 0)` | same SoC, other board |
| pong-power | `PongAdsp.cpp:320-321` | when relocatable, then `QCOM_SCM_PAS_MEM_SETUP(..., base, qcom_mdt_span(&image.mdt))` | same SoC, other board |
| pong-power | `PongAdsp.cpp:537` | `if (qcom_mdt_span(&adsp.mdt)>kAdspSize) fail(StFirmware,-7);` — the firmware span must be smaller than the reserved region | same SoC, other board |
| pong-power | `PongAdsp.cpp:581` `:519-520` | `QCOM_SCM_PAS_AUTH_AND_RESET` / `QCOM_SCM_PAS_SHUTDOWN` | same SoC, other board |
| pong-power | `PongAdsp.cpp:199` | `qcom_smp2p_find_in(&view, "slave-kernel")` | same SoC, other board |
| pong-power | `PongAdsp.cpp:202-204` | AOSS ready check: `rd(gAoss,0)==0x4d41494c` ("MAIL") and `rd(gAoss,0xc)==0xffff` | same SoC, other board |
| **uefi-mondrian** | `MemoryMapLib.c:34` | `{"adsp_region", 0x9FD00000, 0x03100000, ...}` — **different board, different address** from Pong's 0x85700000 | **measured on this board** |
| UniXNU-upstream | `docs/devices/zizhan.md:55` | original text: `ADSP uses 0x9fd00000+0x3100000, versus Pong 0x85700000+0x2800000. SMEM, IPCC, AOSS and cmd-db addresses agree.` — exactly matches the K60 | same SoC, other board · on device |

**Conclusion: the three ADSP facts must change together** — base 0x9fd00000, size 0x3100000, and the DTB location follows adsp_region.
Pong's 0x85700000 is `video_region` on the K60 (see 12.1); copying it writes over the video firmware region.

### 4.2 GLINK / GPR / SMEM

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-power | `QcomGlink.c:104` | `qcom_glink_channel(g, name, intent_size, intent_count, storage, ...)` | same SoC, other board |
| pong-power | `QcomGlink.c:107` | `intent_count > QCOM_GLINK_MAX_LOCAL_INTENTS` returns 0 outright | same SoC, other board |
| pong-power | `QcomGlink.c:4` | comment: the sender leaves 8 bytes so a full FIFO does not look empty, and another 16 bytes for READ_NOTIF | same SoC, other board |
| pong-power | `QcomGlink.c:341-342` | comment: even when the small intent table is filled by idle small packets, a large intent must be kept (graphics commands need a larger intent) | same SoC, other board |
| pong-power | `QcomSmem.c:81` | `header = align_up(ENTRY, p->cacheline), last = rd(smem, p->offset + 16)` — the SMEM entry layout | same SoC, other board |
| pong-power | `ShengGpr.c:12-14` | GPR header layout: word0 = version 3:0 \| header size in words 7:4 \| packet size in bytes 31:8; word1 = dst domain 7:0 \| src domain 15:8 | same SoC, other board |
| pong-power | `PongAdsp.cpp:142-143` | `kickGlink()` raises `QCOM_IPCC_CLIENT_LPASS / QCOM_IPCC_SIGNAL_GLINK_QMP`; `kickSmp2p()` raises `SMP2P` | same SoC, other board |
| live FDT | `fdt_dump.txt:9272` | `ipcc@ed18000` | measured on this board |
| live FDT | `fdt_dump.txt:9281` `:9301` `:9320` `:9327` `:9342` | `remoteproc-adsp@03000000` → `glink-edge` → `pmic_glink_rpmsg` / `qcom,gpr` / `q6prm` | measured on this board |

### 4.3 AudioReach parameter IDs and GPR packing

`references/pong-power/ShengAudioReach.c` (17,656 B) is the only reference that spells out the AudioReach parameter IDs in full:

| Parameter | ID |
|---|---|
| `PARAM_SG_CONFIG` | 0x08001001 |
| `PARAM_CONTAINER_CONFIG` | 0x08001000 |
| `PARAM_MODULE_LIST` / `_PROP` / `_CONN` | 0x08001002 / 0x08001003 / 0x08001004 |
| `PARAM_SG_LIST` / `PROP_SG_PERF` / `_DIRECTION` / `_SCENARIO` | 0x08001005 / 0x0800100E / 0x0800100F / 0x08001010 |
| `PROP_CONT_CAPS` / `_POS` / `_STACK` / `_DOMAIN` / `PROP_PORT_INFO` | 0x08001011 / 12 / 13 / 14 / 15 |
| `PARAM_I2S_INTF` / `PARAM_HW_EP_MF` / `PARAM_FRAME_SIZE_FACTOR` | 0x08001019 / 0x08001017 / 0x08001018 |
| `PARAM_PCM_OUTPUT` / `PARAM_MEDIA_FORMAT` | 0x08001008 / 0x0800100C |
| `PARAM_CODEC_DMA_INTF` / `PARAM_HW_EP_POWER_MODE` | 0x08001063 / 0x08001176 |
| `CONTAINER_GC` / `MEDIA_PCM` | 0x0B001001 / 0x09001000 |

| Repository | File:line | Fact |
|---|---|---|
| pong-power | `ShengAudioReach.c:64` | GPR packing order: `put32(w,0); put32(w,ADSP\|APPS<<8); put32(w,port); put32(w,dst); put32(w,token); put32(w,opcode);` |
| pong-power | `ShengAudioReach.c:126` onwards | exports `ar_open_speaker_device` / `ar_open_playback_stream` / `ar_open_mic_device` / `ar_open_capture_stream` / `ar_config_speaker_device` / `ar_config_mic_device` / `ar_config_playback_stream` |

### 4.4 WCD938x codec

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-power | `PongWcd938.h:34` | cmd-db lookup of `smpb10` (PM8350 S10B feeds the WCD RXTX/buck/IO 1.8 V), then `vote(resource.address+8,7) && vote(resource.address,1800) && vote(resource.address+4,1)` | same SoC, other board |
| pong-power | `PongWcd938.h:76` | MMIO: `va_macro 0x033f0000(0x1000)`, `tx_macro 0x03220000(0x1000)`, `lpass_lpi 0x03440000(0x17000)`, `lpi_slew 0x034da000(0x1000)`, `swr_master 0x033b0000(0x10000)` | same SoC, other board |
| pong-power | `PongWcd938.h:88` | `version=swr.r(0); v17 = version==0x01070000u` — the SoundWire v1.7 criterion | same SoC, other board |
| pong-power | `PongWcd938.h:111` | slave ID match `(id & 0xffffffffffff) == 0x000d01170223` (DTS `reg=<0x0d 0x01170223>`) | same SoC, other board |
| pong-power | `PongWcd938.h:73` | `prmClock(AR_CLK_TX_CORE_MCLK, 19200000)` must be ACKed before touching macro/bus | same SoC, other board |
| pong-power | `PongWcd938.h:20` | clock rate table `{rate, rate==19200000?9600000:19200000}` | same SoC, other board |
| live FDT | `fdt_dump.txt:19556` | `spf_core_platform` → `lpass-cdc` node exists | measured on this board |

SoundWire v1.7 and v2 have different FIFO registers (v1.7: fifoStatus 0x328 / readCommand 0x320 / readFifo 0x334; v2: 0x5050 / 0x5024 / 0x5040),
**whether the K60 is v1.7 or v2 is unverified** — that is the first thing the audio line has to measure.

### 4.5 AW882xx smart PA (K60-only, Pong has none)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| live FDT | `fdt_dump.txt:11228` `:11240` | two nodes, `aw882xx_smartpa@34` and `aw882xx_smartpa@35` (I2C addresses 0x34 / 0x35) | **measured on this board** |
| pong-power | `PongAudio.cpp:29` onwards | the Pong audio stack has no trace of AW882xx (`grep -i aw882` empty) | same SoC, other board |
| **measured on this board (2026-11-14)** | `evidence/audio-probe-j/run1/console.log:214-220` | **the part is now identified: both are AW88261 (chip ID `0x2113`)**. `amp0 addr=0x34 id=0x2113 chip=AW88261 status=0x0000 faults=0x0000 pll=0`, `mask=0xffff ctrl=0x3343 i2s=0x04e8 dbg=0xa003 vbat=0x0263 pvdd=0x0263 temp=0x0019`, `vcal=0x2000 fuse=0x83fd/0x5bf3/0x83fd/0x5bf3`; amp1 likewise (`fuse=0x8009/0x5bf7/0x8009/0x5bf7`); `amp probe done found=2/2 transfers=28 failed=0 timeouts=0 stray=0 recovered=0 gcc_misses=0` | **measured on this board (read-only)** |

The read-only probe's preconditions were measured as well (`console.log:191-213`): the amp-related GPIOs are **1 / 3 / 43 / 52 / 56 / 57 / 63 / 88**; `gcc gpll0 vote=0x00000001 mode=0xe0000005 locked=1`, `gcc vote 0x0 -> 0x1f readback 0x1f`; the halt state of wrap2_core / core_2x / m_ahb / s_ahb / s0 is `0x4220 / 0x4220 / 0x0 / 0x80000002 / 0x4220` respectively with `running=1`; the I2C pads GPIO56/57 were changed from `cfg=0x1` to `0x7`; `se15 fw=0x00000303 proto=3 disabled=0x0 clock=0x11`; `se15 ready config=0x03000021 status=0x0 level=0`; reset amp0=GPIO1 / amp1=GPIO3 released by the probe (`0x1 -> 0x3c0`).
Image `E:/k60-work/artifacts/audio-probe-20261114j/boot.img` sha256 `877D0A9D08AE0BFF591CCB6D470A47EAC46BDFA26A0D0FF4376A711C35723EF2`, serial 6033dbec, `bootAccepted=true`, the capture ended on budget (not a panic). Second boot `bootAccepted=false`, no evidence.

→ **The reference repositories still do not cover the implementation** (Pong only has WCD938x), but the "which chip is it" gap **is closed**:
the audio line lists it in `docs/research/audio/AMPS.md:15-16` as "the only device verification that could be completed before ADSP (AW88261 = 0x2113)",
and `case 0x2113: return "AW88261"` in `drivers/PongAudio/PongAudioPlan.h:129` has now been confirmed on real hardware.
What remains open is **the register sequence / protection strategy**, not the part number.

---

## 5. WiFi / Bluetooth shared radio (QCA6490)

### 5.1 PCIe endpoint and BAR

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-wifi | `PongWifiPci.cpp:117` | endpoint identity: `read32(0) != 0x110317cb \|\| read32(0x2c) != 0x010817cb` → QCA6490 device/subsystem ID (vendor 0x17cb) | same SoC, other board |
| pong-wifi | `PongWifiPci.cpp:120` | BAR criterion: `(bar & 0xfffffff0) == 0x60200000`, `(bar & 1)` clear, `(bar & 6) == 4` (64-bit) | same SoC, other board |
| pong-wifi | `PongWifiPci.cpp:134` | `bar.open(0x60200000, 0x200000)` — BAR0 = 2 MiB | same SoC, other board |
| pong-wifi | `PongWifiPlatform.cpp:344` | second check, failure message `QCA6490 endpoint identity mismatch` | same SoC, other board |
| pong-wifi | `PongWifiPlatform.cpp:339` | comment: the real range is `0x60200000..0x63ffffff`, **not Sheng's 0x60300000** | same SoC, other board |
| pong-wifi | `PongWifiPlatform.cpp:350` | ATU mapping sequence: `atu.w(b,0); atu.w(b+8,0x60200000); atu.w(b+12,0); atu.w(b+16,0x63ffffff); atu.w(b+20,0x60200000); atu.w(b+24,0); atu.w(b+4,0x80000000);` | same SoC, other board |
| pong-wifi | `PongWifiPlatform.cpp:538` | `mapPhys` only allows pa ∈ [0x60200000, 0x60400000) | same SoC, other board |
| UniXNU-pong | `configs/pong-wifi-sm8475.json` | board-level PCI parameters: vendor 0x17CB / device 0x1103 / subsystem_device 264 / BAR0 0x60200000 2 MiB | same SoC, other board |
| live FDT | `fdt_dump.txt:16407` | `pcie@1c00000` | measured on this board |
| live FDT | `fdt_dump.txt:10479` | `cnss-qca6490@b0000000` — **the K60's WiFi is QCA6490, the same part as Pong** | measured on this board |

### 5.2 Power sequencing and XO latch (the pitfall easiest to miss)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-wifi | `PongWifiPlatform.cpp:196` | original comment: `QCA6490 CNSS2: assert XO_CLK before WLAN_EN and keep the latch` | same SoC, other board |
| pong-wifi | `PongWifiPlatform.cpp:177` | comment: the real PCIe ref_clk_src is **RPMH_CXO_CLK**, not just GCC CLKREF_EN | same SoC, other board |
| pong-wifi | `PongWifiPlatform.cpp:71-72` | Nothing's `msm_pinmux_set_mux` uses bit12 to declare an EGPIO-capable pin; **GPIO204 (QCA6490 XO latch) reports PRESENT bit11** | same SoC, other board |
| live FDT | `fdt_dump.txt:1138` `:3613` | `bt_qca6490` node; `cnss_pins` / `cnss_wlan_en_active` pinctrl groups | measured on this board |

### 5.3 Firmware package

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-wifi | `PongWifiFirmware.cpp:15` | firmware path `/pong/firmware/qca6490.pwf` (board name hardcoded, the K60 must change it) | same SoC, other board |
| pong-wifi | `PongWifiFirmware.cpp:60` | exports `pong_wifi_firmware_get(name, &data, &bytes)` | same SoC, other board |
| pong-wifi | `proprietary-files.txt:3-8` | required images: `image/qca6490/{amss.bin, amss20.bin, m3.bin, regdb.bin, bdwlan.*, bdwlang.*}` | same SoC, other board |

⚠ **`PongWifiFirmware.cpp` exists only in the `references/` snapshot** (the hackios copy does not have it), see 2.3.

---

## 6. Touch (GENI SPI / Goodix m11a / TLMM)

All the first-hand ground truth for this board's touch lives in the live FDT and in `yibiya-upstream/docs/plans/K60-TOUCH-PARAMS.md` (267 lines).

### 6.0 Chip identity: Goodix **GT9916R BerlinD** (2026-11-14, three sources agree, closed)

The real-hardware log read the chip identity out directly, it is not an inference:

```
K60S19: bitbang dev_confirm -> OK
goodix: chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255
goodix: touch report at 0x10308, coordinates up to 1440 x 3200
K60S19: bitbang goodix_probe -> OK
Pong touch: Goodix initialization failed; normal UI boot continues
```

| Evidence | File:line | Fact |
|---|---|---|
| measured on this board | `evidence/usblog-20261110-152720/console.log:692-698` | first `device confirm mismatch aa aa aa aa (attempt 0)` → `device confirm OK (0x10000 = 8 x 0xAA)` → reads `chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255`, report address `0x10308`, coordinate ceiling 1440x3200 |
| coverage | 61 boot directories / 71 occurrences | full scan of 2,468 evidence files; the model string is **identical every time** (BERLIN / 9916R / 05.80.02.63 / sensor 255), it is not one-off noise |
| report address stability | 69 times `0x10308`, 1 time `0x10400` | the single exception is `usblog-20261110-174720:703-705`: `goodix: misc candidates +0=0x10174 +12=0x10218 +24=0x10400 +44=0x10308` → `using touch_address=0x10400 (misc+24), alt=0x10308 (misc+44)`, afterwards it settled back on 0x10308 |
| same part (other board) | `references/ruby-bringup/docs/touch-goodix-9916r.md:16-17` | ruby (MT6877) is also **GT9916R BerlinD**, ROM PID `BERLIN` / patch PID `9916R` read from `0x10014` |
| firmware binary | `docs/research/touch/03-reverse-and-device-data.md:42-46` | `goodix_firmware_m11a.bin` header offset 0x08 = `"BERLIN"`, 0x10 = `"9916R"` |

**But identifying the chip ≠ initialising it**: the very next line in the same log is `Pong touch: Goodix initialization failed`; the full scan also holds 5 occurrences of `goodix: firmware-version contains only bus default bytes, no chip response` and 5 of `Pong touch: chip identity unavailable; no /dev/pong-touch`. So the conclusion in 6.4 that "touch is still not fixed" **holds**, it is just that the failure point is not chip identification but the init sequence / power.

### 6.1 Nodes and properties (live FDT, measured on this board)

| `fdt_dump.txt` line | Node/property | Value |
|---|---|---|
| `:10729` | `soc/spi@990000` | `compatible=qcom,spi-geni`, `reg=<0x990000 0x4000>`, `interrupts=<0 0x25d 4>` (GIC SPI 605, level-high), `spi-max-frequency=0x2faf080` (the 50 MHz controller ceiling), `clock-names=se-clk,m-ahb,s-ahb`, `clocks=<0x24 0x5e 0x24 0x86 0x24 0x87>`, `phandle=0x35b` |
| `:10748` | `xiaomi_touch@0` | `compatible="xiaomi,m11a-spi"` (**not `goodix,*`**), `reg=<0>` (CS0), `spi-max-frequency=0xe4e1c0` (15 MHz), `interrupt-parent=0x3c` (TLMM), `interrupts=<0x15 0x2008>` (GPIO 21), `pinctrl-0=0x585`, `pinctrl-1=<0x2f1 0x2f0>` |
| `:10748` | power/GPIO | `goodix,avdd-gpio=<0x3c 0x47 0x0>` (GPIO 71 active high), `goodix,iovdd-name="vdd"`, `vdd-supply=0x301` (**pm8350c_l2 / ldoc2**), `goodix,irq-gpio=<0x3c 0x15 0x2008>`, `goodix,reset-gpio=<0x3c 0x14 0x0>` (GPIO 20, active low), `goodix,irq-flags=0x2` (falling edge) |
| `:10748` | coordinates | `goodix,panel-max-x=0x3840`(14400), `panel-max-y=0x7d00`(32000), `panel-max-w=0xff`, `panel-max-p=0x1000`; `panel=<0x6a3 0x697>` |
| `:10748` | firmware | `goodix,firmware-name=goodix_firmware_m11a`, `goodix,config-name=goodix_cfg_group_m11a`, `touch-expert-array=<2 3 2 2 4 3 3 2 3 3 4 2>` |
| `:1182` | `soc/pinctrl@f000000` | `compatible=qcom,cape-pinctrl`, `reg=<0xf000000 0x1000000>`, `phandle=0x3c` |
| `:727` | `clock-controller@3d90000` | GPUCC (unrelated to touch, listed here for reference) |

Pin groups (`K60-TOUCH-PARAMS.md` agrees with the live FDT):

| Group | phandle | Contents |
|---|---|---|
| `mi_ts_spi_active` | 0x581 | GPIO 16/17/18, function=qup4, drive-strength 6, bias-disable |
| `mi_ts_cs_active` | 0x582 | GPIO 19, qup4, ds 6, pull-up |
| `mi_ts_spi_sleep` / `mi_ts_cs_suspend` | 0x583 / 0x584 | same pins switched back to gpio |
| `mi_ts_active` | 0x585 | GPIO 21, 20, gpio mode, ds 8, pull-up |
| `ts_int_suspend` / `ts_reset_suspend` | 0x2f1 / 0x2f0 | GPIO 21 / 20, ds 2, pull-down |

### 6.2 The 9 ADT properties the driver needs (pong schema, absent from the K60 DT)

| Property | Value | Confidence | Note |
|---|---|---|---|
| `spi-base` | 0x00990000 | high | agrees with the live FDT |
| `tlmm-base` | 0x0f000000 | high | **must be added to `gpio-offset`** to get 0x0f100000 |
| `gcc-base` | 0x00100000 | high | cape GCC, size 0x1f4200 |
| `rsc-base` | 0x17a20000 | high (address) / **accessibility measured** | fill in drv-2, not drv-0; drv-2 is readable and writable (49 boots, see 3.1 / 14.1), **drv-0/drv-3 are off limits** |
| `cmd-db-base` | 0x80860000 | high (address) | never read at runtime |
| `gpio-offset` | 0x00100000 | medium | derived from the pong schema, the K60 DT has no such property |
| `pins` | `<16 17 18 19 21 20>` | high | order = MISO/MOSI/CLK/CS/INT/RESET (**role not confirmed line by line**) |
| `max-x` / `max-y` | 14400 / 32000 raw | medium | the panel is 1440x3200, raw is a factor of 10 larger; unit still to be checked |

Three pitfalls you will hit (original text in `K60-TOUCH-PARAMS.md`):

1. `tlmm-base` and `gpio-offset` are **added**. Writing `tlmm-base=0x0f100000` means `gpio-offset` must be set to 0.
2. Fill `rsc-base` with **0x17a20000** (drv-2), not 0x17a00000 (drv-0); pong's TCS computation `rsc + 0xd00 + reg` takes drv-2 directly as its base.
3. `max-x/max-y` at 14400/32000 are Goodix raw, **not** panel pixels; pong's original 1080/2412 are panel pixels, mixing them shrinks the touch points into the top-left corner.

### 6.3 GENI SPI comparison against a same-SoC, other board

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| phk110-port | `wave12-touch-buttons.md:58` | PHK110's touch: QUPV3 wrap1 **SE4**, controller `0x09900000` size 0x4000, GIC SPI 0x25d=605 level-high, node `/soc/spi@990000/synaptics_tcm_hbp@0` | same SoC, other board · on device |
| phk110-port | same file `:133-137` | TLMM 0x0f100000: MISO=16 / MOSI=17 / CLK=18 / CS=19 (function 1 = qup4), INT=21 input, RESET=20 active low, VDD load switch=97 active high | same SoC, other board · on device |
| phk110-port | same file `:141` | GENI SPI uses FIFO polling, `touch_spi_hz` defaults to 10 MHz | same SoC, other board · on device |
| phk110-port | same file `:106-108` | `drivers/input/hakios.goodix.c` (1538 lines) is a complete model: TLMM direct writes + RPMh voltage setting + GCC vote to enable the GENI clock (DFS preset table) + FIFO polling + 125 Hz INT polling | same SoC, other board · on device |
| QcomGeniSpi | `GeniSpi.c:9-13` | SE init clears interrupts: `SE_GSI_EVENT_EN=0`, then clear the M/S/DMA TX/DMA RX IRQ to all 1 | reference code |

⚠ PHK110's touch chip is a **Synaptics TCM**, the K60 is **Goodix**. Bus/clock/pins can be referenced directly, the protocol layer (v2 header CRC-6, v1 bare frame 0xA5..0x5A) **cannot** be copied.

### 6.4 The 8 patches that already failed on K60 touch (do not walk them again)

All in `references/ios-sweet-k60/xnu/patches/`, the author's conclusion is "touch is still not fixed":

| Patch | What it did | Outcome |
|---|---|---|
| `0240-k60-touch-pins-rpmh` | the full TLMM/GCC/SE/RSC/cmd-db address set + GPIO 16-21/71 + IOVDD ldoc2 1800 mV mode 7 | the header claims drv-2 reads `DRV_ID=0x20700`, but 0246 says the first TCS read kills the machine — **the two contradict each other, cause undetermined** |
| `0241-k60-touch-geni-spi` | GCC vote, halt, RCG, SPI 4 MHz, packing; three gates (vote readback / halt bit31 all clear / root clock not ROOT_OFF) | **stages 3/4/5 never ran on real hardware** |
| `0242-k60-touch-goodix` | Berlin reads `0xf1+4` address, writes `0xf0`; GT9xx 0x8140/0x814e/0x8150 dual ABI | **not a single real-hardware `K60 TOUCH: ID:` log exists in the whole repository** (that prefix really is zero; but the other path `goodix: chip ...` has 71 real-hardware outputs, see 6.0 — the reason this patch failed is not that the chip could not be identified) |
| `0243-k60-touch-hid-thread` | staged stages 1-5, default stage 2 | never reached stage 5 |
| `0244-k60-rpmh-slot-probe` | read-only print of TCS ctrl/enable/status/irqen | read-only, safe |
| `0245-k60-touch-irq-pullup-pins` | IRQ pull-down changed to pull-up | not resolved |
| `0246-k60-touch-skip-rpmh` | adds `k60rpmhoff=1` to **skip the whole RSC vote** | **a bypass is not a fix** (comment: not one RSC register can be read) |
| `0248-k60-rsc-address-probe` | `k60rscprobe=1` read-only probe, reads 0x20000/0x20d00/0x20d14/0x20d1c/0x20d20/0x21000 | read-only, safe |

First on-device parameters (`K60-TOUCH-PARAMS.md` ④): `k60touchstage=4 k60rpmhoff=1 k60touchdelay=8 k60touchhz=4000000`.
**Do not** add `k60rscprobe=1`; **do not** use stage≥2 with `k60rpmhoff=0`.

stage 4's acceptance log (prefix `K60 TOUCH:`): `se4 fw 0x102 version 2 protocol 1 (SPI=1)`, `se4 spi cfg word 0x4 mclk 0x51`,
`se4 status 0x0 fifo 64 words`, `abi berlin selected, axes 14400 x 32000, panel 1440 x 3200`, `stage 4: goodix id ok, abi 1`.
Failure branches: `pins failed` / `clocks not ready stopping before SE` / `abi none: the chip answers neither framing` (suspect IOVDD first).

## 7. Display / backlight

> **Conclusion layer**: `docs/research/display/RESEARCH.md` — the executable conclusions and gap list for panel m11a / DSI / MDP / the 5 power rails. Sections 7.2–7.6 here are its evidence lines; when a conclusion changes, change both sides.

### 7.1 Panel and canvas (K60's own contract)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| yibiya-upstream | `patches/xnu/0210-k60-display-native-canvas.patch:12-16` | original comment: `The panel is 1440 x 3200, DSC video mode, 60 Hz. CoreAnimation takes its canvas from the mode this display publishes; a canvas that is not the panel's own pixel grid -- an iPhone-shaped 1125 x 2436, or the 1170 x 2532 of the 8 Plus class -- makes WindowServer's BoundingPathBitmap assert... So on this board the canvas is the panel` | this board (K60 patch) |
| yibiya-upstream | same file `:22-23` | `#define K60_PANEL_WIDTH 1440` / `#define K60_PANEL_HEIGHT 3200`, tunable `k60_panel` defaults to 1 | this board |
| yibiya-upstream | same file (`k60PanelNative()`) | requires `vinfo.v_width==1440 && vinfo.v_height==3200`, on a hit prints `K60 DISPLAY: fbwidth/fbheight/fbscale refused, the canvas is the panel` | this board |
| UniXNU-upstream | `docs/devices/zizhan.md:104` | same SoC, other board: SimpleFbDxe framebuffer=0xb8000000, **2160x1916**, inherits cont_splash_region — **resolution differs, cannot be applied** | same SoC, other board · on device |
| this board | `fdt_dump.txt:13` | bootargs `msm_drm.dsi_display0=qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd:` → **the device actually enables the m11a panel (phandle 0x6a3)**; `qcom,dsi-default-panel=<0x697>` of `dsi-display-primary` (`:28881`) is the visionox r66451 video panel (`:22521`, **1080x2340**: `timing@0` (`:22562`) `panel-width=0x438`, `panel-height=0x924`), **not the one this machine uses** | measured on this board |
| this board | `fdt_dump.txt:27733-27811` | m11a node: `panel-type="dsi_cmd_mode"`, `bpp=0x18`, `dsi-ctrl-num=0`/`dsi-phy-num=0` (single DSI), `mi,panel-id=<0x4d313141 0x420200>` (`M11AB`+0x02), `brightness-max=0xfff`, `hbm-bl-max=0x7ff`, `bl-inverted-dbv`, `bl-pmic-control-type="bl_ctrl_dcs"`, `platform-reset-gpio=<&tlmm 0 0>` (GPIO 0), `esd-err-irq-gpio=<&tlmm 0x74 0x2008>` (GPIO 116), `reset-sequence=<1 11 0 1 1 11>` | measured on this board |

### 7.2 Panel node (live FDT, measured on this board)

**Decisive evidence: the panel the device actually enables is m11a, not the generic reference panel.** bootargs (`fdt_dump.txt:13`) says `msm_drm.dsi_display0=qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd:`; whereas `qcom,dsi-default-panel=<0x697>` of `dsi-display-primary` (`:28881`) points at the visionox r66451 video panel (`:22521` `qcom,mdss_dsi_visionox_r66451_fhd_plus_video`, **1080x2340**, not 1440x2340). **Writing code against `dsi-default-panel` selects the wrong panel.**

| Property | Value | Line |
|---|---|---|
| `qcom,mdss-dsi-panel-name` | `xiaomi 42 02 0a cmd mode dsc dsi panel` | `:27811` |
| `qcom,mdss-dsi-panel-type` | `dsi_cmd_mode` (**command mode, not video mode**) | `:27810` |
| `qcom,mdss-dsi-bpp` | 0x18 = 24 | `:27807` |
| `qcom,dsi-phy-num` / `qcom,dsi-ctrl-num` | 0 / 0 → **single DSI** (by contrast sharp_qhd is <0 1>/<0 1>) | `:27802-27803` |
| `mi,panel-id` | `<0x4d313141 0x420200>` = ASCII `M11AB` + 0x02 | `:27771` |
| `qcom,mdss-brightness-max-level` / `bl-max-level` / `bl-min-level` | 0xfff / 0xfff / 0x1 | `:27739-27741` |
| `mi,hbm-bl-max-level` | 0x7ff (HDR highlight ceiling, the normal ceiling is 0xfff) | `:27765` |
| `mi,normal-max-brightness-clone` / `mi,max-brightness-clone` | 0x1fff / 0x3fff | `:27769-27770` |
| `qcom,mdss-dsi-bl-pmic-control-type` | `bl_ctrl_dcs` (**backlight goes through DCS commands, not a separate backlight controller**) | `:27742` |
| `qcom,mdss-dsi-bl-inverted-dbv` | DBV inverted | `:27780` |
| `qcom,platform-reset-gpio` | `<&tlmm 0 0>` = **GPIO 0** | `:27738` |
| `mi,esd-err-irq-gpio` | `<&tlmm 0x74 0x2008>` = **GPIO 116**, falling edge | `:27772` |
| `qcom,mdss-dsi-reset-sequence` | `<1 11 0 1 1 11>` (three level/delay ms pairs) | `:27791` |
| TE | `te-using-te-pin` + `te-pin-select=1` + `te-dcs-command=1` + `wr-mem-start=0x2c`/`continue=0x3c`; the TE pin is `qcom,platform-te-gpio=<&tlmm 0x56 0>` of `dsi-display-primary` = **GPIO 86** | `:27783-27788`, `:28884` |
| physical size | `pan-physical-height-dimension=0x609`, `width=0x2b7` (unit 0.1 mm → about 154.5 x 69.5 mm) | `:27789-27790` |
| `qcom,bl-update-flag` | `delay_until_first_frame` (do not write brightness before the first frame) | `:27779` |

### 7.3 Panel timing (live FDT, three modes 60 / 90 / 120)

| timing node | Line | `panel-framerate` | `panel-width` | `panel-height` | `display-topology` | `phy-timings`(14B) | `mdp-transfer-time-us` |
|---|---|---|---|---|---|---|---|
| `timing@0` | `:27813` | 0x3c = **60** | 0x5a0 = 1440 | 0xc80 = 3200 | <2 2 1> | `00270a0a1b250a0b0b0a0204200f` | 0x1c84 = 7300 |
| `timing@1` | `:27910` | 0x5a = **90** | 0x5a0 | 0xc80 | <2 2 1> | `00270a0a1b250a0b0b0a0204200f` | 0x1c84 |
| `timing@2` | `:28007` | 0x78 = **120** | 0x5a0 | 0xc80 | <2 2 1> | `00270a0a1b250a0b0b0a0204200f` | 0x1c84 |

Parameters shared by all three modes (`timing@0`'s `:27890-27907`, same values in the other two): `v-pulse-width=0xe`, `v-front-porch=0x10`, `v-back-porch=0x6`, `h-pulse-width=0xc`, `h-back-porch=0x8`, `h-front-porch=0x8`, `h-sync-skew=0`, `panel-clockrate=0x47868c00` (**1.2 GHz**), `panel-jitter=<5 1>`.
DSC parameters (`:27871-27879`): `block-prediction-enable`, `bit-per-pixel=0x8`, `bit-per-component=0xa`, `slice-per-pkt=0x2`, `slice-width=0x2d0`, `slice-height=0x20`, `scr-version=0x0`, `dsc-version=0x12`, `compression-mode="dsc"`.
Command packets: on-command **1534 B** (`:27889`), off-command 18 B `390000001400022800390000006400021000` (`:27888`), timing-switch-command **98 B and different in all three modes** (`:27885` / `:27982` / `:28079`).

**Only 6 bytes differ between the three modes (packet-by-packet comparison on 2026-11-14, all three are 135 packets / 1534 B)**:

| Packet | Packet | 60 Hz | 90 Hz | 120 Hz | Where it differs |
|---|---|---|---|---|---|
| #19 | `39 c50b0b0b` | `ack`=`00` | `40` | `00` | header byte 4 (index 3), not payload |
| #27 | `15 f455` | `ack`=`40` | `00` | `00` | header (index 3) |
| #51 | `39 3b00180010` | `ack`=`40` | `00` | `00` | header (index 3) |
| #56 | `15 2f` | `2f 02` | `2f 01` | `2f 00` | payload |
| #59 | `15 8b` | `8b 00` | `8b 10` | `8b 00` | payload |
| #64 | `15 df` | `df 21` | `df 20` | `df 20` | payload |

→ **90 Hz is not another init sequence**: the same init only branches on these three DCS parameters. Supporting evidence: timing-switch-command (98 B / 10 packets) also differs only in `2f`/`8b`/`df` across the three modes (60→90 differs by 3 packets, 60→120 by 2); flat-mode on/off (116 B each) also differ only in these three values; `mi,mdss-flat-status-control-lhbm-gamma-cfg` = 60 Hz `00000023 00000021`, 90/120 Hz `00000022 00000020`. **Exactly 6 properties differ** between the three modes: on-command, timing-switch-command, panel-framerate, flat-mode-on/off-command, flat-status-control-lhbm-gamma-cfg.

**Header format (measured; the old description was one byte short and has been corrected)**: the 7-byte header is `<dtype> <last> <vc> <ack> <wait> <dlen_hi> <dlen_lo>` — **wait (the delay in milliseconds) is at 0-based index 4**. In the 135 packets `last` and `vc` are all 0, `ack` (index 3) is `0x40` in 110 of them and `0x00` in 25, and only 2 have a non-zero `wait` (#67 `15 ce01` = 20 ms, #103 `05 1100` = 120 ms). Criterion: the off-command `39 00 00 00 14 00 02 28 00` has `0x14`=20 ms, which corresponds exactly to the XML's `DSITermSequence` `FF 14` (20 ms); if wait were at index 3 this would not explain it.

### 7.4 Panel power chain (live FDT)

`qcom,panel-supply-entries = <0x6a2>` (`:27743`) → `/soc/dsi_panel_pwr_supply_M11a` (`:28938`) with three entries; on top of that the 4 regulators of `dsi-display-primary` (`:28874-28877`) and one GPIO switch.

| Rail | Voltage | Supplied by | Line |
|---|---|---|---|
| `vddio` | 1,800,000 µV (0x1b7740) | `pm8350c_l12` = **rpmh-regulator-ldoc12**, phandle 0x30a, `init-mode=4` | supply-entry@0 `:28942-28951`; regulator `:5224-5231` |
| `vddd` | 1,070,000 µV (0x1053b0) | `display_panel_vddd` (gpio-regulator, **GPIO 66** active high, `regulator-boot-on`) | supply-entry@1 `:28952-28961`; regulator `:28974-28982` |
| `vci` | supply-entry writes 3,000,000 µV (0x2dc6c0); **the ldoc13 node itself is `init-voltage=0x2932e0`=2.7 V, min 2.7 V / max 3.4 V**, the two disagree, the power-up value follows the LDO node | `pm8350c_l13` = **rpmh-regulator-ldoc13**, phandle 0x30b, `init-mode=4` | supply-entry@2 `:28962-28972`; regulator `:5240-5247` (`init-voltage` at `:5245`) |
| `extvdd` | 1,200,000 µV (0x124f80) | `pm8350b_l1` = **rpmh-regulator-ldod1**, phandle 0x30e | `:28875`; regulator `:5282-5289` |
| `avdd` (`display_gpio_regulator@1`) | 5,500,000 µV (0x53ec60) | GPIO **186** (0xba) active high, `ramp-delay=0xe9` (233 µs), `proxy-consumer-enable` | `:28912-28925` |

Timing (supply-entry): `vddio` post-on 0x14=20 ms / post-off 0xa=10 ms, enable-load 0x493e0; `vci` pre-on 0xa=10 ms / post-on 0xf=15 ms.
**3 of these 5 rails are RPMh LDO votes** → the blocking point is **not** "RSC inaccessible" (drv-2 is measured readable and writable, see 3.1 / 14.1), it is "the cmd-db resource addresses and vote parameters for these 3 rails have not been taken from this board yet"; until they are, panel power can only reuse the state the bootloader already turned on.

### 7.5 DSI controller / PHY / MDP base addresses (live FDT)

| Block | Base and length | Key properties | Line |
|---|---|---|---|
| DSI ctrl0 | `0xae94000+0x400`, `0xaf0f000+0x4`, `0xae36000+0x300` | `qcom,dsi-ctrl-hw-v2.6`, `vdda-1p2-supply=0x233`, `interrupts=<4 0>` | `:28107-28120` |
| DSI phy0 | `0xae94400+0xa00`, `0xae94900+0x400`, `0xae94200+0xa0` | `qcom,dsi-phy-v4.3.2`, `pll-label="dsi_pll_5nm"`, `vdda-0p9-supply=0x232`, `platform-regulator-settings=1d1d1d1d1d`, `platform-lane-config=<0xa0a 0xa0a 0xa0a 0xa0a 0x8a8a>` | `:28161-28176` |
| MDP | `0xae00000+0x84000`, `0xaeb0000+0x2008`, `0xaeac000+0x800` | `/soc/qcom,mdss_mdp@ae00000` | `:21793`, `:21958` |

### 7.6 Backlight (K60 goes through DCS; Pong's NT37705 is only a structural reference)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-power | `PongBacklight.cpp:2` | `// Pong NT37705 DCS brightness.` | same SoC, other board |
| pong-power | `PongBacklight.cpp:336` | controller criterion `board.version != 1 \|\| board.base != 0xae94000 \|\| board.span != 0x400` → **backlight controller base 0x0ae94000 (0x400)** | same SoC, other board |
| pong-power | `PongBacklight.cpp:135` `:141` `:321` | DCS packet constants `0x80370002`, `0xa0060052`, `0xc0390003` + `0xff000051 \| (wire<<8)` | same SoC, other board |
| pong-power | `PongBacklight.cpp:171` | `// NT37705 returns DBV most-significant byte first.` | same SoC, other board |
| pong-power | `PongBacklight.cpp:238` | fade: `fadeStart=nowNs(); fadeDuration=(latest & 0xffff)*1000000ULL;` | same SoC, other board |
| pong-power | `PongBacklight.cpp:218` | success log `PongBacklight: NT37705 DCS service ready, level=%u max=%u, readback PASS` | same SoC, other board |

✅ **The K60's panel XML has been found (2026-11-14, correcting this section and 14.6 / 15).** Panel = xiaomi **m11a** (`mi,panel-id` = `M11AB`/0x42/0x02), 1440x3200, DSC, command mode, single DSI, three modes 60/90/120. The vendor XML is at `Device-Binaries/marble/RawFiles/Panel_M11a_42_02_0a_amoled_dsc_cmd.xml` — **it is not at the repository root but in the `marble/` (Xiaomi 13) subdirectory**; the earlier "2,117 files, none match" was a method error: guessing from the root directory and the filename only (never running `git ls-files | grep -i m11a`). Packet-by-packet comparison in 7.7.

### 7.7 K60's vendor panel XML (found and compared packet by packet on 2026-11-14)

| Item | Value |
|---|---|
| Path | `Device-Binaries/marble/RawFiles/Panel_M11a_42_02_0a_amoled_dsc_cmd.xml` |
| Size / lines / sha256 | 4,799 B / 203 lines / `65cd6826a2abcce28db60b7d82ab34aa9fa8ecd2aa82f5fc4f21f9853b4be482` |
| Introduced by commit | `a1501e0c2e642d6ac0d8f52c85af2a67b75a7799` "gts9wifi: Initial support (#202)" (2026-10-04) |
| Repository | `Device-Binaries` HEAD `d3f7cb72` (main); `git ls-files "*/RawFiles/Panel_*.xml"` = **2,117** files, **exactly 1** with `m11a` in the name |
| Why it was not found before | it is not at the repository root but under the `marble/` directory; earlier only the root directory and the filename were guessed, no `git ls-files | grep -i m11a` |

**The XML's static fields agree with the live FDT field by field** (this is the basis for "it is this panel"):

| Field | XML | live FDT (`timing@0`) |
|---|---|---|
| resolution | H=1440 / V=3200 | `panel-width=0x5a0` / `panel-height=0xc80` |
| porch | hfp=8 hbp=8 hsync=12 / vfp=16 vbp=6 vsync=14 | `h-front-porch=0x8` `h-back-porch=0x8` `h-pulse-width=0xc` / `v-front-porch=0x10` `v-back-porch=0x6` `v-pulse-width=0xe` |
| DSC | Major=1 Minor=2 / slice 720x32 / per-pkt 2 (**the XML has no bpp/bpc fields**, `DSIDSC*` stops at per-packet) | `dsc-version=0x12` / `slice-width=0x2d0` `slice-height=0x20` `slice-per-pkt=0x2` / **`bit-per-pixel=0x8` `bit-per-component=0xa` exist only in the DTB** |
| clock | `DSIBitClockFrequency=1200000000` | `panel-clockrate=0x47868c00` = 1,200,000,000 |
| lane | `DSILanes=4` | `lane-0..3-state` all four present |
| panel ID | filename `M11a_42_02_0a` | `mi,panel-id=<0x4d313141 0x420200>` = `M11AB` + 0x42 + 0x02 |

**Packet-by-packet conclusion: same family, different revision, it cannot be used directly as an init string.** The XML's `DSIInitSequence` has 131 lines, 2 of which are `FF <ms>` delays — the DTB folds the delay into **the previous packet's wait byte** (7-byte header `<dtype> <last> <vc> <ack> <wait> <dlen_hi> <dlen_lo>`, wait at 0-based index 4, the length is a 16-bit big-endian at index 5-6; in the 135 packets `ack` is 0x40 in 110 and 0x00 in 25, only 2 have a non-zero `wait` (20 ms after `15 ce01`, 120 ms after `05 1100`)), so merged the XML = **129 packets**. LCS against the 135 packets of live FDT `timing@0`: **125 packets are exactly identical, only 3 substantive differences** (plus 2 that are just the encoding difference of "the delay folded into the previous packet" described above):

| Difference | XML | live FDT |
|---|---|---|
| 3 packets deleted | `39 f055aa520801`, `15 6f02`, `15 d22a` (packets 17–19) | — |
| 9 packets inserted | — | `39 f055aa520801`, `39 d20000000015`, `15 6f05`, `39 d2010000`, `15 6f0e`, `39 d20000101332`, `39 e480030000000000000033`, `15 6f0a`, `39 e4800300100053` (packets 42–50) |
| 1 packet type changed | `39 6f46` (long write) | `15 6f46` (short write) |
| delay encoding, 2 places (not substantive) | `FF 14` / `FF 78` as separate delay lines | folded into the previous packet's wait byte |

Independent support for the delay semantics: the DTB `off-command` = `39 00 00 00 14 00 02 28 00` + `39 00 00 00 64 00 02 10 00`, i.e. wait=20 ms then send `0x28`, wait=100 ms then send `0x10`; the XML's `DSITermSequence` is exactly `05 28 / FF 14 / 05 10 / FF 64`.

All 2,117 XMLs in the repository scored with the same wait-aware LCS (**re-checked 2026-11-14**): first place is still the marble one, **131 lines → 129 packets after merging delays, 125 packets the same as `timing@0`, 3 edit blocks**; second place `nuwa/RawFiles/Panel_M11_42_02_0a_dsc_cmd.xml` (136 lines → 134 packets) has **125 packets the same, 6 edit blocks**. The two tie at 125 packets, everything else has ≤4 packets the same.

Both are **60 Hz revisions**: both match only `timing@0`'s `2f02`/`8b00`/`df21`; against `timing@1`/`timing@2` the identical count drops to 122/123 because those three values differ. → **neither marble nor nuwa can be used directly as an init string**; using one means patching the differences first (marble 3 edit blocks, nuwa 6).

---

## 8. GPU / Adreno

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-adreno | `PongAdrenoRegisters.h:1` | header comment: `Register facts from NothingOSS SM8475 gen7_reg.h. Dword offsets.` | same SoC, other board |
| pong-adreno | `PongAdrenoRegisters.h:3-14` | GMU registers (dword offsets): `GMU_CM3_BOOT_CONFIG 0x1f801`, `GMU_CM3_CFG 0x1f82d`, `GMU_CM3_FW_INIT_RESULT 0x1f81c`, `GMU_CM3_SYSRESET 0x1f800`, `GMU_HFI_CTRL_STATUS 0x1f980`, `GMU_HFI_CTRL_INIT 0x1f986`, `GMU_AHB_FENCE_RANGE_0 0x23b11` | same SoC, other board |
| pong-adreno | `PongAdrenoGmu.c:11` | GMU mapping windows `{0x03d00000,0x40000},{0x03d68000,0x37000},{0x03d50000,0x10000}` | same SoC, other board |
| pong-adreno | `PongAdrenoGmu.c:50` | `if(reg==GEN7_GMU_CM3_FW_INIT_RESULT && (v&0xe00)) return PongGpuIo;` — the firmware init failure bits | same SoC, other board |
| pong-adreno | `PongAdrenoPlatform.cpp:318` `:326` | GPU register base `0x03d00000 + reg*4` | same SoC, other board |
| pong-adreno | `PongAdrenoPlatform.cpp:291` | GPU SMMU base `0x03da0000` | same SoC, other board |
| pong-adreno | `PongAdrenoPlatform.cpp:279` | IOVA table `{0x4000, 0x60000000, 0x60002000, 0x60006000}` (cache/dummy/hfi/logmem) | same SoC, other board |
| pong-adreno | `PongAdrenoPlatform.cpp:207` | comment: shared ASID namespace, reserve 1 for GMU and 2 for GPU, independent of each other | same SoC, other board |
| pong-adreno | `PongAdrenoPlatform.cpp:344` | `map(gcc,0x100000,0x1f4200) && map(rsc,0x17a20000,0x10000) && map(db,0x80860000,0x20000)` — the GPU uses the same window set | same SoC, other board |
| pong-adreno | `PongAdrenoClocks.c:2` `:79` `:96` `:119` | comment: the Cape clock and GDSC facts come from Nothing's `gpucc-waipio.c`; the `qcom,cape-gpucc` DT node; after HFI START the GMU firmware takes over enable/frequency change; the power state lives in a separate `HW_CTRL 0x953c`, **not GDSCR bit31** | same SoC, other board |
| pong-adreno | `PongAdrenoScanout.cpp:43` | `extern "C" void pong_scanout_initialize(address,bytes,stride,width,height)` | same SoC, other board |
| live FDT | `fdt_dump.txt:727` | `clock-controller@3d90000` (GPUCC) | measured on this board |
| live FDT | `fdt_dump.txt:10523` `:10876` | `qupv3_0_geni_se@9c0000` / `qupv3_1_geni_se@ac0000` (unrelated to GPU, listed here for reference) | measured on this board |

⚠ **The clock check at `PongAdrenoPlatform.cpp:181` does not hold on this board**:
`return !parents_ready || !(rd(gcc,0)&0x80000000) || rate!=600000000;` — it hard-requires 600 MHz, while the K60's Adreno goes up to 900 MHz. Copying it makes GPU bring-up fail outright.

---

## 9. Storage (UFS)

> **Conclusion layer**: `docs/research/storage/RESEARCH.md` — the candidate values for UFS PHY / controller / interrupts and "which ones must not be copied across boards". Section 9.1 here is the dual-source cross-validation evidence line.

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-ufs | `PongUfsTransport.cpp:157` | UFS host controller base `0x01d84000` (0x3000) | same SoC, other board |
| pong-ufs | `PongUfsTransport.cpp:190` | APPS SMMU `0x15000000` (0x100000) | same SoC, other board |
| pong-ufs | `PongUfsTransport.cpp:219-238` | init sequence: QUERY power mode → SCSI `0xd0` START STOP UNIT → TEST UNIT READY polling → READ CAPACITY, **requires blockSize==4096** otherwise `unsupported LUN geometry` | same SoC, other board |
| pong-ufs | `PongUfsTransport.cpp:54-55` | LUN0 4K LBA range `0x413248 .. 0x75a40ea` | same SoC, other board |
| pong-ufs | `PongUfsTransport.cpp:240` | ready log `PONG_UFS: transport ready LUN=0 block=4096 blocks=%llu; WRITE(10) FUA=%s; writes stay inside declared SHNGROOT windows` | same SoC, other board |
| pong-ufs | `RootLayout.h:67` | GPT header check `le32(gScratch)!=0x20494645("EFI ") \|\| le32(+4)!=0x54524150("PART") \|\| le32(+84)!=128` | same SoC, other board |
| pong-ufs | `RootLayout.h:72` | partition entry size `0x00010000`, headerBytes ∈ [92, 4096] | same SoC, other board |
| pong-ufs | `RootLayout.h:157` | window magic `0x474e4853` / `0x544f4f52` = `"SHNGROOT"` | same SoC, other board |
| uefi-mondrian | `MemoryMapLib.c:111` | `{"SMMU", 0x15000000, 0x00200000, ...}` — **the K60's SMMU window is 2 MiB, the Pong driver only maps 1 MiB** | **measured on this board** |
| yibiya-upstream | `configs/mondrian_defconfig:28` | `CONFIG_XNU_NATIVE_UFS=y`; `:46` `CONFIG_XNU_OWNER_DATA_VOLUME_UUID="E313398B-D70A-4EB8-9425-4B1A7BE3E1F5"`; `:55` `CONFIG_XNU_PONG_RAMOOPS_CONSOLE=y` | this board |
| UniXNU-upstream | `docs/devices/mondrian-mzyxsl.md:45` (also `:249`) | `board.toml [userdata]` in the official record: **first_lba 53342976 / last_lba 61731583 / lba_bytes 4096**, window OS + Cryptex1,SystemOS | official (fork self-report) |
| ShengUfs | `NativeUfs.cpp` (148,723 B) | official complete implementation, but **hardcoded for SM8550**, cannot be swapped in wholesale; `RootCommands.h` (29,932 B) and the 12 tests under `tests/` are the porting model | official |

### 9.1 Cross-board validation: liuqin (same SM8475, Xiaomi Pad 6 Pro)

`UniXNU-liuqin` is another SM8475 board whose board-level values were verified against its stock firmware and its live FDT, and **they match the K60's own live FDT item by item**, so the entries below rise from "single point" to "two independent sources agree".

| Fact | liuqin provenance | K60 provenance (`fdt_dump.txt` line) |
|---|---|---|
| **UFS PHY base 0x1d80000** (not SM8450's 0x1d87000) | `docs/liuqin-hardware.md:23` (also `board.toml:103`) | `:9577` `/soc/ufsphy_mem@1d80000`, `:9578` `reg=<0x1d80000 0x2000>` |
| UFS PHY compatible `qcom,ufs-phy-qmp-v4-cape` | `docs/liuqin-hardware.md:23` | `:9587` |
| UFS PHY supply vdda-phy / vdda-pll | — | `:9588` `vdda-phy-supply=<0x232>`, `:9589` `vdda-pll-supply=<0x233>`, `:9590` max 0x30188 µA, `:9591` max 0x5c94 µA |
| UFS controller 0x1d84000 (+ ICE 0x1d88000 / HWKM 0x1d90000) | — (liuqin only checks the sector size: `docs/liuqin-hardware.md:4`, 1TB SK Hynix HN8T35DZHKX079, 4096 B logical/physical sector) | `:9593-9596` `reg=<0x1d84000 0x3000 0x1d88000 0x8000 0x1d90000 0x9000>`, `reg-names=ufs_mem,ufs_ice,ufs_ice_hwkm` |
| UFS interrupt GIC SPI 0x109 (265) level high | — | `:9597` `interrupts=<0 0x109 4>` |
| UFS path affinity `prime-mask 0x70` / `silver-mask 0xf`, lanes 2 | — | `:9601-9603` |
| **PMIC family = pm8350 / pm8350b / pm8350c / pm8450 / pmk8350 / pmr735a** (the SM8450 waipio set, **not** the SM8550 one) | `docs/liuqin-hardware.md:22` | `:8121` `pmk8350@0`, `:8535` `pm8350@1`, `:8576` `pm8350c@2`, `:8808` `pm8350b@3`, `:8973` `pmr735a@4`, `:8998` `pmr735b@5`, `:9022` `pm8450@7` |
| ADSP reserved region `0x9fd00000 + 0x3100000` | `docs/liuqin-hardware.md:21` | `MemoryMapLib.c:34` (`{"adsp_region", 0x9FD00000, 0x03100000, ...}`) |
| ramoops `0xa7000000 + 0x400000` | `docs/liuqin-hardware.md:19` | `MemoryMapLib.c:38` |
| xbl_ramdump `0xa6b80000+0x280000` / xbl_sc `0xa6e00000+0x40000` | `docs/liuqin-hardware.md:20` | `MemoryMapLib.c:35-36` |
| ABL splash framebuffer `0xb8000000 + 0x2b00000` (45 MiB) | `docs/liuqin-hardware.md:18` (same value in `board.toml`) | `MemoryMapLib.c:52` Display Reserved |
| UEFI FD window `0xA7000000 + 0x400000` (+ Reserved `0xA7400000+0x200000`) | `docs/liuqin-hardware.md:36` | the K60 uses `0xA7400000 + 0x300000` from `Resources/Configs/mondrian.toml:9-13` — **the K60 moved the FD to avoid ramoops**, different layout but both self-consistent |
| DXE Heap `0xF8000000 + 0x7C00000` | `docs/liuqin-hardware.md:40` | the K60 uses `0xC7000000 + 0x18000000` (`MemoryMapLib.c:83`) — **different board, different value, do not copy either way** |
| shared IMEM `0x146AA000`, `UefiMemUseThreshold 0x1900`, `SecPagePoolCount 0x800`, NumCpus 8 | `docs/liuqin-hardware.md:41/:43` | same-named entries in `ConfigurationMapLib.c` have the same values |

**How to use it**: previously only Pong's controller address (`0x01d84000` at `PongUfsTransport.cpp:157`) was available for the UFS entries; now the PHY base 0x1d80000 and the `qmp-v4-cape` compatible have a second independent confirmation, so the driver can use them directly. Conversely **do not copy DXE Heap / the Kernel reserved region across boards** (liuqin 0xF8000000 vs K60 0xC7000000).

**A lead on the side**: liuqin's panel XML is named `Panel_M81_42_02_0b_dualdsi_dsc_lcd_video.xml` (`docs/liuqin-hardware.md:44`), the same mi naming scheme as the K60's `M11a_42_02_0a` (`<project>_<42>_<02>_<0a/0b>`), so searching for the K60 panel XML can follow that shape.

---

## 10. USB (DWC3)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-usb | `Dwc3Registers.h:9-14` | regions: XHCI 0x0000, GLOBALS 0xC100..0xC6FF, DEVICE 0xC700..0xCBFF, OTG 0xCC00 | same SoC, other board |
| pong-usb | `Dwc3Registers.h:17-22` | `GSBUSCFG0 0xC100`, `GCTL 0xC110`, `GEVTEN 0xC114`, `GSTS 0xC118`, `GSNPSID 0xC120`, `GUID 0xC128` | same SoC, other board |
| pong-usb | `Dwc3Registers.h:87-88` | `GSNPSID_MASK 0xFFFF0000`, `GSNPSID_DWC_USB3 0x55330000` | same SoC, other board |
| uefi-mondrian | `MemoryMapLib.c:108` | `{"USB", 0x0A600000, 0x00200000, AddDev, MMAP_IO, ...}` | **measured on this board** |
| uefi-mondrian | `FdtBlob/Source.txt` | the DTB is compiled from the `tyalie` branch of `sm8450-mainline/linux`, contains `usb-role-switch`, added at line 1003 to fix USB OTG Mode | this board (firmware comment) |
| phk110-port | `wave13-usb-host.md` (216 lines) | the complete Windows → libusb → loader USB gadget `18d1:d00d` toolchain | same SoC, other board · on device |

---

## 11. Battery / launchd

### 11.1 PMIC GLINK battery

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| pong-power | `ShengBattmgr.c:1` | comment: `NothingOSS qti_battery_charger.c standard property IDs; no Xiaomi extensions or charger writes.` | same SoC, other board |
| pong-power | `ShengBattmgr.c:5` | property IDs: `TEMP=12` (deci-C), `CHG_COUNTER=14` | same SoC, other board |
| pong-power | `ShengBattmgr.c:215` | comment: `0xe0004000 + n`: host 0 / DCP 4 / CDP 5 / unknown 7 / Type-C 9 / PD 10 | same SoC, other board |
| pong-power | `ShengBattmgr.c:219` | `case 1: return 0xe0004000u;` (host); `:219-224` the full mapping | same SoC, other board |
| pong-power | `ShengBattmgr.c:70` | request packet `put32(out+12, 0); /* battery 0 */` | same SoC, other board |
| pong-power | `ShengBattmgr.c:55` onwards | exports `sheng_battmgr_init/enable_request/refresh/next/timeout/receive` | same SoC, other board |
| UniXNU-mondrian | `docs/research/battery/RESEARCH.md` | the unlock chain PAS1 → GLINK → PMIC GLINK → battery protocol → IOPMPowerSource, **there is no way around it**; the official power page gives the six-step flow and the unit conversions | official + this project's research |

⚠ `ShengBattmgr.c` states outright "no Xiaomi extensions, no charger writes" — **the K60 is a Xiaomi machine**, so the charger protocol (PD/PPS, Mi Turbo Charge) is very likely different.

### 11.2 launchd / hw.target

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| phk110-port | `wave20-launchd.md` | root-cause chain: libignition, embedded in dyld, calls `sysctlbyname("hw.target")` at startup, `kern_mib.c:502-508` directly does `return EINVAL(22)` when `PEGetTargetName` returns false, and libignition makes launchd exit as soon as it sees an errno that is not 0. `PEGetTargetName` goes through `IOPlatformExpert.cpp:944` → `IODTPlatformExpert`, and fails when the DT root has no `model` property. Two-layer fix: the loader uses the real identity (`xnuloader/mkidentity.sh`) + the kernel gains an `hw_target` boot-arg fallback | same SoC, other board · on device |

## 12. This board's ground truth, collected (quotable directly, highest confidence)

> **Conclusion layer**: `docs/research/memory/RESEARCH.md` — DDR reserved regions, register windows, and the **cross-board boundary** (which values must never be copied across boards). This section is its evidence lines.

Source: `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/Library/MemoryMapLib/MemoryMapLib.c` (generated by measurement on 2026-10-27) + the live FDT of device 6033dbec.

### 12.1 DDR reserved regions (the ones that block other people's code)

| Name | Base | Size | Line |
|---|---|---|---|
| `video_region` | 0x85700000 | 0x00700000 | `MemoryMapLib.c:22` |
| `adsp_region` | **0x9FD00000** | **0x03100000** | `:34` |
| `SMEM` | 0x80900000 | 0x00200000 | `:19` |
| `aop_cmd_db_region` | 0x80860000 | 0x00020000 | `:14` |
| `ramoops` | 0xA7000000 | 0x00400000 | `:38` |
| `ABL Staging` | 0xA8300000 | 0x0FD00000 | `:51` (comment :39-50 explains ABL stops here to place the DTB and splice the initrd, level-2 translation fault when there is no descriptor) |
| `Display Reserved` | 0xB8000000 | 0x02B00000 | `:52` |
| `Kernel` | 0xBB000000 | 0x0C000000 | `:75` |
| `DXE Heap` | 0xC7000000 | 0x18000000 | `:83` (comment :76-82: DarwinBoot wants one contiguous 256 MiB, a 320 MiB heap reports biggest run 0xF0A0000) |
| `XNU High Arena` | 0x900000000 | 0x140000000 | `:94` (comment :85-93: high DDR is at >= 0x800000000, `[0x100000000,0x800000000)` is a hole, only the measured-contiguous 8 GiB is exposed) |

Of these, `adsp_region`, `ramoops`, `xbl_ramdump`/`xbl_sc` and `Display Reserved` have the **same values** in liuqin's (another SM8475 board, Xiaomi Pad 6 Pro) stock firmware, which is cross-board validation, see 9.1. `DXE Heap` and `Kernel` however have **different board, different value**, do not copy them across boards.

### 12.2 Register-region windows

| Name | Base | Size | Line | Relation to the other sections here |
|---|---|---|---|---|
| `QUP` | 0x00800000 | 0x00300000 | `:103` | touch SPI 0x990000 is inside it |
| `USB` | 0x0A600000 | 0x00200000 | `:108` | section 10 |
| `AOSS` | 0x0B000000 | 0x04000000 | `:109` | `kAoss=0xc300000` from 4.1 is inside it |
| `TLMM` | 0x0F000000 | 0x01000000 | `:110` | section 6 gpio |
| `SMMU` | 0x15000000 | 0x00200000 | `:111` | section 9 |
| `APSS_HM` | 0x17000000 | 0x02000000 | `:112` | RSC 0x17a00000 is inside it |
| `PMIC ARB SPMI` | 0x0C400000 | 0x2800000 | `:65` | section 3.3 |

### 12.3 Firmware and boot configuration

| File:line | Fact |
|---|---|
| `MemoryMapLib.c:63` | `UEFI FD 0xA7400000 + 0x300000` (consistent with `Resources/Configs/mondrian.toml:11-13`) |
| `Resources/Configs/mondrian.toml:9` | comment: the K60 UEFI FD was moved to 0xA7400000, ramoops occupies 0xA7000000, conflict avoided |
| `Resources/Configs/mondrian.toml:26-27` | `[boot_image] header_version = 4` (the K60 stock boot.img is v4); `:18-20` kernel gzip + `append_dtb = true` |
| `Platforms/Xiaomi/mondrianPkg/Include/RAW.inc:1-5` | original comment: `the SecParti.cfg and the ~72 Panel_*.xml below are the pong generic display library (Binaries/pong/RawFiles). None match the K60 1440x3200 panel; they are inert today... Before enabling a vendor display driver, replace them with the K60 panel XML extracted from the K60 dispdcbx partition or device tree.` |
| `FdtBlob/Source.txt` | the DTB comes from the `tyalie` branch of `sm8450-mainline/linux`, contains `usb-role-switch`, added at line 1003 to fix USB OTG Mode |
| `mondrian.fdf:114` | `SECTION RAW = mondrianPkg/FdtBlob/sm8475-xiaomi-mondrian.dtb` (`FILE FREEFORM = 25462CDA-221F-47DF-AC1D-259CFAA4E326`, `SECTION UI = "DeviceTreeBlob"`, consumed by `EmbeddedPkg/Drivers/DtPlatformDxe`) → **this board's UEFI runs the mainline-derived DTB compiled into the firmware, not the vendor DTB** |
| `mondrian.dsc:83` | the only source of the memory map: `MemoryMapLib\|mondrianPkg/Library/MemoryMapLib/MemoryMapLib.inf`. To change the memory map, change `MemoryMapLib.c` only |
| `RawFiles/uefiplat.cfg` (**deleted**) | deleted on 2026-10-28 by `43e245ea16b4dfa57c4295739b8fc1eb9d11a0a6` ("mondrian: repo hygiene"); `git grep uefiplat` now has **zero hits** in the whole tree → it neither takes part in the build nor is a source of the memory map. The old snapshot can be recovered: `git show 43e245e^:Platforms/Xiaomi/mondrianPkg/RawFiles/uefiplat.cfg` (81 lines, generated from the live FDT on 2026-10-27), but its `Kernel 0xBB000000+0x10000000`, `DXE Heap 0xCB000000+0x4000000` **differ** from the current `MemoryMapLib.c:75/:83`, **do not quote the old values** |

### 12.4 Frequently used FDT nodes (`fdt_dump.txt` line numbers)

| Line | Node | Purpose |
|---|---|---|
| `:58` | `aop_cmd_db_region@80860000` | cmd-db |
| `:84` | `smem_region@80900000` | SMEM |
| `:727` | `clock-controller@3d90000` | GPUCC |
| `:1138` | `bt_qca6490` | Bluetooth |
| `:1182` | `pinctrl@f000000` | TLMM (phandle 0x3c) |
| `:3613` | `cnss_pins` / `cnss_wlan_en_active` | WiFi power pins |
| `:4698` | `rsc@17a00000` | RPMh RSC |
| `:8106` | `qcom,spmi@c42d000` | SPMI arbiter |
| `:8121` `:8127` | `pmk8350@0` / `pon_hlos@1300` | key PON |
| `:9272` | `ipcc@ed18000` | IPCC |
| `:9281` `:9301` `:9320` `:9327` `:9342` | `remoteproc-adsp@03000000` → `glink-edge` → `pmic_glink_rpmsg` / `qcom,gpr` / `q6prm` | ADSP chain |
| `:10479` | `cnss-qca6490@b0000000` | WiFi |
| `:10523` `:10876` | `qupv3_0_geni_se@9c0000` / `qupv3_1_geni_se@ac0000` | GENI SE |
| `:10729` | `spi@990000` | touch SPI |
| `:10748` | `xiaomi_touch@0` | the touch device itself |
| `:10774` | `i2c@994000` (`fsa4480@42`, `eusb2_repeater@4f`) | USB Type-C switch |
| `:11228` `:11240` | `aw882xx_smartpa@34` / `@35` | Smart PA |
| `:16407` | `pcie@1c00000` | WiFi PCIe |
| `:19556` | `spf_core_platform` → `lpass-cdc` | audio codec |
| `:21793` `:21958` | `qcom,mdss_mdp@ae00000` (reg 0xae00000+0x84000 etc.) | display MDP |
| `:22033` | `qcom,mdss_dsi_sharp_qhd_plus_dsc_cmd` (phandle 0x6a4) | generic reference panel, **this is what yibiya's 120Hz document copied** |
| `:22521` | `qcom,mdss_dsi_visionox_r66451_fhd_plus_video` (phandle 0x697) | `dsi-default-panel` points at it, **this machine does not enable it** |
| `:27733` | `qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd` (phandle 0x6a3) | **the K60's actual panel**, see 7.2–7.5 |
| `:28107` `:28161` | `mdss_dsi_ctrl0@ae94000` / `mdss_dsi_phy0@ae94900` | DSI controller / PHY |
| `:28872` | `qcom,dsi-display-primary` | the binding point between panel and regulator/TE |
| `:28938` | `dsi_panel_pwr_supply_M11a` | the panel's three supply entries |
| `:28912` | `display_gpio_regulator@1` (avdd, GPIO 186) | panel avdd switch |

---

### 12.5 Structural difference between the two DTBs: the one compiled into the firmware vs the one measured from the device (2026-11-14)

This board has **two** DTBs with different purposes; mixing them yields wrong conclusions:

| | `FdtBlob/sm8475-xiaomi-mondrian.dtb` (compiled into the firmware) | `live-6033dbec-fdt.dtb` (measured from the device) |
|---|---|---|
| Location | `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/FdtBlob/` | `/mnt/e/k60-work/reports/` |
| Bytes / sha256 | 480,692 / `d09f4f10bb84d0e5481433b61bc969ea31b793ead394da18a5363d2e9d4b655c` | 919,210 / see the path mapping in 1.1 |
| Source | `sm8450-mainline/linux` `tyalie` branch + `usb-role-switch` patch | the vendor DTB ABL hands over on `fastboot boot` |
| Node count | **3,034** | **4,206** |
| regions with reg under `/reserved-memory` | 36 | 38 |
| direct children of `mdss@ae00000` | **4** | **34** |
| of which DSI panel nodes | **0** | **30** |

Parsing method (`fdt_dump.txt` **cannot** be used for byte-by-byte comparison, it truncates long hex strings): pure-Python FDT parser `/mnt/e/k60-work/scratch/refmine/treeparse.py`, `parse(fn) -> (data, nodes, props)`. The key points: the first 10 BE u32 of the header are magic, totalsize, **off_struct**, **off_strings**, off_rsv, version, last_comp, bootcpuid, **size_strings**, **size_struct**; after BEGIN_NODE the name and after a PROP value both need 4-byte alignment.

Three conclusions:

1. **The reserved-region table is the same in both trees**: the 36 same-named regions have **identical address and size item by item**, not one "same name, different address". The live side only has two extra entries filled in at runtime: `ramoops@0xa7000000` (0xA7000000+0x400000) and `splash_region` (0xB8000000+0x2B00000); in the in-tree DTB `ramoops_region`'s `alloc-ranges` is a dynamic allocation of all 0s/all Fs. → For quoting reserved regions the two trees are interchangeable, but **if you need a hardcoded address, use the live side**.
2. **Panel information exists only on the live side**: the in-tree DTB's `mdss` has only 4 direct children (`qcom,platform-supply-entries`, `qcom,sde-dspp-blocks`, `qcom,sde-sspp-dma-blocks`, `qcom,sde-sspp-vig-blocks`), **not a single panel**; of the live side's 34 direct children, 30 are `qcom,mdss_dsi_*` (including this board's `qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd`, plus the l1/l2s/l18/l3s/m16t, r66451 and sim/dual_sim families). → **Do not count on the in-tree DTB for display work**; m11a's init string can only come from the live DTB or from `dispdcbx` (7.7).
3. **`/chosen` differs only in runtime fields**: in-tree it only has `bootargs`/`phandle`/`stdout-path`, live adds `kaslr-seed`, `linux,initrd-start`, `linux,initrd-end`; on both sides the `bootargs` prefix is **exactly the same**. → The in-tree DTB is the live one with "panels and runtime fill-in removed", which is consistent with the mainline origin stated in `Source.txt`.

Reproduction scripts (all under `/mnt/e/k60-work/scratch/refmine/`): `treeparse.py` (the parser), `resmem.py` (print reserved regions by address), `dtbdiff.py` (set difference of the reserved regions of the two trees + mdss children), `mdss_count.py` (the counts in the table above).

---

## 13. Official records (`UniXNU`'s registry + the device pages in `references/UniXNU-upstream`, trustworthy but needing discrimination)

| Repository | File:line | Fact | Confidence |
|---|---|---|---|
| UniXNU | `devices.toml:1585-1598` | `[[device]] name=mondrian repository=Emilelu/UniXNU-mondrian format=2 revision=c39ff292... board=mondrian soc=SM8475 os_profile=ipados-16.6.1-20G81 components=[ArmDTPlatform,ArmCpu,XnuPrelink,PongUfs] record_state=available`; there are 3 more fork records (mondrian-mzyxsl :1600, mondrian-wohusaixing :1616, mondrian-xtom0706 :1631) | official (fork self-report) |
| UniXNU-upstream | `docs/devices/mondrian.md` | only a 7-line hub page: links to `Emilelu/UniXNU-mondrian`, requires porting.toml to be filled in before subsystem records are published; the only conclusion sentence is `Emilelu/UniXNU-mondrian/storage: implemented work needs evidence` (**contradicts the ZxbMsl page's storage=planned**) | official |
| UniXNU-upstream | `docs/devices/mondrian-zxbmsl160918.md:13-27` | status table (**self-reported by the ZxbMsl160918 fork**): Configuration=implemented, Firmware and boot=device-verified, CPU and interrupts=implemented, Memory and DMA=implemented, **Storage/Display/Input/GPU/Network/Audio/Power all planned**, Image assembly=host-verified, Diagnostics=device-verified | official |
| UniXNU-upstream | `docs/devices/mondrian-zxbmsl160918.md:102` | original device evidence: `Darwin 24 loader boots the board every time: green bar from Entry.S, then the upstream probe's blue and magenta bars at the kernel entry and just before the MMU comes on.` Command `scripts/k60-device.sh boot /mnt/d/Android/k60-ios/boot-darwin24-bc8.img`, revision `d2af811a...` | official (fork self-report, on device) |
| UniXNU-upstream | `docs/devices/mondrian-mzyxsl.md:37-46` | the four-layer merge order profiles/arch/arm64 → `soc.toml` of **UniXNU-sm8475-common** → OS profile → `board.toml`; five pinned feeds (xnu 8796.141.3=1b191cb5 and so on); OS profile takes iPad7,1/16.6.1/20G81 (chip 32785=0x8011, board 12); `board.toml [userdata]` first_lba 53342976 / last_lba 61731583 / lba_bytes 4096; patches/xnu/series 98 entries | official (fork self-report) |
| UniXNU-upstream | `docs/devices/mondrian-mzyxsl.md:107-111` | three hard facts: ① the loader only installs the `UniXNULoader` protocol in RAM and restores on unload, **it writes no firmware variable and no partition** (the premise that fastboot boot is read-only bring-up); ② DarwinBoot must run at EL1 (`DarwinCurrentEl()!=4` means `EFI_UNSUPPORTED`), a payload started at EL2 never reaches XNU; ③ the green bar is the trampoline, not the kernel | official (fork self-report) |
| UniXNU-upstream | `docs/devices/zizhan.md:55` `:104` `:147-153` | same SoC, already booted: ADSP 0x9fd00000+0x3100000 differs from Pong; SimpleFbDxe framebuffer 0xb8000000 **2160x1916**; SM8475 four A510 + three A710 + one X2, GICv3, 19.2 MHz timer, PSCI; `PONG_ADT_CLUSTERS=1`; `pong_fast_pri=47、pong_fast_cpu=7`; `ml-timeout-lock-panic-scale=40`, `interrupt-masked-debug-mode=1` | same SoC, other board · on device |
| UniXNU | `kits/` | officially only 6 kits: AdrenoFirmware, AdrenoPM4, AirNir, ArmSmmu4K, VerifiedRoot, XnuPrelink — **no audio/touch/WiFi kit** | official |
| yibiya-unixnu-upstream | `docs/devices/mondrian*.md` | in the upstream-ised repository the K60-related material is only device records and `pong-driver/configs/mondrian_defconfig`, **no hardware implementation** | official |

---

## 14. Known contradictions and pitfalls (copying them breaks things)

### 14.1 RSC "readable" and "one read kills it" contradict each other (the most expensive entry)

- The header of `references/ios-sweet-k60/xnu/patches/0240-k60-touch-pins-rpmh.patch` claims that on 2026-10-31 it read `DRV_ID=0x20700` on drv-2.
- The comment in `0246-k60-touch-skip-rpmh.patch` from the same batch says: **"on this machine not one RSC register can be read: the first TCS read kills the whole machine"**, and it added `k60rpmhoff=1` to skip the whole thing.
- `0248-k60-rsc-address-probe.patch` therefore only does a read-only probe (`k60rscprobe=1`). **Its comment gives the exact scope of the contradiction** (`:30-33`):
  `0x17a00000` (drv-0) gives an external abort on the first read, `0x17a30000` (drv-3) hangs when read, so only drv-2 in the middle is probed.

**Re-check by measurement on 2026-11-14** (full scan of 582 boot directories, script `E:/k60-work/scratch/refmine/rsc_audit3.py`, detail table in 3.1):

| Observation | Number |
|---|---|
| boots with `goodix: RPMh caps=` | 49 |
| of which the TCS4 vote was accepted (printed `rails on (ldoc2=0x42c00…)`) | 48 |
| of which `RPMh: timeout waiting` | 1 (`usblog-20261110-190459`, the round with the wrong IRQ_STATUS criterion in P-87) |
| of which the panicMarker is non-empty | 5 (`normalize*` / `keepctrl` / `nometal`; stopReason is `budget` in every one, the panic comes 50–100 lines after the caps line) |
| read `goodix: chip "BERLIN" … "9916R"` | 49 / 49 |
| the `k60rscprobe` read-only probe actually ran | **0 times** (not one `K60 TOUCH: rsc probe` line in all 582 boots) |

**Conclusion (replacing the old conclusion "root cause undetermined, the biggest single blocker")**:
1. **`0x17a20000` (drv-2 / APPS RSC) is readable and writable**: since `usblog-20261110-191312` (2026-11-10 19:13), every boot reads
   `caps=0x800c8104 count=8 ncpt=16 ver=0x20700 tcs4_idle=1`, and the ACTIVE TCS4 vote succeeds 48/49 times.
2. **"One read kills it" holds only for drv-0 (`0x17a00000`)**; drv-3 (`0x17a30000`) also hangs according to the comment in 0248 — this is **not** RSC being wholly inaccessible.
3. **Still undetermined**: what differed in the fatal experiment on drv-0 / drv-3 (window size? wrong drv? or `ml_io_map` returned 0 at the time and caused a null pointer dereference —
   HR-01 records a misdiagnosis of that same kind) **left no log**: `k60rscprobe` appears 0 times in 582 boots, so this **cannot be closed with the existing evidence**,
   and using it means redoing a read-only probe with logging (on drv-0/drv-3 only, and flushing the address to disk first).
4. Two problems that used to be filed under this one **have nothing to do with RSC**: the `0x10308` frame area is still static (touch checklist item 6 FAIL, SPI is proven working);
   the 5 panics are all in the GPU/display `normalize*` experiments, with no temporal correlation to RSC access.

**Operational conclusion for the other lines**: the RPMh path for touch IOVDD (pm8350c ldoc2) **has been proven to work by measurement**, there is no need to wait for "RSC to be unlocked";
but **only use drv-2's `+0xd00 + 4*0x2a0` (ACTIVE TCS4)**, do not touch drv-0/drv-3. Audio ADSP LCX/LMX, GPU and WiFi ref_clk
use their own RSC/BCM votes and still need to be verified separately (this table only proves "this RSC block can be read and written", it does not prove those rails' vote parameters are right).

### 14.2 ADSP base address differs from Pong

Pong `PongAdsp.cpp:45` uses `0x85700000`; the K60's `0x85700000` is **video_region** (`MemoryMapLib.c:22`), ADSP is at **0x9FD00000 + 0x3100000** (`:34`).
UniXNU-upstream's zizhan device record gives the same conclusion (`docs/devices/zizhan.md:55`). **Copying Pong writes the ADSP firmware into the video firmware region.**

### 14.3 GPU clock check hardcoded to 600 MHz

`pong-adreno/PongAdrenoPlatform.cpp:181`: `return !parents_ready || !(rd(gcc,0)&0x80000000) || rate!=600000000;`
The K60's Adreno goes up to 900 MHz, so this line makes GPU bring-up fail outright. It must be changed to read this board's OPP table.

### 14.4 Two versions of the WiFi BAR range

Comment at `pong-wifi/PongWifiPlatform.cpp:339`: the real range is `0x60200000..0x63ffffff`, **not Sheng's 0x60300000**; `mapPhys` at `:538` also only lets through `[0x60200000, 0x60400000)`.
When quoting, always confirm you are using the newer references snapshot (see 2.3).

### 14.5 pong's TCS slot is 4, not 2

`PongPlatformResources.cpp:79` uses `0xd00+4*0x2a0` (DRV slot 4), while the live FDT declares `qcom,drv-id=<2>`.
The two do not conflict (drv-id is this core's DRV, slot 4 is the TCS number used inside that DRV), but **copying them mixed up computes the address wrong**.

### 14.6 Pong's panel library does not match K60 — but K60's own XML is in Device-Binaries (corrected)

The original text of `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/Include/RAW.inc:1-5` says the roughly 72 `Panel_*.xml` are all pong's and none is the K60's 1440x3200 panel — **that entry holds for that pong library**.

**Correction 2026-11-14**: `Device-Binaries` **does** have the K60's m11a XML, it is just not at the repository root but under `marble/RawFiles/`: `Panel_M11a_42_02_0a_amoled_dsc_cmd.xml` (4,799 B / 203 lines / sha256 `65cd6826a2abcce28db60b7d82ab34aa9fa8ecd2aa82f5fc4f21f9853b4be482`, introduced by commit `a1501e0c`, 2026-10-04). The repository holds **2,117** `Panel_*.xml` in total, **exactly 1** with `m11a` in the name. The earlier "2,117 files, none match" was a **method error**: only the root directory and the filename were guessed, no `git ls-files | grep -i m11a`. Packet-by-packet comparison in 7.7 (marble 131 lines, 129 packets after merging delays, 3 edit blocks; nuwa 136 lines, 134 packets, 6 edit blocks; both are only 60 Hz revisions).

### 14.7 yibiya's 120Hz document quotes the generic Sharp panel, not K60's m11a

The timing table in `references/yibiya-upstream/docs/plans/K60-120HZ-PLAN.md` was read from the `qcom,mdss_dsi_sharp_qhd_cmd` node of `D:\Android\k60-ios\dtb\dtbo_a_fdt15.dtb`. After checking every value it is confirmed: what it quotes is exactly the `qcom,mdss_dsi_sharp_qhd_plus_dsc_cmd` at `fdt_dump.txt:22033` in the live FDT (phandle 0x6a4, panel-name `Sharp qhd cmd mode dsi panel`).

| Item | yibiya document / sharp_qhd node | **live FDT's m11a node (this machine's active panel)** |
|---|---|---|
| modes | 2 modes (120 / 60) | **3 modes (60 / 90 / 120)** |
| panel-width / height | 0x2d0=720 / 0xc30=3120 (after DSC compression) | **0x5a0=1440 / 0xc80=3200 (uncompressed)** |
| dsc-slice-width / height | 0x168=360 / 0x8 | **0x2d0=720 / 0x20=32** |
| dsc bit-per-component | 0x8 | **0xa** |
| h-front-porch / v-front-porch | 0x48=72 / 0x27=39 | **0x8 / 0x10** |
| mdp-transfer-time-us | 0x1efd=7933 | **0x1c84=7300** |
| display-topology | <2 2 **2**> | <2 2 **1**> |
| single/dual DSI | dual (`dsi-ctrl-num=<0 1>`) | **single (`dsi-ctrl-num=0`)** |

**Conclusion: the 120Hz plan's numbers cannot be moved over directly.** Doing 120Hz requires the m11a node's `timing@2` (`:28007`) and its 98-byte `timing-switch-command` (`:28079`), not the sharp node's 68-byte command.

### 14.8 Toolchain gaps

- This machine **has no dtc** (`command -v dtc` is empty), **no fdtdump**, and Python **has no libfdt** (`import fdt` → ModuleNotFoundError).
- `python3` is the **Windows-side interpreter**: it cannot read `/mnt/e/...` (FileNotFoundError), you must write `E:/...` or `cd` to `/mnt/e` first and then use relative paths.
- **`research-gate.py:34` is still `REPO = '/mnt/e/hackios/UniXNU-mondrian'`** (measured on `origin/main` = `90d8271` on 2026-11-14). Run it in any worktree and it validates the main checkout's `SOURCES.toml` (32 entries), not the 50 this tree has after appending. Self-checks on this line always run a copy "copied to scratch with only `REPO` swapped to this tree's path", never touching the script in the repository (iron rule ⑧).
- `check-docs.py:24` on `origin/main` **has already been changed to self-locate** (`REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`), so it reads whichever tree it is run in.
- **Correction (2026-11-14)**: this used to say "`research-gate.py:88` does not pass `verbose`, so problems never print" — **that is wrong**, the default of `def check(verbose=True)` is True (`research-gate.py:38`), so problems do print. That conclusion is withdrawn, and the corresponding patch is withdrawn too (see section 16).
- The commit that fixed all 9 scripts in one go and added `scripts/check-repo-paths.py` against regressions is **`39a783c`** (`fix(scripts): judge the tree a gate lives in, and gate the pattern (P-183)`); it exists only on `feat/audio-merge`, **it has not reached main**.

---

## 15. Coverage gaps (what the next person should dig into)

| Gap | Impact | Suggested action |
|---|---|---|
| ~~**AW882xx smart PA has no reference implementation**~~ **part identified (2026-11-14)** | audio line (K60-only) | both are **AW88261 (0x2113)**, the real-hardware read-only readings are in 4.5. What remains is **the register sequence and protection strategy** (no datasheet). ~~Look for aw882xx firmware in `Device-Binaries`~~ **disproven**: `git ls-files | grep -ci aw88` = 0 in that repository, and zero bdwlan/amss/.pwf |
| ~~**K60 panel XML not extracted**~~ **closed (2026-11-14)** | display/backlight | `Device-Binaries/marble/RawFiles/Panel_M11a_42_02_0a_amoled_dsc_cmd.xml` (sha256 `65cd6826…`) is the m11a vendor XML, its static fields agree with the live FDT item by item; but the init sequence is **same family, different revision** (129 packets vs 135, LCS 125 packets the same, 3 edit blocks), so using it means patching the differences first. Details in 7.7 and `display/RESEARCH.md` 1.1 |
| ~~**purpose of m11a's 90Hz mode unknown**~~ **narrowed (2026-11-14)** | display | the three modes share one init, **only 6 bytes differ** (the three DCS parameters `2f`/`8b`/`df` + 3 header bytes, see 7.3) → 90 Hz costs no extra driver work, it just means selecting `timing@1`. On the device side (rerun on 2026-11-14 with `scratch/refmine/fps_boots.py`; the evidence directory only grows, so the numbers grow with capture): of 494 `console.log`, 453 print the panel line, **only 60 Hz (180 times) and 120 Hz (273 times)**, the string ` 90 Hz` has **0 hits** across the whole evidence directory → our own bring-up has never selected `timing@1`. What remains is the product decision "whether to expose it", not an evidence gap |
| **3 of the panel's 5 power rails are RPMh LDOs** | display/power | vddio=ldoc12, vci=ldoc13, extvdd=ldod1. **The blocking point has been corrected**: it is not RSC being inaccessible (drv-2 is measured readable and writable, see 3.1 / 14.1), it is that the cmd-db resource addresses and vote parameters of these 3 rails have not been taken on this board; until they are, only the bootloader state can be reused |
| **K60 firmware package for QCA6490 not located** | WiFi/BT | Pong uses `/pong/firmware/qca6490.pwf`; the K60 needs `amss.bin/m3.bin/bdwlan.*` extracted from the `vendor` partition. **Added 2026-11-14: none of the reference repositories has these files** — `git ls-files` in `Device-Binaries` has 0 hits for bdwlan/amss/.pwf; `QcaBluetooth` is a pure source repository (46 tracked files, HEAD `986d631`, the only firmware-related item is `shim/linux/firmware.h`). So they can only be taken from the device partitions, stop digging through the reference repositories |
| ~~**`Device-Binaries` 698 MB not systematically mined**~~ **surveyed (2026-11-14)** | everything | 651 MB / 9,707 files / **78 model directories** all classified (model → `Build/<Family>`): Palima=b4q/marble/pong/senna_a/senna_bc, Waipio=gts8p/ingres/r0q, Netrani=garnet, Kailua=aston/b5q/dm2q/gts9wifi/nuwa/nx729j/qrd8550/salami, Pakala=annibale/dodge/pagani/onyx, the rest are SM8250/SM8150/SM8350/SDM845 and other old platforms. **No SM8475/taro model at all** → it cannot give this board's UEFI a same-SoC reference; the only usable output is `RawFiles` (panel XML, see 7.7) and the cross-board layout comparison (see section 3 of memory/RESEARCH.md). **Not one** of the 74 `uefiplat.cfg` contains the K60's `0xC7000000` (DXE Heap) or `0x85700000` (video_region) |
| ~~**root cause of RSC accessibility undetermined**~~ **narrowed (2026-11-14)** | everything power-related | drv-2 (`0x17a20000`) is **measured readable and writable**: 49 boots read `caps=0x800c8104`, the ACTIVE TCS4 vote succeeds 48/49 (3.1 / 14.1). "One read kills it" holds only for drv-0 (`0x17a00000`) and drv-3 (`0x17a30000`), and those two experiments **left no log** (`k60rscprobe` 0 times in 582 boots). What remains is "do not touch drv-0/drv-3", not a blanket blocker |
| ~~**Goodix chip model unconfirmed**~~ **closed (2026-11-14)** | touch | the real-hardware log read `goodix: chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255` 71 times (61 boot directories, identical model string every time), three sources agree → **GT9916R BerlinD**, see 6.0. What is still missing is the root cause of the init failure, not the model |
| **`UniXNU-ruby` is not an empty repository, but it is not a git repository** (corrected 2026-11-14) | documentation error | `references/UniXNU-ruby/` holds only a `porting.toml` (246 lines / 15,547 B, `soc = "MT6877"`, `os_profile = "ios-16.7.16-20H392"`, self-described *selects no UniXNU components*). It **has content**, it is just not a git repository and not a build tree — the original wording "empty repository" is wrong |

---

## 16. Machine-readable part

The human-readable facts in this file have been synchronised into **21 new `required` entries** of `SOURCES.toml` (appended 2026-11-14; the last 3 are real-hardware logs):

| Subsystem | Change | Entries |
|---|---|---|
| `power` | **new** section (RSC/TCS, SPMI, cmd-db, live FDT); **new measured RSC accessibility logs** (3.1 / 14.1) | 5 |
| `touch` | added the real-hardware log of the K60 chip identity (6.0) | 1 |
| `display` | **new** section (panel canvas contract, 120Hz reference panel timing, DCS backlight, **m11a panel and power live FDT**) | 4 |
| `usb` | **new** section (DWC3 offsets, eUSB2 PHY, Type-C mux) | 3 |
| `bluetooth` | **new** section (QCA6490 route, the K60's BT node) | 2 |
| `audio` | added the AudioReach parameter IDs, GLINK intent constraints, ADSP reserved region; **new real-hardware read-only readings of AW88261** (4.5) | 4 |
| `wifi` | added PCIe endpoint identification, the K60 cnss node | 2 |

After appending, the whole file has 11 subsystems and **53** `required` entries (originally 7 subsystems, 32 entries). How to check:

```bash
python3 scripts/research-gate.py        # verify every path exists, examined is non-empty, finding >= 20 characters
```

**Path rule (read this before writing a `path`)**: the gate only tries two resolutions —
① `os.path.join(REPO, path)` (REPO is this repository, e.g. `docs/research/...`);
② `os.path.join('/mnt/e/k60-work', path)` (e.g. `references/...`, `reports/...`).
So `path` **cannot be `E:/hackios/...`**. The reason `E:/k60-work/reports/live-6033dbec-fdt.dtb` works as a `path` in this index is that it is also `reports/live-6033dbec-fdt.dtb` (fallback ② hits).

Two repositories fall outside those two fallbacks, they **cannot enter the gate** and can only be recorded as facts in this file's body (a known structural limitation):
- `E:/hackios/QcaBluetooth` (the only copy of the Bluetooth implementation) — see section 5;
- `E:/hackios/UniXNU-liuqin` (Xiaomi Pad 6 Pro, same SM8475) — see 2.1 and 9.1.
**Handling of the soft blocker (2026-11-14)**: the Lead has decided the Lead side will add a third fallback prefix or a `K60_REPO` environment-variable override; this line, per iron rule ⑧, **does not change the gate itself**; the limitation is also written into the file-header comment of `SOURCES.toml` (that is where whoever writes a `path` looks, see this round's commit).

**Both gate patches have been withdrawn (2026-11-14)**: `docs/research/evidence/gate-repo-switch.diff` and `gate-repo-switch-lead.diff` have been deleted, and the registration lines in `evidence/README.md` removed with them. The Lead's decision is "the hardcoded REPO has already been solved uniformly on main by the USB line, these two patches are not adopted". The check result **only holds half**: `check-docs.py:24` really does self-locate now; `research-gate.py:34` on `origin/main` (`90d8271`) **is still hardcoded** (measured, see 14.8). The proper way to fix it is not a diff from this line but merging **`39a783c`** (P-183, including `scripts/check-repo-paths.py` against regressions) from `feat/audio-merge` into main. Also: the original patch's claim that "`:88` omits verbose so problems never print" is a misjudgement and has been withdrawn in 14.8.

---

## 17. Maintenance rules

1. **A new fact** = one table row: repository | file:line | fact | confidence. Missing a column means it is not accepted.
2. **Line numbers must have been measured.** "Probably" is not allowed; only what `grep -n` produced counts.
3. **Changing branch/snapshot means re-verifying line numbers.** The line numbers in this index are bound to the HEADs listed in 2.2 (especially `pong-power@c117a67`, `pong-wifi@20e1e5b`, `phk110-port@a7d4575`, `yibiya-upstream@522c6ea`).
4. **A downgrade in confidence must state the reason.** For example, once you have disproved a "same SoC, other board" value by measurement, change it to "measured on this board (disproves X)" and keep the provenance.
5. **Contradictions are not merged, they are written side by side.** See 14.1: when two patches contradict each other, keep both and mark the cause as undetermined.

