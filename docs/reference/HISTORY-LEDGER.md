# History commit ledger (K60 iOS port)

> **Purpose**: a commit-level running ledger (converged through 2026-11-03) — answers "what is this sha for / why did we change it then".
> **Who should read it**: when you need the background of a commit; it **does not answer** "where are we stuck / what is next" (go to INDEX/ISSUES/DECISIONS).
> **Boundary**: event conclusions defer to the numbered entries in DECISIONS.md (darwin24 stopped = item 1 + D-2026-11-03-14; progress-bar baseline = D-2026-11-03-10/11; ramoops = D-2026-11-04-01; manifest geometry = I-20261103-11); this table is only a commit index, event narratives are no longer expanded here.

Read-only search artefact. Scope: the author's own repositories' git history (upstream reference repositories listed separately). "commit evidence only" means the conclusion comes from the commit message alone, with no code-level review. All times are commit dates (+08:00).

## 0. Overall timeline

| date | phase |
|---|---|
| 2026-10-26/27 | K60 UEFI baseline + device repository baseline; ios-sweet-k60 had already got GPU/display working (upstream XTOM0706) |
| 2026-10-28 | device repository migrated to format 2; 20G81 prelink works; kernel boots to the console |
| 2026-10-29 | UFS root volume wiring (PongUfs); display patch set (1440x3200); ADT/CPU topology |
| 2026-10-30 | the Data volume saga (RAM disk → UFS window), trust cache lock panic, ramoops/pstore evidence, keybag |
| 2026-10-31 | watchdogd attack and counter-attack, sandbox registration, sig=9 storm attribution blocked → user decides to abandon 16.6.1; route-a-17 (17.7.11) endpoint → route-a-18 (iPadOS 18/darwin24) started |
| 2026-11-01 | darwin24's twenty-seven rounds: FDT hypothesis falsified, prelink gap, breadcrumbs, CPU start-order panic; in the evening **roll back to 16.6.1** (restore profile/patch series/MACHINE_CONFIGS/Darwin22 start order) |
| 2026-11-02 | 4 GiB high window measured and settled (`fix/k60-measured-high-window`), back to userland abort evidence |

## 1. Emilelu/UniXNU (fork, build core)

Checkouts: WSL `/tmp/k60build` (`k60build` branch), `~/hackios/UniXNU`, `~/smp-core` (detached), `D:\Android\k60-ios\UniXNU-fork` (old snapshot).
`k60build` branch mainline, 25 commits (all of them, newest first):

| sha | date | title | what it solved |
|---|---|---|---|
| db7177c | 10-31 | k60: give FBSDisplayMode a nonzero preferred scale | SpringBoard display-mode trap: FBSDisplayMode preferred scale being 0 caused the trap (matches the record for 852fd65 in the device repo) |
| 8bbecce | 10-31 | k60: disable effaceable storage for the keybag | the keybag lost effaceable storage |
| 3aa19a0 | 10-30 | k60: take the Data seed size as a workflow input | Data seed size parameterised |
| f0521fd | 10-30 | k60: publish /chosen boot-manifest-hash for launchd mount | launchd's mount check needs the manifest-hash |
| 5d8ed7f | 10-30 | k60: set /chosen debug-enabled so PE_i_can_has_debugger() is true | turns the debug check on |
| 79a0e6a | 10-30 | ci: revert to macos-26 | macos-15 queues just as long and lacks Xcode 26 → **reverted** 72000fd |
| 72000fd | 10-30 | ci: try macos-15 | a shot at macos-26 running out of capacity (later reverted by 79a0e6a) |
| f372a28 | 10-29 | k60: restore the 33 prelink roots (revert the cluster removal) | **reverts** 069fbb0: dropping the Apple platform cluster left the prelink roots missing, restores all 33 roots |
| 7bf70ad | 10-29 | k60: fix the prelink roots list after dropping the Apple platform cluster | a patch-up of 069fbb0 (still not enough, see above) |
| 069fbb0 | 10-29 | k60: keep the Apple Silicon platform cluster out of the prelink | tries to exclude the Apple platform cluster (where it started going wrong) |
| 8a2d786 | 10-29 | k60: cap the ADT CPU count with [payload] cpus | ADT CPU count capped by config |
| 58de14c | 10-29 | ci: upload the payload FAT alongside the native kernel | CI artefact |
| 1f01eec | 10-29 | k60: drop generic driver build recipes | driver archives now owned by the device baseline |
| ade7a38 | 10-29 | k60: compile driver archives against the board machine records | builds archives against the board-level machine records |
| 48331ff | 10-29 | k60: include storage-abi headers when building PongUfs | PongUfs was missing the storage-abi headers |
| f1f974d | 10-29 | k60: ADT whitelist for pong UFS/SMMU windows + cpu-id/max_cpus | ADT whitelist |
| b37751a | 10-29 | k60: PongUfs catalog repository/revision for GHA module fetch | GHA module fetch catalogue |
| 2dd28d1 | 10-29 | k60: PongUfs component (SM8475 UFS) wiring | PongUfs component wiring |
| 9f59b34 | 10-29 | profile: prelink com.apple.kec.pthread and set security-mode-change-enable | rounds out the 20G81 profile |
| fc27d90 | 10-29 | ci: opt-in K60 data seed workflow | Data seed CI |
| 43c93c1 | 10-28 | profiles: add the 16.6.1 20G81 OS profile | **start of the 16.6.1 route** |
| 9f65d07 | 10-28 | ci: opt-in upload of the native kernel | CI |
| 6d2b4a3 / 3450ca0 | 10-28 | macos Summary pipe fix / ci trigger | CI odds and ends |
| ae68700 | 10-26 | docs: refresh device records | upstream sync (authored UniXNU Docs) |

Branch ledger (19 local branches, all around the same mainline, most already merged into `k60build`): `corek60`/`k60rev` (prelink roots restore point), `k60roots`/`k60roots2` (cluster exclusion experiment), `k60cpu` (CPU cap), `k60dt` (ADT whitelist), `k60edit` (PongUfs catalogue), `k60c2/c3/c4` (the three driver-archive build steps), `k60push`/`wf154` (CI upload), `wf15`/`wf26` (runner drift), `oscfg` (20G81 profile), `coretc` (/chosen debug-enabled), `smp-0340` (0340 skips the AppleARMCPU check, **note: that patch breaks the darwin24 route, the device repo's BRANCHES.md records it as not to be merged**), `main` (tracks upstream).
Also: every overflow commit from `git log --all --not k60build` comes from branches merged in by the upstream UniXNU organisation (authored rpone / UniXNU Docs / Cursor Agent / Sharky Wang, contents GPU/turnip, the sheng device, docs), not work of this project.

## 2. Emilelu/UniXNU-mondrian (device repository, 222 commits)

Checkouts: WSL `~/hackios/UniXNU-mondrian` (`fix/k60-measured-high-window`) + `~/hackios/work-display/device` (`main`). The worktree currently holds ~40 dirty files (board.toml, dts, series, many scripts), belonging to the 11-02 memory-window work, uncommitted.

### 2.1 Baseline (10-27 → 10-28)

| sha | date | title | what it solved |
|---|---|---|---|
| 6c45c58 | 10-27 | mondrian: K60 UEFI device support baseline | the device repository's starting point |
| c25caf3 | 10-28 | mondrian: console-first kernel config and 20G81 prelink | console-first kernel config |
| ae1c65d | 10-28 | porting: migrate the K60 device repository to format 2 | porting.toml format 2 migration |
| 2245a1c | 10-28 | kernel: port the prelink early security initializer to 8796.141.3 | prelink early security initialiser ported to the 16.6.1 kernel |
| 673b997 | 10-28 | kernel: leave AppleImage4 unstarted, its start function panics without a manifest | **AppleImage4.start() always panics without a manifest** → do not start it |
| eeccca0 | 10-28 | pong: leave AppleARMPlatform unstarted like AppleImage4 | same treatment for AppleARMPlatform |
| 702480e | 10-28 | pong: give the Darwin 22 CPU topology a second cluster slot | Darwin22 needs a second CPU cluster slot |
| caa310e | 10-29 | pong: log duplicate prelink classes instead of panicking | duplicate prelink classes no longer panic |

### 2.2 UFS root volume wiring (10-29)

| sha | date | title | what it solved |
|---|---|---|---|
| 274daaa | 10-29 | mondrian: Phase 2 v1 - UFS root wiring | PongUfs component, userdata, dts UFS node, native-ufs parameters |
| e40e548 | 10-29 | k60: name the UFS ADT node ufshc so the driver personality matches | if the ADT node name does not match, the driver personality never matches |
| 6b232b9 | 10-29 | k60: single-CPU ADT for bring-up (pong parity) | single CPU first, to match pong |
| 0526fcc→36a83f9 | 10-30 | eight CPUs and allow the unsealed read-only root / find SHNGROOT in the unixnu partition instead of Pong's userdata | 8 CPUs; **SHNGROOT now looked for in the unixnu partition** (the partition difference between K60 and pong) |
| 8d6395b / 3b1a152 / ebbdbf9 / b62e434 | 10-29 | IM4P parsing / binding raw storage ctor and dtor / deriving the storage binding from the prelinked address space / kernelcache passed to prelink_placement | the storage-binding prelink loop closed (commit evidence only) |
| 1615c68 etc. | 10-29 | data seed builder script (hdiutil .cdr naming, 3 duplicate commits) | Data seed build |

### 2.3 Display (10-29)

| sha | date | author | title |
|---|---|---|---|
| 3de020b | 10-29 | A2 display | k60: display bring-up patch set for the 1440x3200 panel |
| 10e50a8/fef75ea | 10-29 | A5 | k60: countdown on the payload menu so first boot runs unattended (duplicate commit ×2) |
| b8df9fc | 10-30 | XTOM0706 | k60: pin the current display scale in the board overlay (introduced by a collaborator's commit) |
| acb5c2d | 10-30 | mzyxsl | k60: fix the board inputs the payload, lock and prelink steps read (introduced by a collaborator's commit) |

### 2.4 The Data volume saga (10-30, in order)

`d91dfe8` enables a RAM-block Data volume so launchd can mount /private/var → `a8d4121` scratch mount opt-in + trace on every step → `c3ef534` switch to mounting from the real UFS Data window → `33b832c` delete the in-memory scratch disk → `e548891` mount the Data window read-only to isolate the hang → `94ec2f9` mount Data after the union, read-only by default → `aa7a1f1` trace the first UFS write to find where the read-write mount hangs → `655c1f8` the Data probe ends in a panic so the result is not scrolled off → `c62fcdd`→`19f8892` the mkdir result goes from a panic back to a one-line summary → `8bfa0dd` force MNT_CPROTECT → `0f7d0f1` **revert** → `044af77` force it again → `a6ff16b` **finally abandons MNT_CPROTECT: the real gate is the missing key store** → `e2c4bf0` create the runtime directories after the Data mount → `5af93db` trust the mount result rather than the overwritten vnode → `261f6ee` point the Data volume lookup at the regenerated seed → `c134e3f` validate the seed against the requested size.
Files touched (commit evidence only): the kern_exec mount chain, the 0239 directory patch, the seed build script.

### 2.5 trust cache / signing (10-30)

`b424011` enables XNU_TRUST_CACHE_RUNTIME (**that is the switch name startup.c actually reads**) → `8327c1d` defers the runtime when img4 is not registered → `94fc4c7` a query answers not-found first → `7aeed61` carries the 20G81 trust-cache bundle with the sealed volume → `1b9619b` turns signature enforcement off for unsealed userland → `7b072c3` gives the non-sleepable RW lock panic a name → `f4b2dac` keeps the PPL trust cache lock sleepable → `7a66e6b` enables native trust cache, initialising the runtime lock → `132e55b` leaves only the switch until the lock is fixed → `8b82eb3` [payload] registers the trust cache whitelist → `df99f2e` initialises the trust cache runtime without img4.

### 2.6 SystemOS union / owner cache (10-30)

`99b3cf3` the owner cache boot path supports a SystemOS union mount → `0586183` the owner cache mount completes the Data chain → `03c0357` gives launchd a writable Data → `4ffd2ad` the owner cache mount no longer runs only when scratch fails → `15780cd` panics with the owner cache state when dyld cannot be served → `14a5aa6` reports the mount state beside init exec → `e3a9540` probes the dyld shared cache layout on the union root → `48d641c`→`ece7de8` offline-owner-systemos-mount.patch moved → **deleted (superseded by the systemos mount)**.

### 2.7 Evidence infrastructure (10-30)

`d2c5e49` publishes the panic to the Android pstore pmsg area and resets → `a024d02` debug=0x144 makes PE_i_can_has_debugger() true → `469ab81`/`4594e82`/`c0eb3ea`/`7ec4333`/`aa8c08f` the ramoops patches collapsed into a single TU and wired into the kern_exec series → `5b5c03d` reports why /private/var is missing and proves the ramoops image usable → `de71f85` suppresses the resource monitor's watch when it is missing → `ce509e2` picks the software keybag at boot.
(Later confirmed in the 11-02 handover: **ramoops does not work on device**, DRAM loses power on reset; final evidence came from "a screen that does not scroll + a photo".)

### 2.8 watchdog / keybag / crash storm (10-31, authored k60-ios unless noted)

`1644482` publishes IOWatchdog and stops dumping cores → `8c7f13b` watchdog moved into the key store TU → `a0552d4` moved into the display service entry → `34b26cb` console reports the watchdog state → `82ff14e` **final approach: disable watchdogd through launchd policy**.
`4f283cd` answers MobileKeyBag's keybag-storing selector → `ce1dd20` writes a plaintext plist system keybag after the Data mount → `f8cfe47` key store call counting.
`7cfce0c` (Emilelu) **registers the Sandbox policy unconditionally, retires the AMFI stand-in** → `c9d49c0` attributes the sig=9 storm to an unregistered minimac policy (docs) → `8598c97`/`99eeba9` k60-no-lc=1 skips the launch constraints (duplicate commit ×2).
→ **Result: the storm did not stop** (11-02 handover §3.3 rules "the 26%→15% figure is invalid, the screen is scrolling").

### 2.9 Userland stall and display wrap-up (10-31)

`a24242a` userland stall analysis and a new probe (docs) → `6e92110` 0236 expanded into managed-memory + panel report → `6d05ecf` panel framebuffer problem and the boot-arg gated cap (docs) → `26c0780` link PongAdreno, the accel/ramoops bridge, IOMFB selector fallback → `bea4d90` platform archive link fix + console font scale overflow fix → `4918a1e` observes the committed exit reasons without changing the termination policy → `0f6a15a` publishes the /chosen identity (needed for the K60 reference port) → `e1e2b05` 0234-0236 into the series → `852fd65` SpringBoard display-mode trap and the scale fix (docs, matches db7177c in the core repo) → `7f57666` display scale fix measured, and the progress-bar stall (docs) → `68df29e`/`6d4586b` 10-31 handover (progress-bar stall, toolchain gaps).

### 2.10 route-a-17 (17.7.11) and route-a-18 (iPadOS 18/darwin24) (10-31 → 11-01 morning)

| sha | date | title | what it solved |
|---|---|---|---|
| e5f23c4 | 10-31 | route-a: minimal series = the 62 patches that apply to xnu-10063 | the minimal patch set for 17.7.11 (xnu-10063) |
| 7ea7ce5 | 10-31 | route-a: add the core public-entitlements-header patch | entitlements headers |
| 6e94f41 | 10-31 | route-a-17 final state: 0242 shim, BCM2837 machine, 17.7.11 profile | **end of 17.7.11** (later absorbed by route-a-18) |
| 3e23d1d | 10-31 | route-a-18: first darwin24 kernel on Linux | darwin24 kernel built on Linux for the first time |
| e24207d | 10-31 | route-a-18: darwin24 payload and boot image through the K60 pipeline | through the proven K60 pipeline |
| b38621f | 10-31 | route-a-18: darwin24 prelink data from the real 22H374 kernelcache | real 22H374 prelink data |
| 1c674d4 | 10-31 | route-a-18: give the darwin24 kernel a K60 ramoops console | ramoops console |
| 31f68da | 10-31 | route-a-18: link the K60 platform layer into the darwin24 kernel | K60 platform layer linked |
| 449a204 | 11-01 | docs: route-a-18 handover, full state after 27 rounds | **the 27-round handover** |
| 61d39e2 | 11-01 | readme: announce the darwin22 -> darwin24 route change | announces the route switch |
| 1659829 | 11-01 | docs(route-a-18): the FDT hypothesis falsified, recorded as a prelink gap instead | **the FDT hypothesis falsified** |
| 353438b | 11-01 | docs(route-a-18): the status table becomes a prelink gap + breadcrumb plan | breadcrumb plan started |
| 74c0ec8 | 11-01 | xnu(darwin24): 0244 early-boot breadcrumbs | 8 slots written to 0xA73FF000; file `patches/xnu-ipados18/0244-k60-breadcrumbs.patch` |
| 818694a / 934647b / 6463182 / 979939c | 11-01 | build/scripts: apply 0244 idempotently, darwin24 kernel build+ADT+bootimg validation, image validation, darwin24 prelink (5 root + 3 library-only) | toolchain |
| a86eb84 / c326dfd | 11-01 | scripts: breadcrumb block-mapping PTE static model / breadcrumb page added to the ramoops readback | breadcrumb readback |
| e636e44 | 11-01 | xnu(darwin24): breadcrumbs drawn on the framebuffer + 6 stages inside arm_vm_init | breadcrumbs made visible |
| ea64a62 | 11-01 | xnu(darwin24): 0245 PONG cluster count 1 -> 3 | cluster topology |
| cc384bb | 11-01 | xnu(darwin24): 0246 port 0214's font scale to darwin24 | patch port |
| 6cdcc21 | 11-01 | dts: CPU reg changed to the real MPIDR (0x0-0x3 / 0x100-0x102 / 0x200) | **DTS uses the real MPIDR** |
| d2af811 | 11-01 | fix(armcpu): start the processors the Darwin 24 way | Darwin24 start order (against the cpu_common.c:586 assert panic) |
| 3f0e785 | 11-01 | fix(smp): let the firmware pick, and let a woken core wait for its turn | SMP gives way |
| 8d80731 | 11-01 | docs(route-a-18): the CPU start order and what the panic said | full panic archived (the first readable panic on bc6) |
| 5033446 / e492683 | 11-01 | docs(route-a-18): two hard rules + the conclusion that upstream 26/27 is not migrated / records the upstream ipados27 SHA and the reasons not to migrate | **the three reasons 26/27 are not migrated** (evidence invalidated, patches do not apply, zero arm64e evidence) |
| 556298e | 11-01 | Merge the darwin24 route into main | darwin24 merged into main |

### 2.11 Rolling back to 16.6.1 (11-01 evening, **the most important rollback chain in this ledger**)

| sha | title | meaning |
|---|---|---|
| b4198de | fix(board): point the repository back at the 16.6.1 profile | board points back at 16.6.1 |
| 1963891 | fix(series): restore the 16.6.1 patch set the storm was observed on | restores the 16.6.1 patch series the storm was observed on |
| dcb901b | fix(build): restore MACHINE_CONFIGS=PONG and pass the driver source through | restores the PONG machine config |
| 0979d04 | fix(build): put the driver project's c++filt wrapper first on PATH | build fix |
| 48abe35 | fix(armcpu): restore the Darwin 22 start order the 16.6.1 kernel links | **restores the Darwin22 start order** (the commit HEAD sits on) |

Why (commit + document evidence only): darwin24 was stuck at "loader trampoline runs (green bar) → silent reset once the kernel is in"; pong's darwin24 never produced reproducible on-device evidence (ROUTE-A-18-HANDOFF §2 says of itself "this project's bug may be pong's own bug"); after 27 rounds the decision was to go back to 16.6.1, where the evidence is most complete.

### 2.12 Maintenance and documentation (interleaved)

`d6b6456` fork decision record + public fork audit; `9595de1` introduces the fork offline record checker; `52b7048` device docs workflow switched to manual; `0971b17`/`6dc9a7b` **Data ENOSPC attribution and the 2 GiB Data install** (proof that unixnu's remaining space went unused); `350d1c5` branch ledger (46 dev* branches retired); `a44d6ec` upstream ecosystem and the iOS 16→27 ladder; `1e611e7` replaces "one variable at a time" with attribution-based batching rules.

## 3. Emilelu/uefi-mondrian (25 commits, all recorded)

| sha | date | title | what it solved |
|---|---|---|---|
| f92c387 | 10-27 | mondrianPkg init | starting point |
| 78b6c1c / afcf934 / c774389 | 10-27 | region names aligned with the pong convention (splash→Display Reserved, xbl_dtlog→DT BLOB, SMEM/HYP/AOP etc.) | framebuffer/IORT/memory map naming |
| 1691b74 / 3520c3b / 07b7bd3 / aac7008 / c576cc5→c318b43→17e4166 | 10-27 | EnvDxe assert loop → debug build tolerates it → moved out of the FV → APRIORI ordering → open-source RamPartitionDxe (SMEM item 15 provides EFI_RAMPARTITION_PROTOCOL) | **the EnvDxe constructor ASSERT blocked DXE dispatch** |
| 367e8af | 10-27 | K60 minimal DXE: keep only the open-source skeleton (drop the whole vendor driver stack) | the closed-source stack would not build |
| 7d27120 | 10-27 | K60: BDS AfterConsole auto-starts the UniXNU app; add RamDiskDxe; quieten fb log spam | boot chain |
| f4cbb97 / 28d45ed | 10-27 | K60ButtonsDxe v7 arbiter layout → v3 auto-detects v5/v7/v2 | buttons |
| 587c515 | 10-27 | mondrian: K60 UEFI bring-up baseline | baseline |
| 43e245e | 10-28 | repo hygiene | Mu patch list, dead files, gitignore |
| 4be99ad | 10-29 | reserve the ABL fastboot staging window | reserves the ABL fastboot staging window |
| 86dd47b | 10-29 | make a clean clone buildable | a clean clone builds |
| 1a5006e | 10-29 | vendored: import pong UniXNUPkg + DarwinBootPkg, retire out-of-tree loader | vendored, out-of-tree loader retired |
| eb47698 | 10-29 | drop the keypad idle auto-reset | keypad idle auto-reset misfired |
| f679172 | 10-29 | docs: .fd rebuilds are not byte-identical | a note that builds are not byte-reproducible |
| e06211d | 10-31 | ci: build UEFI images on demand only | CI |
| (dirty) | 11-02 | MemoryMapLib.c (XNU High Arena), BootArgs.h (Darwin22), Mu_Basecore pointer | **4 GiB high-window work, uncommitted** |

## 4. ios-sweet-k60 (fork of XTOM0706; reference + collaboration, 84 commits selected)

Only 4 commits are the author's own: `8c47846` (10-29, touch wiring /k60-touch, ID readback, rpmh mapping-order fix), `18d019b`/`91d5b3b`/`3fbaa5e` (CI runner probing).
Key arcs upstream (XTOM0706 / XTOM.汤姆 / miyu):

- **GPU/GMU** (10-27): `c931e70` real HFI queue table → `19bc209` mirror the firmware cache over the new context to light CM3 → `02b7d26` stage-1 context → `ba4ecd1` RSCC/PDC pre-sequence → `d1966be` wake the GPU RSC before touching RSCC, fix the PDC/CX_MISC window → `6d0299f` map the whole 16 MB GMU cache window (0205) → `5b438f8` **changed to mapping only the window the firmware writes (0207)** → `6a4babb` GMU cold start aligned with the SM8550 reference.
- **Display canvas** (10-27/28): `0ec402d` present the panel as an iPhone X 1125x2436 (0209) → `c03653c` canvas override made opt-in (0211) → `0814108` canvas width/height moved to 4-byte data (0212) → `2a89ddf` digitizer 1440x3200→1125x2436 mapping (0214) → `e7c1531` report a 1170x2532 canvas so UIKit finds the factory bitmap (0217) → `fdf570c` publish the display mode, CoreAnimation native driver (0218) → `d11a3c0` **records how far the lock screen was reached and where touch stuck** (key document).
- **Touch** (10-28/31): `12860b0` staged touch bring-up → `2f07bed` pong's Goodix-over-GENI-SPI stack ported (0240-0243) → `524598b` SE4 clock and QUPv3 root → `98d9698` SM8450 GCC vote bits → `d92f36d` bit-bang SPI fallback → `0eea76c` **the fifo interface switch is 0x2008, not 0x64**.
- **Buttons/RPMh** (10-31/11-01): `c4a00a1` PON periph 0x13 power key/volume-down + pm8350 GPIO6 volume-up; `a5dda36` RPMh votes rewritten after QcomRpmh (layout-adaptive + ARC level index).
- **11-01 docs**: GPU status list, iOS 26/27 assessment, self-signing/jailbreak feasibility, the pandora (SM8850) teardown list, camera feasibility.

## 5. The author's other repositories

- **UniXNU-sm8475-common** (3 commits): `bff96bc` SM8475 shared platform support → `70f2026` CPU nodes named by unit address → `d0c90f1` each CPU node tagged with its Darwin cluster (10-28).
- **PongUfs**: only `c959284` (10-29) is visible in the feed cache, referencing the vendor PongProbe.h in the same directory.
- **work-display/pw** (5 commits, no remote): `47e6b74` baseline → `b2374ba` 0210 native canvas → `20534d7` 0211 display bring-up → `403186b` 0212 empty accelerator → `6f5d6dc` 0213 first frame (10-29, authored A2 display).
- **UniXNU-pong** (reference, Chengdong-Yu): locally there are two extra **stash records**, `e5f03fd`/`3d5ea22` (10-31, "WIP/index on main: ab74f07 Mark UFS and APFS support available"), traces of the author having stashed work in the upstream worktree (commit evidence only). Upstream itself is the iPadOS18/Darwin24 format 2 port (`f62243e` etc.).

## 6. Upstream anchors (pinned feed versions)

| feed | version | purpose |
|---|---|---|
| xnu-c465a9f8 | xnu-8796.141.3 | **16.6.1 mainline kernel baseline** (origin of xnu-work) |
| xnu-b7545ced | xnu-10063.141.1 | 17.7.11 route baseline |
| xnu-11417 | xnu-11417.140.69 | iPadOS18/darwin24 route baseline (origin of route-a18 xnu-work) |
| libdispatch-* | libdispatch-1325.120.2 | userland library reference |
| mu_basecore | microsoft/mu_basecore | UEFI framework |
| corecrypto-2023 | ONLYA/corecrypto-2023 | builds the NativeAES loop from source (corresponds to `dda77e9`) |

> The state of the uncommitted worktree changes is in `E:\k60-work\HANDOFF-2026-11-02.md` §4/§8 (kern_exit.c STR/corpse, MiniIOMobileFramebuffer compression etc.); they belong to no commit and this ledger does not expand on them again.

## 7. Milestone tag register (2026-11-03, shape after branch convergence)

> After branch convergence (D-2026-11-03-17), milestones are anchored with annotated tags only; no same-named branches are kept.
> Each repository is left with only `main` (+ mondrian's `archive/darwin24-main-20261103`, the fork's `k60`/`k60build`).

| tag | repository | → commit | milestone |
|---|---|---|---|
| `v0.0.9-premain-8598c97` | UniXNU-mondrian | `8598c97` | anchor before the main switch (the tip of remote main in the darwin24 era) |
| `v0.1.0-progressbar` | UniXNU-mondrian | `66a603f` | M1 progress bar + backboardd first frame (kernel tree, 126 commits replayed) |
| `v0.1.0-progressbar-device` | UniXNU-mondrian | `48abe35` | M1 device config anchor (committed state of board/dts/series) |
| `v0.1.1-ios16-main-merged` | UniXNU-mondrian | `3c1bea3` | device line merged into iOS16 main (merge = `c39ff29`) |
| `v0.2.0-darwin24-archive` | UniXNU-mondrian | `10d1be3` | darwin24 45-commit archive (the iOS18 starting point) |
| `v0.1.0-progressbar-core` | UniXNU (fork) | `db7177c` | M1 orchestration-side anchor (FBSDisplayMode scale fix) |
| `v0.1.0-high-window-fd` | uefi-mondrian | `e06211d` | 4 GiB high-window FD baseline |
| `v0.1.1-fd-darwin22` | uefi-mondrian | `6244582` | FD: Darwin22 boot_args + measured high-window arena |

sha mapping for the deleted branches (for recovery): `progress-bar-20261102`=v0.1.0-progressbar; `baseline/progressbar-device-20261102`=v0.1.0-progressbar-device; `ios16-main-20261103`=main; `fix/k60-measured-high-window`(mondrian)=v0.1.1-ios16-main-merged; `a5-timeout`=`fef75ea` (judged absorbed and deleted, diff archived at `docs/archive/a5-timeout-fef75ea.diff`); `baseline/progressbar-core-20261102`=v0.1.0-progressbar-core; `baseline/high-window-fd-20261102`=v0.1.0-high-window-fd; `fix/k60-measured-high-window`(uefi)=v0.1.1-fd-darwin22.

### 7.0 Milestone progression record (before convergence, earlier on 2026-11-03)

Criteria: major progress points such as the progress bar/backboardd first frame appearing for the first time, the Data expansion completing, first entry into launchd, the memory ladder passing.
Every progress point a commit can anchor has been given an annotated tag and a baseline branch (all pushed to GitHub); progress points with no commit are only registered in the ledger.

| # | milestone | date | repository | tag | baseline branch | anchoring commit | image/boot/payload sha | capability reached | known defects | verification |
|---|---|---|---|---|---|---|---|---|---|---|
| M1 | progress bar + backboardd first frame (kernel side) | 11-02 20:03 | UniXNU-mondrian | `v0.1.0-progressbar` | `progress-bar-20261102` | `66a603f` (after re-rooting; code tip `e4778db`) | boot `302a001b48fc…`; payload `0854bb38…`; kernel `65fbe51e…`; kcdata version `6153c2aa…`/`64ae6488…` | K60DATA rw mount, launchd loaded, backboardd first frame 1440x3200 | xpcproxy spawn EACCES (site=1), daemons sig=6/5, never reached SpringBoard, USB log not working | ✅ verified by screen photo (several rounds on 11-02/11-03) |
| M1b | same (core orchestration side) | 10-31 | UniXNU (fork) | `v0.1.0-progressbar-core` | `baseline/progressbar-core-20261102` | `db7177c` | same image | FBSDisplayMode preferred scale non-zero fix (key to progress-bar rendering) | main is 556 behind org | ✅ same |
| M1c | same (firmware side) | 10-31 | uefi-mondrian | `v0.1.0-high-window-fd` | `baseline/high-window-fd-20261102` | `e06211d` | FD baked into `302a001b…` | 4 GiB high-window FD | the shipped FD depends on uncommitted changes (BootArgs.h/MemoryMapLib.c/Mu_Basecore) | ✅ same |
| M1d | same (device repo side) | 11-01/11-02 | UniXNU-mondrian | — (the branch is the anchor) | `baseline/progressbar-device-20261102` | `48abe35` | — | device config baseline (committed state of board.toml/DTS/series) | real build state = 48abe35 + uncommitted worktree (55 files) | ✅ (inferred back from the on-device image) |
| M2 | kcdata STR diagnostic build | 11-02 22:xx | intermediate kernel-tree state (no standalone commit) | — | — | — | boot `6153c2aa…`; kernel `64ae6488…` | STR suicide (sig=6)/killed (sig=5) classification works | — | ✅ IMG_0180.JPG |
| M3 | memory 4.5 GiB passes | 11-03 00:5x | uefi worktree (changes uncommitted) | — | — | no commit | image went with the 4g-quiet rounds (later overwritten by a repack) | `mem=4608` three numbers agree | later superseded by 4.75 GiB | ✅ screen photo `mem=4608` |
| M4 | P1 argfix reaches launchd | 11-03 | config change (no commit) | — | — | no commit | boot `310c25a8…` | got past the vnode_rele_ext panic, into launchd | — | ✅ screen photo |
| M5 | memory 4.75 GiB passes | 11-03 | uefi worktree (uncommitted) | — | — | no commit | the `e5171421c6c6…` round was marked not booted; the passing round's sha is not fully registered | pass judged by reaching XNU | 5 GiB failed (a 128 KiB alignment gap in the loader) | ✅ screen photo (into XNU) |
| M6 | Data 20 GiB window write | 11-03 around 09-10 | no git commit (partition contents) | — | — | — | window image `data-window-20354.img`, window-level sha `adbbf0ddc4bb…` | 20354 MiB window written + full-window readback matches | — | ✅ sha256 full-window readback |
| M7 | 0305 probe localises site=1 | 11-03 10:47 | current kernel-tree state (= M1 archive branch) | (same as M1) | `progress-bar-20261102` | `e4778db` (code tip) | boot `bb0498dd…` | `execerr=13 where=spawn site=1` localised to the spawn attribute block | — | ✅ screen photo |

> Note: the root of the M1 kernel archive branch is the self-contained root `cad1c22` (the tree is byte-identical to apple-oss `1b191cb`; because the shallow clone left the parent pointer dangling,
> GitHub's connectivity check rejected it, so commit-tree rebuilt a parentless root and replayed the 126 commits). The replay script and the commit-message drafts are in
> `E:\k60-work\git\` (`replay-baseline.sh`, `msg-*.txt`).

### 7.1 darwin24 archive branch (2026-11-03, by user decision)

- Branch `archive/darwin24-main-20261103` (= the local `main` tip `10d1be3`) and the annotated tag
  `v0.2.0-darwin24-archive` are pushed to the `UniXNU-mondrian` origin; **remote `main` was not pushed and not touched** (still `8598c97`,
  45 commits behind local main).
- Those 45 commits = the darwin24/iPadOS18 archive line (build chain 17, docs/handover 12, route-a-17 endpoint 3, research/spec 6,
  payload probes 2, merges and ledger 5), **not mixed with the iOS16/20G81 mainline (`progress-bar-20261102`)**;
  for the current fix only the two payload probe commits `9807d4b`/`58746fc` are worth studying, the other 43 do not help directly.
- Sensitive surface: zero credential hits; the device serial `6033dbec` already has a public record on the remote, so it is not a new
  exposure; the `deepseek-harness` absolute path is a new exposure (of no credential nature). Details in `E:\k60-work\git\main45-report.txt`.
- **Route ahead**: that archive branch is the starting point for a future iOS 18 (Darwin 24) restart; the route decision (iOS18 scheduled after
  iOS16 is basically usable) is in `DECISIONS.md` D-2026-11-03-14 (including the persona difference reminder).

### 7.2 Pending patch drafts (mondrian worktree, not in the series, uncommitted)

2026-11-03, user decision: the following patch files stay untracked and **are not moved** (moving them could break the build scripts' path
matching); their purpose and enabling conditions are registered here. When enabling one, add it to `patches/xnu/series` first, then commit.

| patch file | effect (inferred from the filename/header) | why it is not in the series | when it may be used |
|---|---|---|---|
| `patches/xnu/zzyb-native-cryptex-os-view.patch` (174 lines) | native cryptex OS view (probably a dyld shared cache / cryptex mount view probe) | the current focus is spawn EACCES (site=1), which does not involve cryptex | once userland gets to the dyld/cache stage |
| `patches/xnu/zzyc-owner-skip-launch-constraints.patch` (31 lines) | skip launch constraints on the owner side (same family as 0241, already in the series; probably an owner-cache path variant) | 0241 already carries skip-launch-constraints in the series; zzyc is an alternative implementation that is not enabled | when 0241 proves insufficient or conflicting |
| `patches/xnu/zzzz…-k60-quiet-watch.patch` (22 lines) | quiet-watch observation (same family as quiet-wakes, already in the series) | quiet-wakes is in the series and covers wake observation; watch is a finer-grained variant, not needed for now | when watchdog-granularity observation is needed |

## 2026-11-04 init-v7probe written + booted

- **Write**: all four gates green (11:28:44). Gate1 backs up init-v6 (sha `1533CC58C3E04132D101D6783DA14AC3CD84771380BF91B84AB5688A298305EA`, directory `E:\k60-work\rollback\pong-init-20261104-112844`); Gate2 dd `bs=4096 seek=2501111 count=9 conv=notrunc,fsync`; Gate3 whole-extent readback sha `CEF43EBB5A0AC4CC9466E4BC901910F9E9391BC9F89A35CD050B46CE2299F699`; Gate3b bare prefix sha `A00DA80E44415708FC415251357EAF2BC8C9E27C2E912EFD501D577254CA5CB1` (== init-v7probe).
- **boot**: `fastboot boot E:\k60-work\candidates\4g-quiet\boot-ios16-4g-quiet-v5.img` (201,883,648 B, sha256 `310F7BC17EDF6EAFAAFF35824F60CEE735073DAC3E36A7140FBE102DD5F29792`, the same file booted as v6, containing the XNU kernel + the `pong_init_path` hook), dispatched at 2026-11-04 11:30:05.
- **What to watch** (awaiting a screen photo): `enter configure_ui_library` / `UI compatibility library absent; SKIP` / `exec original 20G81 launchd`; with a newline-free shim, whichever string it stops on last is the death point.

## 2026-11-04 init-v9alias written + booted

- **Write**: all four gates green (12:15:17). Gate1 backs up init-v7probe (extent sha `CEF43EBB5A0AC4CC9466E4BC901910F9E9391BC9F89A35CD050B46CE2299F699`, directory `E:\k60-work\rollback\pong-init-20261104-121517`); Gate2 dd `bs=4096 seek=2501111 count=9 conv=notrunc,fsync`; Gate3 whole-extent readback sha `D398900E07662545B92F21825D4E30F6E237941893FA112774D34AE020229D6D`; Gate3b bare prefix sha `78DCEE4C412FC712DEB790C24D910C76F6D918010D96DF6D1662C06903DAED87` (== init-v9alias).
- **boot**: `fastboot boot E:\k60-work\candidates\4g-quiet\boot-ios16-4g-quiet-v5.img` (201,883,648 B, sha256 `310F7BC17EDF6EAFAAFF35824F60CEE735073DAC3E36A7140FBE102DD5F29792`, the same file as the last boot), Sending OKAY 4.522s / Booting OKAY 0.150s / Total 4.906s, dispatched at 2026-11-04 12:16:10.
- **What to watch**: v9alias's fifth guard — if it takes effect it prints `Pong init: wallpaper alias SKIP (no source)`, then `UI compatibility library absent; SKIP` and `exec original 20G81 launchd`; if it still hangs, pull `/private/var/pong/status.txt` via TWRP and translate it with the token table (the last token = the death point; stopping at `B4x` = hung in the guard's stat; stopping at `B4b` = before entering mount).

## 2026-11-04 init-v10guard built (not written to the device, not booted)

- **Background**: the early stop when v9alias was booted was characterised as a trace observer effect (I-20261104-05 decided: status.txt shows zero traces, so the early stop cannot be used as evidence against mount); direction = remove the observation variables, keep the guards and extend them to target-first, and test the fifth mount on its own (the reading rules go into GAP-AUDIT).
- **Source**: `init.c.v10guard-mondrian-src` (sha `399cb8d9…`) — v9alias with all trace helpers removed (`g_trace_fd`/`trace_open`/`tr`) and the 16 `tr()` call sites (A0-A4/B0/B1/B4a/B4b/B4e/B4s/B4x/B4y/C1/D1/D2/E1); the guards become **target-first criteria**: `stat("/Library/Wallpaper")!=0` → `wallpaper alias SKIP (no target)`, `stat("/private/var/pong/Wallpaper")!=0` → `wallpaper alias SKIP (no source)`, and if either is missing the whole thing skips without entering mount; the greeting becomes `[v10guard]`; no new file writes are added.
- **Artefact**: `init-v10guard` 34,880 B, sha256 `db7e4eee780fd357b93f52d740f3e980afde86449299457468ebf75d00b98865` (the ≤36,864 extent assertion passed). Four versions side by side: v6 34,872/`25d23885…`, v7probe 34,880/`a00da80e…`, v9alias 34,880/`78dcee4c…`, v10guard 34,880/`db7e4eee…`.
- **Compile (WSL)**: `/opt/unixnu-linux/llvm/bin/clang -target arm64-apple-darwin22 --ld-path=/opt/unixnu-linux/CommandLineTools/usr/bin/ld -Os -static -nostdlib -ffreestanding -fno-stack-protector -fno-stack-check -fno-builtin -I libmini -Wl,-e,_start -Wl,-pagezero_size,0x100000000 -Wl,-sectcreate,__TEXT,__entitlements,init-entitlements.plist -Wl,-x -Wl,-adhoc_codesign libmini/start.S libmini/mini.c init.c -o init-v10guard`.
- **Toolchain recompute note**: rebuilding v9alias with the same command and comparing byte for byte with the delivered file — same 34,880 B length, every otool section identical, the symtab's 69 symbols identical; the differences are only 16 random UUID bytes + 96 ad-hoc signature bytes + **10 semantically equivalent instruction bytes** (4× movi zeroing encoding `0x6F↔0x4F`, 1× swap of independent instruction order). This is a compiler idiom fingerprint: this machine's clang-24 and the historical build (probably the mac channel; compare `/tmp/init-v3/init-v2-repro`, same family as the 8 B difference in init-v2) cannot be reproduced byte for byte, functional equivalence holds. The `__data` section disappeared with the removal of `g_trace_fd` (`__DATA` nsects 4→3).
- **Binary evidence (all pass)**: 0 hits for the trace strings (`/private/var/pong/status.txt`, `trace open failed`, `trace write failed`); 0 hits for the 17 token literals in `__cstring`; 1 hit each for the guard strings `(no target)`/`(no source)`, 1 hit for `wallpaper aliases SKIP (stock view unavailable)` (the two call sites share a deduplicated literal); 1 hit for the greeting `[v10guard]`, 0 hits for `[v9alias]`/`[v8trace]`.
- **Offline check**: the Data window (`data-window-20354.work.pristine-backup.img`, apfs list directory) has only `init` under `/pong` — neither `/private/var/pong/Wallpaper` nor `stock-wallpaper` exists (measured, cross-confirming GAP-AUDIT); the OS window's `/Library/Wallpaper` has no local image and **cannot be checked offline** (document-level: ios16's upstream init.c has the same 5 views and build.py does not seed Wallpaper, the design expects stock to have that directory) — the target-first guards cover both cases.
- **Write script**: `E:\k60-work\usb-a-stage\scripts\write-pong-init-v10guard.ps1` (all four gates inherited; Gate1 anchors the current v9alias value with a double assertion: bare sha `78DCEE4C…` + extent sha `D398900E…`). Once the device is back in TWRP, run `-BackupOnly` first; from Gate2 on, wait for clearance.

## 2026-11-04 init-v10guard written + booted

- **Write**: all four gates green (13:55:02). Gate0 state=recovery (TWRP); Gate1 all three values equal (device/host/expected extent sha all `D398900E07662545B92F21825D4E30F6E237941893FA112774D34AE020229D6D`, double assertion passed), backup directory `E:\k60-work\rollback\pong-init-20261104-135502` (the `-BackupOnly` rehearsal backup `…-135448` had the same value first); Gate2 dd `bs=4096 seek=2501111 count=9 conv=notrunc,fsync`; Gate3 whole-extent readback sha `ED6C3BF17A7CD6E869802BCBCBC42A03C863A46799904EAAEF2339DA20BAF6E1`; Gate3b bare prefix sha `DB7E4EEE780FD357B93F52D740F3E980AFDE86449299457468EBF75D00B98865` (== init-v10guard); Gate4 registers WRITE-RESULT.json.
- **boot**: image sha checked first (`310F7BC17EDF6EAFAAFF35824F60CEE735073DAC3E36A7140FBE102DD5F29792`, 201,883,648 B, **not the USB panic version**), `adb reboot bootloader` → fastboot online (6033dbec) → `fastboot boot E:\k60-work\candidates\4g-quiet\boot-ios16-4g-quiet-v5.img`; raw fastboot return Sending OKAY 4.522s / Booting OKAY 0.150s / Total 4.785s, **dispatched at 2026-11-04 13:56:03**. Boot only, no flash.
- **What to watch (reading rules in GAP-AUDIT "reading rules (v10guard)")**: ① after the 4 SKIPs it prints `Pong init: wallpaper aliases SKIP (stock view unavailable)` and continues to `UI compatibility library absent; SKIP` → `exec original 20G81 launchd` ⇒ the fifth was skipped safely by the guards and the mount deadlock line of inquiry closes; ② **still hangs after the 4 SKIPs** ⇒ the death point is in the fifth or on its kernel side (`bindfs` may have no usable path in this XNU build), switch to the kernel line immediately, add no more userland probes; ③ the guard strings `(no target)`/`(no source)` only appear when the stock-wallpaper plist exists but the source/target is missing (on the current Data both are missing in the measurement, so branch ① is expected); ④ no Pong init output at all → check init's current location per I-20261104-02 (LBA 2501111, the bare sha should be `db7e4eee…`). **Awaiting a screen photo.**

## 2026-11-04 Live Data volume evidence: write capability confirmed three ways + the "hang" narrative overturned (I-20261104-06)

- **Action (read-only, device Android root adb)**: dd pulled the container head 128 MiB (skip=2494976 count=32768, sha `a1ce6709…`) and the tail region 334 MiB (skip=7623424 count=81664, containing the current omap root block 5128782 — after the container grew, omap sits in a high block, sha `73324ee1…`); both sha checks agree; sparse assembly (21,340,618,752 B) + guarded parsing (all 83 block reads inside the evidence region). Sidecar: `E:\k60-work\evidence\data-live-20261104\SIDECAR.json`.
- **Directory entry verdict**: `/pong` = { `init`, `status.txt` }; `/pong/init` 36864 B sha `ed6c3bf1…` (== the Gate3 extent value) / first 34880 B `db7e4eee…` (== v10guard); **`/pong/status.txt` 39 B = the full token chain `A0 A1 A2 B0 B1 B4a B4e B4s C1 D1 D2 E1` (sha `b823e52c…`) — v9alias ran the whole init and exec'd launchd**; `/cores`(1775), `CoreDuet/Knowledge`, `IdentityServices/PDS`(uid 501) and the two timezone links were all created by init and persist across reboots; `/codes`, `/containers` (uid 0, absent from the baseline, attribution pending — suspected launchd traces).
- **Conclusion**: the user's A/B/C framework verdict = **A (corrected-criteria version), writing to disk works**; the absence of `.pong-write-check` is by design (unlink). I-20261104-03/04/05 are closed on this basis and moved to the resolved section; pitfall 41 (trace observer effect) is corrected and voided, new pitfalls 43 (self-reported success ≠ on disk)/44 (the last line on screen ≠ the process's death point, console dies silently)/45 (not covered by a scan ≠ absent)/46 (a raw overwrite does not update inode.size, ceiling 35160 B).
- **New front line**: root cause of the console dying silently (the CONSOLE drainer promoted to mainline) + attributing launchd progress; screen photos are demoted to supporting evidence, disk traces promoted to the only trustworthy channel.

## 2026-11-04 launchd liveness T1/T2 + console path walkthrough (I-20261104-07)

- **T1/T2 (task A)**: the T2 snapshot (~50 min apart, the device in Android, no reboot) is byte-identical to T1 in both regions' sha ⇒ the volume was static in that window (Android does not write sda38). **mtime attribution**: `/codes`, `/containers/{Bundle,Data,Shared,Temp}`, `/installd`, `/keybags`, `/db/com.apple.xpc.launchd` are all **epoch+35/36s** (the uncalibrated-clock stretch, earlier than status.txt's 44s) ⇒ **launchd got as far as the installd layer**; `/cores`, `CoreDuet`, `IdentityServices` and the timezone links are 11-03 20:31:40 (the v5 image packaging epoch, created by init on earlier rounds).
- **console path (task B, source walkthrough of the progress-bar tree)**: `cnwrite`(cons.c:76)→`kmstart`/`kmoutput`(km.c:299/:347)→`kmputc`(:272 **G1**:275)→`console_write`(serial_console.c:517, **ramoops :520 comes before every display gate**)→`_cnputs`(:269 **G3**:274)→`vcputc_options`(video_console.c:1239 **G4**:1241)→framebuffer. Three breakpoint candidates: ① **rendering into memory the panel no longer scans** (mapping/scrolling confusion, video_console.c:2956-2967, gc_scroll_up:1114, the best fit); ② disableConsoleOutput/gc_enabled turned off (:362/:2800, but ARM has no caller of the disable/release op, trigger unknown); ③ the console_io_allowed arm64 panic branch (serial_console.c:161-175, which explains the reset back to Android). Ruled out: vcputc_lock deadlock, ramoops write blocking (both contradict E1). **Discriminating experiment**: export the ring via a kernel sysctl (the accessor already exists at arm_init.c:175-191) or have the drainer write `/private/var/pong/dbc.log`; if the ring tail has new kernel lines after the screen death point ⇒ the display side is confirmed dead. Reading the ring from init in userland is **not possible** (no phys channel).
- **Docs**: ISSUES gains I-20261104-07; HANDOFF's "do not try again" gains "adding more userland probes to init"; SIDECAR gains a T2 section.

## 2026-11-04 Milestone settled: the pong userland port is past a key step (mtime/content attribution)

- **Additional evidence (read-only)**: pulled another 4 MiB from the middle (skip=6590976 count=1024, sha `9e46916a…`; container blocks 4096000-4097023, containing plist data block 4096025); every small-file content parsed successfully (plistlib decoding XML/bplist00).
- **Milestone evidence chain (all measured on disk, not inferred)**: init (`status.txt` full token chain `A0…E1`) → launchd (`disabled.plist={'com.apple.watchdogd': True}`) → installd-level skeleton (`/codes`, `/containers/{Bundle,Data/System,Shared/SystemGroup,Temp}`, `/installd/Library`, epoch+35s, which init cannot have created) → cfprefsd (`.GlobalPreferences.plist` en_US/en) → **SpringBoard** (`com.apple.springboard.plist={'BKNoWatchdogs':1,'FBLaunchWatchdogExceptions':{purplebuddy:100}}`) → **Setup Assistant ran every step** (`com.apple.purplebuddy.plist={'SetupDone':1,'SetupFinishedAllSteps':1,'SetupVersion':11}`). `systembag.kb={'KeyBagKeys':b'SWEET'}` is a placeholder, judged to be a stub write from the port side. **〔Correction: the same-day review (next entry) removed `.GlobalPreferences.plist` (shipped with the seed, sha identical to the baseline); every other item was confirmed against the baseline as newly written at runtime.〕**
- **Change of framing (user decision)**: the only current blocker = **the observation channel** (console dying silently I-20261104-07 + no log outlet), not the userland port; the next first action = **on-device verification of the USB channel**; the display side opens a parallel line off the critical path; init must not change (35,160 B ceiling, 280 B of headroom).
- **Artefacts**: `references/BOOT-PROGRESS-MARKERS.md` (the on-disk evidence checklist for progress after launchd, L0-L6 layers + reading discipline + evidence-procedure quick reference); HANDOFF/INDEX status sections updated; ISSUES I-20261104-07 gains a "division of work" subsection.

## 2026-11-04 Review ruling out "shipped with the seed" for the milestone evidence (user request, read-only)

- **Method**: the same comparison script parses the baseline image (`data-window-20354.work.pristine-backup.img`, xid=7 generation) and the live volume, comparing 9 paths item by item for existence/content sha16/mtime; on the seed side, checked `var.skel`, ios16 build.py and build-ipados18.py for producers.
- **Result**: `/keybags/systembag.kb`, `…/Preferences/com.apple.{purplebuddy,springboard}.plist`, `/db/com.apple.xpc.launchd/disabled.plist` are **all absent** from the baseline ⇒ **written at runtime** (c=epoch+36s, m=epoch+39s); `/mobile/Library/Preferences/.GlobalPreferences.plist` is already in the baseline with the **same sha (`633dfefd…`) = shipped with the seed, removed from the evidence**; the four `/private/var/db/` paths are in neither version (cannot decide; the live counterparts are under Preferences and com.apple.xpc.launchd and were judged separately). Seed side: var.skel has only the keybags directory entry (:114); ios16 build.py has no producer; ipados18 does seed a same-named SetupDone shape but is not this window's build pipeline, and the live content lacks the `ForceNoBuddy` key (which does not match the upstream seeded shape) → pointing at a real runtime Setup completion.
- **Conclusion**: **partly holds** — the milestone holds except for `.GlobalPreferences.plist`. HANDOFF/INDEX/BOOT-PROGRESS-MARKERS were reworded to match (the removed item is marked explicitly); the sidecar gains a "baseline_vs_live" section.

## 2026-11-04 Display handover path established (static, new site facts absorbed)

- **New site facts (user-confirmed)**: the screen sits on the last frame of console text (neither black nor white), no Apple logo, no progress bar — the kernel console still holds the framebuffer; consistent with the disk side saying "the system is running" (the display was never handed over).
- **Mechanism (measured level)**: the **only handover point** for the iOS userland picture (IOSurface→`IOMobileFramebufferUserClient`→swap) is at [MiniIOMobileFramebuffer.cpp:1008-1012](file:///E:/k60-work/git/progress-bar-20261102/iokit/Kernel/MiniIOMobileFramebuffer.cpp#L1008-L1012) (`fGraphics=true` + `PE_initialize_console(NULL, kPEGraphicsMode)` + drawLayer); `k60_textonly` is defined in the same file at :138 (default 0) and at :999-1007 it `continue`s past every UI frame ⇒ the handover never happens and kernel text owns the panel. The cmdline in service is measured to contain `-v … k60_textonly=1` (`candidates/4g-quiet/extracted/unixnu.toml:12`); "no Apple logo / progress bar" is also because under the `-v` text path vc_progress never draws at all (pexpert/arm/pe_init.c:542-558).
- **Verdict**: **A (k60_textonly is the only thing blocking the userland picture) holds (measured level)**; **B (the iOS-side display driver is missing) does not hold (measured level)** — MiniIOMobileFramebuffer start() :390-483 starts the thread/publishes the UserClient, MiniIOSurface.cpp:2050 starts, software compositing draws locally without the GPU. Remaining uncertainty (inferred level): whether SpringBoard/backboardd really submits swap frames (zero-cost corroboration: whether the 5 s summary area of a screen photo already shows a frame count).
- **Experiment design (no device)**: only `k60_textonly=1→0`, every other boot-arg unchanged word for word, and the new boot.img is only `fastboot boot`ed. Criteria: ① it switches to the graphical UI (Hello/Setup-finished screen, **not an Apple logo**) ⇒ A holds; ② graphics but all black ⇒ the handover happened but no frame was submitted (check backboardd/WindowServer); ③ still on the text frame ⇒ the handover never triggered (turn on `fbtrace=N`). Rollback: boot only, no persistent effect.
- **Docs**: ISSUES I-20261104-07 gains a "display handover" subsection; HANDOFF's next steps gain a second column (the display handover experiment, after USB).

## 2026-11-04 gfx experiment (k60_textonly=1→0 cmdline patch) built + booted

- **Build (no kernel rebuild)**: `boot-ios16-4g-quiet-v5.img` (201,883,648 B / `310F7BC1…29792`) as the base, the cmdline is the args line of unixnu.toml inside the ramdisk window (@0x349B499, 319 B); `k60_textonly=1` has a **single** hit in the whole image at @55162233, so it is an **equal-length single-character replacement** (`1`→`0`, 0x31→0x30 @0x349B586) — **no length change, so no header field (magic/ksz@8=548774/rsz@12=192MiB), no kernel section, no all-zero trailer moves** (the user's warning about "length dragging header fields" does not fire in this case; the format follows the existing splice model: 4 KiB header + kernel 4 KiB aligned + 192 MiB ramdisk window + 4 KiB trailer).
- **Hard checks (all pass)**: ① a byte-level diff over the whole image shows **exactly 1 byte** (@0x349B586); ② extract-cmdline re-extraction + token-by-token diff: **the only difference = `k60_textonly=1→0`**; ③ new image 201,883,648 B, sha256 **`65d8f2950a9f64995b99e42f58e4647483cf09beafdda123da8db6d35950e576`**; ④ the first 4096 B of the header have the same sha, the kernel section has the same sha (`6f34b220…`, proving no rebuild), the all-zero trailer is the same.
- **On device (boot only, no flash)**: `adb reboot bootloader` → fastboot online (6033dbec) → `fastboot boot boot-ios16-4g-quiet-v5-gfx.img`; raw return Sending OKAY 4.538s / Booting OKAY 0.152s / Total 4.820s, **dispatched at 2026-11-04 15:41:02**.
- **What to watch (three criteria, awaiting a screen photo)**: ① the screen switches from text to the graphical UI (Hello/Setup-finished screen — not an Apple logo) ⇒ the handover worked (`k60_textonly` settled as the only blocker); ② graphics but all black ⇒ the handover completed but no frame was submitted (check whether backboardd/WindowServer are alive; not a driver problem); ③ still on the text frame ⇒ the handover never triggered (turn on `fbtrace=N` and check the UserClient/swap path).

## 2026-11-04 gfx verdict lands (criterion 3) + on-disk GUI process evidence (T3)

- **Verdict (user report)**: with the gfx image booted the screen still sits on the Pong init text frame ⇒ **criterion 3: the handover never triggered, no process ever submitted a first frame** (`fGraphics` was never set).
- **T3 evidence (read-only, Android; xid 15→16, sidecar `evidence/data-live-20261104/SIDECAR.json` T3 section)**: the crash evidence is **all empty** (DiagnosticLogs/cores/log/asl/diagnostics/uuidtext all 0 items or absent); `/mobile/Library/Caches` empty; the `/containers/*` skeleton exists but everything inside is empty; **`disabled.plist`/`purplebuddy.plist`/`springboard.plist` mtime epoch+39s→45s, rewritten with identical content** (a new checkpoint, data block 4096025→4096029-31, content identical key by key).
- **Verdict = ② boot traces but no crash records**: SpringBoard/purplebuddy/launchd were alive during the gfx boot and re-persisted state, but **zero crash reports, zero frame submissions** ⇒ the processes live but submit no frames. **This is not a display driver problem** (the driver exists, per the earlier A/B verdict). Next: look at the swap callers (backboardd/WindowServer's IOMobileFramebuffer open/submit path); candidate channels `fbtrace=N` or a kernel log outlet (drainer/USB).
- **Docs**: ISSUES I-20261104-07 gains the verdict and the evidence; HANDOFF §4's second column becomes "handover never triggered → check the GUI processes".

## 2026-11-04 evening: the 0301–0305 diagnostic patches committed to the mainline (local)

- **commit**: `1c0f468ef5d74b763605b552e2be683dacdd939a` (`feat(series): add k60 diag probes 0301-0305`), branch `fix/k60-measured-high-window` (local HEAD `3c1bea3` → `1c0f468`). **Pushed (2026-11-04 evening, one-off user approval)**: `git push origin fix/k60-measured-high-window` — the remote had no branch of that name, so `[new branch]` created it; the remote tip rechecked with `ls-remote` == `1c0f468`; exactly 1 new commit relative to remote `main` (`c39ff29`, untouched); no force.
- **Contents**: `patches/xnu/0301-0305` (sandbox histogram/execerr kxp/K60HB heartbeat/kxq rate and site tags, 5 files 611 lines in total) + 5 lines in `series` — i.e. the diagnostic surface the v5/v6/v9 images actually carried but that was never committed, existing only in the `/tmp/usb-a-stage/device` worktree (the drift source found as pitfall log #42).
- **Method**: plumbing (temporary index + commit-tree + update-ref), **deliberately not touching the worktree** (two sets of dirty changes, console-export/init, were running on it); after committing, the worktree's series gained 5 lines + the 5 patch files were added + the index mixed-reset — the worktree residue was restored to someone else's original single `+0243` line.
- **Verification**: `git show --stat` (6 files, 616 insertions); the same bytes already compiled in the 2026-11-04 third full kernel build (0 errors, kernel.macho `7cd756d5…`); the "HEAD+0301-0305 without 0300" shape was not compiled separately (0300's file surface does not intersect 0301–0305: `bsd/dev/k60_usblog.c`/`conf/files`/`arm_init.c`/`bsd_init.c` vs `kern_exec/kern_exit/kern_minimac`), the theoretical risk was ruled out so no full build round was spent on it.

## 2026-11-04 evening: B-decision commit + F1(cdc3) rebuilt

- **B-decision commit**: `d881352fa8100ee8f5dcd33455046d53d2128695` (`chore(config): adopt the B decision, drop the trust-cache path`), branch `fix/k60-measured-high-window` (HEAD `1c0f468` → `d881352`); contents = two `y→n` in the defconfig + `board.toml trust_cache_sha256=[]` (**rings 1–3**, byte-identical to the text of `diffs/v4-baseline-config.patch`). **Pushed to the fork** (`1c0f468..d881352` fast-forward, `ls-remote` agrees, main `c39ff29` untouched).
- **Ring 4 (miniamfi reverted to pong's text)**: verified that `libkern/amfi/miniamfi.c:136` in **the current tree is already pong's text** (`mini_tc_loadModule` returns `kTCReturnUnsupported`), and the carrier `diffs/v4-baseline-miniamfi-revert.patch` is a 0-byte empty file — nothing to commit, so the four rings close here.
- **F1(cdc3) rebuilt** (cdc2 clone + B inputs, everything else untouched): kernel `dafb3c1510b344cf90ea466e3afede6c723b86aaf9e842f2f032a58e04f08413` (`trust_cache_init` hits **0** = the same fingerprint as v5); the payload is not passed `--trust-cache` (the `kernel.macho.trustcache` sidecar hits **0**); `boot-usb-cdc3-20261104.img` (201,883,648 B, sha `43a383b67c154d12fa9d910c3dc6b15653fb177a9c938cd8500c23e27a8a9fb7`); cmdline gate PASS (v5 + only `k60_usblog=2`); `K60 USBLOG`×49, `K60HB`×1 present. **Built only, not booted**, waiting for a window.

## 2026-11-05 console-export 0306 on device PASS (channel open)

- **Action**: after user approval, `fastboot -s 6033dbec boot boot-console-0306-20261105.img` (sha `56953b8c…`, 201,883,648 B); Sending OKAY 4.525s / Booting OKAY 0.150s; **no flash/erase/GPT, no partition written**. After XNU exits the device returns to **TWRP recovery** (root can read the block devices).
- **Disk-side reading (measured, APFS OwnerData xid=19, on-demand read-only parse)**: `/pong/console.log` inode 249, root:wheel, mode 0644, **size 24,715 B** (0 B at the same path on the first round). First line `===== K60LOG boot epoch=1793709100 ring_total=24006 dropped=0 =====`, then real kernel output: `K60 USBLOG: GDSC usb30_prim …`, `K60CONSOLE: font scale 3`, `Darwin Kernel Version 22.6.0: Thu Nov  5 11:41:56 CST 2026; emilelu:ios-obj/DEVELOPMENT_ARM64_PONG` (= this round's build), ending `Pong init: exec original /sbin/launchd` / `KE 2 1 init /sbin/launchd`. → **PASS: the sysctl export channel is open** (I-20261105-01 closed).
- **Evidence optimisation (mandatory from this round)**: switched to `tools/apfs-device-read.py` to fetch blocks on demand (81 blocks ≈ 324 KiB this time), producing `DEVICE-READ.json` + `console.log.txt`(24,715 B) + `REPORT.md`, and **no longer writing the full 21 GB container image** (pitfall #61). Also deleted a 19.9 GB duplicate full copy on E: that differed from the exact image by only 95 B; E: free space 62.95→82.82 GB.
- **Left over**: ① `console.log` permissions are still 0644, should be 0600; ② marker/quota (16/64 MiB)/500 MiB floor/fsync/rotation/STOP persistence semantics are not hardened, and init has only 248 B left (34,912/35,160), so a size experiment comes first; ③ `dropped=0` is an observation from this round only; ④ the USB reader change from the same source waits for the USB cable to be restored.

## 2026-11-05 console-export fix 0306 (root-only cursor + unified ring snapshot)

- **Trigger**: the first disk-side reading (I-20261105-01) localised the 0243 OID as RD-only while init passes a `newp` cursor, rejected by the front door at `kern_newsysctl.c:1709-1714`; it also found that writer/reader have no generation, and the three readers 0243/USB/`kern_exec` each read twice, so consistency cannot be proven.
- **Environment prerequisite**: the host WSL2 had become unavailable (I-20261105-02 / pitfall #58); after user authorisation, `Microsoft-Hyper-V-Hypervisor`+`HypervisorPlatform` were enabled and the machine rebooted, `HypervisorPresent=True`, and the toolchain and both build trees came back.
- **Implementation (new `0306-k60-console-snapshot.patch`, 16,001 B, sha `03db2b5a61c7de09918789ebff357efc40e3c3531531c77d085d33ced66b8e6a`)**:
  1. `osfmk/arm/arm_init.c` + `osfmk/arm64/pong_ramoops_console.h`: adds `pong_ramoops_seq`; after a successful busy the writer wraps one write in an odd/even sequence, metadata is published atomically, the payload keeps volatile byte stores + PoC clean + `dsb sy`; adds `pong_ramoops_snapshot()`, with the read side bounded (8 attempts) and non-blocking; the physical 12 B DBGC header is unchanged.
  2. `bsd/dev/k60_console_export.c`: the OID becomes `CTLTYPE_OPAQUE|CTLFLAG_RD|CTLFLAG_WR|CTLFLAG_LOCKED` (**without** `CTLFLAG_ANYBODY`); the handler does a real root check with `kauth_cred_proc_ref`+`kauth_cred_getuid` on every request (including reads with no newp) and accepts only a strict 8 B cursor; it uses the shared snapshot; it adds `_Static_assert` for `sizeof==56` and the key `offsetof`s; an unstable snapshot returns `EBUSY` (not EAGAIN, to avoid unbounded retries in `userland_sysctl`).
  3. `bsd/dev/k60_usblog.c`: the USB reader switches to the same snapshot API, keeping its own cursor and the first 64 KiB replay.
  4. `bsd/kern/kern_exec.c`: **unchanged** (pre-init diagnostics still go through the already-atomised debug getters).
- **Build**: a new out directory `/tmp/usb-cdc-mainline/out3` (out2's dirty tree not reused). The first run failed because fakeroot lacked `Availability.h` (pitfall #35 reproduced, fixed by copying out2's fakeroot header set); the next failed because `arm_init.c` did not include errno (pitfall #60); after adding `#include <sys/errno.h>`, **0 errors**, `kernel: prelink` succeeded.
- **Artefacts (measured, already placed outside at `E:\k60-work\deliverables\console-export-0306-20261105\`)**:
  - `kernel-0306.macho` 53,813,248 B sha `7a944a0ae08e69cb33b931d549403d0b107e3b77e4859f814833c33140eeac55`
  - `payload-0306.img` 201,326,592 B sha `b6c08c5859a97d8089bc1168bee41379c397f9bbd7e96893fdb2064bef302eb1`
  - `boot-console-0306-20261105.img` 201,883,648 B sha `56953b8ce189211e4366ed42159c77ae740346df9dc7a725f0cd78d92931b609`
- **Offline gates (all pass)**: `trust_cache_init`=**0** (the B decision was not rolled back); `pong_ramoops_snapshot`=1, `K60 console ring export`=1 present; the cmdline's 18 tokens are **the same set** as the 11-04 baseline (only the existing `k60_console_export=1`, `k60_usblog=2`); kernel `error:`=0.
- **Not done**: nothing written to the device, not booted, init unchanged (still v11drain 34,912 B); not committed to git (the worktree still holds another session's dirty changes). Booting requires separate approval on a new short ticket.

## 2026-11-05 console-export + init-v11drain first boot (boot only, disk side not open)

- **Write gates (measured)**: device 6033dbec, target `/dev/block/sda38` (unixnu); the full extent was backed up before writing to `E:\k60-work\rollback\pong-init-20261105-011015\prewrite-device-backup.bin`, LBA 2501111..2501119, 9×4096=36,864 B, sha `ED6C3BF17A7CD6E869802BCBCBC42A03C863A46799904EAAEF2339DA20BAF6E1`, time 2026-11-05 01:10 Asia/Shanghai. The pre-write re-read matched the backup; the old init's 34,880 B prefix sha `DB7E4EEE…B98865`. v11drain 34,912 B, sha `12B9DF42CB76C2FFE21A1326215ABE2021AD02CE332B9215E7C2B0FE1AC26B94`; the extent zero-padded on the right sha `ECEB785EA615906EB59A351062BA04F82472F0EAEA8EE6ECA99940E5E0B03FFD`. After writing, both the whole extent and the 34,912 B bare prefix matched on readback; result in `WRITE-RESULT.json`.
- **boot (measured)**: image `E:\k60-work\usb-a-stage\out\boot-usb-console-export-20261104.img`, 201,883,648 B, sha `A246507B371D2AB06CE059A8892227B2F5BF3DD14796C6FE69A83A89D74C3C8E`; the command was only `fastboot -s 6033dbec boot <image>`, Sending OKAY 4.533s / Booting OKAY 0.152s / total 4.823s; no flash/erase/GPT executed. The user explicitly reports the screen shows `Pong init: var: stat root`; that screen is not taken as evidence of a process stop point.
- **Disk-side criteria (measured)**: read-only capture of the complete OwnerData APFS container in the sda38 Data window, anchor LBA 2494976, bs=4096, skip=2494976, count=5210112. The adb raw stream is 21,340,618,847 B, sha `35E496AB4C7C0137C43057A7C93C34D23172A216A4FBC6B7C3E16576452CB975`; the extra 95 B are toybox dd's diagnostic tail, the raw stream is kept. A parse copy of the expected container length was generated, 21,340,618,752 B, sha `257AEC0B8B44DDDEB2DC7C077B2B994066A6077C30CDADB210AC22FEB610DED0`, with the NXSB anchor at offset 32. APFS OwnerData xid=18; metadata checksum 7 checked / 0 bad. `/pong/console.log` inode 249 size=0 B; `/pong/status.txt` 39 B; no `.1/.2/.3`. Full sidecar `E:\k60-work\evidence\console-drain-20261105\SIDECAR.json`.
- **Verdict (docs + measurement)**: the previous round had no console.log inode, this round has a new inode + mode root:wheel 0644, and given the init source only the post-fork drainer can create it, which proves init got past `var: stat root`, finished the Data write-check and forked, and the drainer reached mkdir/open; 0 B with no `K60LOG boot epoch` means the first sysctl pull/response-header check did not reach the marker. **The source-level interface defect is confirmed, the runtime errno was not actually read**: the 0243 OID is `CTLTYPE_OPAQUE|CTLFLAG_RD|CTLFLAG_LOCKED`, and the drainer passes an 8 B cursor as the sysctl `newp`; in practice `bsd/kern/kern_newsysctl.c:1709-1714` returns EPERM for such a request before the handler, so the handler is never called; init treats only errno 2 (`ENOENT`) as an old kernel and exits silently, and reports unreadable then exits on any other error. That source path matches this round's 0 B file on disk, but the specific errno is not a value read back from the device. See ISSUES I-20261105-01, PITFALLS #57.
- **Next**: no more booting, no rollback. This round ends on a clear failure criterion. Before fixing, review the security boundary of the OID's `CTLFLAG_WR`, or design a read cursor ABI that does not depend on `newp`; complete the research review, build, self-check and new short verification ticket, and device operations require the user's approval again.
