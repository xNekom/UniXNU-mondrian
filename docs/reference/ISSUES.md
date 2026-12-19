# K60 iOS port — issues and pitfall log (ISSUES)

> **Purpose**: the issue log — **the single authoritative source (SSOT) for "where we are stuck / what is still unsolved"**.
> **Who should read it**: one of the three documents every new agent must read on entry; to find the current blocker, read the "Unresolved" section first.
> **Boundary**: decided direction belongs in DECISIONS.md; recurrence-prevention criteria belong in PITFALLS*.md. When citing a conclusion, write the I- id.
> Fixed fields: symptom / evidence / root cause / fix / verification / impact / residual risk.
> **Unresolved first, resolved after (each in reverse chronological order).** Append as soon as an issue is resolved; do not wait for wrap-up.
> Entry ids: I-YYYYMMDD-NN. Anything without physical evidence is marked "pending verification".

---

## Unresolved

### I-20261104-09 cdc3 on device: zero `K60 USBLOG:` lines — which stage the worker reached is invisible (arg/hook proven present, awaiting the E-worker-state periodic status-line experiment to split the cases)

- **Date**: 2026-11-04, evening
- **Symptom**: `boot-usb-cdc3-20261104.img` on device gets past `:921` (decision B in effect) and advances to init's four SKIPs; the tail frame has zero `K60 USBLOG:` lines; the host sees no new COM port for 120 s (`VID_1209` never enumerates).
- **Ruled out with evidence**: the hook points (`arm_init.c:675-676`, `bsd_init.c:1322-1323`) are present and correctly placed; the symbol entities (`_k60_usblog_init/_start/_mode`) are in the unstripped image; `conf/files` compiles them in; the arg is in the image cmdline; the `PE_parse_boot_argn` mechanism is available at the call site; the compile gate macro is shared and proven to take effect. Details in `references/USBM-LOG-CHANNEL-AUDIT.md` §18.
- **Open**: which stage the worker actually reached — **"no lines in the tail frame" proves nothing about "it did not run", per pitfall #48 (scrolling) and I-20261104-07 (console dying silently)**; DarwinBoot's `CommandLine[1024]` not hitting its ceiling makes arg truncation unlikely, but "the arg actually arrives" cannot be proven offline.
- **Next step**: the E-worker-state experiment (worker entry line + a `st=` status line every ~2 s from the poll loop, net increase ≤6 lines, one variable per boot) — dense in-frame traces read out directly which stage it stopped at: waiting-ufs / plan / configure / soft-reset / endpoints / qscratch / running (audit §18.3, **pending the user's decision**).

### I-20261104-08 cdc2 recurs the static trust cache load panic (`:921`) — root cause located: the v4 "decision B" never entered the series, so a fresh clone does not carry it

- **Symptom** (2026-11-04 evening, user checked the screen-photo readings): `boot-usb-cdc2-20261104.img` (sha `5606aabd…`) shows two lines on the boot screen:
  1. `Attempt to take mutex 0xfffffff007ad3ac0 with preemption disabled (1) @lock_mtx.c:194` (**a warning, not the cause of death**);
  2. `panic(cpu 0 caller 0xfffffff007772940): failed to load static trust cache module: 0 @kern_trustcache.c:921` (**the real panic**).
- **Root cause** (document + measurement grade): cdc2 = a fresh clone of mainline `3c1bea3` + 0300 + 0301–0305 probes; the repo truth at `3c1bea3` = `CONFIG_XNU_NATIVE_TRUST_CACHE=y`, `CONFIG_XNU_TRUST_CACHE_RUNTIME=y`, `board.toml trust_cache_sha256=["344ae644…"]` (measured with `git show`), miniamfi = pong's original `kTCReturnUnsupported`; what keeps v5 from panicking is **v4 "decision B"** (removing the whole tc path, D-2026-11-04-04), and that decision exists only in `E:\k60-work\diffs\v4-baseline-*.patch` + the build tree, **not in the series, not in the repository**, so a fresh clone loses it by construction. The claim "0301–0305 = the v5 factual patch surface" is wrong (INDEX §7, 11-04 cdc2 entry, already corrected).
- **Offline proof** (no device needed): `grep -a -c trust_cache_init`: cdc2 boot img=1, v5 boot img=0 (that string sits inside the `#if … XNU_NATIVE_TRUST_CACHE` block at `startup.c:742`, so it is a compile-time fingerprint of whether the path exists).
- **Fix**: cdc3 = cdc2 build surface + `diffs/v4-baseline-config.patch` + `v4-baseline-miniamfi-revert.patch` (nothing else touched); the real cure = get both into the series (pending decision, D-2026-11-04-04 ③).
- **Minimal verification criteria table**:

| # | Criterion | Pass shape | Evidence grade |
|---|---|---|---|
| 1 | build configuration (offline) | build tree defconfig `TRUST_CACHE=n/n`; board.toml `trust_cache_sha256=[]` | measured (file read) |
| 2 | payload (offline) | `payload.json` has no non-empty `trust_cache_sha256`; Payloads/ contains **no** `kernel.macho.trustcache` | measured (mcopy/mdir) |
| 3 | boot img fingerprint (offline) | `grep -a -c trust_cache_init <img>` == **0** | measured (baseline established this round: v5=0/cdc2=1) |
| 4 | on device | no `failed to load static trust cache module` panic; progress ≥ v5's stage | screen photo |
| 5 | if 1–3 all pass and it still panics at `:921` | the patch never reached the actual build tree → re-check the build tree's `startup.c` block and the defconfig truth | — |

- **Which line the mutex belongs to**: it shares the screen with the panic but is not the cause of death (the real panic follows it); symbolicated over the USB line, `0xfffffff007ad3ac0` = `_vm_page_locks+0x80`, a cascade from the existing print path (incidental noise, audit §15), and it does not block this fix.
- **Impact**: the second on-device round of the USB channel (HANDOFF §2); other lines are unaffected.
- **Residual risk**: as long as the two v4 pieces stay out of the repository, any fresh-clone build recurs it (item 47).

### I-20261104-07 the screen console dies silently (characters lost on the display side; the write path never blocks, kernel log enters the ring before the ramoops gate)

- **Symptom**: mid-boot the screen stops updating (v9alias stops at `write-check done`, v6/v7probe stop at the 4 SKIPs, **the stop point drifts version by version**), then the device reboots back into Android; no panic screen.
- **Established facts**:
  - `/pong/status.txt` holds the full 39 B token chain (`A0…D2…E1`) ⇒ init ran to completion and exec'd launchd (I-20261104-06) ⇒ **every printf returned**, so the write path **never blocks** (this rules out both the vcputc_lock deadlock and a blocking ramoops write).
  - launchd traces: the mtimes of `/codes`, `/containers/{Bundle,Data,Shared,Temp}`, `/installd`, `/keybags`, `/db/com.apple.xpc.launchd` are all **epoch+35/36s** (the uncalibrated-clock segment, earlier than the 44s when the init trace created status.txt) ⇒ **launchd got as far as installd** (T1/T2 task verdict).
  - T1/T2 snapshots (about 50 min apart, in Android): the head region (sha `a1ce6709…`) and the tail region (sha `73324ee1…`) are byte-identical ⇒ the volume inside the window is **static** (Android does not write sda38; but this result **cannot** refute launchd having touched it during the 13:56 boot — iOS had already exited by then).
- **The chain (source walk, progress-bar-20261102 tree)**: `cnwrite` (bsd/dev/arm/cons.c:76) → tty → `kmstart` (bsd/dev/arm/km.c:299) → `kmoutput` (:347) → `kmputc` (:272, **gate G1** `!disableConsoleOutput && initialized` :275) → `console_write_char` (serial_console.c:612) → `console_write` (:517, **writes ramoops first :520**, then goes to :528 direct write / ring buffer; **gate G2** `console_io_allowed` :542 → on arm64 with interrupts disabled this **panics** directly :161-175) → `_cnputs` (:269, **gate G3** `disableConsoleOutput` :274) → `_cnputc` (:240) → cons_ops → `vcputc_options` (video_console.c:1239, **gate G4** `gc_initialized && gc_enabled` :1241) → `gc_putchar` → framebuffer.
- **The silent gates and who flips them**: `disableConsoleOutput` set = video_console.c:362 (`gc_enable(FALSE)`), :2800 (`gc_pause(TRUE)`), cleared = :453/:2912/arm_init.c:723; `gc_enabled` set/cleared = :364/:452/:2801. Driver ops: `kPEAcquireScreen`(:2997-3025)/`kPEDisableScreen`(:3027-3031)/`kPEReleaseScreen`(:3059-3062). **Note**: no actual caller of `kPEDisableScreen`/`kPEReleaseScreen` was found on the ARM side (IOPlatformExpert.cpp:385-389 is commented out); under the `-v` text path (pexpert/arm/pe_init.c:542-558) the console is ENABLED after acquire — **"shut down by the display takeover" currently has no trigger source, still to be found**.
- **Three breakpoint candidates (in order of likelihood)**:
  1. **Rendering into memory the panel no longer scans out** (mapping/scroll-region state confusion): video_console.c:2956-2967 (`pmap_remove` of the old framebuffer mapping, `lastVideoVirt` remap; `kPEBaseAddressChange` has no caller on ARM), `gc_scroll_up` (:1114, triggered at :644/:899/:928), `vc_paint_char` — the kernel keeps drawing, into an invisible region; the process stays safe and the stop point drifts with the print volume, **which fits the scene best**.
  2. **disableConsoleOutput/gc_enabled turned off** (the gate family above) — the mechanism exists but **the trigger source is unknown** (to check: who issues the disable/release op; the IOPM/IODisplayWrangler power callbacks IOPMrootDomain.cpp:5924/:7190 are power management only).
  3. **the arm64 panic branch of console_io_allowed** (serial_console.c:161-175) — a print with interrupts disabled → panic (this may explain **why the device reboots back into Android**; with the console already dead the panic screen is equally invisible); it is a parallel event to "silence", not the same event.
  - **Ruled out**: the `vcputc_lock` deadlock (:161; hanging while holding the lock would block the writer → contradicts E1), a blocking `pong_ramoops_console_write` (arm_init.c:117-173 has no blocking primitive, busy only drops bytes :121), and a `gc_scroll_up` data abort (that would panic).
- **Key inference (ring region)**: the kernel printf path (osfmk/kern/printf.c:849/863/915 → `console_write_char` → `console_write:517` → **ramoops :520**) writes the ring region **before** any display gate ⇒ **after the screen dies the kernel log very likely still enters the ring**; init's userland prints passed G1 (kmputc:275), and after `disableConsoleOutput` they **do not enter the ring**. Telling the two apart settles "display dead" vs "write path dead".
- **Discriminating experiments (design only, no device)**:
  - Ring-read channels (by effort): ① kernel sysctl export (~30 lines; reuse the existing accessors arm_init.c:175-191 `pong_ramoops_debug_base/start/size`, read head + last N bytes, **touching no write path**); ② the CONSOLE-FULL-CAPTURE drainer (`drainer-for-v8.patch` draft): a kernel thread periodically appends the ring delta to `/private/var/pong/dbc.log` (size-capped rotation), after which any disk-side block read (sidecar flow) works; ③ TWRP `/dev/mem` — **not available** (PITFALLS 16).
  - **Reading the ring from inside init (user asked for an assessment)**: **not feasible** — init is a userland process with no phys channel (no /dev/mem, no sysctl exposing the ring region); only a kernel-side export works (① or ②). The smallest change is ② (it does not depend on any userland staying alive).
  - Decision rule: if after the screen-death point the ring tail has **kernel** lines (cross-checked against where the init trace tokens stopped) ⇒ the display side is confirmed dead and the drainer becomes the only channel; if the ring stops too ⇒ check G1/`console_suspend` (serial_console.c:151/:482; callers IOCPU.cpp:280, AppleARMSMP.cpp:468).
- **Impact**: until this is fixed **screen photos are auxiliary only** (PITFALLS 44); every boot verdict goes through the disk-side channel.

**Division of work (user decision, 2026-11-04)**:
- **The current critical path = the observation channel** (USB log channel verified on device → console drainer) — this is the only blocker; the "ring read / discriminating experiment" items listed in this entry advance along that path.
- **Not on the current critical path (a separate parallel line)**: the display-side root-cause fix (framebuffer mapping rebuild / scroll-region confusion for candidate 1, chasing the disable trigger source for candidate 2) — until it is fixed screen photos are auxiliary only, and **not fixing the display does not block the mainline**; mainline verdicts always come from the disk side (`references/BOOT-PROGRESS-MARKERS.md`).
- **Do not modify init**: hard size ceiling 35,160 B (PITFALLS 46), and v10guard is already 34,880 B (280 B of headroom); stop adding any probe to init (the chain is proven fully connected, I-20261104-06).

**Display handover (added 2026-11-04, absorbing new on-site facts)**:
- **New on-site fact (user confirmed)**: the screen **stops on the last frame of console text** (not black, not white), **no Apple logo, no progress bar** — the kernel console still holds the framebuffer and the picture never refreshes; this is **consistent and not contradictory** with the disk side showing "launchd/installd/SpringBoard/Setup all freshly written at runtime: the system is running, the display was never handed over".
- **The handover chain (source walk)**: when the iOS userland picture (backboardd/SpringBoard → IOSurface → `IOMobileFramebufferUserClient` → swap) reaches the display driver, it hits the **single handover point** at [MiniIOMobileFramebuffer.cpp:1008-1012](file:///E:/k60-work/git/progress-bar-20261102/iokit/Kernel/MiniIOMobileFramebuffer.cpp#L1008-L1012): `fGraphics=true` + `PE_initialize_console(NULL, kPEGraphicsMode)` + `drawLayer(...)` — after the first frame the kernel text gives way and the UI goes on screen.
- **Where `k60_textonly` bites (measured)**: defined at [MiniIOMobileFramebuffer.cpp:138](file:///E:/k60-work/git/progress-bar-20261102/iokit/Kernel/MiniIOMobileFramebuffer.cpp#L138) (`TUNABLE(uint32_t, gK60TextOnly, "k60_textonly", 0)`, default 0); intercepted at [:999-1007](file:///E:/k60-work/git/progress-bar-20261102/iokit/Kernel/MiniIOMobileFramebuffer.cpp#L999-L1007) — `if (gK60TextOnly != 0) { continue; }`: every UI frame is skipped (counted, never drawn), `fGraphics` is never set ⇒ **the handover never happens and kernel text owns the panel**. The in-service cmdline demonstrably contains `-v … k60_textonly=1 …` ([4g-quiet/extracted/unixnu.toml:12](file:///E:/k60-work/candidates/4g-quiet/extracted/unixnu.toml#L12)).
- **Attributing "no Apple logo / no progress bar"**: ① kernel progress bar / Apple logo — under the `-v` text path (pexpert/arm/pe_init.c:542-558) vc_progress never activates, so it **is never drawn anyway**; ② the userland picture — blocked by `k60_textonly=1`. Both are **deliberately set diagnostic bits**, fully consistent with "stops on the last frame of text".
- **A/B verdict**:
  - **A (`k60_textonly=1` is the only thing blocking the userland picture) — holds (measurement grade)**: mechanism above; the display driver **exists** (B does not hold — MiniIOMobileFramebuffer start() :390-483 starts threads/publishes the UserClient/reports the mode, MiniIOSurface.cpp:2050 starts up; software composition draws on the CPU, with no dependence on the GPU/Adreno DPU). **Corrected criterion wording**: what appears after removing it is **not the Apple logo** (that belongs to the iBoot/kernel progress UI stage and is absent in -v mode by definition) but **the SpringBoard/purplebuddy UI** (the Hello screen, or the post-Setup screen).
  - **B (the iOS-side display driver is missing) — does not hold (measurement grade)**: the driver exists in full inside the kernel and runs.
  - **The one remaining unknown (inference grade)**: whether SpringBoard/backboardd actually submits swap frames — the disk side only proves it wrote prefs, not that it "ever submitted a picture frame". Zero-cost corroboration: if the 5s summary area in the screen photo (`K60 DISPLAY: first frame presented` / the swap frame counter lines, around MiniIOMobileFramebuffer.cpp:1019/:1027/:1040) already shows a frame count ⇒ swap has been submitting all along and was merely blocked.
- **Experiment design (design only, no device)**: the only variable is `k60_textonly=1 → 0` (or delete the arg, 0 is the default), every other boot-arg byte-for-byte unchanged; run the existing packaging flow to produce a new boot.img and **only `fastboot boot`, never flash**. Criteria: ① the screen switches from text to the graphical UI (Hello / post-Setup screen) ⇒ A holds; ② it switches to graphics but stays all black ⇒ the handover happened but no frames are submitted (check backboardd/WindowServer liveness, not a driver problem); ③ it still stops on the text frame ⇒ the handover never triggered (check the UserClient/swap path, turn on `fbtrace=N`). Rollback: boot only, no persistent effect.
- **Experiment executed (2026-11-04 15:41:02)**: the cmdline-patched `boot-ios16-4g-quiet-v5-gfx.img` (201,883,648 B / sha `65D8F295…`; the only byte difference in the whole image = `k60_textonly=1→0`, an equal-length single-character replacement @0x349B586, no recompile, header/kernel segment/trailer all identical) was pushed with `fastboot boot` (OKAY 4.538s/0.152s). **Awaiting the screen-photo verdict** (three criteria above; raw return and verification details in the HISTORY-LEDGER 2026-11-04 gfx entry).
- **gfx verdict (user report) = criterion 3: the handover never triggered** — the screen still stops on the Pong init text frame, `fGraphics` was never set ⇒ **no process ever submitted a first frame**. Switching to disk-side evidence on "GUI processes running / have crashed" (T3 snapshot, xid 15→16, sidecar updated at `evidence/data-live-20261104/SIDECAR.json`).
- **Disk-side GUI process evidence (T3, measured)**:
  - **Crash evidence entirely empty**: `/cores` 0 entries; `/mobile/Library/Logs/CrashReporter/DiagnosticLogs` 0 entries (no `.ips`/`.crash`/`.panic`); `/log/asl`, `/log/com.apple.xpc.launchd` 0 entries; `/db/diagnostics` 0 entries; `/db/uuidtext` does not exist.
  - **GUI traces**: `/mobile/Library/Caches` 0 entries (no SpringBoard/backboardd cache); the `/containers/{Bundle,Data/System,Shared/SystemGroup,Temp}` skeleton exists (epoch+35s) but is **entirely empty** (no app container moved in); `/tmp`, `/run` 0 entries.
  - **launchd state**: `/db/com.apple.xpc.launchd/` still holds only {config (empty), disabled.plist}; **the mtimes of `disabled.plist`, `purplebuddy.plist`, `springboard.plist` advanced from epoch+39s to epoch+45s** — all three were **rewritten with identical content** during the gfx boot (a new checkpoint, data blocks 4096025→4096029-31; content identical key by key).
- **Verdict (one of three) = ② start traces present but no crash records**: SpringBoard/purplebuddy/launchd **re-persisted their own state** during the gfx boot (proof those processes were running), but zero crash reports and zero submitted frames ⇒ **the processes are alive but submit no frames**. Next direction: find the swap caller (backboardd/WindowServer's IOMobileFramebuffer open and submit paths) — the disk side has no direct evidence of this, so candidate channels = `fbtrace=N` (MiniIOMobileFramebuffer.cpp:162 debug bit) or the kernel log outlet (drainer/USB, see "discriminating experiments" in this entry). **It is not a display driver problem** (the driver exists and was proven callable, see the A/B verdict above).

### I-20261104-06 write capability verified (real volume-directory read): writes work, proven; the "hang" narrative flips — the silent console death is the real fault, and the new front is launchd/console

- **Task**: re-examine the premise "can this volume be written at all" — read the OwnerData volume directory entries off the device and determine the existence of `.pong-write-check`/`status.txt`/`pong/init` (read-only; nothing written, no boot).
- **Evidence (all measured; sidecar `E:\k60-work\evidence\data-live-20261104\SIDECAR.json`)**: container head 128 MiB (skip=2494976 count=32768, sha `a1ce6709…`) + tail region 334 MiB (skip=7623424 count=81664, containing the current omap root block 5128782 — the container was grown, omap sits in a high block, sha `73324ee1…`) pulled with dd, device/host shas identical; sparse assembly + **read guardrail** parsing (any block read outside the evidence region errors out; 83 block reads enumerated, all in bounds).
- **Key directory-entry facts** (live xid=15 vs baseline xid=7; files 42 vs 37, dirs 178 vs 163, symlinks 2 vs 1):
  - `/pong` = { `init`, **`status.txt`** }; `/pong/init` really reads 36864 B sha `ed6c3bf1…` (== the Gate3 segment value), first 34880 B sha `db7e4eee…` (== init-v10guard) — "init is loaded from `/private/var/pong/init`" is confirmed at the FS layer. **Note**: the inode.size field still says 35160 (a raw overwrite does not update the inode, PITFALLS 46).
  - `/pong/status.txt` 39 B (uid 0 mode 644), content = **`A0 A1 A2 B0 B1 B4a B4e B4s C1 D1 D2 E1`** (the full 12-token chain, sha `b823e52c…`) — **E1 is the last token before execve: v9alias ran the whole of init and exec'd launchd** (no A3/A4 after A2 = var.skel absent, an early exit by design; B4e+B4s = item 5 took the stock-skip; D2 = libpong-ui absent, SKIP).
  - everything init wrote at runtime persists across reboots: `/cores` (mode 1775 uid 0), `/mobile/Library/CoreDuet/Knowledge`, `/mobile/Library/IdentityServices/PDS` (uid 501 mode 700), and the two links `/db/timezone/{zoneinfo→/usr/share/zoneinfo.default, localtime→/var/db/timezone/zoneinfo/UTC}` — against the baseline (all missing) this confirms init created them.
  - `/codes`, `/containers` (uid 0, absent in the baseline, not init's product) — suspected early launchd traces, **still to be checked**.
  - `/.pong-write-check` is absent — **by its `unlink` design it should be absent, so this is not evidence of a write failure**.
- **Ruling (user's A/B/C framework)**: **A (corrected-criteria version) — userland can write to disk**: three kinds of evidence persist across reboots — file creation (status.txt) + directory creation (cores/CoreDuet/IdentityServices) + link creation (timezone); `.pong-write-check` is absent by design.
- **Fallout for existing conclusions (three old entries close and move to the resolved section on this basis)**:
  - I-20261104-05 "the trace write hangs" — **the premise is wrong**: status.txt really is created and filled with all 12 tokens; the earlier "zero traces" was a **coverage illusion** from a strings scan that did not cover the high block region (the current omap/jtree sit around block 5.1M) (PITFALLS 45).
  - I-20261104-04 "item 5's mount deadlocks" — **disproven**: B4e+B4s+C1 = item 5 took the stock-skip and the loop ended cleanly; the mount was never reached.
  - I-20261104-03 "the death point is inside the item-5 iteration" — **disproven**: real progress reaches D2/E1.
  - **The real fault = the screen console dying silently** (v9alias's screen stops at write-check done, v7probe/v6 stop at the 4 SKIPs, while the processes all reached configure_ui_library and even execve) — the CONSOLE investigation's S2 hypothesis (it silently swallows writes and keeps running blind) is confirmed; **"the last visible line on screen ≠ the process's death point"** (PITFALLS 44).
- **New front**: (i) root cause and fix of the silent console death (gc_pause/scroll path; the drainer route in CONSOLE-FULL-CAPTURE.md is promoted to the mainline); (ii) how far past the launchd exec we get (who created `/codes` and `/containers`, re-tabulating the SpringBoard gap against GAP-TO-SPRINGBOARD) — **screen-photo evidence is demoted to auxiliary and disk traces are promoted to the only trusted channel**.
- **v11markers go/no-go**: **feasible** — write capability is proven; but reading the markers back must go through a real disk-side read, never the program's self-report (PITFALLS 43), and no unverified write path may be added inside the suspect domain without a unit test first (PITFALLS 41).

### I-20261104-02 on-device risk of the resident `/pong/init` being overwritten (a hand-written extent outside the allocator's books)

- **Symptom**: `/pong/init` on the device Data volume can be overwritten by a runtime RW allocation at any moment, with no warning beforehand.
- **Evidence**:
  - device window `data-window-20354.img`: `/pong/init` ino=216 extent `[(0,36864,6135)]`, but that extent was stuffed in on 11-03 by "hand dd-writing 9 blocks", **never through the normal APFS allocation path**, and blocks 6135-6143 are free in the spaceman bitmap.
  - Control group: the 36 files written by `cp -a` on 11-02 have extents on physical blocks 5970-6134, ending contiguously at 6134, which confirms 6135 onward is free (verified read-only with apfs.py; there is no spaceman parser, so two observations corroborate each other: "the allocator ends contiguously at 6134" + "apfs.ko really reuses 6135").
  - Reproduction: during the pong seed-injection round, an apfs.ko `cp -a` on the copy allocated var.skel at block 6135, inode 216's extent was rewritten to `(0,16384,6135)`, and the `/pong/init` lookup turned None — init got eaten (see PITFALLS item 24).
- **Root cause**: hand-written extents and normal APFS allocation are two sets of books that know nothing about each other; spaceman does not know 6135-6143 is already taken by init. **(Added 2026-11-04: the "free" verdict for 6135-6143 is downgraded to "inference"** — there is no spaceman bitmap parser, so two competing hypotheses stand side by side: (i) the device really does mark that region free (in which case init can be overwritten by a runtime RW allocation at any moment); (ii) apfs.ko merely misread the spaceman bitmap on the copy and reused 6135 (the device may not mark it that way at all). **The evidence leans to (ii)**: the anchor measurement (PITFALLS 26) found init-v6 intact at LBA 2501111, and several iOS RW writes (the 6400 keybag and others) never touched that region — if the device really marked it free, the runtime would have overwritten it long ago, so "the device marks it free" is doubtful. The risk level of this entry drops accordingly, but it still needs watching until the migration to normal apfs.ko allocation is done.**)**
- **Fix (landed per D-2026-11-04 direction A)**: init is now allocated normally by apfs.ko (rm the hand-extent file + a normal cp write); on working copy 20354 init's new extent = `(0,36864,6144)`, and an allocation probe (probe block 6159) confirms no overlap and no falling back into 6135-6143; future init updates overwrite **in place, same length, inside the already allocated extent**, and introduce no new hand-written extents.
- **Verification**: all four gates pass on the copy (apfsck rc=0; read-only spot reads give init sha=init-v6 `25d23885…` and var.skel sha `2fa76a69…`; full enumeration of `/pong`+`/pong/etc` with nothing missing; the 5 skeleton files intact); **nothing has been written to the device yet (the device is untouched before step 2)**.
- **Impact**: if a device boot ever shows **no Pong init output at all** on screen, the first thing is to check whether the content at init's current address is still init (read back the sha against init-v6 `25d23885…`), **not to open a separate investigation line** — this is the biggest source of "boot shows no output" being misdiagnosed as a new death point. **Check anchors**: init's current address (hand-written extent, pre-migration) = container blocks 6135-6143 → window blocks 6391-6399 → **device LBA 2501111-2501119** (`dd bs=4096 skip=2501111 count=9`, the bare-34872 sha should == `25d23885…`; the 2026-11-04 anchor measurement was a MATCH, so the overwrite risk **has not triggered** yet); after migrating to normal apfs.ko allocation the new address = container blocks 6144-6152 → window blocks 6400-6408 → **device LBA 2501120-2501128**. The coordinate arithmetic is in PITFALLS item 26 (base=2494720, do not add the container offset twice).
- **Residual risk**: on the device side the resident risk stays until the migration to "init allocated normally by apfs.ko"; after the migration init's physical block moves from 6135 to 6144, so any external assumption that depends on a fixed block number (such as the pong_init_path kernel hook finding init by physical address) needs re-checking.

### I-20261104-01 the kernel log bypass (ramoops) exists but cannot be read from the device side

- **Symptom**: after XNU freezes we want to salvage the kernel log; the ramoops channel genuinely exists on the kernel side, yet there is no way to read it from the device side.
- **Evidence**:
  - Write side: `osfmk/console/serial_console.c:517-575` `console_write` byte by byte calls `pong_ramoops_console_write` first (a 2 MiB ring region starting at physical address `0xA7000000`, `DBGC` header), then goes to the screen — the only kernel log bypass in this project.
  - Read side: TWRP (Fuutao 5.10.237) has no `/dev/mem` and no `/dev/kmem`; `/proc/kcore`, `devmem` and busybox devmem were never verified to work.
  - Failure transcript (2026-11-04 06:03): within 1 second of `fastboot reboot recovery` into TWRP, both device nodes returned No such file or directory, and then TWRP adb dropped.
- **Root cause (conclusion: the channel is structurally unusable, not a timing problem)**: the ramoops region is ordinary DRAM; **after an XNU reboot/reset its contents cannot be read from any subsequent system — not from TWRP, not from Android (user confirmed on site, 2026-11-04)**. The prerequisite for reading the log is itself a reboot, and a reboot always clears DRAM, so in our flow this channel **has no usable window**; add the hard constraint that TWRP userland has no devmem-class interface.
- **List of failed paths (do not retry)**: `/dev/mem`, `/dev/kmem` (absent in TWRP); `/proc/kcore`, `devmem`, busybox devmem (never verified to work); **reading from Android after an XNU reset (user confirmed on site that it cannot be read)**.
- **Fix direction (the only viable solution, confirmed in the user's own words: "unless you get the USB log channel inside XNU working.")**: before the reset, the kernel itself spits the console stream out over USB, with no dependence on reading anything after a reboot. Known death point: the `k60_usblog.c` SMMU path — apps_smmu stream 0 has no context → TZ forces a reset (I-20261103-04); a way through already has a draft (the SMMU stream 0 context design). **Marked as a mainline parallel requirement (debug amplifier)**: it directly sets how much information each trial round yields (today one round = one screen photo). (The flash-persistence route is rejected: it needs write capability and a published driver, which we do not have.) Until then evidence collection is fixed as screen photos (PITFALLS P-10, RECORDING-RULES §7).
- **Verification**: not applicable (a conclusive close, see D-2026-11-04-01); the criterion for the USB channel working = the host side receives the XNU console stream.
- **Impact**: how evidence is gathered for every XNU-freeze-class problem; no investigation plan may contain a "read ramoops" step again.
- **Residual risk**: if the USB log channel turns out to be infeasible, DECISIONS needs an addition to reopen the evidence route (screen photos remain the fallback).

### I-20261103-11 `make-shngroot-manifest.py` LAYOUT treats planned sizes as truth → the whole v2–v5 series fails to mount root

- **Symptom**: every v2–v5 boot shows the three-window `found=3 prepared=0 published=0`, and v5 panics with `Failed to mount root device @IOKitBSDInit.cpp:971`; v1 (using the correct 05:17 manifest `33626441…`) reaches launchd normally.
- **Evidence**: `tools/make-shngroot-manifest.py` L22-26 hardcodes OS `4096`/6144 MiB and SystemOS `6145 MiB`/3584 MiB; the device truth is OS `0x100000`, SystemOS `0x12FE00000` (03:40 rollback manifest + `archive/rollback-v2-ponginit/rb-manifest.bin`); `shngroot-v2.bin` generated at 17:05 (sha `5dfc7ea7…`) carries the wrong geometry and was written to the device at 17:09; PongUfsTransport's signature checks (OS/Data +512 `EFI PART`, SystemOS +32 `NXSB`) necessarily fail at the wrong offsets.
- **Root cause**: the manifest generator treats the planned layout as device truth; the positive precedent for the right way = the early-hours `build-manifest.py`, which inherits the OS/SystemOS entries from the device's in-service manifest (producing `33626441…` with all geometry correct).
- **Fix (decided, pending the user's go-ahead)**: start from `rb-manifest.bin` (`33626441…`), replace only the Data entry's sha256 (the pong-init image `81a2662f…`, provided re-checking shows that window's content is still in place) and recompute the self-hash over the first 4064 bytes, rewriting only the 4 KiB manifest block; on the script side, change LAYOUT to parse from the device's current manifest/rollback and add a pre-write assertion (see D-2026-11-03-18).
- **Verification**: after the fix, booting the same v5 image should pass the signature checks, publish the root media and get past `IOKitBSDInit.cpp:971`.
- **Impact**: every mainline candidate image from v2 on cannot reach root; the 20 GiB of content in the Data window is itself unaffected by this bug.
- **Residual risk**: `make-shngroot-manifest.py`'s docstring still calls itself "the K60 unixnu layout"; left unchanged it will mislead again.

### I-20261103-13 pre-write backup range < write range (at 17:09 only the Data head + manifest were backed up)

- **Symptom**: the rollback material before the 17:09 v2 write was only the Data window head, 16 MiB (`rb-head.bin`), + the 4 KiB manifest (`rb-manifest.bin`); the OS / SystemOS windows had no independent backup for that round, so only the 03:40 9.4 GiB front-segment rollback was available.
- **Evidence**: `archive/rollback-v2-ponginit/ROLLBACK-METADATA.json`; compare `archive/unixnu-rollback-20261103-0330/ROLLBACK.json`.
- **Root cause**: the gate design covered only "the head of the written window", not "the full written range + adjacent windows".
- **Fix**: a hard rule is now in place (D-2026-11-03-18) — back up the full range that will be overwritten before writing, and only proceed once two reads of the sha256 agree.
- **Verification**: in the next write's ROLLBACK metadata the backup range ≥ the write range.
- **Impact**: rollback precision; if OS/SystemOS really were damaged this round, the recovery baseline is the 03:40 rollback, not this round's backup.
- **Residual risk**: none (the rule exists, pending verification by execution).

### I-20261103-08 `patch-sandbox-label-update.py` is missing: the payload sandbox binary patch is silently skipped

- **Symptom**: the fork's `scripts/unixnu/payload.py:148-153` references `scripts/patch-sandbox-label-update.py`, but that script exists in no checkout; the `is_file()` guard keeps the build from erroring, so **the sandbox patch (forcing `mpo_cred_label_update_execve` to return 0) never actually took effect**.
- **Evidence**: `ls scripts/unixnu/patch-sandbox-label-update.py` → No such file; the inline comment in payload.py commit `066a3da` states the intent (eliminate launchd execve → SIGKILL / `OS_REASON_EXEC/EXEC_EXIT_REASON_SECURITY_POLICY`).
- **Root cause**: the script was never written; the intent came out of the P2-lite investigation (the hypothesis that a sandbox MAC hook rejects execve), which the sig=6/5 attribution later partly disproved, so its priority dropped.
- **Fix (when it needs writing)**: when the spawn EACCES investigation (I-20261103-05, site=1) lands inside the MAC hook segment, write that tool — locate the sandbox policy's `mpo_cred_label_update_execve` entry in kernel.macho and change it to `return 0`; once written, payload.py needs no change (it picks it up automatically).
- **Impact**: zero impact today (silently skipped under the guard); but the variable "does the sandbox hook reject the source" was still not experimentally excluded in the v2 round (D-2026-11-03-03).

### I-20261103-09 the `unixnu.lock` xnu pin `d8b80295` is unidentified and was not adopted

- **Symptom**: the mondrian workspace's `unixnu.lock` once changed `[source."xnu"]` from `1b191cb58250d0705d8a51287127505aa4bc0789` (xnu-8796.141.3, the in-service build baseline) to `d8b80295118ef25ac3a784134bcf95cd8e88109f`.
- **Evidence**: `d8b80295` cannot be located in the feeds cache (xnu-c465a9f8 does not have that object; xnu-b7545ced has a commit with the same prefix but its identity is unverified); the in-service xnu-work and the archived branch `progress-bar-20261102` are both based on `1b191cb`.
- **Disposition (2026-11-03, user decision)**: **do not commit that pin**; before committing, the line was restored to its original value `1b191cb` (the one permitted exception to editing content), so the actual `unixnu.lock` commit (`c28f5e8`) only adds the PongUfs pin `c959284`.
- **Open**: where `d8b80295` came from (when and why it entered the lock) is unresolved; if the darwin24/17.7.11 line restarts later, verify its identity first and only then decide whether to adopt it.

### I-20261103-07 mainline image (302a001b) K60SELF panics in the new Data environment: Data mount -EINVAL stage 0

- **Symptom**: booting the archived mainline "progress bar" snapshot (sha `302A001B…`) at 2026-11-03 11:51 onto the current device (new 20 GiB Data window + new manifest) panics and stalls before any code scrolls: `K60SELF novar … sig=43474244 datastage=0 dataerr=-22 @kern_exec.c:8019`, with a nested lock_mtx cascade → stall.
- **Evidence**: screen photo `evidence/screen-4g-quiet-a1-panic-20261103.png` (sha `54B80ECC…`); the self-check code in mainline kern_exec.c:8099-8131 (panics when `k60_data_attempt && native_owner_data_status != 0`); that same morning's A-tier kernel (argfix→0305) mounted **the same new Data** successfully (`dw=20354 dm=1`, block count 5210112).
- **Root cause**: undetermined. Known: the image was healthy on the same device yesterday (backboardd first frame); the new Data window/manifest were written this morning (D-2026-11-03-04). The difference lies in the Data validation path of the mainline versus the A tier (candidates: window geometry/offset (old 7420 vs new 9745), the APFS volume UUID, or a mainline-private validation stage). **Inference: the mainline kernel expects the old Data layout/seed**.
- **Review progress (2026-11-03, DECISIONS D-2026-11-03-10)**: every change since the baseline was reviewed one by one — none touches the display/spawn functional paths (the three mainline diagnostic files diff to zero function; args are aligned; `k60_usblog` is inert except usblog2, already excluded); the only unexcluded items left are ① this entry (new Data) and ② byte-level differences in the A-tier packaging chain (unaudited; a re-test after A2 decides).
- **Fix**: A2 — write the rollback file `archive/unixnu-rollback-20261103-0330/rollback-0-0x24FB00000.bin` (sha `fca1ffaa…`) back over the old Data and re-boot the same image to verify; if it works again, the environment difference is nailed down, and then decide whether to relax the mainline Data validation to the new layout.
- **Verification**: after A2, K60SELF passes + the progress bar appears.
- **Impact**: the mainline observation platform (backboardd reachable) is currently unusable; line A advances by bisection.
- **Residual risk**: after writing the old Data back, this morning's new 20 GiB layout is temporarily void (it can be rewritten per D-2026-11-03-04; the images are in the archive).

### I-20261103-05 A-tier argfix kernel: xpcproxy for every launchd job exits in a loop with exit=78 (the screen stops at the KX! 300 rate limit)

- **Symptom**: the P1 (args completed) image `310c25a8…` on device: past the vnode panic, Data/UFS/keybag all pass, and after `load_init_program` starts launchd, `xpcproxy` exits in a loop for everything with `exit=78 sig=0 ns=0 code=0x0 rf=0x0 jf=0x0` (KX! sequence 269→300, pid 386→399 climbing); once the 300-entry rate limit fills, the screen goes quiet and it does not reset.
- **Evidence**: the user's 2026-11-03 screen photo (cross-checked: every mkdir returns `[17]` EEXIST, and `mem=actual=managed=4096` agree); the rate-limit code in `kern_exit.c` L1640-1643 (`_Atomic k60_reason_sequence`, prints only while `k60_record <= 300`, counting never stops) → "stops at 300" is the rate limit, **not a hang**.
- **Root cause (latest determination, D-2026-11-03-08)**: **78 = EACCES(13) inside the attribute segment (px_sa block) after posix_spawn activation**. Evidence: `ler=13 lw=spawn` (full line in the 0304 screen photo), `KX? #200/#400 execerr=13 where=spawn`, and `site=1` read straight off the screen on 0305 (= the `bad_px_sa:` label, kern_exec.c:4475); `kxq==abn` matches point for point (overturning the old "never reaches exec" claim); `KX? comm=xpcproxy` pins the failure to the child side after activation. Candidates: `proc_set_task_ruse_cpu` (L4459) or a MAC hook inside the segment (setpgid/setsid/setsigvec are already excluded by their error signatures); 0306 (goto-level site=10..14 + psa_flags printing) will pin it down.
- **Root cause (the Sandbox stand-in hypothesis was disproved on 2026-11-03)**: after P2-lite, `K60 SANDBOX: stand-in policy registered` is in effect (user confirmed; binary evidence: `kern_minimac.o` contains `k60_sandbox`/the registration string, kernel.macho contains `k60_sandbox`), **yet the 78 storm is unchanged** (the `KX#` histogram keeps climbing for xpcproxy, 96→1996, ~99.7% share, zero successful starts) → ENOPOLICY is not the root cause. Corrected direction: the uniform failure sits on the spawn/exec boundary (the KE lines show the exec attempt path intact; no target process name ever enters the histogram → no target ever replaced the image and survived), so the next step is to print the exec failure errno in `kern_exec.c` (after namei / at the `bad*` exits) to locate the stage (ENOENT/EACCES/mach-o/spawn-attr). Also note: the "malformed path" clue is withdrawn (PITFALLS P-08 hole-punch truncation).
- **Fix**: P2-lite executed (2026-11-03, D-2026-11-03-03): `0301-k60-sandbox-kx-histogram.patch` — `kern_minimac.c` byte-synced with the mainline (`k60_sandbox=1` registers the stand-in) + `kern_exit.c` rate limiting changed to a first-seen table / KX# histogram. Image `boot-ios16-4g-quiet-argfix2.img` (sha `b99064f1…`). **0302 (D-2026-11-03-05) adds observation**: exec error-code printing (`KX? … execerr= where=exec|spawn`) + KX! gains `KXP <pid> <path>` (a 128-slot rolling pid→path table), image `boot-ios16-4g-quiet-20261103.img` (sha `9478a25f…`); the same patch raises the Data 2 GiB cap to 24 GiB (claiming the 19.87 GiB new window).
- **Verification**: after P2-lite the 78 storm should change shape (daemons get going, entering the mainline's known A/B/C shape or advancing to backboardd); if it does not change, the Sandbox hypothesis is disproved and the next checks are plist/domain configuration/amfi.
- **Impact**: zero userland progress; it blocks environment alignment before USB tier B (ECM/UDP log stream).
- **Residual risk**: `exit=78` may include a few jobs failing for other reasons; until the rate limit is relaxed (KX! to first-seen + histogram) there is no per-service accounting.

### I-20261103-04 the usblog image resets silently: USB DMA does not pass apps_smmu stream 0 (no panic, SoC-level reset)

- **Symptom**: `boot-a-usblog2.img` (sha `47c7bcee…`, `k60_usblog=2`) three times on device with the same shape: code scrolls → `K60 USB: soft reset done after 1 ms; GCTL 0x00102001 DCFG 0x00480814` is the **last line** → an immediate silent reset (no panic text), Android ~35-45 s later.
- **Evidence**: the usbipd timeline of the three 2026-11-03 runs (`logs/usb-watch-20261103-012138.log`: fastboot disappears → Android's early ADB reappears ~30 s later, with no `1209:0001` throughout); the user's screen-photo cross-check (no QSCRATCH/VBUS lines → never executed); what follows L558 in `k60_usblog.c` = L564-586 (GEVNT programming → ep0 → `ud_start_setup()`'s first DMA).
- **Root cause (determined, strong inference)**: USB3 DMA on SM8450/8475 goes through **application-side SMMU stream 0x0** (`sm8450.dtsi` L5483 `iommus = <&apps_smmu 0x0 0x0>`); the code, following the sweet strategy, hands over a physical address `0x9xxxxxxxx` (the K60 high window) that is not in ABL's leftover context → **SMMU context fault → TZ force-resets the whole machine** (standard QC platform behaviour for an unhandled SMMU fault, hence no panic). The control run (no USB code) survived ≥4 min, proving the rest of the path is harmless. GCTL=`0x00102001` (device mode), DCFG=`0x00480814` (SS+address 2, a normal ABL fastboot leftover).
- **Fix**: one of two — (a) build an SMMU context for USB stream 0 (`ArmSmmu4K` kit is ready-made, PongUfs `SmmuTakeover.h` as the template); (b) first run a minimal image that stops right after soft reset (return after L562) to nail down L564-586. ECM/UDP (tier B) comes only after that.
- **Verification**: (b) the screen gets past `soft reset done` and boot continues without a reset at ~35 s, which nails it; after (a), `lsusb` on the host shows `1209:0001`.
- **Impact**: progress on the USB live log channel (the answer to I-20261102-03); it does not affect mainline boot. **Ruled out as the culprit for "the progress bar disappeared"** (2026-11-03, D-2026-11-03-10): every boot except usblog2 (`k60_usblog=2`) lacks this arg, `k60_usblog.c` L167-170/L514-517 returns inert, and the baseline image (`302a001b…`) does not contain this code at all (0 occurrences of the `K60 USBLOG` string).
- **Residual risk**: if ABL/QHEE actually configured stream 0 into a special state other than bypass, the current SMMU state must be read before building the context (ArmSmmu4K has audit capability).

### I-20261103-02 ramoops semantics settled: usable as loader/DXE-side evidence, **not** as an XNU kernel log channel

- **Symptom**: the first segment of the 5 GiB round's loader log has `RAMOOPS: sig=0x43455343 size=0x8A (no xnu log)` — the ramoops region's signature is non-empty, but there is no XNU log content.
- **Evidence**: `evidence/loader-5g-nowindow-20261103.log` L3 (sha `3e85885f…`).
- **Root cause (first-hand explanation from the user, settled 2026-11-03)**: that log was captured inside unixnu with **advancedlogger**; `sig=0x43455343` (ASCII `CESC`) is advancedlogger's signature area, **not written by XNU**. ramoops could be read only because **there had been no reboot and RAM never lost power**; the moment XNU takes over the channel it breaks, and **the contents do not survive a reboot**.
- **Conclusion (settled)**: ramoops **cannot** serve as an XNU kernel log channel, only as loader/DXE-side evidence; any future idea of "reading ramoops to get the XNU log" is marked **does not hold**.
- **Fix**: none (a semantics correction).
- **Verification**: —
- **Impact**: evidence-channel planning (the constraint in I-20261102-03 stands; real-time XNU-side evidence goes through the USB ECM line, see USB-LOG-CHANNEL.md).
- **Residual risk**: none.

### I-20261103-01 the loader rejects the 5 GiB memory window (NO WINDOW, a single-variable failure)

- **Symptom**: the `owned_memory_size=0x140000000` (5 GiB) image `fastboot boot`s OKAY but stops at the unixnu menu, and pressing the power key to pick XNU does not hand over either (user's own account, small hours of 2026-11-03); same shape as 8 GiB (window allocation failure), not a kernel crash. Control: 4.5 GiB (`0x120000000`) boots normally, the three numbers agreeing at 4608.
- **Evidence**: the window allocation code `UniXNU-mondrian/drivers/DarwinBoot22/DarwinBootPkg/Driver/DarwinBoot.c` L422-468 (`AllocateWindow`: scans EfiConventionalMemory for a contiguous free run, and on failure prints `NO WINDOW %lx BIG RUN %lx @ %lx` + the FREE list on the menu screen); the arena definition in `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/Library/MemoryMapLib/MemoryMapLib.c` L94 (`XNU High Arena` [0x900000000, +0x140000000) = 5 GiB, Conv).
- **Root cause (determined by measurement, small hours of 2026-11-03)**: the log proves the **arena is 100% free and contiguous** — `DARWINBOOT: no window 0x140000000, biggest run 0x140000000 at 0x900000000` and `free 0x900000000 + 0x140000000` (`evidence/loader-5g-nowindow-20261103.log` sha `3e85885f…`), **which refutes the "DXE occupies the top of the arena" hypothesis**. The real sticking point is **the window base's alignment offset**: `DarwinBoot.c` L453 requires the candidate address = `ALIGN_VALUE(run_start, 2 MiB) + (Kernel->Base & (2 MiB−1))`; the verified-working 4/4.5 GiB window bases are all `0x900020000` (HANDOFF §3.1) ⇒ the kernel image's in-block offset = **0x20000**. The arena end 0xA40000000 − 0x900020000 = **0x13FFFE000 < 0x140000000, short by exactly 128 KiB** → no legal candidate → NO WINDOW. That is, "when window == arena it always fails, and the shortfall is always the kernel base offset".
- **Fix**: path A (criterion met: BIG RUN `0x140000000` ≥ `0x130000000`): try `0x130000000` (4.75 GiB), giving a window [0x900020000, 0xA20020000) that falls entirely inside the arena. Path B (move the base) is not needed for now.
- **Verification**: the BIG RUN measurement is in hand (see the evidence file L33-35/42-44 etc.; all six attempts gave the same value). **Round A result (2026-11-03): 4.75 GiB passes; the criterion = the window is accepted and XNU is handed over successfully** (100 s after boot both adb and fastboot are gone and the kernel has taken over); the mem three-number line scrolled off the top of the screen and was not read (recording limit: this tier does not record three-number verification). This entry turns resolved with round A passing — see the resolved-section copy below.
- **Impact**: the memory ladder's ceiling; the 7 GiB re-evaluation (the stage-bar probe must come back before returning to 7 GiB).
- **Residual risk**: none; 4.5 GiB is the current verified ceiling.

### I-20261102-01 a batch of userland daemons exits abnormally and SpringBoard never stays up (already split into three sub-issues A/B/C)

- **Symptom**: after boot `abn` keeps climbing, and it is a **continuous restart loop**, not a single crash.
- **Evidence (overall)**: the user's screen photo `IMG_0180.JPG` from the evening of 2026-11-02 (boot image `6153c2aa…` / kernel `64ae6488…`): `K60 ex=` has reached **1388**, `abn=` **446**, free steady at **99k–108k pages** (about 400 MB) → not memory pressure; ns=2 = OS_REASON_SIGNAL; the kcdata STR (see I-20261102-09) already reads out each death's `sender=`/`from=`/`desc=`.
- **Root cause**: **undetermined**. Split into three sub-issues by the STR from/desc fields; the evidence for all three comes from `IMG_0180.JPG`:
  - **Sub-issue A (the silent-crash group)**: `accountsd`, `dad`, `aggregated`, `ScreenTimeAgent` — `sender == own pid`, `from='<own name>'`, `sig=6` SIGABRT, **desc always `-`** (userspace never went through abort_with_reason with a reason, so these are silent crashes; do not misread it as a missing log, see PITFALLS P-07).
  - **Sub-issue B (the exc_handler group)**: `financiald`, `cloudd`, `chronod`, `mmaintenanced`, `mobileactivation`, `liveactivitiesd` — `from='exc_handler'`, `sig=5` SIGTRAP, killed by a signal from a process named **exc_handler**. A **new clue**, filed separately as I-20261102-13.
  - **Sub-issue C (suggestd)**: keeps returning `exit=163 sig=0 ns=0 code=0x0`, prints no STR, unrelated to A/B, tracked separately in I-20261102-14.
- **Ruled out**: insufficient memory (free steady at 99k–108k pages), missing Sandbox policy (D-2026-11-02-03), display prerequisites (REFERENCE-WALL-AUDIT has them all), missing ADT keys (key-by-key comparison shows none missing), the `/private/var/containers` tree (built by 0239).
- **Fix**: none (awaiting root cause).
- **Verification**: the A/B/C split evidence is a line-by-line re-check of `IMG_0180.JPG`; later verification in I-20261102-13 / I-20261102-14.
- **Impact**: SpringBoard and all userland stability.
- **Residual risk**: the wall noted in the reference project (ios-sweet-k60/NOTES.md) where `container_system_path_for_identifier` returns NULL → backboardd NSException is marked **OPEN** by us; it is one suspect direction, but unproven.

### I-20261102-13 to check: exc_handler kills a batch of daemons with SIGTRAP (sub-issue B)

- **Symptom**: the STR lines for `financiald`, `cloudd`, `chronod`, `mmaintenanced`, `mobileactivation`, `liveactivitiesd` show `from='exc_handler'`, `sig=5` SIGTRAP — the signal sender is **not the process itself** but a process named exc_handler.
- **Evidence**: the user's screen photo `IMG_0180.JPG` from the evening of 2026-11-02 (boot image `6153c2aa…` / kernel `64ae6488…`), the `sender=`/`from=` fields of the kcdata STR.
- **Root cause**: undetermined. Suspect direction: **the exception port / exception-intermediary chain** turns an exception that was recoverable (or should have produced a crash report) into SIGTRAP and kills outright; whether exc_handler is the exception-handling intermediary inside the launchd domain or some stand-in process awaits a source comparison.
- **Fix**: none. Next step: find exc_handler's identity in xnu-work and iOS userland (who registers it, who spawns it, the kill conditions); also note it may swallow the first-hand crash scene.
- **Verification**: pending a source comparison + a re-check on device next round.
- **Impact**: 6 background daemons; it may mask the real exception cause (the first-hand evidence is intercepted by the intermediary).
- **Residual risk**: this group's desc is `-` as well, so the intermediary path most likely attaches no reason text either; do not count on desc to fill the gap.

### I-20261102-14 suggestd keeps exiting with exit=163 (sub-issue C, tracked separately)

- **Symptom**: `suggestd` repeatedly returns `exit=163 sig=0 ns=0 code=0x0` and produces no STR line.
- **Evidence**: `IMG_0180.JPG` (image `6153c2aa…` / kernel `64ae6488…`); an earlier record of the same kind in HANDOFF §3.2.
- **Root cause**: undetermined. `exit=163` is an `_exit()` status code, not a signal; `ns=0` means no exit_reason — the kcdata STR producing no output for it is **expected**, not a probe failure.
- **Fix**: none. Needs an independent evidence path (`K60XT` fallback lines, launchd-side records of how it handles this job).
- **Verification**: —
- **Impact**: suggestd alone; unrelated to the SIGABRT/SIGTRAP loops of A/B.
- **Residual risk**: 163 may be a launchd throttle/disable-class status code; check launchd's exit-code handling table.

### I-20261102-02 launchd's `vm_shared_region_start_address()` fails twice

- **Symptom**: the user observed `vm_shared_region_start_address()` failing twice during the launchd stage.
- **Evidence**: **pending verification** (user's account; no screen photo or log archive in the repository; a full-text search of docs/tools/reports finds no such line; on the evening of 2026-11-02 the user was asked to photograph the two lines).
- **Root cause**: undetermined. Possible directions: dyld shared cache mount/path, the interaction between the shared-region mapping window and the 4 GiB high window.
- **Fix**: none. Get the evidence first (photograph / copy the full lines on the next on-device round).
- **Verification**: —
- **Impact**: if the shared cache never mounts, every dynamically linked process is affected — possibly the same root as I-20261102-01, possibly independent.
- **Residual risk**: `kern_exit.c` already carries the `k60_probe_dyld_cache` probe scaffold (path vnode_lookup), which can confirm cache reachability.

### I-20261102-03 the only evidence method left is "screen + camera"

- **Symptom**: once XNU takes over, USB is entirely gone; serial ports COM3/COM4 are Bluetooth virtual ports that cannot read kernel output; ramoops is unusable because DRAM loses power on reboot.
- **Evidence**: HANDOFF-2026-11-02.md §6.5/§6.6; `logs/boot-attempt-20261102-200610.log`.
- **Root cause**: platform limits (no UART brought out; the USB stack is not up during the XNU stage).
- **Fix**: none (a constraint, not a defect). The working method has adapted: all diagnostic output fits on one screen.
- **Verification**: —
- **Impact**: iteration speed; every printf has to be designed carefully.
- **Residual risk**: pixel-level character loss on screen (console and UI fight over the framebuffer), so transcription needs 4x magnification and a character-by-character re-check.

---

## Resolved (reverse chronological)

### I-20261105-02 host WSL2 will not start (HypervisorPresent=False) — resolved (user authorised enabling Hyper-V and a reboot)

- **Date**: 2026-11-05 (closed the same day at 11:26)
- **Symptom**: every `wsl.exe -d Ubuntu-24.04 ...` fails immediately, reporting `WSL2 is unable to start since virtualization is not enabled`, `HCS_E_HYPERV_NOT_INSTALLED`; the distribution list still shows Ubuntu-24.04 as Stopped.
- **Evidence (read-only measurement)**: `HypervisorPresent=False`; `VirtualMachinePlatform=1`, WSL=1, `Microsoft-Hyper-V-Hypervisor=2` (not installed); `hypervisorlaunchtype` is already Auto.
- **Fix**: with the user's approval, an administrator DISM enabled `Microsoft-Hyper-V-Hypervisor` and `HypervisorPlatform` (both returned success), and the user rebooted Windows.
- **Verification (measured)**: `HypervisorPresent=True`; `wsl -d Ubuntu-24.04 -- uname -m` returns `x86_64`; clang-24, `/tmp/usb-cdc-mainline` and `/tmp/k60build` are all reachable; the 0306 kernel build then succeeded.
- **Outstanding**: WSL startup still prints `Failed to mount S:\` (the E drive is already mounted at `/mnt/e`, which does not affect the build); not addressed.


### I-20261105-01 console-export first round empty log — resolved (0306 fix on device PASS, 2026-11-05 12:2x)

- **Date**: 2026-11-05 (resolved on the afternoon of 2026-11-05)
- **Final verdict**: after `fastboot boot` of `boot-console-0306-20261105.img` (sha `56953b8c…`), on the disk side (APFS OwnerData **xid=19**, on-demand read-only parse) `/pong/console.log` inode 249 is **24,715 B**, its first line `===== K60LOG boot epoch=1793709100 ring_total=24006 dropped=0 =====`, followed by real kernel log (`K60 USBLOG…`, `Darwin Kernel Version 22.6.0: Thu Nov 5 11:41:56 CST 2026` = this round's build). → **PASS, the sysctl export channel works**.
- **Root cause (first round, derived from source)**: the 0243 OID is `CTLTYPE_OPAQUE|CTLFLAG_RD|CTLFLAG_LOCKED`; the drainer passes an 8 B cursor as `newp`, which `bsd/kern/kern_newsysctl.c:1709-1714` rejects with EPERM before the handler runs (the runtime errno was never read back). At the same time writer/reader carry no generation, and 0243/USB/`kern_exec` each read twice, so consistency cannot be proven.
- **Fix (0306-k60-console-snapshot.patch, 16,001 B, sha `03db2b5a…`)**: the OID gains `CTLFLAG_WR` (no `ANYBODY`); the handler falls back to root via `kauth_cred_proc_ref`+uid==0 on every request (including a read with no newp); a strict 8 B cursor; a new `pong_ramoops_seq` odd/even writer wrapper and a unified `pong_ramoops_snapshot()` (shared by 0243 and the USB reader, with the `kern_exec` getter made atomic); a 56 B header `_Static_assert`; an unstable snapshot returns `EBUSY` rather than EAGAIN.
- **Verification (offline)**: kernel `7a944a0a…` (53,813,248 B), payload `b6c08c58…`, boot `56953b8c…` (201,883,648 B); `trust_cache_init`=0; the 18 cmdline tokens are the same set as the 11-04 baseline; compile errors=0.
- **Verification (on device)**: `fastboot boot` only, Sending OKAY 4.525s / Booting OKAY 0.150s; no flash/erase/partition write. The device came back to **TWRP recovery** for read-only block-device forensics. Report `evidence/console-drain-0306-20261105/REPORT.md`, log original `console.log.txt` (24,715 B), parse record `DEVICE-READ.json`.
- **Forensics method change**: switched to `tools/apfs-device-read.py` for on-demand read-only block reads (81 blocks this time ≈324 KiB), **no longer writing a 21 GB full image**; also cleared one duplicate full copy on the E drive (19.9 GB), E free space 62.95→82.82 GB.
- **Outstanding (next step)**: ① `console.log` permissions are still 0644, should be 0600; marker/quota (16/64 MiB), the 500 MiB floor, fsync, rotation and STOP persistence semantics are not hardened, bounded by init's 35,160 B inode.size ceiling (v11drain is currently 34,912 B); ② `dropped=0` is an observation from this round only; ③ the USB reader change from the same source has not been verified on the USB line (that line is still paused).



### I-20261104-05 the trace disk write itself suspected of hanging (v9alias stops earlier than v7probe)

> **Closed (2026-11-04, I-20261104-06 ruling)**: the premise was wrong — status.txt was in fact produced (39 B, the full token chain through E1); "zero trace" was a scan-coverage artefact (PITFALLS 45); "early stop" = the console dying silently (PITFALLS 44).

- **Symptom**: init-v9alias on device, the last line visible in the screen photo is `Pong init: var: write-check done`, after which there is only one `K60UFS write#5` — **not even the 4 `optional boot view SKIP` lines v7probe used to print appeared**, so it stopped earlier than v7probe.
- **Evidence**: read-only check under TWRP — `/private/var/pong`, `/private/var/pong/etc` and `status.txt` **are all absent** from the APFS volume (a direct ls does not find them; strings scans of the sda38 container header area + init's 6144 data area + the 5177600 newly allocated area all show no `A0/A1/…/status.txt` trace); the bare prefix sha on disk `78dcee4c…` confirms what ran was v9alias.
- **Root cause (redirected, inference level)**: v9alias's first trace write `tr("A0")` is at `:142` (after `write-check done` at :141, before the var.skel read at :143), and its `trace_open` (:22-27) lazily performs `mkdir("/private/var/pong")` → `open(status.txt,O_CREAT|O_APPEND)` → `write`+`fsync`. The screen photo stops at write-check done and status.txt was never produced ⇒ **init most likely died in the first trace disk write of `tr("A0")` (mkdir/open/fsync), on the path that creates a new inode on the APFS volume during early boot** — not in the "5th mount" inferred earlier. **The trace disk write itself became the new death point.**
- **Static re-check (trace call order, v9alias source)**: `tr("A0")` :142 is the **first** trace call (after `write-check done` :141); `trace_open` :22-27 lazily does `mkdir → open(O_CREAT|O_APPEND) → fsync`; the earlier write-check at `:115-117` (open+close+unlink `.pong-write-check`) **already succeeded** — proving open/unlink works on the same volume, but **the mkdir new directory / open O_CREAT new file / fsync "create+sync" path is unverified**.
- **Competing hypotheses**: (i) `mkdir("/private/var/pong")` hangs on APFS (creating a directory entry triggers a B-tree split/vnode lock that conflicts with the keybag/policy/prefs writes); (ii) `open(O_CREAT)` creating an inode hangs; (iii) `fsync` waiting for new data to flush hangs; (iv) it is the same vnode-lock root cause as the mount deadlock in I-20261104-04, and the trace merely exposed it earlier. **Note**: v8trace (never run on device) and v9alias both contain the trace, and v7probe (no trace) reaches the 4th SKIP — **presence of the trace correlates strongly with "how early it stops"**, which supports "the trace disk write hangs".
- **Fix direction (undecided)**: ① make the trace disk write **optional** (enabled only with boot-arg `pong_trace=1`, off by default) and finish verifying the mount deadlock first; ② or change the trace target from "create a new file" to "write into a **pre-existing** empty file" (reusing the open path the write-check already proved, avoiding mkdir/O_CREAT); ③ or defer the trace until after the mount succeeds (but then the steps before A0 still have no trace). **First confirm which of mkdir/O_CREAT/fsync is the death point** (that can be probed per version, but it falls back to the old "one probe per boot" road — see PITFALLS 30, so a one-shot discrimination method is needed instead).
- **Verification**: the next step is a version where the trace reuses an existing file (no mkdir, no O_CREAT), or a version with the trace off by default, to see whether it gets back to v7probe's 4th SKIP progress and can then be narrowed down.
- **Blast radius**: the viability of the trace scheme itself; if the early-boot APFS create+fsync path has a lock conflict, **every side-channel logging scheme where "init writes a Data file" is affected** (including the status.txt side channel GAP-AUDIT once suggested).
- **Residual risk**: if even "open+write into a pre-existing file" hangs, then during early boot init can only read the Data volume, not write it (the write-check's open O_CREAT|O_EXCL did in fact create `.pong-write-check` and unlink it — **it succeeded**, so creation is viable, and the contradiction is unresolved: why does `.pong-write-check`'s O_CREAT succeed while status.txt's O_CREAT hangs? The difference is in `O_APPEND`/`fsync`/path depth).
- **Conclusion (user decision, 2026-11-04)**: **the trace is itself an observer effect** — v7probe (no trace) reaches the 4 SKIPs, v8trace/v9alias (with trace) both stop earlier and leave zero trace of status.txt ⇒ the "early stop" of v9alias is a new variable introduced by the trace, **so it cannot serve as counter-evidence that "the 5th mount is fine", nor does it prove the mount deadlock hypothesis in I-20261104-04 wrong**. Ruling = original candidate ①: **remove the observation variable**, ship init-v10guard (delete every trace helper and the 16 `tr()` calls, keep the guard and extend it to target-first), and verify the 5th mount on its own. Original candidates ② (reuse an existing file) / ③ (defer enabling) are archived and not adopted. Artefacts: `init-v10guard` 34,880 B sha `db7e4eee…` (build and evidence in the HISTORY-LEDGER 2026-11-04 build entry); write script `write-pong-init-v10guard.ps1` (Gate1 anchored to the current v9alias value, two assertions).
- **Reading rule (direction after the ruling)**: if v10guard **still freezes** after the 4 SKIPs ⇒ the death point is the 5th entry or its kernel side (`bindfs` mount may have no usable path in this XNU version), and **the direction switches to the kernel immediately**, with no more userland probes burning on-device runs (the full rule is in the GAP-AUDIT "reading rules" section).


### I-20261104-04 5th entry, the wallpaper alias `mount`, suspected deadlock (hang, not panic)

> **Closed (2026-11-04, I-20261104-06 ruling)**: hypothesis disproved — tokens B4e+B4s+C1 prove the 5th entry took stock-skip and the loop finished completely; mount was never reached.

- **Symptom**: init-v7probe on device, after the 4 `optional boot view SKIP` lines print **the screen freezes and the device does not reboot** — a hang (deadlock/block). The 5th `wallpaper aliases SKIP`, the `enter configure_ui_library` probe and `UI compatibility SKIP` all fail to appear.
- **Evidence**: the user confirmed on site that it "freezes and does not reboot" (GAP-AUDIT "hang vs panic" section); the first 4 view iterations (pure stat+puts+continue) ran through 4 times, and the 5th is **the only entry with a `mount`** (:254 `mount("bindfs","/Library/Wallpaper",MNT_RDONLY,"/private/var/pong/Wallpaper")`).
- **Root cause (inference level, pending v9alias confirmation)**: the 5th entry **still reaches the :254 mount** when stock-wallpaper is missing, and its bindfs directory bind waits on a vnode lock that never gets released — very likely conflicting with vnode locks left by init's earlier writes of keybag/launchd policy/boot preferences (the screen photo's `keybag write err=0` and so on). Competing hypotheses: (i) mount waits on a vnode lock (supported on site); (ii) the stock special case at :243/:244 itself hangs (the first 4 succeeded on the same path, so demoted); (iii) the screen photo missed lines (contradicted by the absence of `enter configure_ui_library`, so demoted).
- **Fix (init-v9alias, a legitimate semantic guard, not a workaround)**: add a guard to the 5th entry — when the source (`/private/var/pong/Wallpaper`) or the target (`/Library/Wallpaper`) parent directory does not exist, **the whole alias step is skipped and mount is not entered**, printing `wallpaper alias SKIP (no source)`; keep all 14 v8trace tokens, and add `B4x` (entering the guard) / `B4y` (decided to skip) around the guard.
- **Verification method**: write v9alias → boot → ① if it gets past the 5th entry (prints `wallpaper alias SKIP (no source)` or continues to `C1`/`D1`/`E1`) → the deadlock hypothesis holds and the original mount is the death point; ② if it still freezes → pull `/private/var/pong/status.txt` under TWRP and locate the last token (stopping at `B4x` = the stat inside the guard hangs; stopping at `B4b` = before entering mount). **When it still hangs, investigate as a vnode lock (lock release from the keybag/policy/prefs writes), not as a crash** (PITFALLS 38).
- **Blast radius**: it directly decides whether launchd can start; the 5th entry is optional decoration, and a SKIP should not block exec — the fact that it hangs shows that mounting a userland directory hits a lock conflict in the kernel during early boot.
- **Residual risk**: even if the guard bypasses mount, `configure_ui_library`'s `sysctlbyname("kern.exec_inject")` and `execve` remain unverified downstream risks.


### I-20261104-03 init stalls inside the 5th view iteration of prepare_boot_services (two competing hypotheses)

> **Closed (2026-11-04, I-20261104-06 ruling)**: both competing hypotheses were disproved — the process actually ran to D2/E1 (before execve); the death point is not inside the 5th iteration.

- **Symptom**: init-v7probe on device, after the 4 `optional boot view SKIP` lines appear, the 5th `wallpaper aliases SKIP`, the `enter configure_ui_library` probe and `UI compatibility library absent; SKIP` **all fail to appear** — the process died inside the 5th view iteration of the prepare_boot_services loop (after the 4th SKIP, before `wallpaper aliases` prints).
- **Evidence**: the v7probe screen photo (USERLAND-PONG-GAP-AUDIT third-round correction, line-by-line transcription 2026-11-04 11:3x); the `enter configure_ui_library` probe is absent ⇒ it did not pass `:314`; `wallpaper aliases SKIP` is absent ⇒ it did not pass the 5th entry's `:245` special-case print.
- **Root cause (two competing hypotheses, not separated)**:
  - **(a) the 5th entry's alias logic crashes on its own**: `stat("/private/var/pong/stock-wallpaper/Collections/Collections~ipad.plist")` (:239) or the subsequent `symlink` that builds the alias hits a **null pointer/out-of-bounds**, and the process crashes (but a PID1 crash usually prints from the kernel, and no panic was visible on screen — to be checked).
  - **(b) the missing `/private/var/pong` directory makes ENOENT fatal**: the stock-wallpaper source directory does not exist on the Data volume (the GAP-AUDIT missing-items list already confirms both Wallpaper/stock-wallpaper are missing), and after some `stat`/`symlink` returns ENOENT the logic treats it as a fatal error and stalls (instead of skipping gracefully).
- **Fix (next step)**: ship init-v8probe — probes land inside the loop (print `view[i]` at the start of every iteration), three split points inside the 5th entry (entry → alias resolution done → before creating the link), with `errno` on every call that can fail.
- **Verification**: after v8probe runs on device, whichever `view[i]`/errno line it stops at is the death point.
- **Blast radius**: it directly decides whether launchd can start; view 5 is "optional decoration", and a SKIP should not block exec in theory — so the fact that it **stalls** shows init's fault-tolerance path has a bug (it should SKIP but crashes).
- **Residual risk**: even if the 5th entry is bypassed, `configure_ui_library`'s `sysctlbyname("kern.exec_inject")` and `execve` remain unverified downstream risks.


### I-20261103-12 [closed: disaster misdiagnosis] wrong geometry when reading the device → the "all three windows destroyed" illusion; the window contents were never damaged

- **Closing conclusion (2026-11-04, user confirmed by name + byte-by-byte comparison)**: **"destroyed" = forensic read offset (read with the v2 wrong geometry) + a full-zero segment inherent to the image. The three windows' contents were never damaged; the only real difference = the device's first 4 KiB manifest being overwritten by the v2 wrong-geometry version (`5dfc7ea7…`).** The v5 failure = a manifest geometry error (I-20261103-11), not window content corruption. The lesson and the recurrence-prevention process are in PITFALLS-FROM-HISTORY item 19 (the three conditions a disaster-level conclusion must meet). This entry keeps the original record below.
- **Symptom**: for a while the 21:43–22:09 forensic reading held that "the OS window is all zeros with no NXSB, the SystemOS header has turned into iOS file content, the Data header is high-entropy = large-scale disk destruction".
- **Evidence and re-check**:
  - **The OS window header is intact (hard evidence)**: `evidence/blocks/oshead-32k.bin` is byte-identical to the 03:40 rollback `[0x100000,+32K)` (sha `6fed98dd…`), `EFI PART`@+0x200 and `NXSB`@+0x4420 are present; `scan-osbody.bin` measures NXSB×8. The "OS all zeros" reading came from `blk-a-os-v2geom.bin`, read with the v2 wrong geometry `0x1000`.
  - **The SystemOS header / Data header "anomalies" were actually read offsets**: the contents of `blk-d-sysos-rbgeom.bin` and `probe-data64-device.bin` match segment by segment the `0x13020000` / `0x25F10000` regions of the 03:40 rollback (inside the old OS window, where the iOS file area is naturally high-entropy) — it read somewhere else, the window was not rewritten; every dump lacked a sidecar (PITFALLS-FROM-HISTORY item 7), so the read points could not be re-checked at the time.
- **Root cause**: the forensic read points used the wrong geometry + the dumps had no sidecar to re-check against.
- **Fix**: the three-condition rule for disaster-level conclusions (item 19); forensics discipline (sidecar + targeted spot reads, D-2026-11-03-18).
- **Verification**: closed (byte-by-byte comparison + user confirmation).
- **Blast radius**: it removes the wrong contingency of "rebuilding all three windows from zero"; the repair surface narrows to the 4 KiB manifest (I-20261103-11).

### I-20261103-06 Data write incident: wrong seek radix wrote 1.19 MiB off into the OS window (resolved: rollback restore + rewrite at the correct offset + full verification)

- **Symptom**: while writing the 20 GiB Data image for the first time, dd landed at `0x26510000` (inside the OS window) and wrote 1,327,499 corrupted bytes; the OS window digest mismatched.
- **Evidence**: three-way comparison (on-site/rollback/image shas); after recovery the segment sha `5db74a2d…` matches and the re-checked OS digest `bc4c5670…` matches the manifest (`logs`/ROLLBACK.json incident entry; PITFALLS P-09).
- **Root cause**: seek treated a hexadecimal block number as decimal (correct is `0x261100000/4096=2494720`) + a large `adb shell` stdin stream broke the pipe and got corrupted.
- **Fix**: restore-seg write-back → block-by-block comparison of all 76 blocks of the window, all OK → rewrite through the four gates (formula seek, landing-point check, 64 MiB probe, segmented write + segment-level sha) → full-window read-back `adbbf0dd…` matches → manifest rewrite (`33626441…`, data first then manifest).
- **Verification**: three-level sha256 closure (segment/window/manifest); the device stayed in TWRP, XNU was never entered.
- **Blast radius**: the Data window already holds the final 20 GiB layout (`0x261100000`); OS/SystemOS contents unchanged.
- **Residual risk**: until the 2 GiB ceiling at `kern_exec.c` L7437/L7447/L7451 on the kernel side is relaxed, XNU still handles the new Data as ≤2 GiB (pending the next rebuild).

### I-20261103-03 A-tier build (clean tree) control image `vnode_rele_ext uscount -ve` nested panic (resolved: boot-args drift, passed once P1 filled the gap)

- **Symptom**: `boot-a-control.img` (sha `e8290aff…`, clean-tree 124-patch kernel, no `k60_usblog`) on device: after `mem=actual=managed=4096`, `panic(cpu 0): vnode_rele_ext: vp … uscount -ve: -1, v_tag=0(VT_NON), v_type=8(VBAD), v_flags=0x84801(VROOT|VSTANDARD|VNCACHEABLE|VOPENEVT)` (vfs_subr.c L2679), then `lock_mtx.c:194` preemption assertions nested in a chain (Nested panic 2/3/4/5 → stall). The usblog image is the same kernel but died earlier in I-20261103-04 (SMMU); the two lines are independent.
- **Evidence**: the user checked the panic text in the screen photo word by word; `vfs_subr.c` L2671-2694 (the panic condition: another rele on a vnode whose usecount is already 0 = double free/use-after-reclaim), `vn_set_dead` L6122-6131 (sets VT_NON+VBAD on reclaim); **file-by-file diff of the two trees' vfs/vnode code is identical** (the only differences are the 0300 USB patch + 4 mainline diagnostic files).
- **Root cause**: **boot-args drift** — the A payload lacked `pong_data_mount=1 pong_data_rw=1 fb_threads=3 k60-no-lc=1 k60_textonly=1 k60_sandbox=1 applog=1` (against the full 4g-quiet set, see `candidates/4g-quiet/extracted/unixnu.toml` vs the A payload), so the mount topology and the daemons' survival shape changed and tripped the double rele latent in shared code.
- **Fix (P1, verified)**: repack only the payload to add the 7 missing args (**the kernel is byte-identical**; the embedded kernel sha `ac896498…` matches before and after), artefact `candidates/4g-quiet/boot-ios16-4g-quiet-argfix.img` (sha `310c25a8…`, payload `851f72a1…`).
- **Verification (passed on device 2026-11-03)**: no more panic; `K60DATA mounted ro=0 fstype=apfs`, mkdir all `[17]`, K60UFS write1..4 `result=0`, keybag/launch policy/boot preferences `err=0`, `load_init_program` starts launchd. The new blocker is recorded separately as I-20261103-05.
- **Blast radius**: the A-tier build chain is confirmed usable; the clean tree + 123-patch kernel alone can boot to launchd.
- **Residual risk**: the latent double-rele code is still in the shared patches and can bite again once the environment lines up; re-check after P2/P3 environment alignment.

### I-20261102-12 the errno distribution behind `K60DATA mkdir ok=1/28` (resolved: all EEXIST, the skeleton is built and persistent)

- **Symptom**: the first round transcribed `ok=1/28`; the heartbeat round reported `mkerr=17` (image `db9f3c8b…` / kernel `a73e80c8…`); the histogram round reported **`mkE=17/28`** (image `ed328cfc…` / kernel `cc8cf34e…`).
- **Evidence**: the user checked the screen photo item by item (late night 2026-11-02); `kern_exec.c` L7612-7632 (`mk` counts only mkdir() returning 0 = **created new**, so EEXIST=17 counts as failure).
- **Root cause**: all 28 entries are EEXIST = the directories already exist. Reconciling with "empty volume": the empty volume is the state **at install time on 10-31** (mkapfs, xid=1); the directories were created by our own kernel's mkdir loop across boots and persisted through APFS checkpoints (the tx_flush lines on screen) across power loss. The EEXIST explanation holds as the main item, and it disproves the read-only conclusion: **the Data read/write path is fully usable**.
- **Fix**: nothing to fix. The mkdir layer is closed; the "Data read-only" direction in I-20261102-01 is formally disproved.
- **Verification**: `mkE=17/28`, no 30/13; the heartbeat carries `mkerr/at/dir/mkE` every 15 seconds.
- **Blast radius**: the freeze root cause is unrelated to directory creation; the exc_handler/EX_CONFIG line continues.
- **Residual risk**: none.

### I-20261102-11 the `\\n` escape bug in handoff-probes.py produced the illusion of per-program KX! dedup always being 0

- **Symptom**: the probe script reported "KX! dedup absent", yet the kernel clearly already contained that change.
- **Evidence**: the probe needle was written as the literal `\\n` (backslash + n, two characters) and can never match the real newline in the binary; `tools/handoff-probes.py` (fixed at 20:41).
- **Root cause**: a typo in a Python byte-string escape.
- **Fix**: correct the needle; current output `per-program KX! dedup 1`.
- **Verification**: re-ran the probes against kernel `64ae6488…`, all 9 green.
- **Blast radius**: it nearly misdiagnosed "the build did not take the change" and triggered an unnecessary rebuild.
- **Residual risk**: similar needle typos may exist in other one-off scripts; when the count is 0, suspect the probe before the kernel (see PITFALLS P-04).

### I-20261102-10 the "reason fmt should appear 2 times" assertion is stale

- **Symptom**: if packaging verification keeps the old empirical value `count==2`, it reports a false failure.
- **Evidence**: the comment at lines 38–42 of `tools/package-textonly.py`: after KX! dedup merged the two old printfs, `ns=%u code=0x%llx rf=0x%llx jf=0x%x` appears exactly **1** time; `count==2` belongs to the previous kernel generation.
- **Root cause**: the kernel change altered the string's occurrence count and the verification script's empirical value was not updated.
- **Fix**: change the check to expect 1 and write down why.
- **Verification**: `package-textonly.log` shows identity OK.
- **Blast radius**: the credibility of packaging verification.
- **Residual risk**: **string counting is a fragile version fingerprint**; the next time the kernel changes its output format, both handoff-probes.py and package-textonly.py must be updated together (see PITFALLS P-05).

### I-20261102-09 STR probe measured completely empty (4 GiB pagezero) → kcdata scheme [verified on device]

- **Symptom**: the old STR probe (scanning the process address space `[4K, 4MiB)` for anomaly text) printed not a single line on device.
- **Evidence**: the comment at lines 162–168 of `xnu-work/bsd/kern/kern_exit.c` demonstrates it: that range falls inside arm64's 4 GiB pagezero, is never mapped, and `copyinmap` fails everywhere.
- **Root cause**: wrong address range — the low 4 MiB is never readable on arm64.
- **Fix**: switch to reading the exit_reason kcdata payload (`KCDATA_TYPE_PID` / `KCDATA_TYPE_PROCNAME` / `EXIT_REASON_USER_DESC`), see D-2026-11-02-07.
- **Verification**: build passed + probes all green; **on-device verification complete** (evening of 2026-11-02, photo `IMG_0180.JPG`, boot image `6153c2aa…` / kernel `64ae6488…`): STR successfully distinguished "suicide" (`sender==own pid`, `from='<own name>'`, `sig=6`) from "killed" (`from='exc_handler'`, `sig=5`), so the probe works and moves from "pending verification" to "verified".
- **Blast radius**: the main forensic channel.
- **Residual risk**: if a process dies without an exit_reason (OS_REASON_NULL), the new version cannot print a desc either — the `K60XT` fallback path line can partially cover it.

### I-20261102-08 memory window settled: 4 GiB works, 12/8/7 GiB measured infeasible

- **Symptom**: the early 296 MiB window looked insufficient; a bigger window was wanted.
- **Evidence**: live FDT six banks (`reports/live-6033dbec-*`); the 8 GiB image was rejected (DXE occupies the range), the 7 GiB one was accepted by the loader but XNU did not start (AGENT-COORDINATION 17:51 entry, image sha `8ea52daf`); 4 GiB measured on screen as `mem=4096 actual=4096 managed=4096`, `free_pages≈105012` (≈1.6 GiB).
- **Root cause**: physical layout — the 12 GiB sits in 6 discontiguous banks, 4–32 GiB has no DRAM, and XNU arm64 manages only one contiguous range; the loader caps at ≤8 GiB.
- **Fix**: settle on the 4 GiB high window `0x900020000..0xA00020000` (D-2026-11-02-04).
- **Verification**: the three values measured on device + free_pages.
- **Blast radius**: the ADT `/chosen` of every later candidate image.
- **Residual risk**: none; 1.6 GiB free shows memory is not the current bottleneck.

### I-20261102-07 Data volume ENOSPC

- **Symptom**: the 10-31 record shows `launchd/usermanagerd/logd_helper: ENOSPC` (free_blocks 1208 < threshold 1310).
- **Evidence**: `UniXNU-mondrian/docs/DATA-SPACE-2026-10-31.md` (the ENOSPC line the user transcribed).
- **Root cause**: the inner Data APFS is only 256 MiB; the outer 32 GiB unixnu has 24.5 GiB unallocated but the APFS allocator will not borrow it automatically.
- **Fix**: Data was grown to 2 GiB (GPT window + inner APFS grown together).
- **Verification**: screen transcription on device at 20:03 of `K60DATA mounted ro=0 fstype=apfs`, `K60DATA mkdir ok=1/28` (the user's account, **no photo on file, pending verification**); HANDOFF §2 records "already grown to 2 GiB".
- **Blast radius**: launchd/containers/log writes.
- **Residual risk**: the semantics of 1/28 in `mkdir ok=1/28` (1 success out of 28? or a counting convention) await word-by-word re-check against the next round of photos.

### I-20261102-06 firmware falsely reports the high segment + boot_args ABI generation mismatch

- **Symptom**: the high-window candidate image faulted early; the PE metadata was once misdiagnosed as an ArmCpuDxe fault.
- **Evidence**: `reports/fault-pe-inventory.json`; DarwinBoot RVA 0x48fc = ZeroMem's `str xzr, [x20], #8`; the firmware's local header uses Darwin24 offsets while the kernel is iOS16 (Darwin22).
- **Root cause**: the old Conv segment `[0x100000000,0x380000000)` falls entirely in the 4–32 GiB no-DRAM hole; the BootArgs offset was mismatched across generations.
- **Fix**: restore the low-segment descriptor + add only the `[0x900000000,0xA40000000)` arena; switch BootArgs to Darwin22 (D-2026-11-02-02).
- **Verification**: firmware sha `1c870bb2…`, candidate `aa680659…`, screen mem=4096.
- **Blast radius**: the bottom of the boot chain.
- **Residual risk**: none.

### I-20261102-05 the "kernel not rebuilt" narrative is out of date (documentation misleading risk)

- **Symptom**: HANDOFF-2026-11-02.md §4 says "the source is changed but the kernel is not rebuilt", and the STR row in the table points to the old address-scanning version.
- **Evidence**: that narrative was true when written at 19:30; at 20:42 the rebuild had happened (`64ae6488…`, with the kcdata fix); and the 19:54 4g-quiet (`302a001b…`) already contained the previous generation's rebuilt kernel `65fbe51e…` and ran on device.
- **Root cause**: work continued after the handoff document was written and the document was not refreshed.
- **Fix**: this docs system (INDEX is annotated; the DECISIONS image identity chain goes by sha); RECORDING-RULES requires refreshing INDEX before a handoff.
- **Verification**: `logs/kernel-exit-summary.log`, `logs/package-textonly.log`.
- **Blast radius**: the next person rebuilding the old STR per §4 wastes a round.
- **Residual risk**: the HANDOFF body is unchanged (read-only inventory principle); protection against the misleading text rests on the prominent annotation in INDEX.

### I-20261102-04 mcopy's interactive overwrite prompt stalls packaging

- **Symptom**: extracting files from payload.img (FAT) stalls with no output.
- **Evidence**: lines 33–34 of `tools/package-textonly.py` always pass `mcopy -o` (the user reports it once hung here).
- **Root cause**: `mcopy` confirms interactively before overwriting by default, and in an unattended script stdin has no input → it waits forever.
- **Fix**: every mcopy call always carries `-o`.
- **Verification**: the 19:54 packaging ran through with no manual intervention.
- **Blast radius**: every script that extracts files from a FAT ramdisk.
- **Residual risk**: easy to miss when writing a new script (see PITFALLS P-03).

---

### I-20261103-10 the whole-directory gitignore on pong-driver wrongly dropped build dependencies (resolved: restored in 315cf99 + gitignore narrowed to artefacts + P-11 established as a rule)

- **Symptom**: v2 `unixnu build kernel` failed repeatedly: ① `pong-driver/scripts/build-pong-platform-macos.py` does not exist; ② (after adding it) the adreno script's `ROOT` resolution overshoots and `PongAdrenoCpProfile.h` is not found; ③ `bindings.json` missing; ④ the GMU firmware's `/Volumes/...` default path does not exist; ⑤ (once the build ran) prelink hits `Rebased component collides with native __DATA` (the autoslide wrapper was reset by the tree refresh and needs its `emit_prelink_orig.py` counterpart restored).
- **Root cause**: repo tidy-up treated `pong-driver/` as a reference copy and `.gitignore`d it wholesale (one line, `/pong-driver/`), but its `scripts/` and `shim-bin/` are executables of the build chain (board.toml `pong_native_driver_source` points there); the firmware lives outside the repo at `D:\Android\k60-ios\firmware\k60-gpu` (after the restore the script's `--firmware-dir` default says so itself).
- **Fix**: `git checkout 315cf99 -- pong-driver/scripts pong-driver/shim-bin pong-driver/mac-build/native-ufs/bindings.json` restored them and committed `cafab71 fix(vendor): restore pong platform build scripts`; `.gitignore` now ignores only artefacts (`*.a`/`*.o`/`*.log`/`build/`/`build-report.json`), and `git check-ignore -v` proves the scripts are not ignored; the five firmware pieces are byte-identical to the bytes embedded in the 13:55 build output (`D:\Android\k60-ios\firmware\k60-gpu` really is on the machine); the autoslide wrapper was reinstalled per the preflight steps (`emit_prelink_autoslide.py` → entry, stock → `emit_prelink_orig.py`).
- **Lesson**: written into PITFALLS P-11 (before tidying a directory, check whether scripts/ is a build dependency; gitignore only artefacts).
- **The 30-second check**: before ignoring or deleting any directory → grep the build scripts and board.toml first; a whole-directory ignore rule is a straight no.

---

## External leads register (sources only, no conclusions)

| Registered | Source | One-line note |
|---|---|---|
| evening 2026-11-02 | `https://github.com/XTOM0706/ios-sweet-k60` | the hackios approach repo; on the same hardware it already reached userland, not finished |
| evening 2026-11-02 | `https://github.com/oosexgang` | hackios was renamed **hakios**; this is the organisation page |
