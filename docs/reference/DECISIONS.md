# K60 iOS port — decision record (DECISIONS)

## D-2026-12-19-01 iOS 27 line frozen; native iOS 27 work moves to the HakiOS route

- **Date**: 2026-12-19
- **Background**: the UniXNU `feat/ios27` line has not reached Home with an iPhone 27 profile: `cupid` stalls in `bsd_init`, `houji` in `launchd`, `shennong` in `_arm_init` and `vermeer` in root lookup, and the only iOS 27 Home reached with this framework was an iPadOS 27 profile (`sheng`, `uke`). The HakiOS route (`oosexgang/xnu-uefi`: OpenDuet, `loader.efi` and `tools/ios`, with `oosexgang/hakios-xnu-kernel` branch `darwin`) is the only native iOS 27 route with repeated Home on Qualcomm phones (SM7350, SM8150, SM7125, SM7150). The K60 hardware facts measured for iOS 16 (ios-mondrian) transfer to it.
- **Decision**:
  1. Freeze this line as it stands; do not delete the branch. No new iOS 27 work lands here until the HakiOS route is abandoned or succeeds.
  2. The new work lives in its own device repository (`hakios-mondrian`), private until its contents are scrubbed; the loader and kernel changes go upstream as pull requests.
  3. Target iOS 27.2 (24B119) as an iPhone 12 (iPhone12,1), no Apple kexts, `pacstrip` userland, boot from RAM. The phone stays on `fastboot boot` only; the iOS 16 root on `darwin` (sda38) is untouched and persistence is not started without explicit approval.
- **Pending in the frozen line, for whoever retakes it**:
  1. **P-313 overflow.** `patches/xnu-12377/k60-console-font-scale.patch` keeps the `vc_render_char()` block (`for (line = 0; line < VC_CH; line++)`): with `k60_fontscale=3` it writes 1536 B into a 512 B buffer per character. Emilelu's `0544` removed it. Candidate for the 2026-11-28 black screen.
  2. **Prelink roots on `feat/ios27-upstream`.** `bda3eb38` copied the 44 iPad roots from sheng (a 49-entry collection), including `com.apple.iokit.IOHIDEventDriver`, which the iPhone17,2 kernelcache does not have. Return to the profile's 30 roots and check with `scripts/check-prelink-roots.py --kernelcache <24A446>`.
  3. **PAC.** The claim at `docs/engineering/IOS27.md:235` ("the firmware disabled PAC") is probably false: the capture had only EnIA/EnIB with the MMU off; ISAR1 gives GPA = 1, against `IOS27.md:185`; cupid saw a real FPAC fault (EC 0x1C) on the same cores with all four bits active. Repeat the test with the MMU on: bits 0xC8002000, APGA key, and print `TCR_EL1`.
  4. **Map of the next blockers** (cupid, `docs/research/STATE.md` and `patches/xnu/series`): `*_chk` bindings and `ml_get_hwclock`; UFS SMMU stream; root trust; trust bundle + `amfi_get_out_of_my_way=1`; TLB shootdown hang; the `pac-sctlr`, `pac-subtype`, `pac-srkey` and `native-pac-arm64-user-jop` patches.
  5. **DarwinBoot upstream:** changes `c6c50118e7`, `44dd5f0494`, `1b49280213` and `f47689c0a0`, and the `entry_probe_reset_after` probe, are not picked up yet.
  6. **`userdata` geometry.** `board.toml [userdata]` uses Emilelu's geometry (a 32 GiB `unixnu` partition), but on this phone sda38 is `darwin`, 64 GiB. Measure it before F3.
- **Verification**: this entry is in force while no commit on `feat/ios27` adds iOS 27 work; the HakiOS work records its own boots in its device repository.
- **Rollback**: reopen the line by reverting this entry and resuming from the pendings above.
- **Related files**: `docs/engineering/IOS27.md`, `patches/xnu-12377/k60-console-font-scale.patch`, `docs/research/STATE.md`, `board.toml`.

## D-2026-11-04-04 trust cache path decision, addendum: the v4 "B decision" recorded + cdc2 recurrence verdict

- **Date**: 2026-11-04 (addendum to the 11-03 decision + the 11-04 evening recurrence verdict)
- **Background**: v2 boot panic `failed to load static trust cache module: 0 @kern_trustcache.c:921` (miniamfi `loadModule` returns `kTCReturnUnsupported`); v3 changes the return code to `kTCReturnSuccess` but supplies no module → EL1 data abort (measured, INDEX §5/§7). On 11-03 the "B decision" was settled: **align with pong, tear out the whole trust cache path** — but at the time it only landed in `E:\k60-work\diffs\v4-baseline-config.patch` / `v4-baseline-miniamfi-revert.patch` and the build tree, **not recorded, not in series**.
- **B decision content (per the text of v4-baseline-config.patch)**: `configs/mondrian_defconfig` sets `CONFIG_XNU_NATIVE_TRUST_CACHE=n` + `CONFIG_XNU_TRUST_CACHE_RUNTIME=n`; `board.toml` `trust_cache_sha256=[]`; the packaging chain no longer passes `--trust-cache` (payload has no sidecar); the two miniamfi load stubs **revert to pong's original text** (`kTCReturnUnsupported`). Effect: the `trust_cache_runtime_init()`+`load_static_trust_cache()` block at `startup.c:741-749` is excluded at compile time by `#if … XNU_NATIVE_TRUST_CACHE`, `loadModule` is never called, structurally identical to pong (both pong defconfigs carry the same double n).
- **Recurrence verdict (2026-11-04 evening, cdc2)**: `boot-usb-cdc2-20261104.img` (sha `5606aabd…`, fresh clone `3c1bea3` + 0300 + 0301–0305 probes) panicked on device at the same `:921` (reading off the screen photo, checked by the user). Root cause: the repo truth at `3c1bea3` is still `TRUST_CACHE=y/y` + whitelist `["344ae644…"]` (measured with `git show 3c1bea3:`), **the B decision is not in series**, a fresh clone does not carry it; the claim "0301–0305 = v5 fact patch surface" was wrong (0301–0305 are diagnostic probes only, the v5 functional surface = the two v4 baseline items + v5-step1..4).
- **Offline proof**: `grep -a -c trust_cache_init` — cdc2 boot img = **1** (path compiled in), v5 boot img = **0** (path torn out); the v5 payload has no `kernel.macho.trustcache` sidecar.
- **Decision**: ① the B decision is the current decision, rolling back to the v3-style "empty success" is forbidden (TRUSTCACHE-UPSTREAM-PRIOR-ART §0/§3 already proved that avalanches); ② every later build based on a fresh clone must apply `diffs/v4-baseline-config.patch` + `v4-baseline-miniamfi-revert.patch` as a **constituent part of the baseline** (cdc3 = cdc2 + these two, nothing else touched); ③ the root fix = turn the two v4 items into series patches and commit them to the repo (to be executed after the user decides; it removes the "lost on clone" shape).
- **Verification**: only after the three offline gates pass (see the ISSUES I-20261104-08 criteria table) does it go on device; the on-device criterion = no `:921` panic, progress at least catching up with the v5 stage.
- **Rollback**: pure packaging/config layer change, no device writes; revert = drop the two patches and repack.
- **Related files**: `E:\k60-work\diffs\v4-baseline-{config,miniamfi-revert}.patch`, `references/TRUSTCACHE-UPSTREAM-PRIOR-ART.md`, PITFALLS-FROM-HISTORY item 47, I-20261104-08.

## D-2026-11-04-03 USB log channel shape decided: pong-usb CDC-ACM (ECM virtual NIC dropped), one mode, no tiers

- **Date**: 2026-11-04
- **Background**: the user asked "the hackios virtual NIC or pong-usb, are you sure it works". Two candidates: A = the ios-sweet era CDC-ECM+UDP (`USB-LOG-CHANNEL.md` 11-02 recommendation); B = pong-usb CDC-ACM (the v3 plan under review).
- **Evidence**: ①B has **real-hardware measurement on the same SoC SM8475** (pong-usb `6070a991`, 108,518 B in 12 s, `UniXNU-pong-upstream` services135 L45) + independent SM8850 corroboration (pandora `PLAN.md` "USB serial live log" listed as accepted on hardware, captured live 2026-11-04); ②A is only measured on SM7150 (no apps_smmu premise, does not apply to K60), and the K60 adaptation (ios-sweet-k60 0143/0148) has **0 on-device runs** (gap table text at commit `b2ae97e`); ③the UniXNU mainline has only 1 USB commit across all branches (`b9ecfdb`, host-side tool only, zero kernel-side implementation); ④the kernel hard prerequisites (SMMU SID0/GCC/DMA high word/cache) are identical for both paths, ECM adds three more failure surfaces (ifnet/mbuf/UDP) and Windows has no inbox driver.
- **Decision**: USB log channel = pong-usb CDC-ACM shape, single point `bsd/dev/k60_usblog.c`, `k60_usblog=2` one mode to the end (no v1/v2/v3 tiers); host side a driverless Windows usbser COM port. The ECM recommendation in `USB-LOG-CHANNEL.md` is void (that document already carries a correction pointer in §0, the original text is kept for reference). If a network shape (KDP/gdb) is needed later, start a separate item once the channel is stable.
- **Implementation points (settled with the case)**: quiesce order halt→SMMU→CSFTRST; SMMU bypass ports `SmmuTakeover.h` and adds R-B1 (NUMS2CB refusal); C3's UFS wait changes from "kext export" to "worker hardware polling SMR 0xe0" (the kernel proper cannot reference kext symbols at link time, semantically equivalent and more truthful); ring consumption obeys D-2026-11-04-02 (read-only, independent cursor, seqlock double read).
- **Verification**: on-device criteria and the failure-shape matrix are in `E:\k60-work\usb-a-stage\REPORT-CDC.md` §4/§5 (host receives a real console byte stream = the channel is up).
- **Rollback**: removing the `k60_usblog` boot-arg returns to the status quo; the image is only booted, never flashed, zero persistent side effects.
- **Related files**: `references/USBM-LOG-CHANNEL-AUDIT.md` §9/§10/§11, `E:\k60-work\usb-smmu\` (DESIGN/RISKS/draft), `E:\k60-work\usb-a-stage\REPORT-CDC.md`, pitfall log items 39/40.

> **Purpose**: every "do it this way, not that way" decision — **the single authoritative source (SSOT) for conclusion-type information**.
> **Who should read it**: one of the three a new agent must read on entry; come here for the number when citing any settled conclusion.
> **Boundary**: problems/symptoms belong in ISSUES.md; lessons/30-second check in PITFALLS*.md; the commit stream in HISTORY-LEDGER.md. Where other files mention the same conclusion they keep one sentence + a pointer to the D-number.
> Reverse chronological. Each entry: date, background, evidence, decision, verification, rollback, related files.
> Only write what has evidence; anything without physical evidence is marked "to be verified". New entries are appended at the **very top** (below §1).
> **Known numbering anomalies (recorded, not fixed unilaterally)**: two `D-2026-11-03-04` entries exist; after D-17/18 were inserted the top numbering is not strictly reverse chronological.

## D-2026-11-04-02 console ring decided as "single writer / multiple readers, each with its own cursor"

- **Date**: 2026-11-04
- **Background**: the console full-capture research (`references/CONSOLE-FULL-CAPTURE.md`) is final and entering implementation. The kernel ramoops ring (physical `0xA7000000`, 2 MiB, `DBGC` header sig/start/size, no read pointer) will have several consumers: the file drainer (`kern.pong_ramoops` sysctl → Data volume, patch `0243-k60-console-export.patch`), the future USB/ECM log stream (k60_usblog thread), and any later reader.
- **Evidence**: writer implementation `osfmk/arm/arm_init.c:117-173` (busy spin, contention drops bytes); `pong_ramoops_console.h:16-20` (header only sig/start/size); the hakios `sweet_log_copy` callers keep their own cursor, precedent (`USB-LOG-CHANNEL.md:92`); the current `k60_usblog.c` only reaches the ep0 probe and does not read the ring yet (usb-a-stage measurement).
- **Decision**:
  1. Ring = **single writer, multiple readers**: one writer only (console hook + Adreno diagnostic bridge), each consumer maintains its own independent 64-bit stream cursor, **whoever gets there first reads, no arbitration between them**;
  2. **No reader may write the 12-byte header or take the busy lock** (a reader taking the lock makes the writer drop bytes); consistency comes from a seqlock double read + bounded retries;
  3. Wrap-around "drop the old, keep the new" treats every reader the same, each side records its own GAP, no one eats another's data;
  4. The ring's physical layout (12B header + data area) is unchanged; capacity changes only touch `PONG_RAMOOPS_CONSOLE_BYTES` (the DT reserved region is actually 4 MiB, `mem-audit-dump2.txt:41`).
- **Verification**: once the USB channel lands, run both consumers for one round and compare the two GAP counts against the consistency of the files written to disk.
- **Rollback**: remove the reader side (sysctl / USB stream), the writer semantics are unchanged.
- **Related files**: `references/CONSOLE-FULL-CAPTURE.md`, patch `0243-k60-console-export.patch`, `osfmk/arm/arm_init.c`, `USB-LOG-CHANNEL.md`.

## D-2026-11-04-01 XNU-stage evidence collection fixed as screen photos; ramoops is not a dependable forensic channel

- **Date**: 2026-11-04
- **Background**: the kernel `console_write` does have a ramoops bypass (`osfmk/console/serial_console.c:517-575`, 2 MiB ring starting at physical `0xA7000000`), and "after a freeze, boot TWRP and read ramoops for the log" was once the plan; on 2026-11-04 06:03 TWRP was measured (Fuutao 5.10.237) to have no `/dev/mem`, no `/dev/kmem`, and adb dropped off right after (I-20261104-01).
- **Evidence**: `serial_console.c:517-575` source; the 2026-11-04 06:03 field record (both device nodes No such file or directory); **user confirmation on site 2026-11-04: after an XNU reboot/reset the ramoops content cannot be read in any later system — not in TWRP, not in Android**.
- **Decision**:
  1. **XNU-stage evidence collection is fixed as screen photos** (RECORDING-RULES §7 procedure). The ramoops channel is **structurally unusable, not a timing problem**: the action that precedes reading the log is itself a reboot (into TWRP/Android), a reboot always clears DRAM, so no usable window exists in the flow — no plan or report may again list steps like "read ramoops / devmem / kcore" or "grab it before the reboot";
  2. **The only workable fix (user's own words): "unless the USB log channel inside XNU is opened up."** That is, the kernel itself pushes the console stream out over USB before the reset, depending on no post-reboot read — which is exactly what sidesteps ramoops' "gone on reboot" deadlock. Known death point: the SMMU path in `k60_usblog.c` — apps_smmu stream 0 has no context → TZ forces a full device reset (I-20261103-04); a way through already has a draft (SMMU stream 0 context design). **This item is marked a necessary parallel mainline item (debug amplifier)**: it directly decides how much information each trial round carries — right now a round yields one screen photo, once the channel is up each round yields a full console stream. (The flash persistence route is rejected too: it needs write capability and a published driver, which we do not have.)
- **Verification**: this decision is in force when a text search of every subsequent evidence plan finds no "read ramoops" style step; the screen-photo procedure runs per §7; the USB log channel is up when "the host side receives the XNU console stream".
- **Rollback**: if the USB channel turns out to be unworkable, append a new DECISIONS entry and reconsider; this item does not block mainline evidence collection (screen photos are the floor).
- **Related files**: `osfmk/console/serial_console.c`, `docs/PITFALLS-FROM-HISTORY.md` item 16, `docs/ISSUES.md` I-20261104-01, PITFALLS P-10, ISSUES I-20261103-02/I-20261103-04.

## D-2026-11-03-18 Single source of geometry truth + full-range backup before writing + evidence sidecar/sampling cap (three rules, direction approved by the user)

- **Date**: 2026-11-03 (rules laid down after this round's unixnu resize/evidence post-mortem)
- **Background**: this round exposed three process gaps at once — ① the manifest generation script `tools/make-shngroot-manifest.py` L22-26 writes planned sizes as truth values, producing a wrong geometry manifest and writing it to disk (I-20261103-11, the root cause of the v2–v5 mount root failures); ② evidence was read off the device using the wrong geometry + the dump had no sidecar, which at one point produced the false verdict "all three windows destroyed" (I-20261103-12); ③ the pre-write backup range at 17:09 was smaller than the write range (I-20261103-13).
- **Evidence**: four-manifest parse comparison (draft `d443e541…` / final `33626441…` / v2 `5dfc7ea7…` / `rb-manifest.bin`); `evidence/blocks/` recheck (OS header byte-identical to the 03:40 rollback, sha `6fed98dd…`); `archive/rollback-v2-ponginit/ROLLBACK-METADATA.json`.
- **Decision**:
  1. **The single source of geometry truth** = the device's in-service SHNGROOT manifest or its rollback copy; no script may hard-code window offsets/sizes; before a manifest is written, assert `OS off==0x100000 && SystemOS off==0x12FE00000` (when the device truth changes, change the assertion first and then walk the procedure).
  2. **Full range backed up before writing**: the backup range of any write action must be ≥ the actual write range (whole window, not a head sample), the backup sha256 must read the same twice before release, and rollback copies are registered in the ROLLBACK metadata.
  3. **The two-piece evidence kit**: every dump must write a same-name sidecar json (source device, skip, bs, count, byte offset formula, time, sha256); no sidecar means no evidence; evidence collection does only targeted sampling (≤ 64 KiB per read, serial, with a total cap), never a whole-disk/whole-window read.
- **Verification**: the next write/evidence run executes this checklist and writes back into this entry's "verification" field; the first manifest generated after the `make-shngroot-manifest.py` fix is compared field by field against the in-service device manifest.
- **Rollback**: process-layer rule, no technical rollback; entry revisions go through the normal DECISIONS append.
- **Related files**: `tools/make-shngroot-manifest.py`, `/tmp/build-manifest.py` (positive precedent), `docs/PITFALLS-FROM-HISTORY.md` items 6–14 added in the 2026-11-03 round, `docs/RECORDING-RULES.md` §8.

## D-2026-11-03-17 Branch convergence: each repo keeps only main (+archive), every milestone becomes an annotated tag

- **Date**: 2026-11-03 (user approved "closing it up")
- **a5-timeout verdict (verdict first, then disposal)**: `fef75ea` (payload menu countdown `timeout = -1 → 5`) **was fully absorbed by the mainline** — current main `board.toml:103-110` contains `timeout = 5` and a verbatim-identical comment (including the 2026-10-29 18:47 measurement record) → verdict: useless, **no tag, delete directly**; diff archived at `docs/archive/a5-timeout-fef75ea.diff`.
- **Tag top-up (annotated, all pushed and ls-remote-checked for the deref sha)**:
  - mondrian new `v0.1.0-progressbar-device` (→48abe35), `v0.1.1-ios16-main-merged` (→3c1bea3); existing `v0.0.9-premain-8598c97`, `v0.1.0-progressbar` (→66a603f), `v0.2.0-darwin24-archive` (→10d1be3).
  - fork `v0.1.0-progressbar-core` (→db7177c, already on the remote).
  - uefi new `v0.1.1-fd-darwin22` (→6244582); existing `v0.1.0-high-window-fd` (→e06211d).
- **Remote branch deletion (executed after all tag checks passed)**: mondrian deletes 5 (`progress-bar-20261102`, `baseline/progressbar-device-20261102`, `ios16-main-20261103`, `fix/k60-measured-high-window`, `a5-timeout`); fork deletes 1 (`baseline/progressbar-core-20261102`, `k60build` kept = in use by the build); uefi deletes 2 (`baseline/high-window-fd-20261102`, `fix/k60-measured-high-window`). All succeeded.
- **Local branch deletion (`git branch -d`, not -D)**: mondrian deletes `baseline/*`, `main` (the old darwin24 line); fork deletes `baseline/*`; uefi deletes `baseline/*`, `main`. **Skipped**: mondrian `ios16-main-20261103` (`-d` reports not fully merged — local main is already deleted so the ancestor chain is unreachable, kept per discipline), the three checked-out branches (mondrian/uefi `fix/...`, fork `k60build`), fork `main`/`smp-0340` (checked out in other worktrees). The gone upstreams of the checked-out branches were cleaned with `--unset-upstream`.
- **Wrap-up cleanup (user approved the same day)**: mondrian local `ios16-main-20261103` (`c39ff29`) after a pre-check (`rev-parse` same sha as `origin/main`, `log -1 %H` matching) was deleted with `git branch -D` — the tip content had reached the remote main and tag `v0.1.1-ios16-main-merged` anchors the same content. Fork remote `k60` (`db7177c`) is kept untouched (a fork-inherent branch, not one of our work lines, already marked in REPO-BRANCH-MAP).
- **Final shape (ls-remote measured)**: mondrian = `main`(c39ff29) + `archive/darwin24-main-20261103`(10d1be3) + 5 tags; fork = `main` + `k60` + `k60build` + 1 tag; uefi = `main` + 2 tags.
- **Revert method**: every deleted branch sha is anchored by a tag (or a diff archive), `git push origin <sha>:refs/heads/<name>` restores it.
- **Related files**: `E:\k60-work\git\conv-*.txt`, `docs/archive/a5-timeout-fef75ea.diff`.

## D-2026-11-03-16 Push 11 commits + one-shot switch of remote main to the iOS16 mainline (executed)

- **Date**: 2026-11-03 (user confirmed execution)
- **Phase one (normal push, all succeeded)**:
  - mondrian `fix/k60-measured-high-window` → origin same-name branch (new), remote = `3c1bea3` = local.
  - fork `k60build` → **the `fork` remote** (Emilelu/UniXNU; `origin` is the org repo where we have no permission, the first attempt pushed there by mistake and got 403, then switched to fork), remote = `066a3da` = local.
  - uefi `fix/k60-measured-high-window` → origin same-name branch (new), remote = `6244582` = local.
- **Phase two (switch main, the only force step)**:
  1. Fallback tag `v0.0.9-premain-8598c97` (annotated, tag obj `4a795e57` → `8598c97`) pushed first and its existence verified.
  2. A temporary worktree builds `ios16-main-20261103` from `progress-bar-20261102` (`66a603f`) and merges `fix/k60-measured-high-window` with `--allow-unrelated-histories`; the only conflict = `README.md` add/add, resolved per the user's ruling: the device line is the body + a "kernel baseline (progress-bar-20261102)" chapter is appended (baseline sha/capability/known defects recorded as-is, no facts rewritten). merge commit = `c39ff29`.
  3. Three self-checks all passed: ①13 key paths (board/dts/series/scripts/docs/configs/feeds/lock) merge tree sha equal to the device branch one by one; ②series item count 123 on both sides; ③the 5013 differing paths in `git diff` are all kernel source tree files the device branch does not have + README (expected).
  4. Force push: `git push --force-with-lease=refs/heads/main:8598c9797d455dfe275d889c3a873ca0b0d38796 origin ios16-main-20261103:main` → `8598c97..c39ff29`.
  5. Remote verification: main = `c39ff29`; `archive/darwin24-main-20261103` (10d1be3), `progress-bar-20261102` (66a603f), `baseline/progressbar-device-20261102` (48abe35), `fix/k60-measured-high-window` (3c1bea3), `a5-timeout`, tags `v0.0.9-premain-8598c97`/`v0.1.0-progressbar`/`v0.2.0-darwin24-archive` all present.
  6. Default branch unchanged (still main).
- **Final remote branch shape**: `main` = the iOS16 mainline (the development mainline, moving forward); `progress-bar-20261102` = milestone kept permanently; `baseline/*`, `archive/*` = kept as anchors; `fix/k60-measured-high-window` = device config work line (already merged into main, may keep being used or be retired, user to decide).
- **Revert method**: `git push --force-with-lease origin 8598c97:main` (tags/archive branches all present).
- **Discipline observed**: the xnu-work dirty tree untouched, the build tree untouched, reference repos untouched; fork repo remote ownership recorded (origin=org read-only, fork=own writable); submodule pointers not bumped.
- **Related files**: `E:\k60-work\git\push-p*.txt`, `p2-*.txt`, `docs/MAIN-SWITCH-PLAN.md`.

## D-2026-11-03-15 Three sets of dirty changes tidied into compliant commits (mondrian 6 + fork 4 + uefi 1) + local submodule commits

- **Date**: 2026-11-03
- **Background**: mondrian 55 items, fork 9, uefi 3 uncommitted changes, tidied into feflow-compliant commits per the grouping plan the user approved; one commit per group, no push, no file content changes (sole exception: the `unixnu.lock` xnu pin `d8b80295` restored to `1b191cb`, see ISSUES I-20261103-09).
- **Commit list**:
  - mondrian (`fix/k60-measured-high-window`, 48abe35 → 3c1bea3): `738c6e2` chore(scripts) executable bit on 37 scripts / `5e97e9d` fix(board) 4.75 GiB high window (board.toml+dts) / `c28f5e8` chore(lock) PongUfs pin / `28d358c` feat(series) 4 diagnostic probes into the series (removes 0240) / `f06cd07` feat(scripts) patch-armcpu-validate.py / `3c1bea3` docs(porting) 3 docs+AGENTS+porting.toml.
  - fork (`k60build`, db7177c → 066a3da): `832b5cd` chore(gitignore) / `a21789e` feat(vendor) c++filt shim restored / `711abc1` fix(build) HOST_CC/MIG environment variables / `066a3da` feat(payload) armcpu patch automation (the sandbox hook references a script that does not exist, recorded in ISSUES I-20261103-08).
  - uefi (`fix/k60-measured-high-window`, e06211d → 6244582): `6244582` fix(fd) Darwin22 boot_args + XNU High Arena descriptor.
- **Submodule local commits (local only, not pushed to the remote, no parent pointer bump)**: XnuPrelink `d2e15c85d413661dca474be15d433cbb9d3cd8eb` (emit_prelink.py adjustment); Mu_Basecore `3d2a9fab4eea41634a0cb4a2feb2580afc59d090` (11 files K60 firmware fix). **Machine swap / rebuild needs the working copy carried along**.
- **pong-driver disposal**: the original V1 vendor commit `315cf99` is abandoned (its disk content vanished + audit found 11 of 12 items have same-source copies in the mondrian repo and can be dropped, only `shim-bin/c++filt` is unique — restored because `build-xnu-4k-baseline.sh:240-247` depends on its shim-bin being on PATH, commit `a21789e`). `315cf99` stays in the reflog, not gc'd.
- **Not committed**: mondrian `mac-build/` (94 MB of build output), 3 orphan patch drafts (zzyb-cryptex / zzyc-skip-launch / quiet-watch, not in series, left untracked, see HISTORY-LEDGER §7.2); fork `pong-driver/` (a symlink farm, gitignored wholesale), `pong-adreno-*/`, the profiles 18.7.10 experiment directory.
- **Verification**: `git status --porcelain` rechecked in all three repos — mondrian has 4 untracked items left (mac-build + 3 orphan patches, all deliberately kept); fork has only submodule pointers (not bumping is deliberate); uefi has only submodule pointers (same). Sensitive-data scan: zero hits.
- **Rollback**: everything is new unpushed commits, `git reset --hard <old HEAD>` is enough (mondrian `48abe35`, fork `db7177c`, uefi `e06211d`).
- **Related files**: `E:\k60-work\git\` (msg-*.txt, commit-log-*.txt, pong-driver-audit-*.txt)

## D-2026-11-03-14 Route decision: iOS 18 (Darwin 24) work waits until iOS 16 is mostly fixed

- **Date**: 2026-11-03 (verbal decision by the user)
- **Nature**: route decision, not a todo.
- **Decision**: the iOS 18 (Darwin 24) route is not pursued in parallel; it starts once iOS 16 (20G81) is basically usable.
- **Basis**: the darwin24 archive line is fully frozen — `archive/darwin24-main-20261103` (45 commits, tip `10d1be3`) + tag `v0.2.0-darwin24-archive` are both pushed, it can be resumed at any time, no re-archaeology needed.
- **Technical difference to remember (for direct reuse later)**: Darwin 24 hard-requires a system-proxy persona; pong solves it by pre-creating two personas with `pong_persona_bootstrap` (`pong-sys` uid=-1, `pong-mobile` uid=501); **Darwin 22 (our 20G81) needs no persona and still reaches launchd** — do not apply the 16 experience directly to 18.

## D-2026-11-03-13 darwin24 archive branch pushed (overrides D-12's "push straight to main" recommendation)

- **Date**: 2026-11-03
- **Background**: the user rejected D-2026-11-03-12's "push directly to main" recommendation, reason: the 45 commits are basically no help to the current iOS16/20G81 fixes (17 build-chain commits belong to the iPadOS18 line, 3 are the old route-a-17 series, the rest docs/research/ledger; only 2 payload probes have reuse value), so they should not go on main.
- **Execution**: mondrian creates `archive/darwin24-main-20261103` (= local main tip `10d1be3`) and `push -u origin`; annotated tag `v0.2.0-darwin24-archive` (tag object `26b45cd` → `10d1be3`) created and pushed. **Remote `main` not pushed, not touched** (still `8598c97`), local main as it was.
- **Verification**: `ls-remote` confirms five remote branches (`main`, `a5-timeout`, `progress-bar-20261102`, `baseline/progressbar-device-20261102`, `archive/darwin24-main-20261103`) + two tags (`v0.1.0-progressbar`, `v0.2.0-darwin24-archive`).
- **Relationship record**: the darwin24 archive line and the iOS16 mainline (`progress-bar-20261102`) do not mix; the usability verdict "only `9807d4b`/`58746fc`, the two payload probes, are reusable" is recorded in HISTORY-LEDGER §7.1.
- **Discipline**: zero force push, zero reset, remote main unchanged.
- **Rollback**: delete that remote branch and tag (pure new refs).

## D-2026-11-03-12 Branch cleanup batch (conservative reading) and the verdict on main's 45 commits

- **Date**: 2026-11-03
- **Background**: the user replied "all as you suggest" to D-2026-11-03-11's deletion list, executed with the conservative reading (anything with unique commits is kept).
- **Deleted (existence before / absence after both checked, remote rechecked via ls-remote)**:
  - Local: mondrian `fix/darwin24-cpu-first-boot` (same commit as the active branch, `48abe35`); fork 16 (`k60c2/c3/c4/cpu/dt/edit/push/roots/roots2/oscfg/wf154` + `corek60/coretc/k60rev/wf15/wf26`, all with 0 unique commits, already merged into `fork/k60`; the last 5 had their stale registrations cleaned with `git worktree prune` first).
  - Remote: mondrian `k60`, `route-a-18` (already merged into main); fork 17 org snapshot topic branches; ios-sweet-k60 fork's `cache-ci`, `fb-probe`.
  - Directories: `~/hackios/work-display/device`, `~/hackios/work-display/pw` (tarred to `~/k60-archive/2026-11-03/work-display-device-pw-backup.tar.gz` before deletion, 1.7 MB; no process holding them; the `work-display` match in `make-pong-adt.py` was a false positive on `artwork-display-gamut`).
- **Kept**: remote `a5-timeout` (unique commit fef75ea); local `smp-0340` (unique commit `4d6d0e4`, checked out in `~/smp-core`); every baseline branch and tag. Failures: 0.
- **Verdict on main's 45 commits** (`git rev-list --count origin/main..main` = 45, attached to local `main`, upstream=`origin/main`; also contained by `fix/k60-measured-high-window` and `baseline/progressbar-device-20261102`):
  - Six subject categories: darwin24 build chain 17, darwin24 docs/handoff 12, route-a-17 endpoint 3, upstream research/spec 6, payload probes 2, merge nodes 2, branch ledger 3.
  - Credential scan: `ghp_/gho_/password/secret/api key/PRIVATE KEY/token` zero hits.
  - Sensitive points: the device serial `6033dbec` in 5 new places (**already present in five documents on origin/main**, not newly exposed); `deepseek-harness` absolute paths are newly exposed (`/mnt/c/Users/Emilelu/Documents/deepseek-harness/…`, not credential material); the rest are local WSL/Windows working paths.
  - Relation to the 123-patch series: no content overlap; only `e5f23c4`/`6e94f41` once changed `patches/xnu/series` to the 17.7.11 62-item old set (main now carries 64 items), the active 123-item series was never committed, so there is no conflict.
- **Push recommendation (not executed this round, awaiting user confirmation)**: recommend **pushing straight to main** (fast-forward, `git push origin main:main`). Reason: main's identity is the darwin24 archive line, the 45 commits are its proper content; `progress-bar-20261102` is a kernel source tree branch with unrelated history and the two will not be confused; the A/B anchor is already carried by `baseline/progressbar-device-20261102`, no need to create `archive/darwin24-main-20261103` as well. Belt-and-braces alternative: `git push origin main:refs/heads/archive/darwin24-main-20261103` (create archive branch) + `git push origin main:main`.
- **Related files**: `E:\k60-work\git\main45-report.txt` (per-commit list and the raw scan text), `E:\k60-work\git\analyze-main45.sh`.

## D-2026-11-03-11 Repo branch tidy-up and progress-bar baseline archive (git state inventory + baseline pushed to GitHub)

- **Date**: 2026-11-03
- **Background**: the user asked for an inventory of branch state across 6 owned repos (mondrian/uefi-mondrian/UniXNU fork/ios-sweet-k60/PongUfs/sm8475-common), and for the "reaches the progress bar" baseline (2026-11-02 20:03, boot `302a001b48fc…`) to be pushed to GitHub as a reproducible commit sequence; two hard requirements were added midway: commits uniformly follow feflow/git-commit-style-guide (original retrieved and archived at `references/feflow-git-commit-style-guide.md`), and major progress points get an annotated tag + a baseline branch and are registered in the ledger.
- **Key facts (inventory)**:
  - mondrian local `main` is 45 commits ahead of GitHub, unpushed; the active 123-item series is **uncommitted working tree changes** (versus the fix branch commit version −0240 +4 zzzz probes; main only has the old 64-item set).
  - The 4 mainline diagnostic files (`kern_exec.c`/`kern_exit.c`/`kern_minimac.c`/`MiniIOMobileFramebuffer.cpp`) were previously on no branch, only in the xnu-work working tree.
  - Of fork's 18 local branches 16 are fully merged into `fork/k60` (0 unique commits); `smp-0340` has 1 unique commit; the 17 remote topic branches are all org snapshots from the time of the fork.
  - mondrian remote `k60`, `route-a-18` are already merged into main; `a5-timeout` has 1 unmerged commit (only changes the board.toml menu countdown).
- **Decisions/actions**:
  1. Baseline archive: `git worktree add` from the xnu-work repo into `E:\k60-work\git\progress-bar-20261102`, using a self-contained root `cad1c22` (tree byte-identical to apple-oss `1b191cb`; the shallow clone's dangling parent pointer made GitHub reject it, so the root was rebuilt parentless with `commit-tree` and the commits replayed by rebase) + one commit per patch for all 123 patches (applier `git apply`, fully consistent with the build chain's `patches.py`) + a single diagnostic residual commit (`e4778db`, byte-identical to all 125 dirty paths of xnu-work after replay) + a README docs commit (`66a603f`).
  2. Push: mondrian gains `progress-bar-20261102` (pushed in 3 fast-forward batches, final `66a603fbf1bd75ff2ec6a0fe3db1b5c159c9a6a4`) and `baseline/progressbar-device-20261102` (`48abe35`); fork gains `baseline/progressbar-core-20261102` (`db7177c`); uefi gains `baseline/high-window-fd-20261102` (`e06211d`).
  3. Tags (annotated, all pushed): `v0.1.0-progressbar` (mondrian, `66a603f`), `v0.1.0-progressbar-core` (fork, `db7177c`), `v0.1.0-high-window-fd` (uefi, `e06211d`). The tag messages carry the achieved capability + image sha + known defects.
  4. Record: the milestone table goes into `HISTORY-LEDGER.md` §7; the commit convention mapping goes into `COMMIT-CONVENTION.md`.
- **Interruption and recovery**: the first re-rooting rebase was interrupted by a machine reboot (the WSL vhdx kept the rebase-merge intermediate state at 59/125); after checking against ORIG_HEAD, `rebase --abort` returned to `9e24ab9` and the rerun succeeded; xnu-work was unaffected throughout (detached @1b191cb, 125 dirty paths unchanged).
- **Verification**: after pushing, `git ls-remote` on all three repos checked sha by sha; the replayed tree was compared byte for byte with xnu-work (121 paths covered by the series + 4 diagnostic files added).
- **Rollback**: delete the new remote branches/tags (all new refs, no existing branch touched; local archives not deleted).
- **Discipline observed**: no branch deleted (the deletion list was submitted as a recommendation only, awaiting user confirmation); no force push; nothing committed or rewritten in xnu-work; reference repos untouched.
- **Related files**: `E:\k60-work\git\` (replay-baseline.sh, msg-*.txt, k60-readme-section.md), `docs/COMMIT-CONVENTION.md`, `docs/HISTORY-LEDGER.md` §7.

## D-2026-11-03-10 Ledger of changes after the progress-bar baseline (11-02 20:03) and the attribution of "UI gone" (USB special section included)

- **Date**: 2026-11-03
- **Background**: the user asked "what changed after the version that reached the progress bar, and why does it not reach the progress bar", and asked for the USB channel changes (`k60_usblog`) to be characterised separately. Baseline = 2026-11-02 20:03:36 boot (boot `302a001b…` / payload `0854bb38…` / kernel macho `65fbe51e…`; composition = xnu baseline commit `1b191cb` (xnu-8796.141.3, the 08-14 upstream tag, **not a 11-02 commit**) + patch series + 4 mainline diagnostic/stand-in files).
- **Commit-layer facts (git log measured, read back 2026-11-03)**: on 2026-11-02 the three repos had **zero commits** — UniXNU-fork `/tmp/k60build` (HEAD `db7177c` 10-31), `UniXNU-mondrian` (HEAD `48abe35` 11-01), `uefi-mondrian` (HEAD `e06211d` 10-31); every change that day was uncommitted working tree (`git status`: xnu-work about 100 modified + 17 new files).
- **Post-baseline change ledger** (by time; nature = diagnostic/feature/build chain/config/data):

  | # | Time | Batch | File/lines | Nature | Artefact and on-device |
  |---|---|---|---|---|---|
  | 1 | 11-02 20:42 | kcdata version STR | `kern_exit.c` 150-240/2340-2370 | diagnostic | image `6153c2aa…` (kernel `64ae6488…`) run on device; STR classification sig=6 self-kill/sig=5 killed took effect (IMG_0180.JPG + crops 22:12-22:20) |
  | 2 | 11-02 evening | heartbeat round→histogram round | `kern_exit.c` (KX! rate limit/histogram) | diagnostic | `db9f3c8b…`/`a73e80c8…` (mkerr=17), `ed328cfc…`/`cc8cf34e…` (mkE=17/28) all run on device (I-20261102-12); build-verification missing (overridden) |
  | 3 | 11-03 00:5x | A-tier tree build + 0300 | `bsd/dev/k60_usblog.c` (new, 608 lines), `bsd/conf/files`, `arm_init.c:672-677`, `bsd_init.c:1318-1325` | **feature (USB DWC3, boot-arg gated)** | `boot-a-usblog2` (arg=2, ~35 s SMMU reset, I-20261103-04)/`boot-a-control` (no arg, vnode panic, I-20261103-03) |
  | 4 | 11-03 early morning | 4.75 GiB step repackage | ADT darwinboot-memory-size `0x100000000→0x130000000` | config/build chain | `e5171421…` (payload `59faf30e…`, kernel `c6ed3cae…`), **not on device** (hardware_tested:false) |
  | 5 | 11-03 | P1 argfix | only payload unixnu.toml gains 7 args (kernel byte-identical `ac896498…`) | config | `310c25a8…` on device: vnode panic gone, KX! 78 storm |
  | 6 | 11-03 | P2-lite argfix2 | `kern_minimac.c` sync + KX! print dimension change | feature stand-in sync+diagnostic | `b99064f1…` on device: 78 unchanged, Sandbox hypothesis disproved |
  | 7 | 11-03 | 0302 | `kern_exec.c` three places `0x80000000→0x600000000` (L7437/7447/7451 area) + exec error code + pid→path | **feature (Data cap relaxed) + diagnostic** | `9478a25f…` on device |
  | 8 | 11-03 | 0303 heartbeat | `kern_exec.c`/`kern_exit.c` (K60HB) | diagnostic | `73a0ad0c…` on device (`dw=20354 dm=1`) |
  | 9 | 11-03 | 0304 | ler/lw + KX? dimension change (about 12 lines) | diagnostic | `41d81932…` on device (`ler=13 lw=spawn`) |
  | 10 | 11-03 | 0305 | site= six places (`kern_exec.c` L3838/3877/3931/4310/4322/4475, about 8 lines) | diagnostic | `bb0498dd…` on device (10:47:22, `site=1`) |
  | 11 | 11-03 03:30+ | **environment: Data volume replaced** | sda38 @0x261100000 written with the 19.87 GiB new seed (`adbbf0dd…`) + manifest `33626441…` | **data** | not an image; the environment for every boot after it (D-2026-11-03-04) |
  | 12 | 11-03 11:51 | A1 | baseline snapshot `302a001b…` + new Data | — | K60SELF panic (`datastage=0 dataerr=-22`), D-2026-11-03-09 |

- **Per-item verdict "can it cause the failure to reach the progress bar"** (①enters XNU ②framebuffer/backboardd ③spawn):
  - #1/#2/#8/#9/#10 (diagnostic): the full diff of the three mainline diagnostic files (`kern_exec.c` 286 lines, `kern_exit.c` 257 lines, `MiniIOMobileFramebuffer` 98 lines) is **all diagnostic, zero functional change on the spawn/display path** (the user has reviewed the conclusion, this item cites it without re-overturning it) → no effect on ①②③. **Confirmed**.
  - #3 USB: see the special section below → inert in every round except the usblog2 one, **does not explain the UI disappearing**. **Confirmed**.
  - #4: not on device, unrelated to the current symptom.
  - #5: after argfix the boot-args match the full 4g-quiet set (I-20261103-03) → equivalent to the baseline, not a regression source.
  - #6: whether the stand-in registers or not does not change the 78 shape (P2-lite rechecked on device) → no observed effect on ②③.
  - #7: the relaxation is one-way, and it is a precondition for the A tier to mount the new Data; it narrows nothing for the baseline/old Data → it produces no new failure.
  - #11 new Data: **not excluded, prime suspect**. Mechanism: the mainline kernel's Data check expects the old layout (7420 MiB offset / ≤2 GiB scale / old volume UUID), the new 9745 MiB offset 19.87 GiB seed is refused with `-EINVAL` — A1 already proved a mainline image must die on the new Data (D-09). Note: the A tier **can mount** on the same new Data (`dw=20354 dm=1`) and still shows no UI → the A tier's missing UI may have another, independent root cause.
  - ①The A-tier packaging chain (`./unixnu payload` vs `package-textonly.py`, ramdisk/ADT/trustcache byte-level differences): **not excluded, secondary suspect**; no byte-level audit done. A1 panicked at the Data self-check itself, so it could not separate this item.
- **USB special section (five questions)**:
  1. **Is it compiled into the image**: yes, the condition is board config only — `0300-k60-usblog-ep0.patch` adds it to `bsd/conf/files`; the file body is `#if defined(ARM64_BOARD_CONFIG_PONG)` (`k60_usblog.c:35`, always true in this build). Binary evidence: every A-tier artefact contains 28 `K60 USBLOG` strings + the `k60_usblog_init` symbol (grep on boot-a-usblog2/control, payload-argfix/argfix2/20261103/0303/0304/0305 one by one); **the baseline snapshot `302a001b…` has 0** (the mainline tree never had the file).
  2. **Does it execute**: the call sites are unconditional (`arm_init.c:672-677`, `bsd_init.c:1318-1325`), but the function gates itself — `k60_usblog_arg()` (`k60_usblog.c:102-110`) returns 0 with no boot-arg → init returns immediately at `:167-170`, start at `:514-517`, **zero register access**. boot-arg binary evidence: `k60_usblog=2` appears only in `payload-a-usblog2.img` (1 place); control/argfix/argfix2/0305 all have 0.
  3. **Timing**: arm_init (before the thread subsystem) and the tail of bsd_init — both before the display service/backboardd; if activated (≥1) it really can block the UI, but that only happened in the `=2` usblog2 round (DMA→SMMU stream 0 fault→SoC reset, ~35 s, I-20261103-04).
  4. **Which boot images contain it**: baseline (302a001b/6153c2aa) = no such code; all of the A tier = code present, only usblog2 carries the arg.
  5. **Verdict**: **usblog is not the culprit for "does not reach the progress bar"**. Corroboration: argfix→0305 rounds survived for minutes each (KX! up to 300, heartbeat t=135+) with no 35 s reset; the only usblog-attributed failure is usblog2 (I-20261103-04).
- **Causal conclusion**:
  - **Confirmed**: after the baseline no change touched the display/spawn functional path; the baseline image must die in the Data self-check on the new Data (A1).
  - **Inferred (pending A2)**: the culprit for the missing UI = this morning's new 20 GiB Data (environment); until the A tier is retested on the old Data, the packaging chain stays a suspect.
- **Verification path**: A2 = write back `archive/unixnu-rollback-20261103-0330/rollback-0-0x24FB00000.bin` (sha `fca1ffaa…`) to restore the old Data → reboot the same `302a001b…`: **expected K60SELF passes + progress bar/backboardd return** → the environment is nailed down; then retest the newest A-tier image (0305 `bb0498dd…`) on the old Data: still no UI → the packaging chain becomes the prime suspect; UI present → both lines share one cause (Data).
- **Rollback**: this item has no code changes; A2 is itself the Data rollback.
- **Related files**: `candidates/4g-quiet*/build-verification.json`, `logs/boot-attempt-20261102-200610.log`, `usb-a-stage/stage-src/bsd/dev/k60_usblog.c`, D-2026-11-03-09, ISSUES I-20261103-04/07.
- **Appendix: reading self-check (violates the §7 consistency constraint, listed only, not changed, marked "needs recheck")**:
  1. `abn=302` (0304 round t=135 line, first read) — violates the confusable pair `3↔8`; the user has checked the true value: **382**. Any archive reference to 302 → needs recheck.
  2. `KE 38` "FDR_Loader malformed path" — a misread from the hole-punch truncation, void (P-08).
  3. A1 panic screen photo: the mutex address after line wrapping is 17 hex digits (wider than 64 bits), `panic_caller` wraps across lines → **digit count uncertain**; `ro_size=16666` (last digit 6, falls in the `5↔6` pair), `Bytes Traced 6448 / Uncompressed 19312` (single point) → screen-photo readings, low confidence; where D-09 cites them, carry this caveat. `sig=43474244` awaits cross-check against the source constant (can be upgraded).
  4. The 0303 three photos (`7A0F17BE…`/`75073806…`/`8864CC0C…`) and 0304 (`5940A4EC…`) heartbeat lines had their fields first-read without adjacent-line differencing → last digits fall in confusable pairs, single-point values → need recheck (the user has already checked `t=135 abn=382`, `KXP 24` per §7-7, preferred, no recheck).
  5. The 11-02 20:03 round's `backboardd first frame 1440x3200` has no photo archive (D-2026-11-02-06 says so explicitly) → stays at the "written paraphrase" evidence level, not upgraded.

---

## D-2026-11-03-09 A1 result: the archived mainline image (302a001b) panics K60SELF on the new Data environment (`dataerr=-22 stage=0`)

- **Date**: 2026-11-03
- **Background**: line A bisect step one — boot the archived mainline "progress-bar version" to the current device (new 20 GiB Data) to separate "build chain vs environment".
- **Evidence**:
  - Image check: `candidates/4g-quiet/boot-ios16-4g-quiet.img` actually reads sha=`e5171421…` (already repackaged by the 4.75 GiB memory step, not `6153c2aa…`); switched to the snapshot `bootimg/boot-4g-quiet-snapshot.img` (sha read back `302A001B48FC…` = the original 20:03 version);
  - boot: 11:51:37 fastboot OKAY, EXIT=0; then the device sat in a panic stall;
  - panic text (`evidence/screen-4g-quiet-a1-panic-20261103.png` sha `54B80ECC…`): `panic(cpu 3): K60SELF novar ro_base=… sig=43474244 ro_start=0 ro_size=16666 var_err=0 datastage=0 dataerr=-22 @kern_exec.c:8019`, nested `lock_mtx.c:194` ×5 → stall;
  - Code location: mainline [kern_exec.c:8099-8131](file://wsl.localhost/Ubuntu-24.04/tmp/k60build/out/mondrian/ipados-16.6.1-20G81/mondrian/tree/.cache/xnu-work/bsd/kern/kern_exec.c) — the `XNU_PONG_RAMOOPS_CONSOLE` self-check: `k60_data_attempt && native_owner_data_status != 0` panics (by design, reporting the Data mount failure + ramoops sig).
- **Decision (verdict, pending user confirmation)**: judge A1 as the **(b) environment branch** — the image itself is healthy (the same device reached backboardd yesterday), the mainline kernel refuses the new Data window replaced this morning (`-EINVAL` stage 0); the A-tier kernel can mount on the same new Data (`dw=20354 dm=1`) — the two Data checks behave differently, to be investigated. A2 plan: write back `archive/unixnu-rollback-20261103-0330/rollback-0-0x24FB00000.bin` (sha `fca1ffaa…`) to restore the old Data, then reboot the same image, expecting the progress bar to return.
- **Rollback**: no writes, no flash; the device sits in a panic stall and needs a physical power-button recovery.
- **Related files**: `bootimg/boot-4g-quiet-snapshot.img`, `evidence/screen-4g-quiet-a1-panic-20261103.png`, ISSUES I-20261103-05

---

## D-2026-11-03-08 78 = EACCES in the attribute section after xpcproxy posix_spawn activation (`ler=13 lw=spawn site=1`, read straight off the user's screen)

- **Date**: 2026-11-03
- **Background**: 0304 (`ler/lw`) + 0305 (`site=`) two pure-observation rounds. 0305 booted at 10:47:22 (sha `bb0498dd…`, payload `f7bb2e43…`, embedded kernel `17992331…`), EXIT=0.
- **Evidence**: 0304 screen photo (`evidence/screen-0304-heartbeat-20261103.jpg` sha `5940A4EC…`): `KX? #200/#400 … execerr=13 where=spawn path=/usr/libexec/xpcproxy`, every heartbeat line `ler=13 lw=spawn`, `kxq==abn` (the t=135 line abn=382 has been checked by the user on 2026-11-03; the KE 38 line is void); 0305 read straight off the screen by the user: **`site=1`** (consistent, not scattered).
- **Decision (verdict)**: 78 = launchd's posix_spawn of xpcproxy returns EACCES(13) **after activation succeeded, inside the attribute section (px_sa block, kern_exec.c L4366-4482)** → converges at `bad_px_sa:` (L4475, site=1) → spawn fails. Locked chain: `KX? comm=xpcproxy` ⇒ p has already been swapped to the child by `proc_exec_switch_task` (L4350) ⇒ the failure must be after activation; `kxq≈abn` (not 2×) ⇒ exec_activate_image itself did not fail. After excluding the in-section EACCES candidates by signature (setpgid does not check its own pid / setsid only EPERM / setsigvec only EINVAL) two remain: `proc_set_task_ruse_cpu` (L4459) and the in-section MAC hooks; methodology note: the site=1 label carries a fall-through ambiguity at label level, the next round refines to goto level (site=10..14 + psa_flags printing).
- **Verification**: wait for 0306 (goto-level site + attribute surface printing), one screen, one fixed point.
- **Rollback**: pure observation patch, remove from series; no behaviour change.
- **Related files**: `kern_exec.c` (0304/0305), `kern_prot.c:596` (setpgid EACCES semantics, already excluded from this flow's hits)

---

## D-2026-11-03-07 0303 heartbeat readings: Data 20 GiB claimed successfully (verified); the "78 never reaches exec" conclusion is overturned by `kxq==abn`

- **Date**: 2026-11-03
- **Background**: 0303 on device (09:50:59), heartbeat appears for the first time. Two key photos (`evidence/0303-screen-3-IMG_0187.JPG` sha `7A0F17BE…`, `0303-screen-1-IMG_0188.JPG` sha `75073806…`).
- **Evidence and conclusions**:
  1. **Data 20 GiB claimed + mounted successfully (verified, closed)**: `K60HB t=30 … dw=20354 dm=1` (every line from the first one on), `handle_mount:765: disk5s1 … block count: 5210112` (×4096 ≈ 20354 MiB), `K60DATA mounted ro=0 fstype=apfs`, `mount returned error=0 result=0 rw=1`;
  2. **"78 = userland EX_CONFIG, never reached exec" (the verdict in D-2026-11-03-06) is overturned**: `kxq` equals `abn` **point by point** across 12 sampling points (93/153/237/298/382/442/525/586/670/730/797/873, the t=135 line abn=382 has been checked by the user) ⇒ every 78 is accompanied by exactly one failed exec/spawn call. The real reason the 0302 round had "zero KX? on the whole screen" is **first-seen dedup + the screen cannot scroll**, the first-seen line was washed away, not that nothing happened;
  3. **The failure point is located "before KE stores the path"**: `KXP 76 /usr/libexec/xpcproxy` — the pid→path of the 78 process was not overwritten by the job path ⇒ the failure is in `execargs_alloc`/`exec_save_path`/spawn-attr, not namei/mach-o;
  4. The heartbeat mechanism verified: appears reliably every 15 s, `dw/dm` semantics correctly separated, storm rate stable at ~4.1/s; some jobs such as `remoted`/`usermanagerd` survive (spawn is not completely dead).
- **Decision**: release 0304 (pure observation, ~12 lines): `KX?` changes to "first seen + one extra print every 200 (with cumulative #n, path always printed, `path=-` when empty)"; `K60HB` gains `ler=` (most recent execerr, `-` when none failed) and `lw=` (exec|spawn|-); the next round's `execerr` value pins the layer directly (EFAULT→bad pointer/config not obtained, ENOENT→path layer, spawn→attribute layer).
- **Verification**: 0304 build 0 errors, marker strings `KX? #%u`/`ler=%s lw=%s` 1 hit each; dispatched 10:15:25 EXIT=0.
- **Rollback**: remove 0304 from series; no flash.
- **Related files**: `kern_exec.c` (all 0304 changes)

---

## D-2026-11-03-06 Verdict "78 = userland EX_CONFIG, never reaches exec" + 0303 periodic heartbeat

- **Date**: 2026-11-03
- **Background**: after 0302 went on device the whole screen had zero `KX?` (user confirmed), while the storm continued. Need to separate "instrumentation broken" from "78 never passes kern_exec at all".
- **Evidence**: the `KX?`/`KXP`/`KX#` marker strings have 1 hit each in kernel.macho and in the payload's embedded kernel; `bad_notrans` is the single convergence point for all failure exits of `exec_activate_image()` (execargs_alloc/exec_save_path/namei/permissions/vn_rdwr/imgact all `goto bad*`, nothing missed); the same series' `KX#` keeps scrolling on screen → the printf path works. **Zero `KX?` ⇒ no failure at the kernel exec layer ⇒ 78 is decided by xpcproxy in the userland configuration stage before execve (EX_CONFIG semantics match)**.
- **Decision**:
  1. Verdict: 78 = userland EX_CONFIG (pending final confirmation by `kxp=0` on screen — the pid→path table is only written at the exec entry, so if the 78 pid has no KXP it never reached exec);
  2. 0303 patch (pure observation, ~60 lines): `K60HB` prints `K60HB t=.. abn=.. xp=.. lag=.. mse=.. kxq=.. kxp=.. dw=.. dm=..` reliably every 15 s; `dw` records the raw window bytes **before** the three size checks such as L7512 (visible even when unclaimed), `dm` is set to 1 on a successful mount (the two quantities have separate semantics); the heartbeat has a double-fallback start (Data mount path L7509 + kern_exit first abnormal exit lazy, atomic cmpxchg once);
  3. The screen cannot scroll ⇒ one-shot prints are all unreliable, from here on diagnostics always self-report periodically.
- **Artefacts**: kernel `d943cbb4…` (previously `fe85c4e4…`); payload embedded `158d1b99…`; boot `boot-ios16-4g-quiet-0303.img` (sha `73a0ad0c…`, payload `4a425d3d…`); args verbatim identical to argfix.
- **Verification**: build 0 errors; the `K60HB` string has 2 hits, `KX?` 1 hit; dispatched 09:50:59 EXIT=0, awaiting the screen photo.
- **Rollback**: remove 0303 from series; no flash, no behaviour path changed.
- **Related files**: `kern_exec.c` (globals/heartbeat/datawin/datamnt), `kern_exit.c` (storm table at file level + k60_storm_count + kxp counting + lazy start)

---

## D-2026-11-03-05 Three variables in one build: Data 2 GiB cap raised + execerr printing + KX! pid→path (0302 patch)

- **Date**: 2026-11-03
- **Background**: the Data window already holds 19.87 GiB (D-2026-11-03-04) and the kernel needs a relaxed cap to claim it; the `exit=78` root cause is not located, so the exec error code and "which services are failing" are two needed observation tools. The three are the same round's decisive experiment (the cap is a feature, the other two pure printing, no interaction between them), merged into one rebuild to save on-device rounds; boundary: the printing changes touch no behaviour path.
- **Evidence**: the three `0x80000000` caps in `kern_exec.c` L7437/L7447/L7451 (Data mount check); the exec failure convergence points `bad:`/`bad_notrans:` (L2351-2354) and posix_spawn `bad:` (L4327); the KE hash block (L2185) stores only the path, not a pid mapping.
- **Decision** (patch `0302-data-cap-execerr-kxp.patch`, three independent hunks):
  1. The three caps `0x80000000`→`0x600000000` (24 GiB), keeping the `!size` and 4K alignment checks;
  2. exec failures print `KX? <pid> <comm> execerr=<err> where=<..> path=<..>` at `bad_notrans` (where=exec, covering namei/permissions/mach-o activation) and at posix_spawn `bad:` (where=spawn, the spawn-attr layer), 8-slot first-seen dedup on (comm,where,err), only failure paths printed;
  3. A rolling 128-slot pid→path table (recorded on every exec), `KX!` first-seen lines followed by an extra `KXP <pid> <path>`.
- **Artefacts**: source kernel `fe85c4e4…` (previously `a4a37775…`); payload embedded kernel `545c157e…`; boot `candidates/4g-quiet/boot-ios16-4g-quiet-20261103.img` (sha `9478a25f…`, payload `5e6d26f0…`); args verbatim identical to the full argfix set.
- **Verification**: build 0 errors; the `KX?`/`KXP` marker strings have 1 hit each; on device 09:14:50 EXIT=0, awaiting the screen photo to read (whether Data claims 20354 MiB, the execerr value, the KXP paths, the KX# shape).
- **Rollback**: removing 0302 from series is the rollback; no flash.
- **Related files**: `kern_exec.c` (3 hunks), `kern_exit.c` (1 hunk), ISSUES I-20261103-05

---

## D-2026-11-03-04 Data window written with 20 GiB (offset 9745/`0x261100000`) + manifest rewrite (incident and recovery included)

- **Date**: 2026-11-03
- **Background**: after P1 (D-2026-11-03-02) the 19.87 GiB Data image (sha `adbbf0dd…`) needed writing into the unixnu partition and the SHNGROOT manifest updating; device TWRP (integrated in the boot partition, root adbd) became the first reliable block-level write channel.
- **Evidence**:
  - TWRP verified: `uid=0`, `unixnu -> /dev/block/sda38` (32 GiB = 34,359,738,368 B), read speed 814 MB/s, the mount table does not contain sda38;
  - Rollback: `archive/unixnu-rollback-20261103-0330/` (9,928,040,448 B, sha `fca1ffaa…`, **read twice, identical**; the OS/SystemOS window digests recomputed and matching the manifest; ROLLBACK.json registered throughout);
  - Incident and recovery (PITFALLS P-09): the first write landed in the OS window at 0x26510000 because of a seek radix mistake (1.19 MiB of corrupted bytes) → restore-seg.bin written back → segment sha `5db74a2d…` matching → **OS digest rechecked `bc4c5670…` matching the manifest**;
  - The real write: seek=2494720 (formula `0x261100000/4096`, printed as evidence; **the user's spoken 2494030 was a slip, corrected per the formula and annotated**); 64 MiB probe (sha `cc6a9020…` read back identical) → 5 segments (4×4 GiB + 4,162,846,720 B) written via adb push + device-side dd, per-segment transfer sha identical segment by segment;
  - Final check: whole-window readback sha256 = **`adbbf0ddc4bbba0d0335ccc07eb497a826b57fc103888187f0ad0f991829da24`** (byte-identical to the source image).
- **Decision**:
  1. Data lands at the final offset `0x261100000` (leaving a ~2.28 GiB gap for OS/SystemOS growth; the driver parse only checks bounds+overlap, the gap is legal);
  2. Manifest rewrite = the current OS/SystemOS two entries as-is (digests already real) + the new Data entry + `imageBytes=0x759300000` + self-check recompute → `candidates/data-20352/shngroot-final-20261103.bin` (sha `33626441…`), **data first, manifest after**, read back identical after writing;
  3. Channel discipline: large binaries only via adb push + device-side dd (adb shell/exec-in stdin measured corrupt, see P-09);
  4. No XNU verification this round; **kernel-side todo**: the three `size > UINT64_C(0x80000000)` (2 GiB) caps in `kern_exec.c` L7437/L7447/L7451 need relaxing to ≥20 GiB (recommended `0x600000000`=24 GiB, or drop the cap and check 4K alignment), folded into the next rebuild (same round as the execerr experiment).
- **Verification**: every sha256 closed loop (segment/window/manifest three levels); the device currently sits in TWRP, XNU not triggered.
- **Rollback**: `archive/unixnu-rollback-20261103-0330/rollback-0-0x24FB00000.bin` (9.93 GB, sha `fca1ffaa…` read twice identical) can be written back wholesale to restore the layout from before 2026-11-03 03:28.
- **Related files**: `candidates/data-20352/` (data-window-20354.img, shngroot-final-20261103.bin), `archive/unixnu-rollback-20261103-0330/`, `scripts/write-data-window2.sh` (WSL `/tmp`)

---

## D-2026-11-03-03 AMFI prelink downgrade (user approved) and the split v1/v2 build

- **Date**: 2026-11-03 (the user decided "just do it" that morning, then decided "ship it in two versions, first version first")
- **Background**: xpcproxy posix_spawn EACCES(13) storm; in the 0305 boot's prelink the real AMFI (`com.apple.driver.AppleMobileFileIntegrity`) and the real sandbox (`com.apple.security.sandbox`) are both loaded as full components, and the exec/signing decision maker is the real AMFI; the pong ios16 route replaces them with miniamfi/minisandbox stand-ins (`E:\k60-work\docs\references\ADOPTION-PONG-USERLAND.md`).
- **Evidence (structural constraint, dry run `tools/dryrun-amfi-prelink.py`)**: removing at roots level **works for sandbox** (nothing depends on it, plan 30 components OK); **does not work for AMFI** — `IOGPUFamily`/`IOHIDFamily`/`IOMobileGraphicsFamily` (all in roots) pull it back via OSBundleLibraries (12 declaring dependents in total). So AMFI can only "stay in the prelink + be protected from a name-collision panic": `libkern/amfi/amfi.c` changed to keep-first registration (miniamfi `EARLY_BOOT/STARTUP_RANK_FIRST` registers first, the real AMFI arriving later only logs and no longer panics `interface already set`).
- **Decision**:
  1. **v1 (built)**: only the three UFS/Data size caps → `UINT64_C(0x600000000)` (kern_exec.c :7557/:7561; :7547 was already raised earlier) + the Data self-check panic downgrade and heartbeat `sf=/svm=` already in the tree; **no** AMFI change of any kind, **no** boot-args adjustment (keeping the original `k60_sandbox=1` string). The `pong_init_path` hunk is a pre-existing uncommitted change in this tree, not activated, kept and registered.
  2. **v2 (to be executed after v1 is verified)**: profile roots drop `com.apple.security.sandbox` (removing the "Sandbox" MAC name collision + its `mpo_cred_label_update_execve` refusal source) + `amfi.c` keep-first + boot-args drop `k60_sandbox=1`, add `amfi_get_out_of_my_way=1 pong_init_path=/private/var/pong/init epoch=<packaging time>` + write the pong init (already compiled and signed, `E:\k60-work\deliverables\pong-init\init` sha256 `faa38544…`) into Data.
- **Verification**: v1 on-device criteria in `E:\k60-work\usb-a-stage\DIFF-AMFI-PRELINK.md` §6 (`dm=1`/`dw=20354`/`block count 5210112`/`K60DATA mounted ro=0 rw=1`/mkdir/heartbeat `sf=0 svm=0`/progress bar).
- **Cost**: v1 adds no risk (pure cap values + comments); v2's keep-first lets miniamfi take over the real AMFI's `amfi` interface first (entitlement/trust-cache answers become more permissive), the real AMFI's MAC policy is still loaded (behaviour same as now); `amfi_get_out_of_my_way` and `k60_sandbox` are mutually exclusive at `kern_minimac.c:386-398`, they cannot be given together.
- **Rollback**: restoring the boot-args (back to `k60_sandbox=1`, drop the three new args) returns to the 13:05 behaviour; restoring roots with `cp E:\k60-work\archive\prelink-before-amfi-20261103\profile.toml.bak` → `profiles/os/ipados-16.6.1-20G81/profile.toml` and rerunning `unixnu prelink payload bootimg` (pure packaging, the kernel need not be rebuilt); `amfi.c`/the two caps revert by reverse-applying the patch; backup and notes in `E:\k60-work\archive\prelink-before-amfi-20261103\README-ROLLBACK.md`.
- **Related files**: `tools/dryrun-amfi-prelink.py`, `tools/apply-amfi-round-edits.py`, `tools/revert-amfi-for-v1.py`, `tools/edit-profile-roots.py`, `E:\k60-work\usb-a-stage\DIFF-AMFI-PRELINK.md`, `E:\k60-work\deliverables\pong-init\`

## D-2026-11-03-04 v2 Pong userland front layer landed (kernel/payload/Data full chain done, awaiting release to device) + init exec target mondrian correction

- **Date**: 2026-11-03 (after v1 passed on device, the user released v2)
- **Background**: the v2 part of D-2026-11-03-03 executed as planned. v1 on-device conclusion: K60SELF panic gone, 20 GiB Data claimed (mnt=0 ro=0 mkE=17/28 sf=0), frame output continues, the xpcproxy 78 storm still there (the problem v2 is to solve).
- **Execution and evidence**:
  1. **Kernel**: mfi.c keep-first (libkern/amfi/amfi.c:7-19); heartbeat drops svm= and keeps sf= (kern_exec.c:7499-7504, the semantic defect where namei follows the mount point and svm is always 0, removed per the user's instruction); miniamfi/minisandbox/pong_init_path are pre-existing tree items activated directly. prelink roots drop com.apple.security.sandbox (31 roots), AMFI kept + keep-first. Kernel macho (from prelink) sha 73a30ea7…; payload extraction sha 66dcc802….
  2. **boot-args**: drop k60_sandbox=1 (kern_minimac.c:386-398 structural mutual exclusion), add mfi_get_out_of_my_way=1 (pong ios18 build-ipados18-prelinked-boot.py:50 text; consumed in this tree at kern_minimac.c:395 + miniamfi.c:266), pong_init_path=/private/var/pong/init (kern_exec.c:8209-8210 hard-checks the single path), epoch=1793695092 (packaging time; consumed by pong userland init.c prepare_calendar, source line UniXNU-pong/userland/init.c:292-309).
  3. **init correction (deviation)**: pong's original execve( /sbin/launchd.ios) relies on a renamed file on its writable root; our root is a sealed read-only union without that file, so booting as-is would fail PID 1 exec with ENOENT. Following pong model semantics (own init → official launchd), changed to exec /sbin/launchd (stock, untouched), a two-line source fix + comment; recompiled (Apple ld64 toolchain, reproducing the original without source changes differs only in the 16-byte LC_UUID) + a self-written ad-hoc signer (verified byte-identical to the original signature: zero difference besides the UUID and the covered page hashes). New init sha256 68d9bb06fa6411b12f2bb1cd4dd7e12b9a8a46fc4ae1573aea8511633738e53e; the original aa38544… kept in deliverables as the fallback.
  4. **Data side**: /private/var/pong/init (0755 root:wheel) written via linux-apfs-rw into the 20 GiB window image (window sha 81a2662f…, pre-write backup dbbf0dd… verified identical), readback verified sha/mode/owner all correct; manifest regenerated shngroot-v2.bin (5dfc7ea7…, OS/SystemOS digests taken from the current device manifest values). Device-side four-gate write: gate1 window header + manifest backup (E:\k60-work\archive\rollback-v2-ponginit\), gate2 device-side sha identical, gate3 landing-point EFI PART signature check, gate4a whole-window readback sha 81a2662f… identical, gate4b manifest readback 5dfc7ea7… identical. Only the unixnu Data window and manifest block were written, no flash, no Android partition touched.
- **Artefacts**: E:\k60-work\candidates\4g-quiet\boot-ios16-4g-quiet-v2.img sha 9ae831e… (payload cf8e920…); **not on device, awaiting user release**.
- **Expected (on-device criteria)**: Pong init: loading helper … + helper exec result=0; the init body lines (static 20G81 helper entered/HackiOS userland adapter/preparing writable Data seed/ar.skel unavailable (no /pong/etc on root, expected)/calendar epoch=1793695092 result=0/boot view SKIP/UI compatibility library absent; SKIP/exec original /sbin/launchd); once miniamfi/minisandbox take over the xpcproxy **78 storm should disappear** (KX?/bad lines stop or change code); one line AppleMobileFileIntegrity interface already set; keeping first registration (the real AMFI arriving later does not panic).
- **Rollback**: restore boot-args (back to k60_sandbox=1, drop the three new args) → repack the payload and you are back to v1 behaviour; restore roots with rchive/prelink-before-amfi-20261103/profile.toml.bak; restore Data with data-window-20354-pre-ponginit-backup.img (sha dbbf0dd…) through the same four gates + the old manifest (rchive/unixnu-rollback-20261103-0330 or the rollback directory rb-manifest.bin); init falls back to using the original aa38544… directly.
- **Related files**: ools/build-v2-round.sh, ools/package-v2.py, E:\k60-work\deliverables\pong-init\ (init-v2 + init.c.v2-mondrian-src), E:\k60-work\candidates\data-20352\ (image/backup/manifest), E:\k60-work\logs\{kernel,payload,package}-v2.log, commit cafab71 (dependency restore).

## D-2026-11-04-03 init allocated normally by apfs.ko instead; later updates overwrite in place, same length, inside the allocated extent

- **Background**: since 11-03 `/pong/init` was put into inode 216 by "hand dd writing 9 blocks into extent `(0,36864,6135)`"; that extent never went through the normal APFS allocation path, blocks 6135-6143 are free in the spaceman bitmap. The pong seed injection round proved it: apfs.ko `cp -a` reused inode 216 and rewrote the extent to point at var.skel, init was overwritten and lost (PITFALLS item 24, I-20261104-02).
- **Decision (user picked direction A)**: init and the pong seed **both take the one normal apfs.ko allocation path** — abandon the "hand-made extent" channel, rm the hand-made extent file and write it normally with `cp`, so init's extent enters the spaceman accounting. On the 20354 working copy the new init-v6 extent = `(0,36864,6144)`, the allocation probe (probe block 6159) confirms it does not overlap init and does not fall back to 6135-6143.
- **Later init update rule**: now that init's physical blocks are allocated by apfs.ko (from 6144 on), **later version updates overwrite in place, same length, inside the already allocated extent** — no more rm/cp (which would reallocate the extent), and no new hand-made extent ever. Same-length overwrite is what keeps the extent unchanged and the block numbers stable.
- **Accompanying constraints**: ① before writing any file, confirm it takes **the same allocation path** as the other writes to that volume (never mix hand-made extents with apfs.ko); ② init's block number moves from 6135 to 6144, so external assumptions that depend on a fixed physical block number (e.g. a pong_init_path kernel hook locating init by physical address) must be rechecked before deployment; ③ until the migration is done on the device, the old permanent-overwrite risk (I-20261104-02) stays live.
- **Related**: PITFALLS items 24/25, I-20261104-02, two new entries under HANDOFF "do not try again".
