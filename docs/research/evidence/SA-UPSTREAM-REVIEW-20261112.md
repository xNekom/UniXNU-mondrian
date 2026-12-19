# SA-UPSTREAM-REVIEW-20261112 — K60 (mondrian / SM8475 / taro) upstream pending-merge commit audit

Audit target: new commits in `yibiya/UniXNU-mondrian` (mirror `E:\k60-work\references\yibiya-upstream`), the `UniXNU` framework (`yibiya-unixnu-upstream`) and `uefi-mondrian` (`yibiya-uefi-upstream`) relative to our pick watermark.
Audit method: read-only. No `git apply` / `checkout` / `commit` / `push` was run and no repository state was changed (the sha256 of `E:\k60-work\.pick-upstream-seen.json` is identical before and after collection: `07A912B3…449177`). This file is the only write of this audit.

## 0. Conclusion

- The picker (`scripts/pick-upstream.py --plan`) reports "104 new commits, of which 88 need picking". Four of the 88 are the same object on the `fix/boot-v4-repack` branch and `main` (`8e691d5d2` `2d6b86e05` `9c9d5f52e` `7b66697dd`), leaving **84 shas** after deduplication; another 16 pure-documentation commits fall under `not-applicable` by rule.
- Verdict distribution: **10 low risk / 28 need watching / 46 must not merge** (84 total).
- Only **10 "additions or equivalents"** can actually land safely as whole files (new patch files, new scripts, `mac-build/*.json` reports, plus one single-line change and one no-op). No second path among the 84 allows a whole-file overwrite without upstream wiping our material: the audit computed "the end state after taking all 84" and "per-commit snapshots" as two separate things, and reading `series` / `board.toml` commit by commit misjudges them — they are single-file snapshots, the intermediate state regresses and the end state restores it; the difference that really stays in the end state is in §3 (of 153 target files, 53 are still different from local, and 21 of those are **larger locally**, i.e. our content would be deleted).
- The three most dangerous whole files: `patches/xnu/0340-k60-uilib-deploy.patch` (local 1,052,856 B vs upstream 626,659 B, 40.5% more locally, and inside is our UI library blob; `4c796cd` already rolled this back once for the same operation), `drivers/NativeUfs/RootCommands.h` (51.9% more locally), `patches/wifi/0003-drivers-PongWifi-k60-rsc-gate.patch` (44.2% more locally).
- Three must-answer questions: A no (`fix/touch-gpu-bringup` already went into main in full, there is no independent increment, the touch chain still lacks GENI GPI/DMA and a confirmed pad role, and the author himself does not claim end-to-end); B no (Metal compiles but `publish` is hardcoded to `'0'`, `0404` is not in series, nobody deploys the seed; the two Adreno files are already byte-identical locally to the upstream end state); C `fix/k60-input-adt` is already entirely in our framework copy, `fix/ufs-data-payload` has only one `payload.py` passage left unlanded, and that passage is exactly what blocks our Data window build; neither touches the 3-window geometry, SHNGROOT v1, `EFI PART@512` or 0302's 24 GiB ceiling.

## 1. Audit criteria

**Scope**: every candidate got `git -C <mirror> show --stat <sha>` + `git -C <mirror> show <sha>`, and for "which file would the pick write to" each one was byte-compared against the local worktree (same size with different content also counts as DIFF). A verdict answers only three questions:

- **Q1** Is it our own file (battery / audio / wifi), and would a whole-file pick overwrite our work;
- **Q2** Would it break the route that boots today: `board.toml`'s `archives` / `packages` / `kernel_args`, the line order and line budget of `patches/xnu/series` (P-155: an early patch touching `bsd/kern/kern_exec.c` shifts the hunk of every later patch), the 3-window NativeUfs contract (OS / SystemOS / Data, SHNGROOT v1, Data must be a GPT disk with `EFI PART` at offset 512), the submodule pins and the `-force_load` archives (P-157: a CONFIG nobody reads is inert);
- **Q3** Do the dependencies arrive with the commit: submodule pins, the Mu patch table, `force_load` archives, config symbols nobody reads.

**Verdict thresholds** (stated up front so they are not decided case by case):

- new additions only / byte-identical to local → `low risk`;
- the file exists locally and the local size is ≥10% larger than upstream → `must not merge` (a whole-file overwrite deletes our content); a single-file commit to `porting.toml` is likewise `must not merge` (a ledger, merge by hunk, otherwise an area like `cellular` gets deleted wholesale — P-151 verbatim); `board.toml` commits where "local is larger" also count as `must not merge` (the 608 B budget of `kernel_args`, `pong_metal=1`, `[kernel].archives` are all item-by-item trade-offs, independent of percentages); conversely, upstream `board.toml` commits that are **larger** (`2994f1fd8` `2d6b86e05` `8e691d5d2` `83bb1181f` `81dd415e5` `7a91ff587`) are pure blocks of additions and count as `needs watching`;
- a difference <10%, touching only `series` / patch files, or touching "ledger + docs" together → `needs watching` (take by hunk; anything touching the build must be build-verified, pure docs do not affect the build but equally cannot be taken whole);
- deleting a patch from `series` that we still need, introducing a submodule we cannot resolve, or reverting the `Data` volume UUID to a value that panics → `must not merge` (regardless of size).

**One point that must be stated clearly**: the picker extracts whole files, while `board.toml` / `patches/xnu/series` / `porting.toml` are **single-file state snapshots**. Judging "does this commit break things" commit by commit produces the illusion of "the intermediate state broke, the end state is fine". So this report gives two sets of conclusions: §2 is per commit (answering "can it be taken this way"), §3 is the end-state net difference (answering "what is left after taking everything"). The merge order follows §8, so that per-commit intermediate regressions never turn into a real build.

## 2. Per-commit master table (84 rows, deduplicated)

First, a note on what has already been taken: `b6a0da6` (`feat(upstream): pick 3 commits…`) already took the three commits `9269d7728` `aec8dc3fb` `5ee976f53` with the picker; immediately after, `4c796cd` rolled the `0340` of `9269d7728` back by whole-file overwrite, with a rollback note reading "his 626,395 B vs our 1,052,856 B, 12,438 lines of difference, 9,500 lines deleted", and left the criterion "**a patch that shrinks 40% is not an update, it is a loss**". Because the pick watermark file was restored to its baseline in this audit, those three will show up again in `--plan` — read this table before taking them; the intent of `9269d7728` (the wallpaper restore entry point) has still not landed in our `0340`.

| # | sha | Date | Title | Verdict | Reason |
|---|---|---|---|---|---|
| 1 | `0d757719b` | 2026-11-08 | docs(drivers): order the driver map per the requested sect… | **must not merge** | public repository root commit (no parent): 595 files imported as a whole tree, 105 differ from local; RootTransportLayout.h 93.2% larger locally, series has only 198 lines, porting falls back to schema 1 |
| 2 | `3ace22d6d` | 2026-11-08 | fix(adt): publish the K60 touch panel maxima | **low risk** | scripts/make-pong-adt.py single line; the end state of that file matches local, the pick is a no-op |
| 3 | `77bb520b5` | 2026-11-08 | k60: freeze patch series; drop GPU scanout until archive l… | **needs watching** | series drops 3 GPU lines (scanout/gpu-only/pitch); we still use them at series:195-197, additions only, never deletions |
| 4 | `873ba9316` | 2026-11-08 | feat(kernel): embed the K60 init helper into the kernel im… | **must not merge** | series deletes 8 lines at once (scanout/gpu-only/pitch/touch-console/goodix/keys…) + the porting ledger; everything deleted is in use |
| 5 | `955a58d20` | 2026-11-08 | fix(0391): mirror the proven 0340 vnode write block; add p… | **must not merge** | LEDGER.md 54.1% larger locally; in the same commit 0391 is a brand-new patch, so take the patch only, skip the docs |
| 6 | `be3673773` | 2026-11-08 | k60: touch/keys bring-up, GPU scanout rebase, 8-step resea… | **must not merge** | 0340 40.3% larger locally + init.c 41.0% larger locally + series reshuffled: three places roll back together |
| 7 | `03c7c3dc1` | 2026-11-09 | feat(reset): automatic return to fastboot verified on devi… | **needs watching** | series +0334b-k60-autoreset, 1 line; after inserting, re-check the line-number shift for P-155 |
| 8 | `0fd703c8a` | 2026-11-09 | fix(data): align Data volume UUID with the committed seed… | **must not merge** | Data UUID reverted to 6DCCF70A; the local comment records that this gives K60DATA dataerr=2 (ENOENT) at kern_exec.c:8463 |
| 9 | `1285ccf0a` | 2026-11-09 | feat(display): 120Hz effective with BT and audio patches i… | **needs watching** | series +8 lines (0500/0501/0502/0502b/0503/0504/0505/0506); line order is sensitive, must build after adding |
| 10 | `1605750dc` | 2026-11-09 | feat(patches): stage memory 8GiB and UFS concurrent patch… | **low risk** | pure additions of patches/memory/8gib-*.patch and patches/ufs/concurrent-32slot.patch (+1,377 lines); not in series means not part of the build |
| 11 | `19faa19b7` | 2026-11-09 | fix(bt): add weak kernel stubs for armcpu_spi_* and native… | **low risk** | pure addition of 0502b-k60-bt-qbt-kernel-stubs.patch (27 lines of weak-symbol stubs), outside series |
| 12 | `1e93ab89c` | 2026-11-09 | chore(repo): drop dangling NativeMetal submodule declarati… | **must not merge** | touch patch 32.9% larger locally (the half that deletes .gitmodules does not affect us); the net effect is a rollback |
| 13 | `2c9eac9e8` | 2026-11-09 | fix(repro): make the public repo buildable - 8 patches fro… | **must not merge** | board.toml (debug 0x144→0x140) + PongUfsTransport.cpp 37.4% larger locally + touch patch: three places roll back at once |
| 14 | `6c1e1f165` | 2026-11-09 | k60(touch): embed Goodix GT9916 firmware extracted from th… | **needs watching** | series +0403-k60-goodix-fw; insert by line, watch the hunk shift of the later patches |
| 15 | `7da999e63` | 2026-11-09 | fix(input): three-part root-cause fix for keys/touch not r… | **must not merge** | touch patch 39.9% larger locally + series reshuffled: what he fixes is exactly what we already implemented ourselves |
| 16 | `7e13afd8c` | 2026-11-09 | fix(input): keys driver now runs - gate + PONG define + GP… | **must not merge** | touch patch 40.2% larger locally + physical-keys + series: the same batch of rollbacks |
| 17 | `807e0d933` | 2026-11-09 | fix(series): drop never-committed 0403 patch reference; ad… | **must not merge** | HANDOFF.md 31.6% larger locally + series drops 0403; docs should not go through a pick |
| 18 | `9c325b7f5` | 2026-11-09 | fix(touch): gate the SE path behind k60_touch_se=1; DT ver… | **must not merge** | touch patch 39.1% larger locally: our version carries the boot-option handshake and the NULL transport guard |
| 19 | `abd9eaaa0` | 2026-11-09 | feat(patches): stage BT/audio/120Hz patch sets (0500-0506)… | **must not merge** | the 0504 audio patch is our area (local 29,471 vs 28,993), 0500/0502 differ; only 0503/0505/0506 already match |
| 20 | `bbf83286b` | 2026-11-09 | fix(input): bump pong_buttons.c new-file hunk to 150 added… | **must not merge** | physical-keys patch 10.9% larger locally; the hunk-count fix has already taken effect for us |
| 21 | `c3d5c63b5` | 2026-11-09 | feat(wifi): stage PongWifi final patch series (0001-0009)… | **must not merge** | wifi 0003-rsc-gate local 2,181 B vs 1,216 B (44.2% more locally); wifi is our area |
| 22 | `da9d98d51` | 2026-11-09 | docs(touch): FDT pin truth, PMIC SPMI path, pitfalls P-63.… | **needs watching** | RootTransportLayout.h local 3,129 vs 3,110 + touch patch 5.2% + docs; merge only the struct, by hunk |
| 23 | `13f2f3eac` | 2026-11-10 | fix(os-window): repair resource forks zeroed by the window… | **low risk** | pure additions of scripts/diagnostics/rf-repair-all.py and rf2-apply.sh, read-only resource-fork repair |
| 24 | `212a12b42` | 2026-11-10 | fix(board): disable the bring-up watchdogs | **must not merge** | board.toml: kernel_args selftest 300→0 and adds k60_autoreset=0; we already have an equivalent trade-off plus pong_metal=1 |
| 25 | `3aa279fca` | 2026-11-10 | fix(init): keep the job archive reader in step with the re… | **must not merge** | init.c 18.1% larger locally + 0401 + 0330: init.c likewise can only be taken at its end state |
| 26 | `47f33678a` | 2026-11-10 | fix(xnu): shared-cache root layout, console perms and boot… | **must not merge** | 0398 22.7% larger locally (1,022 vs 819): our runtime-directory patch has more entries |
| 27 | `522c6ead7` | 2026-11-10 | fix(prelink): give launchd the helper it needs to reach th… | **must not merge** | board.toml (applog_name=SpringBoard / k60_launchd_cache=1) + 0398 19.9% larger locally + init.c 15.4% larger locally |
| 28 | `53ef046a2` | 2026-11-10 | feat(data): 2 GiB Data window installer | **low risk** | pure additions of scripts/data2g-install.sh and reshuangroot.py (the 2 GiB Data volume plan, scripts only, kernel untouched) |
| 29 | `6295ab449` | 2026-11-10 | fix(data): bind the kernel to the 2 GiB seed volume UUID | **must not merge** | Data UUID bound to the 2 GiB RAM seed E313398B; our Data is a 21.3 GB UFS window |
| 30 | `640e02c44` | 2026-11-10 | fix(init): point dyld at the union-mounted shared cache | **must not merge** | the init.c snapshot is 39.3% smaller than local; what is wanted is the end-state copy (upstream 27,712 B > local 24,689 B), not this version |
| 31 | `69b7cfda5` | 2026-11-10 | feat(diagnostics): read the shared-region start address fo… | **needs watching** | series +0400-k60-pid26-slide and the 0400 body (2.1%); insert by line |
| 32 | `7041358df` | 2026-11-10 | fix(diagnostics): compare whole resource forks, not only a… | **low risk** | pure additions of rf3-repair.py / rf3-verify.py, whole-fork comparison tools |
| 33 | `792157f1f` | 2026-11-10 | build(drivers): restore the NativeMetal submodule at da7ae… | **must not merge** | adds .gitmodules + drivers/NativeMetal gitlink (pin da7aedd); we have no such submodule, the directory does not exist, the pin cannot be resolved offline |
| 34 | `960081419` | 2026-11-10 | fix(data): repair zeroed resource-fork blocks from the pri… | **low risk** | pure addition of scripts/repair-resource-forks.py (repairs zeroed blocks from the original IPSW) |
| 35 | `97debfb95` | 2026-11-10 | feat(data): stream the 2 GiB seed into the resized window | **low risk** | pure addition of scripts/data2g-stream.sh (streams the 2 GiB seed into the window) |
| 36 | `b80924d93` | 2026-11-10 | feat(boot): ship the helper and the curated job set in the… | **must not merge** | board.toml + init.c 22.3% larger locally + 0401 + series: one take, three rollbacks |
| 37 | `c3d390ae6` | 2026-11-10 | fix(init): read the archive fields at their real offsets | **must not merge** | init.c 16.8% larger locally + the 0401 offset fix; an intermediate snapshot, just take the end state |
| 38 | `06fc98a1e` | 2026-11-11 | fix(boot): retain event publisher job contracts | **needs watching** | userland/build.py +34 (event-publisher job contracts); same as above, take the end state |
| 39 | `2917907d5` | 2026-11-11 | docs(boot): record Firehose and publisher evidence | **must not merge** | writes only porting.toml: a whole-file overwrite deletes 14 local areas (including cellular), the ledger is merged by area by hand |
| 40 | `5198a6799` | 2026-11-11 | fix(boot): restore selected event publishers | **low risk** | 0394-k60-launchd-cache.patch is byte-identical to local, the pick is a no-op |
| 41 | `6c4681169` | 2026-11-11 | docs(boot): record the current UI library cutover | **must not merge** | writes only porting.toml (UI library cutover record); excerpt by area, do not take whole |
| 42 | `8839ef8a5` | 2026-11-11 | chore(build): record cand7 archive inputs | **needs watching** | touches only mac-build/*/build-report.json artefacts (5.4% larger locally); no effect on the build |
| 43 | `ac5481d76` | 2026-11-11 | fix(userland): rebuild the deployed UI blob | **needs watching** | userland/build.py +58/−8; end state upstream 34,590 B > local 30,078 B, check the local increment before taking |
| 44 | `b8d6ab949` | 2026-11-11 | fix(boot): retain candidate userland preparation | **must not merge** | 0340 40.3% larger locally + 0394 + init.c + series: one take loses four places |
| 45 | `c6e555c18` | 2026-11-11 | fix(userland): embed the rebuilt UI library | **must not merge** | 0340 49.7% larger locally: a whole-file take simply swaps in that uilib build of his |
| 46 | `f291b523e` | 2026-11-11 | fix(userland): defer SpringBoard preferences | **must not merge** | ui_compat.c 15.5% larger locally: local already contains the handling that defers to SpringBoard preferences |
| 47 | `04a819c4b` | 2026-11-12 | fix(touch,gpu): adopt the upstream handshake, config downl… | **must not merge** | porting.toml 19.3% larger locally + init.c; excerpt the evidence entries by area, do not take files whole |
| 48 | `04bda86f2` | 2026-11-12 | fix(touch,power): land the handshake, config download and… | **needs watching** | the 12 battery files are byte-identical to local (we are already in his post-update state), the real increment is 0602 + a series line + 260 lines of the touch patch |
| 49 | `0a5474b6d` | 2026-11-12 | docs(input): distinguish code inclusion from reports | **must not merge** | writes only porting.toml (code inclusion vs reports); excerpt by area |
| 50 | `0eb295a02` | 2026-11-12 | build(gpu): compile the iOS Metal stack on a Linux host | **must not merge** | a whole-file overwrite of drivers/PongPower/* (battery, our area) where local is 18.6% larger; the metal build scripts can be excerpted separately, leave the Power directory alone (K60PmicGlink.h / LICENSE are not even restored by 04bda86f2) |
| 51 | `1b097285c` | 2026-11-12 | docs(porting): record the adopted touch and GPU upstream f… | **must not merge** | porting.toml 13.2% larger locally + userspace-inputs.json + build scripts; taking the ledger whole deletes our areas |
| 52 | `1e0030e1e` | 2026-11-12 | docs(boot): record persistent Data loader conflict | **needs watching** | porting.toml + PITFALLS.md (cand13/14 Data loader conflict evidence); excerpt by area |
| 53 | `208869cc5` | 2026-11-12 | chore(build): record actual Adreno flag input | **needs watching** | touches only the mac-build/armdt-platform/build-report.json artefact; no effect |
| 54 | `25d621b2f` | 2026-11-12 | feat(gpu): start Adreno 730 and make the scanout gate read… | **needs watching** | board gains pong_adreno_start=1 (already at board.toml:180) + porting ledger; take only the ledger and the series note |
| 55 | `2994f1fd8` | 2026-11-12 | fix(input): supply actual K60 touch metadata | **needs watching** | adds six [adt.arm-io.pong-touch.*] tables (spi 0x990000 / tlmm 0xf000000 / gcc 0x100000 / avdd-gpio 71 / max 14400×32000) |
| 56 | `2d6b86e05` | 2026-11-12 | fix(input): supply measured GPIO touch pin roles | **needs watching** | adds bitbang-pins (the only usable tuple from the PERM scan, the driver requires bitbang_pins[3]==19); move it into local board.toml block by block |
| 57 | `3ba274688` | 2026-11-12 | docs(ui): record native gesture and wallpaper contracts | **needs watching** | porting.toml + PITFALLS (gesture and wallpaper contracts); ledger excerpt |
| 58 | `3fc388181` | 2026-11-12 | docs(debug): qualify selected native UI sink | **must not merge** | writes only porting.toml (native UI console sink qualification); excerpt by area |
| 59 | `4eb839519` | 2026-11-12 | fix(gpu): map only consumed GCC pages | **needs watching** | PongAdrenoPlatform.cpp +33/−8 (maps only consumed pages); the end state matches local, so it is a no-op |
| 60 | `5abea9af3` | 2026-11-12 | docs(boot): record unchanged-kernel recovery candidate | **must not merge** | writes only porting.toml (cand15 recovery record); excerpt by area |
| 61 | `5d2d07e8e` | 2026-11-12 | docs(bringup): record desktop and real hardware | **must not merge** | writes only porting.toml (desktop and real-hardware bring-up record); excerpt by area |
| 62 | `5ee976f53` | 2026-11-12 | docs(ui): record verified wallpaper recovery image | **must not merge** | writes only porting.toml (wallpaper recovery image evidence); excerpt by area |
| 63 | `61544e3f6` | 2026-11-12 | fix(gpu): link actual scanout and mailbox | **must not merge** | deletes 0392-k60-weak-scanout-stubs and drops the line from series; 9f51b8b proves our build needs these weak symbols |
| 64 | `6565837d3` | 2026-11-12 | fix(gpu): use monitor access for K60 RSC | **needs watching** | PongAdrenoPlatform.cpp switches to the secure-IO monitor; the defconfig half is already y locally (:54), do not take defconfig (it would bring the UUID back to E313398B) |
| 65 | `7a0f7b22a` | 2026-11-12 | fix(touch): use actual config staging buffer | **needs watching** | two real fixes in the touch patch (misc offset 24→18, invert the readback failure); move them into our patch by hand |
| 66 | `7a91ff587` | 2026-11-12 | docs(input): qualify native gesture provenance | **needs watching** | changes only two comment lines of [adt.buttons.*]; taking board whole still loses pong_metal=1, change it line by line |
| 67 | `7b66697dd` | 2026-11-12 | fix(input): publish all three PMIC keys | **must not merge** | 0340 40.5% larger locally (local 1,052,856 B vs 626,659 B): inside is the UI library blob we rebuilt for K60 touch/HID |
| 68 | `7bb1fd297` | 2026-11-12 | fix(debug): expose bounded native UI console sink | **needs watching** | series +0603-k60-ui-diagnostic (new patch 1,319 B); pure append, line count 216→217 |
| 69 | `81dd415e5` | 2026-11-12 | fix(board): run the touch driver at its publishing stage | **needs watching** | board kernel_args drops the applog pair, adds k60_touch_se=6 (already local); merge only the 608 B budget note |
| 70 | `83bb1181f` | 2026-11-12 | fix(input): select native no-home gesture policy | **needs watching** | adds [adt.buttons.*] home-button-type=2 + button-names; move block by block, do not take board whole |
| 71 | `8e691d5d2` | 2026-11-12 | fix(input): publish PMIC key arbiter node | **needs watching** | adds [adt.arm-io.pong-buttons.*] (0xc400000/0xc42d000/0xc440000, ee 0, ppid 19/397); pong_buttons.c matches exactly |
| 72 | `9269d7728` | 2026-11-12 | fix(wallpaper): permit explicit native stock restore | **must not merge** | 0340 40.5% larger locally: it only changes the wallpaper restore entry inside the blob, the code hunk is tiny |
| 73 | `97551c889` | 2026-11-12 | docs(porting): claim the in-progress power sources and the… | **must not merge** | writes only porting.toml (power area claims PongPower/*); we already have this area claim itself |
| 74 | `99abc1752` | 2026-11-12 | fix(wallpaper): select genuine stock via native API | **must not merge** | 0340 40.6% larger locally + ui_compat.c: the wallpaper selection logic lives in our blob |
| 75 | `9c9d5f52e` | 2026-11-12 | fix(input): stop reporting volume keys from PON status | **needs watching** | the physical-keys patch is 6.5% smaller than local at that point (local 13,668 B already contains our PON fix); take only the passage where PON stops reporting volume keys |
| 76 | `aec8dc3fb` | 2026-11-12 | docs(ui): record live native wallpaper guard | **must not merge** | writes only porting.toml (measured live native wallpaper guard); excerpt by area |
| 77 | `b1d07d37a` | 2026-11-12 | docs(boot): record v4 packaging regression | **needs watching** | porting.toml + PITFALLS (v4 packaging regression); ledger excerpt |
| 78 | `c80e0e1c9` | 2026-11-12 | fix(input): adapt real Goodix and HID to K60 | **must not merge** | 0340 49.7% larger locally, and it swaps the touch patch too (3,255 B larger locally); both the UI blob and touch roll back |
| 79 | `d997c6b0f` | 2026-11-12 | fix(display): keep retained layers and blend them correctl… | **needs watching** | the 0600 patch is 512 B larger upstream than local (local 41,868 / upstream 42,380) + series +1 + init.c; take only the 0600 incremental hunk |
| 80 | `e7391cb02` | 2026-11-12 | fix(ui): keep initial native lockscreen locked | **must not merge** | 0340 49.7% larger locally + ui_compat.c 15.5% larger locally |
| 81 | `e98c2908f` | 2026-11-12 | docs(touch): record actual config staging evidence | **must not merge** | writes only porting.toml (measured config staging evidence); excerpt by area |
| 82 | `ea885aaa0` | 2026-11-12 | docs(debug): record connected CDC capabilities | **must not merge** | writes only porting.toml (measured CDC capabilities); excerpt by area |
| 83 | `f44574515` | 2026-11-12 | docs(input): record live transport and lockscreen state | **needs watching** | porting.toml + PITFALLS (live transport / lockscreen); ledger excerpt |
| 84 | `ffb9fb70a` | 2026-11-12 | fix(bootimg): align v4 payloads after header page | **low risk** | pure additions of scripts/repack-boot.py and test-repack-boot.py (v4 payloads aligned by page) |

## 3. End-state net difference: files still different from local after taking all 84

Method: take the tree of `25d621b2f` as the end state, compare only the 153 files the 84 commits actually touched, byte by byte against the local worktree. `diff = local − upstream`, **positive = larger locally = a whole-file pick would delete that much** (the table is sorted by this column, largest first, so the most dangerous is at the top); negative means local is still missing content and a pick would add it.

| Status | File | Upstream B | Local B | Diff (local − upstream) |
|---|---|---|---|---|
| DIFF | `patches/xnu/0340-k60-uilib-deploy.patch` | 626659 | 1052856 | local +426197 B (+40.5%) |
| DIFF | `drivers/NativeUfs/PongUfsTransport.cpp` | 30867 | 47569 | local +16702 B (+35.1%) |
| DIFF | `patches/xnu/0401-k60-embedded-init.patch` | 1652005 | 1668068 | local +16063 B (+1.0%) |
| DIFF | `drivers/NativeUfs/RootCommands.h` | 14500 | 30160 | local +15660 B (+51.9%) |
| DIFF | `patches/xnu/zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` | 58849 | 62104 | local +3255 B (+5.2%) |
| DIFF | `patches/wifi/README.md` | 4477 | 7040 | local +2563 B (+36.4%) |
| DIFF | `dts/mondrian.dts` | 2364 | 3903 | local +1539 B (+39.4%) |
| DIFF | `drivers/PongAdreno/PongAdrenoNativeGlue.cpp` | 2731 | 4155 | local +1424 B (+34.3%) |
| DIFF | `drivers/PongMetal/PongMetalPlugin.mm` | 11351 | 12336 | local +985 B (+8.0%) |
| DIFF | `patches/wifi/0003-drivers-PongWifi-k60-rsc-gate.patch` | 1216 | 2181 | local +965 B (+44.2%) |
| DIFF | `patches/xnu/0500-k60-bt-qbt-new-files.patch` | 155670 | 156632 | local +962 B (+0.6%) |
| DIFF | `porting.toml` | 40406 | 41269 | local +863 B (+2.1%) |
| DIFF | `drivers/NativeUfs/RootQueue.h` | 2085 | 2581 | local +496 B (+19.2%) |
| DIFF | `scripts/k60-macos-preflight.sh` | 2165 | 2585 | local +420 B (+16.2%) |
| DIFF | `patches/xnu/0398-k60-pong-runtime-directories.patch` | 819 | 1022 | local +203 B (+19.9%) |
| DIFF | `configs/mondrian_defconfig` | 2922 | 3042 | local +120 B (+3.9%) |
| DIFF | `mac-build/armcpu/build-report.json` | 1575 | 1665 | local +90 B (+5.4%) |
| DIFF | `mac-build/armdt-platform/build-report.json` | 1578 | 1655 | local +77 B (+4.7%) |
| DIFF | `drivers/NativeUfs/RootTransportLayout.h` | 3110 | 3129 | local +19 B (+0.6%) |
| DIFF | `mac-build/native-ufs/build-report.json` | 970 | 977 | local +7 B (+0.7%) |
| DIFF | `patches/xnu/series` | 8158 | 8163 | local +5 B (+0.1%) |
| DIFF | `mac-build/native-ufs/bindings.json` | 1251 | 1251 | same size, different bytes |
| DIFF | `patches/wifi/0001-drivers-PongWifi-vendor-zizhan-087416a.patch` | 134576 | 134576 | same size, different bytes |
| DIFF | `patches/xnu/0330-k60-entitlement-allow.patch` | 1884 | 1881 | local −3 B (upstream 0.2% more than local) |
| DIFF | `userland/libmini/mini.h` | 6959 | 6933 | local −26 B (upstream 0.4% more than local) |
| DIFF | `scripts/build-pong-metal-plugin.py` | 3172 | 3141 | local −31 B (upstream 1.0% more than local) |
| DIFF | `patches/xnu/zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-physical-keys.patch` | 13712 | 13668 | local −44 B (upstream 0.3% more than local) |
| NEW | `.gitmodules` | 111 | 0 | missing locally (the pick would add it) |
| NEW | `userland/icons_cpu.h` | 156 | 0 | missing locally (the pick would add it) |
| DIFF | `scripts/emit_prelink_autoslide.py` | 5086 | 4838 | local −248 B (upstream 4.9% more than local) |
| DIFF | `patches/xnu/0600-k60-display-composition.patch` | 42380 | 41868 | local −512 B (upstream 1.2% more than local) |
| NEW | `drivers/PongMetal/build-patches/0001-mesa-build-tests-gate.patch` | 515 | 0 | missing locally (the pick would add it) |
| DIFF | `userland/ui_compat.c` | 49654 | 49128 | local −526 B (upstream 1.1% more than local) |
| DIFF | `drivers/PongMetal/userspace-inputs.json` | 4155 | 3304 | local −851 B (upstream 20.5% more than local) |
| DIFF | `patches/xnu/zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-k60-mem-report.patch` | 3465 | 2426 | local −1039 B (upstream 30.0% more than local) |
| NEW | `patches/xnu/0603-k60-ui-diagnostic.patch` | 1319 | 0 | missing locally (the pick would add it) |
| DIFF | `docs/ops/PITFALLS.md` | 102016 | 100560 | local −1456 B (upstream 1.4% more than local) |
| NEW | `pong-unixnu.patch` | 1818 | 0 | missing locally (the pick would add it) |
| DIFF | `scripts/build-xnu-4k-baseline.sh` | 70706 | 68365 | local −2341 B (upstream 3.3% more than local) |
| NEW | `scripts/repair-resource-forks.py` | 2625 | 0 | missing locally (the pick would add it) |
| DIFF | `board.toml` | 14991 | 12116 | local −2875 B (upstream 19.2% more than local) |
| DIFF | `userland/init.c` | 27712 | 24689 | local −3023 B (upstream 10.9% more than local) |
| DIFF | `scripts/build-pong-userspace-linux.py` | 29596 | 26440 | local −3156 B (upstream 10.7% more than local) |
| NEW | `scripts/test-repack-boot.py` | 3475 | 0 | missing locally (the pick would add it) |
| NEW | `scripts/repack-boot.py` | 3762 | 0 | missing locally (the pick would add it) |
| DIFF | `docs/plans/GPU-ENABLE-PLAN.md` | 51581 | 47368 | local −4213 B (upstream 8.2% more than local) |
| DIFF | `userland/build.py` | 34590 | 30078 | local −4512 B (upstream 13.0% more than local) |
| NEW | `scripts/gen-var-skel.py` | 6292 | 0 | missing locally (the pick would add it) |
| DIFF | `docs/state/LEDGER.md` | 24132 | 17494 | local −6638 B (upstream 27.5% more than local) |
| NEW | `scripts/prepare-linux.py` | 6768 | 0 | missing locally (the pick would add it) |
| DIFF | `docs/INDEX.md` | 16940 | 9193 | local −7747 B (upstream 45.7% more than local) |
| NEW | `pong-payload.patch` | 26262 | 0 | missing locally (the pick would add it) |
| NEW | `patches/xnu/0391-k60-embedded-init.patch` | 195794 | 0 | missing locally (the pick would add it) |

How to read it: **21 files are larger locally**, roughly 0.49 MB that belongs to us and would disappear in a whole-file pick; the bulk is `0340` (+426,197 B locally), `PongUfsTransport.cpp` (+16,702 B), `0401` (+16,063 B), `RootCommands.h` (+15,660 B), `pong-touch-console` (+3,255 B), `patches/wifi/README.md` (+2,563 B), `dts/mondrian.dts` (+1,539 B), `PongAdrenoNativeGlue.cpp` (+1,424 B), `0003-wifi-rsc-gate` (+965 B). Separately, `patches/wifi/0001…` and `mac-build/native-ufs/bindings.json` are the same size but different bytes (local changes that would be overwritten silently when taken, with nothing showing in the sizes).

## 4. Detail by class (only rows that are not `low risk` expanded)

### 4.1 The UI blob of `0340-k60-uilib-deploy.patch` (9 rows, all must not merge)

`0340` is the largest single file in this repository (1,052,856 B) and its body is an **embedded `libpong-ui` binary blob** (hex lines, line width <200 B, so any diff tool reports only "whole-block replacement"). These 9 upstream commits each carry a blob of their own (around 626,659 B); the difference is not in the code but in "which UI library build it is". `4c796cd` (`revert: do not let a file-level pick erase our uilib work`) is the incident record from the last whole-file take of it; after `9f51b8b` we patched the patch header again.

The local blob contains symbols like `touch HID:`, `MTLDevice`, `volume key`, `IOHID`, which shows that our copy of the UI library was rebuilt for K60 touch/HID + the Metal discovery chain, not the upstream one.

| sha | Title | Target files | Verdict and reading |
|---|---|---|---|
| `0d757719b` | docs(drivers): order the driver map per the requested sections | `.github/workflows/ios16-os-window.yml`; `.github/workflows/porting-record.yml`; `board.toml`; new `.gitmodules`, `pong-payload.patch`; and 105 files in total | **must not merge**: public repository root commit (no parent): 595 files imported as a whole tree, 105 differ from local; RootTransportLayout.h 93.2% larger locally, series has only 198 lines, porting falls back to schema 1 |
| `be3673773` | k60: touch/keys bring-up, GPU scanout rebase, 8-step research… | `docs/INDEX.md`; `docs/state/LEDGER.md`; `mac-build/armcpu/build-report.json` (6.0% larger locally); new `0391-k60-embedded-init.patch`; and 13 files in total | **must not merge**: 0340 40.3% larger locally + init.c 41.0% larger locally + series reshuffled: three places roll back together |
| `b8d6ab949` | fix(boot): retain candidate userland preparation | `patches/xnu/0340-k60-uilib-deploy.patch` (40.3% larger locally); `patches/xnu/0394-k60-launchd-cache.patch` (0.9% larger locally); `patches/xnu/series` (0.8% larger locally); new `gen-var-skel.py`; and 4 files in total | **must not merge**: 0340 40.3% larger locally + 0394 + init.c + series: one take loses four places |
| `c6e555c18` | fix(userland): embed the rebuilt UI library | `patches/xnu/0340-k60-uilib-deploy.patch` (49.7% larger locally) | **must not merge**: 0340 49.7% larger locally: a whole-file take simply swaps in that uilib build of his |
| `7b66697dd` | fix(input): publish all three PMIC keys | `patches/xnu/0340-k60-uilib-deploy.patch` (40.5% larger locally); `patches/xnu/0600-k60-display-composition.patch` (512 B more upstream); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-physical-keys.patch` (44 B more upstream); and 4 files in total | **must not merge**: 0340 40.5% larger locally (local 1,052,856 B vs 626,659 B): inside is the UI library blob we rebuilt for K60 touch/HID |
| `9269d7728` | fix(wallpaper): permit explicit native stock restore | `patches/xnu/0340-k60-uilib-deploy.patch` (40.5% larger locally) | **must not merge**: 0340 40.5% larger locally: it only changes the wallpaper restore entry inside the blob, the code hunk is tiny |
| `99abc1752` | fix(wallpaper): select genuine stock via native API | `patches/xnu/0340-k60-uilib-deploy.patch` (40.6% larger locally); `userland/ui_compat.c` (2.0% larger locally) | **must not merge**: 0340 40.6% larger locally + ui_compat.c: the wallpaper selection logic lives in our blob |
| `c80e0e1c9` | fix(input): adapt real Goodix and HID to K60 | `patches/xnu/0340-k60-uilib-deploy.patch` (49.7% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (24.3% larger locally) | **must not merge**: 0340 49.7% larger locally, and it swaps the touch patch too (3,255 B larger locally); both the UI blob and touch roll back |
| `e7391cb02` | fix(ui): keep initial native lockscreen locked | `patches/xnu/0340-k60-uilib-deploy.patch` (49.7% larger locally); `userland/ui_compat.c` (16.5% larger locally) | **must not merge**: 0340 49.7% larger locally + ui_compat.c 15.5% larger locally |

What to do: take only the non-blob hunks from upstream (the three sections `bsd/dev/k60_uilib.c`, `bsd/kern/kern_exec.c`, `bsd/conf/files`), keep the local blob section always. If upstream wants to merge, it has to split the blob out of the patch and publish it separately (for example in `payload/` and assembled at build time), otherwise anyone doing a file-level sync erases the others.

### 4.2 `board.toml` (11 rows, all must not merge)

`board.toml` is a single-file snapshot too. Upstream end state `14991 B` vs local `12488 B`: he has more than us in `[adt.arm-io.pong-buttons.*]` (8e691d5d2), `bitbang-pins` (2d6b86e05), `[adt.buttons.*]` (83bb1181f), but he **does not** have `pong_metal=1` — local `board.toml:180` does. A whole-file take of any single commit makes `pong_metal=1` and our trade-offs in `kernel_args` disappear with it, and the arm64 budget of `kernel_args` is only 608 B (81dd415e5 itself deleted the `applog` pair for that). At the same time `[kernel].archives` contains `ArmDTPlatform` / `ArmCpu` / `PongUfs`, which we need; overwriting it changes the boot path.

| sha | Title | Target files | Verdict and reading |
|---|---|---|---|
| `2c9eac9e8` | fix(repro): make the public repo buildable - 8 patches from is… | `board.toml` (7.6% larger locally); `drivers/NativeUfs/PongUfsTransport.cpp` (35.1% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (37.4% larger locally); and 4 files in total | **must not merge**: board.toml (debug 0x144→0x140) + PongUfsTransport.cpp 37.4% larger locally + touch patch: three places roll back at once |
| `212a12b42` | fix(board): disable the bring-up watchdogs | `board.toml` (3.5% larger locally) | **must not merge**: board.toml: kernel_args selftest 300→0 and adds k60_autoreset=0; we already have an equivalent trade-off plus pong_metal=1 |
| `522c6ead7` | fix(prelink): give launchd the helper it needs to reach the ma… | `board.toml` (3.5% larger locally); `patches/xnu/0394-k60-launchd-cache.patch` (1.3% larger locally); `0398-k60-pong-runtime-directories.patch` (19.9% larger locally); and 5 files in total | **must not merge**: board.toml (applog_name=SpringBoard / k60_launchd_cache=1) + 0398 19.9% larger locally + init.c 15.4% larger locally |
| `b80924d93` | feat(boot): ship the helper and the curated job set in the ker… | `board.toml` (3.5% larger locally); `patches/xnu/0401-k60-embedded-init.patch` (4.9% larger locally); `patches/xnu/series` (1.3% larger locally); new `prepare-linux.py`; and 4 files in total | **must not merge**: board.toml + init.c 22.3% larger locally + 0401 + series: one take, three rollbacks |
| `25d621b2f` | feat(gpu): start Adreno 730 and make the scanout gate readable | `board.toml` (2503 B more upstream); `docs/plans/GPU-ENABLE-PLAN.md` (4213 B more upstream); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-k60-mem-report.patch` (1039 B more upstream); and 4 files in total | **needs watching**: board gains pong_adreno_start=1 (already at board.toml:180) + porting ledger; take only the ledger and the series note |
| `2994f1fd8` | fix(input): supply actual K60 touch metadata | `board.toml` (64 B more upstream) | **needs watching**: adds six [adt.arm-io.pong-touch.*] tables (spi 0x990000 / tlmm 0xf000000 / gcc 0x100000 / avdd-gpio 71 / max 14400×32000) |
| `2d6b86e05` | fix(input): supply measured GPIO touch pin roles | `board.toml` (2021 B more upstream) | **needs watching**: adds bitbang-pins (the only usable tuple from the PERM scan, the driver requires bitbang_pins[3]==19); move it into local board.toml block by block |
| `7a91ff587` | docs(input): qualify native gesture provenance | `board.toml` (944 B more upstream) | **needs watching**: changes only two comment lines of [adt.buttons.*]; taking board whole still loses pong_metal=1, change it line by line |
| `81dd415e5` | fix(board): run the touch driver at its publishing stage | `board.toml` (315 B more upstream); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (5.2% larger locally) | **needs watching**: board kernel_args drops the applog pair, adds k60_touch_se=6 (already local); merge only the 608 B budget note |
| `83bb1181f` | fix(input): select native no-home gesture policy | `board.toml` (952 B more upstream); `patches/xnu/0401-k60-embedded-init.patch` (1.0% larger locally) | **needs watching**: adds [adt.buttons.*] home-button-type=2 + button-names; move block by block, do not take board whole |
| `8e691d5d2` | fix(input): publish PMIC key arbiter node | `board.toml` (1508 B more upstream) | **needs watching**: adds [adt.arm-io.pong-buttons.*] (0xc400000/0xc42d000/0xc440000, ee 0, ppid 19/397); pong_buttons.c matches exactly |

What to do: merge by hunk by hand, and merge only these three ADT additions + `pong_adreno_start=1`; keep `kernel_args` at its local 28 entries (including `pong_metal=1`, `k60_touch_se=6`), and count the bytes again afterwards (≤608).

### 4.3 `patches/xnu/series` and the patch files (including the GPU/display/battery patches)

`series` is an ordered list of 216 lines; we are at **216 lines / 8163 B**, the upstream end state is **216 lines / 8158 B**, and the difference is exactly two lines: upstream has an extra `0603-k60-ui-diagnostic.patch` (7bb1fd297), we have an extra `0392-k60-weak-scanout-stubs.patch` (line 209, `61544e3f6` deleted it upstream). That is to say: **none of the intermediate series commits needs to be copied, only these two lines need a decision**.

`0603` is a pure addition (1,319 B, appended at the end), low risk.
`0392-k60-weak-scanout-stubs` must not be deleted: `9f51b8b` (`fix(build): restore the weak scanout stubs…`) proves that after deleting it our build is missing symbols — upstream can delete it because its `PongAdreno` archive has these symbols complete and our build script never walks that archive chain. `61544e3f6` is therefore judged `must not merge`.

The patch files themselves (except `0340`) are mostly "our version is larger": `0398` (19.9% larger locally), `0401` (1.0% larger locally), `0600` (1.2% larger locally), `pong-touch-console` (5.2% larger locally), `pong-physical-keys` (0.3% larger locally), `0500` (0.6% larger locally). Taking upstream means rolling our hunks back to his version, so every patch must be compared first and only the increment taken.

| sha | Title | Target files | Verdict and reading |
|---|---|---|---|
| `77bb520b5` | k60: freeze patch series; drop GPU scanout until archive link… | `patches/xnu/series` (9.7% larger locally) | **needs watching**: series drops 3 GPU lines (scanout/gpu-only/pitch); we still use them at series:195-197, additions only, never deletions |
| `873ba9316` | feat(kernel): embed the K60 init helper into the kernel image | `docs/state/BUILD-RECIPE-2026-11-08.md` (50.2% larger locally); `patches/xnu/series` (11.8% larger locally); `scripts/build-xnu-4k-baseline.sh` (11.3% larger locally); new `0391-k60-embedded-init.patch` | **must not merge**: series deletes 8 lines at once (scanout/gpu-only/pitch/touch-console/goodix/keys…) + the porting ledger; everything deleted is in use |
| `955a58d20` | fix(0391): mirror the proven 0340 vnode write block; add post-… | `docs/state/LEDGER.md` (54.1% larger locally); new `0391-k60-embedded-init.patch` | **must not merge**: LEDGER.md 54.1% larger locally; in the same commit 0391 is a brand-new patch, so take the patch only and skip the docs |
| `03c7c3dc1` | feat(reset): automatic return to fastboot verified on device -… | `patches/xnu/series` (6.2% larger locally) | **needs watching**: series +0334b-k60-autoreset, 1 line; after inserting, re-check the line-number shift for P-155 |
| `1285ccf0a` | feat(display): 120Hz effective with BT and audio patches in th… | `patches/xnu/series` (3.1% larger locally) | **needs watching**: series +8 lines (0500/0501/0502/0502b/0503/0504/0505/0506); line order is sensitive, must build after adding |
| `1e93ab89c` | chore(repo): drop dangling NativeMetal submodule declaration;… | `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (32.9% larger locally) | **must not merge**: touch patch 32.9% larger locally (the half that deletes .gitmodules does not affect us); the net effect is a rollback |
| `6c1e1f165` | k60(touch): embed Goodix GT9916 firmware extracted from the de… | `patches/xnu/series` (9.4% larger locally) | **needs watching**: series +0403-k60-goodix-fw; insert by line, watch the hunk shift of the later patches |
| `7da999e63` | fix(input): three-part root-cause fix for keys/touch not runni… | `patches/xnu/series` (6.8% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (39.9% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-physical-keys.patch` (10.9% larger locally); and 4 files in total | **must not merge**: touch patch 39.9% larger locally + series reshuffled: what he fixes is exactly what we already implemented ourselves |
| `7e13afd8c` | fix(input): keys driver now runs - gate + PONG define + GPU-be… | `patches/xnu/series` (6.5% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (40.2% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-physical-keys.patch` (10.1% larger locally) | **must not merge**: touch patch 40.2% larger locally + physical-keys + series: the same batch of rollbacks |
| `807e0d933` | fix(series): drop never-committed 0403 patch reference; add op… | `docs/ops/HANDOFF.md` (31.6% larger locally); `docs/ops/PITFALLS.md` (15.8% larger locally); `patches/xnu/series` (3.4% larger locally); and 4 files in total | **must not merge**: HANDOFF.md 31.6% larger locally + series drops 0403; docs should not go through a pick |
| `9c325b7f5` | fix(touch): gate the SE path behind k60_touch_se=1; DT verific… | `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (39.1% larger locally) | **must not merge**: touch patch 39.1% larger locally: our version carries the boot-option handshake and the NULL transport guard |
| `abd9eaaa0` | feat(patches): stage BT/audio/120Hz patch sets (0500-0506) ver… | `patches/xnu/0500-k60-bt-qbt-new-files.patch` (0.6% larger locally); `patches/xnu/0502-k60-bt-qbt-bsd-init.patch` (same size, different bytes); `patches/xnu/0504-k60-audio-pong-audio.patch` (1.6% larger locally) | **must not merge**: the 0504 audio patch is our area (local 29,471 vs 28,993), 0500/0502 differ; only 0503/0505/0506 already match |
| `bbf83286b` | fix(input): bump pong_buttons.c new-file hunk to 150 added lin… | `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-physical-keys.patch` (10.9% larger locally) | **must not merge**: physical-keys patch 10.9% larger locally; the hunk-count fix has already taken effect for us |
| `c3d5c63b5` | feat(wifi): stage PongWifi final patch series (0001-0009) into… | `0001-drivers-PongWifi-vendor-zizhan-087416a.patch` (same size, different bytes); `0003-drivers-PongWifi-k60-rsc-gate.patch` (44.2% larger locally); `0007-configs-mondrian-wifi-defconfig.patch` (same size, different bytes); and 4 files in total | **must not merge**: wifi 0003-rsc-gate local 2,181 B vs 1,216 B (44.2% more locally); wifi is our area |
| `da9d98d51` | docs(touch): FDT pin truth, PMIC SPMI path, pitfalls P-63..P-7… | `docs/ops/PITFALLS.md` (6.7% larger locally); `drivers/NativeUfs/RootTransportLayout.h` (0.6% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (9.9% larger locally) | **needs watching**: RootTransportLayout.h local 3,129 vs 3,110 + touch patch 5.2% + docs; merge only the struct, by hunk |
| `3aa279fca` | fix(init): keep the job archive reader in step with the record… | `patches/xnu/0330-k60-entitlement-allow.patch` (3 B more upstream); `patches/xnu/0401-k60-embedded-init.patch` (4.9% larger locally); `userland/init.c` (18.1% larger locally); and 4 files in total | **must not merge**: init.c 18.1% larger locally + 0401 + 0330: init.c likewise can only be taken at its end state |
| `47f33678a` | fix(xnu): shared-cache root layout, console perms and boot-scr… | `configs/mondrian_defconfig` (8.4% larger locally); `mac-build/armcpu/build-report.json` (8.2% larger locally); `mac-build/armdt-platform/build-report.json` (7.1% larger locally); and 9 files in total | **must not merge**: 0398 22.7% larger locally (1,022 vs 819): our runtime-directory patch has more entries |
| `69b7cfda5` | feat(diagnostics): read the shared-region start address for pi… | `patches/xnu/0400-k60-pid26-slide.patch` (85 B more upstream); `patches/xnu/series` (2.1% larger locally) | **needs watching**: series +0400-k60-pid26-slide and the 0400 body (2.1%); insert by line |
| `c3d390ae6` | fix(init): read the archive fields at their real offsets | `patches/xnu/0401-k60-embedded-init.patch` (4.9% larger locally); `userland/init.c` (16.8% larger locally) | **must not merge**: init.c 16.8% larger locally + the 0401 offset fix; an intermediate snapshot, just take the end state |
| `04bda86f2` | fix(touch,power): land the handshake, config download and batt… | `configs/mondrian_defconfig` (3.9% larger locally); `patches/xnu/series` (0.4% larger locally); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (5.3% larger locally); and 4 files in total | **needs watching**: the 12 battery files are byte-identical to local (we are already in his post-update state), the real increment is 0602 + a series line + 260 lines of the touch patch |
| `0eb295a02` | build(gpu): compile the iOS Metal stack on a Linux host | `drivers/PongMetal/userspace-inputs.json`; `drivers/PongPower/K60BatteryConfig.c` (1.5% larger locally); `drivers/PongPower/K60BatteryConfig.h` (18.6% larger locally); new `0001-mesa-build-tests-gate.patch`; and 13 files in total | **must not merge**: a whole-file overwrite of drivers/PongPower/* (battery, our area) where local is 18.6% larger; the metal build scripts can be excerpted separately, leave the Power directory alone (K60PmicGlink.h / LICENSE are not even restored by 04bda86f2) |
| `61544e3f6` | fix(gpu): link actual scanout and mailbox | `patches/xnu/series` (1.2% larger locally) | **must not merge**: deletes 0392-k60-weak-scanout-stubs and drops the line from series; 9f51b8b proves our build needs these weak symbols |
| `7a0f7b22a` | fix(touch): use actual config staging buffer | `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (5.2% larger locally) | **needs watching**: two real fixes in the touch patch (misc offset 24→18, invert the readback failure); move them into our patch by hand |
| `7bb1fd297` | fix(debug): expose bounded native UI console sink | `patches/xnu/series` (0.1% larger locally); new `0603-k60-ui-diagnostic.patch` | **needs watching**: series +0603-k60-ui-diagnostic (new patch 1,319 B); pure append, line count 216→217 |
| `9c9d5f52e` | fix(input): stop reporting volume keys from PON status | `docs/ops/PITFALLS.md` (1456 B more upstream); `zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-physical-keys.patch` (6.5% larger locally) | **needs watching**: the physical-keys patch is 6.5% smaller than local at that point (local 13,668 B already contains our PON fix); take only the passage where PON stops reporting volume keys |
| `d997c6b0f` | fix(display): keep retained layers and blend them correctly | `patches/xnu/0401-k60-embedded-init.patch` (1.0% larger locally); `patches/xnu/series` (0.8% larger locally); `userland/init.c` (3023 B more upstream) | **needs watching**: the 0600 patch is 512 B larger upstream than local (local 41,868 / upstream 42,380) + series +1 + init.c; take only the 0600 incremental hunk |

What to do: extract increments hunk by hunk only. Edit `series` in exactly two places (add `0603`, keep `0392-k60-weak-scanout-stubs`); all the other series commits are snapshots, do not copy them. For patch files use `git -C yibiya-upstream show <sha> -- <file>` to see the actual hunk and then move it by hand. If upstream wants to reduce this friction, it has to make `series` a generated artefact (sorted by directory scan) instead of a hand-maintained ordered list.

### 4.4 The `porting.toml` ledger (11 rows, all must not merge)

These commits in substance write only the ledger (`porting.toml`), but the picker collects by extension (`.toml` is not in `SKIP_PATHS`), so it overwrites whole files. The local ledger is 41,269 B / 14 areas (`configuration` … `diagnostics`, `cellular`), the upstream end state is 40,406 B; what differs is not just the size but the state and evidence we recorded for `power` / `audio` / `storage` / `cellular`. What P-151 describes as "the whole-file pick deleted our `cellular` block" is exactly this class.

Verdict: `must not merge` (as a file-level pick); the value lies in the evidence entries, excerpt them by hunk, it does not affect the build.

| sha | Title | Target files | Verdict and reading |
|---|---|---|---|
| `2917907d5` | docs(boot): record Firehose and publisher evidence | `porting.toml` (25.0% larger locally) | **must not merge**: writes only porting.toml: a whole-file overwrite deletes 14 local areas (including cellular), the ledger is merged by area by hand |
| `6c4681169` | docs(boot): record the current UI library cutover | `porting.toml` (27.1% larger locally) | **must not merge**: writes only porting.toml (UI library cutover record); excerpt by area, do not take whole |
| `0a5474b6d` | docs(input): distinguish code inclusion from reports | `porting.toml` (6.4% larger locally) | **must not merge**: writes only porting.toml (code inclusion vs reports); excerpt by area |
| `3fc388181` | docs(debug): qualify selected native UI sink | `porting.toml` (4.3% larger locally) | **must not merge**: writes only porting.toml (native UI console sink qualification); excerpt by area |
| `5abea9af3` | docs(boot): record unchanged-kernel recovery candidate | `porting.toml` (6.3% larger locally) | **must not merge**: writes only porting.toml (cand15 recovery record); excerpt by area |
| `5d2d07e8e` | docs(bringup): record desktop and real hardware | `porting.toml` (19.8% larger locally) | **must not merge**: writes only porting.toml (desktop and real-hardware bring-up record); excerpt by area |
| `5ee976f53` | docs(ui): record verified wallpaper recovery image | `porting.toml` (3.3% larger locally) | **must not merge**: writes only porting.toml (wallpaper recovery image evidence); excerpt by area |
| `97551c889` | docs(porting): claim the in-progress power sources and the GPU… | `porting.toml` (10.3% larger locally) | **must not merge**: writes only porting.toml (power area claims PongPower/*); we already have this area claim itself |
| `aec8dc3fb` | docs(ui): record live native wallpaper guard | `porting.toml` (4.0% larger locally) | **must not merge**: writes only porting.toml (measured live native wallpaper guard); excerpt by area |
| `e98c2908f` | docs(touch): record actual config staging evidence | `porting.toml` (5.5% larger locally) | **must not merge**: writes only porting.toml (measured config staging evidence); excerpt by area |
| `ea885aaa0` | docs(debug): record connected CDC capabilities | `porting.toml` (5.7% larger locally) | **must not merge**: writes only porting.toml (measured CDC capabilities); excerpt by area |

What to do: excerpt evidence from `porting.toml` by area into our own matching area (`input` / `gpu` / `storage` / `power`), never take the file whole; do not even excerpt the `cellular` / `audio` areas (P-151 verbatim). If upstream wants to merge, it has to split the ledger into per-area files (e.g. `porting/input.toml`), otherwise nobody's ledger increment can be moved with file-level tools.

### 4.5 The rest: rows that touch real code/scripts/config

| sha | Title | Target files | Verdict and reading |
|---|---|---|---|
| `0fd703c8a` | fix(data): align Data volume UUID with the committed seed and… | `configs/mondrian_defconfig` (8.4% larger locally); `scripts/build-xnu-4k-baseline.sh` (0.9% larger locally) | **must not merge**: Data UUID reverted to 6DCCF70A; the local comment records that this gives K60DATA dataerr=2 (ENOENT) at kern_exec.c:8463 |
| `6295ab449` | fix(data): bind the kernel to the 2 GiB seed volume UUID | `configs/mondrian_defconfig` (7.5% larger locally) | **must not merge**: Data UUID bound to the 2 GiB RAM seed E313398B; our Data is a 21.3 GB UFS window |
| `640e02c44` | fix(init): point dyld at the union-mounted shared cache | `userland/init.c` (39.3% larger locally) | **must not merge**: the init.c snapshot is 39.3% smaller than local; what is wanted is the end-state copy (upstream 27,712 B > local 24,689 B), not this version |
| `792157f1f` | build(drivers): restore the NativeMetal submodule at da7aedd | new `.gitmodules` | **must not merge**: adds .gitmodules + drivers/NativeMetal gitlink (pin da7aedd); we have no such submodule, the directory does not exist, the pin cannot be resolved offline |
| `06fc98a1e` | fix(boot): retain event publisher job contracts | `userland/build.py` (4512 B more upstream) | **needs watching**: userland/build.py +34 (event-publisher job contracts); same as above, take the end state |
| `8839ef8a5` | chore(build): record cand7 archive inputs | `mac-build/armcpu/build-report.json` (5.4% larger locally); `mac-build/armdt-platform/build-report.json` (4.7% larger locally); `mac-build/native-ufs/build-report.json` (0.7% larger locally) | **needs watching**: touches only mac-build/*/build-report.json artefacts (5.4% larger locally); no effect on the build |
| `ac5481d76` | fix(userland): rebuild the deployed UI blob | `userland/build.py` (2513 B more upstream) | **needs watching**: userland/build.py +58/−8; end state upstream 34,590 B > local 30,078 B, check the local increment before taking |
| `f291b523e` | fix(userland): defer SpringBoard preferences | `userland/ui_compat.c` (15.5% larger locally); new `icons_cpu.h` | **must not merge**: ui_compat.c 15.5% larger locally: local already contains the handling that defers to SpringBoard preferences |
| `04a819c4b` | fix(touch,gpu): adopt the upstream handshake, config download… | `porting.toml` (19.3% larger locally); `userland/init.c` (2778 B more upstream) | **must not merge**: porting.toml 19.3% larger locally + init.c; excerpt the evidence entries by area, do not take files whole |
| `1b097285c` | docs(porting): record the adopted touch and GPU upstream findi… | `drivers/PongMetal/userspace-inputs.json` (777 B more upstream); `porting.toml` (13.2% larger locally); `scripts/build-pong-userspace-linux.py` (1550 B more upstream) | **must not merge**: porting.toml 13.2% larger locally + userspace-inputs.json + build scripts; taking the ledger whole deletes our areas |
| `1e0030e1e` | docs(boot): record persistent Data loader conflict | `docs/ops/PITFALLS.md` (3.8% larger locally); `porting.toml` (6.8% larger locally) | **needs watching**: porting.toml + PITFALLS.md (cand13/14 Data loader conflict evidence); excerpt by area |
| `208869cc5` | chore(build): record actual Adreno flag input | `mac-build/armdt-platform/build-report.json` (4.7% larger locally) | **needs watching**: touches only the mac-build/armdt-platform/build-report.json artefact; no effect |
| `3ba274688` | docs(ui): record native gesture and wallpaper contracts | `docs/ops/PITFALLS.md` (0.4% larger locally); `porting.toml` (4.6% larger locally) | **needs watching**: porting.toml + PITFALLS (gesture and wallpaper contracts); ledger excerpt |
| `4eb839519` | fix(gpu): map only consumed GCC pages | `drivers/PongAdreno/PongAdrenoPlatform.cpp` (3.6% larger locally) | **needs watching**: PongAdrenoPlatform.cpp +33/−8 (maps only consumed pages); the end state matches local, so it is a no-op |
| `6565837d3` | fix(gpu): use monitor access for K60 RSC | `configs/mondrian_defconfig` (7.5% larger locally); `drivers/PongAdreno/PongAdrenoPlatform.cpp` (6.8% larger locally) | **needs watching**: PongAdrenoPlatform.cpp switches to the secure-IO monitor; the defconfig half is already y locally (:54), do not take defconfig (it would bring the UUID back to E313398B) |
| `b1d07d37a` | docs(boot): record v4 packaging regression | `docs/ops/PITFALLS.md` (5.1% larger locally); `porting.toml` (8.0% larger locally) | **needs watching**: porting.toml + PITFALLS (v4 packaging regression); ledger excerpt |
| `f44574515` | docs(input): record live transport and lockscreen state | `docs/ops/PITFALLS.md` (1.7% larger locally); `porting.toml` (5.5% larger locally) | **needs watching**: porting.toml + PITFALLS (live transport / lockscreen); ledger excerpt |

What to do: take only two classes — the `mac-build/*/build-report.json` artefacts (safe to overwrite, the build rewrites them) and the end-state files of `userland/build.py` / `userland/init.c` (replay the local changes on top per §8 step 4). For `configs/mondrian_defconfig` and the Data-related scripts read §7 first: `0fd703c8a` / `6295ab449` change the Data UUID, and `data2g-*.sh` only serves the 2 GiB RAM seed route, which is not the same thing as our 19.87 GiB UFS window.

## 5. Question A: can the touch commits of `fix/touch-gpu-bringup-20261112` bring touch up

**Verdict: no. The code shape of the whole chain is in place, but two hardware qualifications are missing, and the author himself does not claim end-to-end.**

First, align the branch facts (this affects "whether to pick this branch separately"): the mirror has no branch named `fix/touch-gpu-bringup-20261112`; the actual branch is **`fix/touch-gpu-bringup` (tip `81dd415`, 2026-11-12)**, and `git log origin/main..origin/fix/touch-gpu-bringup` is empty — it already went into `main` in full through `ca208ba` (`merge: carry the verified 2026-11-12 bring-up onto main`). So **the branch itself carries no independent increment**; the picker has already covered it on main. Also `7a0f7b2` (`fix(touch): use actual config staging buffer`) is **not** on that branch; it landed on main after the merge: `branch -a --contains 7a0f7b2` shows only `origin/main`.

These four (`c80e0e1` adapting Goodix/HID, `04bda86` landing handshake + config download + battery linkage, `81dd415` touch publishing at stage 6, `7a0f7b2` switching to the real config staging buffer) do fill in the "protocol layer": `7a0f7b2` separates misc offset 18 (`fw_buffer_addr`) from 24 (`frame_data_addr`), lines the staging buffer up with `0x1205c`/4200 B, and turns a readback failure from a "false pass" into a "failure" — that is the right behaviour. But its own commit message says:

> `GPIO pad roles remain unqualified; no real contact or gesture is claimed.`

The status in the upstream ledger reaches the same conclusion:
- `04a819c4b`: `IF_DISABLE=1` (`GENI_IF_DISABLE_RO`, `se+0x064` bit0) means the FIFO interface does not exist and the GENI GPI/DMA path must be used; `next_action` states plainly "Implement the actual K60 GPI path (base 0x900000, EE offset 0x10000, TX0/RX1, SE4, SID 0x5b6)".
- `1e0030e1e` / `f44574515`: cand15's live log only reaches `SE4 protocol1/interfaces1`, FIFO is disabled, and GPIO SPI will not come up because "there are no bitbang roles".
- `2d6b86e05`'s `bitbang-pins="11000000120000001000000013000000"` comes from a hardware scan of 24 permutations; only PERM7/PERM8 read `ff ff ff ff`, and the driver accepts only when `bitbang_pins[3]==19` — this is **hypothesis-level** evidence, not "pad role confirmed".

**Three things are still missing, and none of them is on that branch**:
1. The GENI GPI/DMA transfer path (the branch has only FIFO/PIO probing + the `GENI_DMA_MODE_EN` definition, no real GPI role negotiation);
2. A confirmed GPIO pad role tuple (only bitbang candidates today);
3. The framework side must actually write `[adt.arm-io.pong-touch.*]` into the ADT — that is the `devicetree.py` change of `fix/k60-input-adt` (framework repo), see §7; ours already has it (`E:\hackios\UniXNU\scripts\unixnu\devicetree.py:378-384`), so while his side lacks it the ADT simply has no `/arm-io/pong-touch`.

Also, our own touch patch (`…-pong-touch-console.patch`, 62,104 B) is 5.2% larger than his (58,849 B), and after `f1b5280` we implemented the handshake, the config download and the NULL transport guard ourselves. Taking his branch would delete those 3,255 B — so the answer to A for us is "do not take, compare only".

## 6. Question B: do the GPU commits actually turn Adreno 730 / Metal on

**Verdict: no. The GPU side is only "it starts, it compiles, it can read registers"; on the Metal side publication is hardcoded to 0, and what is missing is the deployment chain, not the driver.**

Row by row:
- `6565837 fix(gpu): use monitor access for K60 RSC`: routes RSC reads and writes through the Qualcomm secure-IO monitor service (`PongAdrenoPlatform.cpp` +91/−30), and flips `CONFIG_XNU_PONG_ADRENO_PLATFORM` in `configs/mondrian_defconfig` from `n` to `y` — local `configs/mondrian_defconfig:54` is already `y`, so the config half is a no-op. This is to fix the `monitor secure-IO denies APSS RSC 0x17a2000c (return -2)` recorded by `04a819c4b`.
- `4eb8395 fix(gpu): map only consumed GCC pages`: narrows the GCC mapping from the whole page range to the pages actually consumed (+33/−8), a robustness fix.
- `61544e3 fix(gpu): link actual scanout and mailbox`: adds `GEN7_GMU_GMU2HOST_INTR_CLR`/`_INFO` (`PongAdrenoRegisters.h`), and **deletes** `0392-k60-weak-scanout-stubs` — see §4.3, that half must not merge for us.
- `0eb295a build(gpu): compile the iOS Metal stack on a Linux host`: builds Turnip 687/687, the metal2vulkan bridge and `PongAdrenoMetal.bundle` on a Linux host, all arm64 Mach-O, NOUNDEFS. But the same commit changes the seed in `scripts/build-pong-metal-plugin.py` from `'1'` to `'0'`, and `build-report.json` records `publication_enabled=False`, `hardware_acceleration_confirmed=False`; the commit message reads:

> `Nothing was run on the device: the kernel still publishes no accelerator, the sealed cache is not extracted and publication stays 0.`

- `25d621b2f feat(gpu): start Adreno 730 and make the scanout gate readable`: adds only `pong_adreno_start=1` (stage A: bring the GPU up, report every stage, **no framebuffer handover**), leaves `pong_gpu_scanout` / `pong_gpu_only` explicitly empty and waits for K60FB lines to prove the framebuffer is outside the VM managed region. His ledger also records "stage A never run on board since 2026-11-12".

**Why Metal still cannot come out** (three hard dependencies, all required):
1. `patches/xnu/0404-k60-metal-deploy.patch` exists (7,978 B) but is **not** in `patches/xnu/series` (there is no 0404 among the 216 lines). Without it the 51 MB `PongAdrenoMetal.bundle` does not land on Data with the boot payload's FAT volume (`/dev/md0`), and that copy before `launchd` never happens.
2. `drivers/PongMetal/PongMetalPlugin.mm:193-200` puts two gates in front of every client: `PongAdrenoMetal.publish` must exist, be a regular file, `st_uid==0`, `(st_mode&022)==0`, first byte `'1'`; `PongAdrenoMetal.clients` has the same permissions and lists process names line by line. If the seed is not deployed the plugin hits `continue` for every client — and `0eb295a` also writes publish as `'0'`, i.e. it closes the door on itself.
3. `PongAdrenoAccelerator.cpp:44` publishes `MetalPluginName=PongAdrenoMetal`, which only resolves when the bundle is already in the system; and the bundle landing depends on the boot payload route in §8 — precisely the disaster area of P-154's "the rebuilt FD cannot find the boot entry".

So the answer to B is: **not one of these five opens Metal on its own**, and two of them are pure staging.

One hard piece of evidence: `git -C yibiya-upstream rev-parse 25d621b2f:drivers/PongAdreno/PongAdrenoPlatform.cpp` and the local `git hash-object` are both `73e82f2d75ec5076583f8f8e2fe4763f5043c842`; `PongAdrenoRegisters.h` is both `7412ceb8364d4f86fcb2b5ac3bcd659ef397f39a`. That means **we already have the file content** of `6565837` / `4eb8395` (byte comparison proves it, independent of which pick), so taking them again only rolls them back to the version of that moment — hence both are judged `needs watching`, and the actual operation is "do not take, confirm before the build that local is still this copy".

Suggested take: `6565837`/`4eb8395` skip (local is already the end state); `25d621b2f` take only the ledger and the series notes (`pong_adreno_start=1` is already at local `board.toml:180`); `61544e3`'s two register lines can be excerpted, the series deletion must not merge; `0eb295a` take only the `drivers/PongMetal/build-patches/0001-mesa-build-tests-gate.patch` and `userspace-inputs.json` increments, and **do not** take its whole-file overwrite of `PongPower/*`. For Metal to actually open, upstream needs to add: `0404` into series + the seed deployed from the build artefact + `publish` written as `'1'`, all three together.

## 7. Question C: what do `fix/k60-input-adt` and `fix/ufs-data-payload` change, and how do they relate to our Data window

**`fix/k60-input-adt` (2 commits: `569b80e` docs, `1e1a70e` code)**: `scripts/unixnu/devicetree.py` gains a "metadata-only peripheral" channel — child nodes declared in `platform.get('arm-io', {})` without a `reg` mapping are pushed into `arm-io` by `platform_node(name, table)`, and a name clash with already-exported hardware does `raise Error('Configured arm-io child duplicates an exported hardware node')`. This is the layer that lets `board.toml`'s `[adt.arm-io.pong-touch.*]` / `[adt.arm-io.pong-buttons.*]` appear in the ADT.

**`fix/ufs-data-payload` (6 commits)**: on top of those two it adds `182c0a2` (`pong,smmu-*`, `pong,ufs-*` added to the `U32`/`U64` type tables; `cpu-id` added to CPU nodes; `max_cpus` added to `cpus`), `5fba86d` (the Data input rule in `payload.py`), plus three docs.

**Measured comparison against our framework copy** (`E:\hackios\UniXNU`, this is the picker's second target):
- `scripts/unixnu/devicetree.py` is **byte-identical** to the branch tip (0 lines of difference) — the ADT part of `fix/k60-input-adt` and `fix/ufs-data-payload` **is already in our tree**.
- `scripts/unixnu/payload.py` is the only gap: `check_data_input()` is still the old version (`"An owner-Data kernel needs a seed even when it resumes a persistent overlay."`). The branch version inverts the rule:

```python
if config.get('XNU_OWNER_DATA_UFS'):
    if data:
        raise Error('CONFIG_XNU_OWNER_DATA_UFS uses the installed Data volume; '
                    'omit --data-ramdisk to avoid attaching a conflicting RAM disk')
    return
```

Which lands exactly on our sore spot: `configs/mondrian_defconfig:37,41` sets both `CONFIG_XNU_OWNER_DATA_MOUNT=y` and `CONFIG_XNU_OWNER_DATA_UFS=y`, while the local `payload.py` looks only at `MOUNT`, so any "UFS-only" payload build is either forced to carry a RAM Data seed (cand13's "Data loader conflict") or fails outright with `requires --data-ramdisk` (cand14 is stuck there). The branch change **does not touch** the window geometry, SHNGROOT v1, `EFI PART@512`, nor does it change 0302's 24 GiB ceiling (`patches/xnu/0302-data-cap-execerr-kxp.patch:113,122,127`'s `UINT64_C(0x600000000)`; our Data window of 21,342,715,904 B = 19.87 GiB still has headroom below the ceiling) — it settles only the single decision "carry a RAM seed or not".

**Conclusion**: both branches are directly relevant to our Data window work, but they are not the same problem domain. `fix/k60-input-adt` has already landed (no need to take it again); `fix/ufs-data-payload` has only the one `payload.py` passage worth landing by hand, and **it is not in the pick plan** — both branches sit at the framework mirror's watermark and the picker will not report them ("0 new commits"). That is a process gap: fixes on the framework side never get brought in by the picker.

## 8. Suggested merge order

1. **Land the manual items first, no picks**: rewrite `E:\hackios\UniXNU\scripts\unixnu\payload.py` per `5fba86d`'s `check_data_input()` (the UFS branch + dropping the forced seed for `MOUNT`). This step only affects payload assembly and does not touch the kernel; once it has landed, drop cand13/14's "Data loader conflict" from the build and only then discuss P-154.
2. **Take the pure additions first (10 rows, low risk)**: `3ace22d6d` (make-pong-adt panel maxima), `19faa19b7` (0502b), `1605750dc` (memory/ufs patch sets), `960081419`/`53ef046a2`/`13f2f3eac`/`7041358df`/`97debfb95` (Data / resource-fork scripts), `5198a6799` (0394 already identical), `ffb9fb70a` (v4 repack scripts). A new patch file that does not go into `series` does not take part in the build and is an inert asset (the positive use of P-157).
3. **Patch increments by hunk**: `d997c6b0f` (0600, 1.2% larger locally), `04bda86f2` (0602 + touch patch +5.3%), `7bb1fd297` (0603 new file), the `series` lines of `47f33678a`/`b8d6ab949`/`69b7cfda5`/`03c7c3dc1`/`1285ccf0a` — but first decide whether `0392-k60-weak-scanout-stubs` stays; if it stays, skip `61544e3`.
4. **Take `userland/init.c` at its end state once, not as intermediate snapshots**: `640e02c44` `3aa279fca` `c3d390ae6` `b80924d93` `522c6ead7` were all 16%–39% smaller than local at the time of the commit (`must not merge` means "do not take that version"), but stacked together, the `init.c` of `25d621b2f` is **27,712 B, larger than local 24,689 B** — which means we are behind on his init line. Approach: start from the end-state copy, replay the local dyld/union changes from after `f1b5280` on top, and go through the build so the hunk counts of `0401-k60-embedded-init.patch` hold (P-155).
5. **GPU stage A**: skip `6565837` / `4eb8395` (`PongAdrenoPlatform.cpp` and `PongAdrenoRegisters.h` are byte-identical to the upstream tip), take only the ledger and the series note from `25d621b2f`. From `0eb295a` take only the `drivers/PongMetal/build-patches/0001-mesa-build-tests-gate.patch` and `userspace-inputs.json` increments, skip `PongPower/*`.
6. **Touch: comparison only**: `fix/touch-gpu-bringup` already went into main in full (`ca208ba`), there is no branch increment to pick separately; use the diffs of `c80e0e1` / `04bda86` / `7a0f7b2` as reference and move only those two lines of `7a0f7b2` (offset 24→18, invert the readback failure) into our patch; our own `pong-touch-console` is already 3,255 B larger.
7. **Never**: whole-file take of `0340`, `board.toml`, `porting.toml`, `series`; and do not take `0fd703c8a` / `6295ab449` (Data UUID rolled back to `6DCCF70A` / `E313398B`, while the local comment records that this gives `K60DATA dataerr=2 (ENOENT) at kern_exec.c:8463`) or `792157f1f` (we do not have the `drivers/NativeMetal` submodule at all).

## Appendix: not-applicable (16 pure docs) and duplicates (4)

Pure docs/CI (no files other than `.md/.txt/.rst/.github`): `a2bb27aaa` `31eefaeff` `db94d5283` `a91fdf50c` `f09f36004` `dd2555818` `230046d7d` `2901026b5` `2b1120040` `9639e5d9d` `d29bce7e2` `c40738505` `74be7da32` `810eecb9e` `ca208ba5d` (merge, only 1 md) `d855ce2d4`.

Duplicates: `8e691d5d2` `2d6b86e05` `9c9d5f52e` `7b66697dd` are on both `fix/boot-v4-repack` and `main`, take them once.
