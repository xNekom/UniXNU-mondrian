# WiFi series death-cause archaeology (BOOT-DEATH-BISECT)

> Status: **static verdict draft (2026-11-15)**. This document only does the
> static bisect of "can it be compiled into the kernel + does it have a boot-path side effect",
> **no build, no on-device run**. The on-device criteria are in §7, experiment suggestions in §8.
> Task source: m04661 (Lead decided C: stop reproducing mhi4, do death-cause archaeology instead).
> Related: `docs/research/wifi/LOCAL-VERIFICATION.md` §5.11–§5.20, `docs/plans/WIFI-REBUILD-CHECKLIST.md`.

---

## 0. Conclusions first

1. **"0618 MHI injection" does not exist**. patches/xnu/ has no patch numbered 0618; the MHI handshake log is a
   build-time injection inside patches/wifi/0009 (k60-wifi commit `6c99d35`), it changes no XNU
   control flow, and only prints inside the worker, on the path after the console gate. **Ruled out as the
   cause of death** (§4).
2. **0011's ten-level stage gate and the console gate are pure delay**: the worker does no MMIO at all
   before `k60_usblog_console_up()`, and by default (mhi3/mhi4's payload_args carry no
   `k60_wifi_stage`) they all run. Statically it pushes the risk back to after the console is up, so it
   **cannot be the root cause of the 0 bytes** (§5).
3. **Series 229 on its own is not fatal**: base-20261113d / base-20261113f, two images that reached userland
   (console 218,488 / 223,923 B), used that same 229-line series
   (`0076aa20902ad3029628352093ab8c074f8a2db77e2079b840a32bd1658dcfdd`),
   and the six touch probes (including `spmi_probe()` with its unconditional SPMI MMIO) were in their kernels too (§3).
4. **The window is ruled out on mhi4; mhi3's headroom is razor thin**: under the same 4.75 GiB window
   (`de2f2c1b…`), base-20261113d/f (54.2 MB kernel, model threshold 5104 MiB, 16 MB headroom) reached userland,
   mhi3 (65.9 MB kernel, threshold 5116 MiB, only 4 MB headroom left) produced 0 bytes; and mhi4 (4.5 GiB,
   threshold about 4860 MiB, about 260 MB headroom) **also produced 0 bytes**. The QEMU model judges mhi3
   "barely boots" and mhi4 "enough headroom to boot", yet both died ⇒ the window can explain mhi3's
   marginal headroom (4 MB on a real board is noise level), but **cannot explain mhi4**, and the latter is
   the hard evidence that "the window is not involved" (§3.3).
5. **The only substantive difference left after elimination**: a wifi-line image = base line + the PongWifi driver
   linked in with `-Wl,-force_load` (including 11.19 MB of firmware into `__TEXT,__const`) + `pong_wifi=1` +
   a kernel of 65,978,368 B (11.8 MB larger than base's 54,181,888) (§6).
6. **The biggest evidence gap**: the clean control `wifi-20261116a2` — 65.9 MB kernel + `pong_wifi=0` —
   **was never run on device**; there is no data yet on where its 0-bytes-vs-userland line falls (§6.3, §8).

Recorded conflict in framing, explicitly: the Lead says in m04661 that mhi4 is "224-series", but both mhi3's and
mhi4's build-manifest.json record `series.count = 229` (`0076aa20…`). The manifest wins;
"224" is the current series line count of the wifi branch after the rebase (e0825c6 retiring the probes), unrelated to either image.

---

## 1. Where the compiled source is (the coordinate system for this static analysis)

The XNU source tree actually compiled into the mhi3/mhi4 kernels is the materialised copy in the build output:

```
/opt/k60/trees/k60build/out-wifi/mondrian/ipados-16.6.1-20G81/mondrian/tree/.cache/xnu-work/
```

- `feeds/xnu-c465a9f8` is the unpatched clean upstream (no pong_goodix.c), kept only as a control.
- Boot-order anchors (xnu-work/bsd/kern/bsd_init.c): `:1161 pong_goodix_init();`
  (touch bring-up, very early) → `:1341 k60_usblog_start();` (USB console, 180 lines later).
  **Any MMIO happening between :1161 and :1341 happens before the console can output anything.**
- `bsd/conf/files`: `:110 bsd/dev/k60_metal_seeds.c standard`, `:400 pong_input.c standard`,
  `:401 pong_goodix.c standard` — all three compiled in unconditionally.
- Console-ready criterion: `bsd/dev/k60_usblog.c:1595-1598`
  `k60_usblog_console_up(void){ return us >= 4; }` (`us` is a static volatile int).

The wifi driver proper lives in the k60-wifi repo under `drivers/PongWifi/` (PongWifiPlatform.cpp / PongWifiNet.cpp /
PongWifiPci.cpp / PongWifiFirmware.cpp / ath11k/PongAth11k.c), introduced by patches/wifi/0001,
and linked into the kernel by 0010 with `-Wl,-force_load` (`build-xnu-4k-baseline.sh:922-926` KERNEL_EXTRA_ARCHIVES
and `:1143-1147` PLATFORM_ARCHIVES, both paths — mondrian's `.config` has
`CONFIG_XNU_SOURCE_CORECRYPTO14` set =y on the second line and =n on the last line, so the latter takes effect and PLATFORM_ARCHIVES is used).

## 2. Bisect method and criteria

For every segment in series (the 229-line historical blob in patches/xnu/ + patches/wifi/ 0001–0011), answer two questions:

- **Q1 can it be compiled into the kernel**: is the patch listed by series, is the target file registered as `standard`
  in conf/files, can its string fingerprint be found in the produced kernel.
- **Q2 does it have a boot-path side effect**: static reachability — in which execution context does its code run
  (SYSINIT / driver start / worker thread / build time), is it reachable before `k60_usblog_console_up()`,
  does it do MMIO / change the memory layout / take locks.

To be judged a "cause-of-death candidate" both must hold: Q1 (it really is in the kernel) and Q2 (reachable before
console start-up, and able to hang or silently kill the kernel). Anything that only satisfies Q1 is demoted to
"coexisting variable".

## 3. Control evidence: series 229 and both window values each have a "boots" sample

### 3.1 Series 229 has two samples that reached userland

| Image | series | board.toml | Kernel | console | Result |
|---|---|---|---|---|---|
| base-20261113d | 229 / `0076aa20…` | `de2f2c1b…` (4.75 GiB) | 54,181,888 B | 218,488 B | reached userland |
| base-20261113f | 229 / `0076aa20…` | `de2f2c1b…` | 54,181,888 B | 223,923 B | reached userland |
| touch-20261114a | 223 / `5a18e929…` | `c349b984…` | 54,181,888 B | 268,137 B | reached SpringBoard |
| wifi-20261116mhi3 | 229 / `0076aa20…` | `de2f2c1b…` | 65,978,368 B | **0 B** | dead |
| wifi-20261116mhi4 | 229 / `0076aa20…` | `c63cd936…` (4.5 GiB) | 65,978,368 B | **0 B** | dead |

(console evidence: `E:/k60-work/evidence/usblog-20261113-basef2`, `usblog-20261113-basef4`,
`usblog-20261114-150931`, `usblog-20261115-002804`, `usblog-20261115-002243`.)

(Framing: the board.toml sha and window values in the table above are image snapshots built **before** the identity seed
landed on main (`3ea8d71`, 2026-11-15 14:40). From `3ea8d71` on, `board.toml`
`[payload."adt"]` adds `unique_chip_id = "required"`, newly built ADTs carry
`/chosen/unique-chip-id`, and neither the board.toml sha nor the ADT property list equals the table above any more —
`t2` and later windows/boards must be recomputed from their own manifest and cannot reuse this table.)

### 3.2 The six touch probes are not the cause of death

:199-204 of the 229 series (historical blob) enable six touch probe patches, all touching only `bsd/dev/pong_goodix.c`.
Among them spmi-probe adds `spmi_probe()` (defined at xnu-work/bsd/dev/pong_goodix.c:676,
**called unconditionally at :1296**, right before :1297 `geni_spi_init()`), which does `ml_io_map` + read
on `0xc400000` (SPMI core, 0x3000) and `0xc440000` (SPMI observer, 0x80000) — this runs inside
`pong_goodix_init()` at `bsd_init.c:1161`, **before the :1341 console**.

But it is not the cause of death: base-20261113d/f's kernels carry the same probes (boot.img string measurement:
`K60LDO rev=12` ×2 present), and they reach userland. **Conclusion: the probes' MMIO executes safely on this board.**

### 3.3 The window key is not fatal

- 4.75 GiB: base-20261113d/f (54.2 MB kernel, success) vs mhi3 / wifi-20261115h2 (65.9 MB kernel, failure).
  Note these two samples have different kernel sizes, so "same window, different result" by itself cannot separate window from kernel —
  the QEMU threshold (table below) is needed to judge headroom.
- 4.5 GiB: mhi4 (failure); there is no successful 4.5 GiB sample yet.

Note (this item decides whether "window ruled out" can hold at all): the QEMU quantitative model in §5.16
(required RAM ≈ window + kernel + 177 MiB) gives two different verdicts —

| Combination | QEMU threshold (minimum successful RAM) | 5120 MiB arena headroom | Model verdict | Measured |
|---|---|---|---|---|
| 4.75 GiB + 54.2 MB (z0 / base-20261113d/f) | 5104 MB | 16 MB | boots | reached userland ✅ consistent |
| 4.75 GiB + 65.9 MB (a2 / mhi3) | 5116 MB | **4 MB** | barely boots | mhi3 0 bytes ❌ inconsistent (but 4 MB is noise level)|
| 4.5 GiB + 65.9 MB (h3q / mhi4) | 4860 MB | 260 MB | boots | mhi4 0 bytes ❌ inconsistent |

So: **mhi3's 0 bytes can still be explained by the window (4 MB headroom), mhi4's cannot (260 MB headroom)**.
"Both died ⇒ the window is not involved" holds only for mhi4; mhi3 and mhi4 very likely die of different causes.
To pin mhi3 down as well, the control needed is "4.75 GiB + 65.9 MB + `pong_wifi=0`" — and that is
`wifi-20261116a2`, never run on device (§6.3).

---

## 4. Candidate one: MHI injection (the "0618" the Lead named) — ruled out

**"0618 MHI injection" does not exist**:

- Neither patches/xnu/ (the 229 historical blob nor the current 224) has a patch numbered 0618. The 06xx range on the
  wifi line is 0600 / 0602 / 0610-k60-metal-seeds / 0611–0616; a whole-tree grep for `0618` hits only
  0503-k60-audio-aw882xx.patch:108's `GENI_M_IRQ_CLEAR 0x0618u` (an audio register value, unrelated).
- The real source of the MHI handshake log: k60-wifi commit `6c99d35`
  "feat(wifi): log the MHI handshake the console could not see" (2026-11-14 20:44),
  touching only two files: patches/wifi/0009-scripts-k60-wifi-build.patch (+82) and
  scripts/build-k60-ath11k.py (+78). The method is turning dev_dbg into info in the ath11k/mhi sources and
  adding symlinks (init.c/main.c/pm.c/boot.c/internal.h) — **pure build-time injection, zero change to XNU control flow**.
  The output is in `/opt/k60/trees/k60build/wifi/ath11k-mhiboot/` (mhi_boot.o, mhi_pm.o,
  ath11k_mhi.o, libPongAth11k.a and so on).

Static verdict:

- Q1 holds: mhi4 kernel has 11 occurrences of the `Pong MHI` format string (measured); the log really did go into the kernel.
- Q2 does not hold: every output point of those logs is inside the worker thread, after the console gate
  (the `nw_wifi_start` path, after PongWifiPlatform.cpp:675). The worker is guarded early in
  `pong_wifi_start_optional()` by `PE_parse_boot_argn("pong_wifi")`, and the only place that is
  called from is ArmDTPlatform.cpp:228 (after registerService).
  A 0-byte console means death happened before `bsd_init.c:1341` — the MHI log path had not even
  started executing at that point.

**Ruled out**. But one observation gets recorded: the worker's logs go through IOLog, and if the console never came up, those logs are lost the same way;
`6c99d35`'s original intent (console cannot see the MHI handshake) and this 0-byte event are two independent problems.

## 5. Candidate two: 0011's ten-level stage gate — ruled out (and it is in fact anti-cause-of-death)

patches/wifi/0011-drivers-PongWifi-k60-bringup-stages.patch (141 lines, unique to the wifi line,
not present on main) adds two gates to PongWifiPlatform.cpp:

- **console gate** (:123-124 patch text; lands at PongWifiPlatform.cpp:655-656):
  `for(;c<240&&!k60_usblog_console_up();c++)IOSleep(500);`
  if 120 seconds pass without the console it exits with `fail("console never came up; WiFi skipped before any MMIO")`.
- **stage gate**: `stageOpen(n,what)` with ten levels (1 TLMM pinmux → 2 SPMI/PMIC → 3 cmd-db →
  4 RPMh/RSC → 5 GCC GDSC → 6 PARF/DBI/PHY → 7 the 82-entry PHY table → 8 PERST/LTSSM →
  9 APPSSMMU SID → 10 PARF MSI0), boot-arg `k60_wifi_stage=N` blocks everything after N+1;
  by default all run. supplies() splits into three tiers 2/3/4 (rail array cap 8).

Static verdict:

- Q1 holds: mhi4 kernel has `held back by k60_wifi_stage` ×1 and `k60_wifi_stage` ×2 (measured).
- Q2 does not hold, and the direction is the opposite: the worker's first action is to wait for the console (240×500 ms),
  **no MMIO before the console is up** (the behaviour before 0011 — direct MMIO — is what explains
  wifi-20261114b's 0 bytes, see LOCAL-VERIFICATION §5.1). The worker is a separate thread started with
  `kernel_thread_start` and does not block the main boot path;
  `pong_wifi_start_optional()` itself only does two `IOLockAlloc` (pong_rpmh_init, :727-731)
  + one `PE_parse_boot_argn` + one `kernel_thread_start`, no MMIO.
- mhi3/mhi4's 30 payload_args contain **no** `k60_wifi_stage`/`k60_wifi_rsc`
  → the gates run by default, so there is no silent-failure path of "a gate blocked MMIO, the device never came up" that could backfire on the kernel.

**Ruled out**. The only theoretical risk is `IOSleep` being called extremely early (the worker may be scheduled by
ArmDTPlatform.cpp:228 before bsd_init:1341), but `IOSleep` only yields the CPU, does no MMIO and
writes no console; worst case the worker sleeps 500 ms then checks `us >= 4` again — statically harmless.

## 6. What is left after elimination

### 6.1 The complete difference set between a wifi image and a booting image

Using base-20261113f (boots, 229 series, 4.75 GiB) as the baseline, mhi3/mhi4 (dead, same series,
same window, same base arg set) differ in only three items:

1. **PongWifi linked in with force_load**: `PongWifi` string 29 occurrences, `Pong MHI` 11
   (base is 0 / 0). The firmware 11,189,974 B goes into `__TEXT,__const` via `.incbin`
   (PongWifiFirmware.s: `.section __TEXT,__const / .p2align 12 / .globl
   _pong_wifi_firmware / .incbin …`).
2. **The command line gained `pong_wifi=1`** (item 30; the other 29 items are identical to base/touch).
3. **Kernel 65,978,368 B vs 54,181,888 B (+11.8 MB)**. Segment-level differences:
   __TEXT vmsize 12,992,512 vs 1,720,320 (+11.27 MB, i.e. the firmware),
   __TEXT_EXEC 8,765,440 vs 8,355,840 (+409,600), __DATA_CONST 933,888 vs 917,504,
   __LINKEDIT 6,668,288 vs 6,569,984; the PRELINK/PLK segments are byte-identical.
   Kernel VM span (Kernel.Base→End): mhi4 0x15AC000 = 22.7 MB, baseline 10.7 MB —
   that span feeds straight into DarwinBoot's `ArgsAddress = ALIGN_VALUE(Address + Kernel.End -
   Kernel.Base, SIZE_16KB)` (DarwinBoot.c:609).

### 6.2 Coexisting variables already eliminated one by one

| Variable | Evidence | Verdict |
|---|---|---|
| The six touch probes (including spmi_probe's unconditional MMIO) | base-20261113d/f kernels carry `K60LDO rev=12` ×2 and reach userland | ruled out |
| 0610 metal-seeds (k60_metal_seeds.c, 99 lines) | no SYSINIT, no boot-path MMIO, static int + done guard; mhi4/base kernels both have `k60_metal` ×14 | ruled out |
| 0615 md-window (memdev.c:707 k60_adsp_note_window) | bookkeeping only, no MMIO | ruled out |
| 0004 UFS lease (weak_import pong_smmu_lease_lock) | a weak symbol that is NULL is skipped outright; only a lock function that exists and returns false causes transportFailure; lock contention is inside isolation(), after the console gate | ruled out |
| Duplicate metaclasses (PongWifiNet.cpp:733-784, six unconditional OSDefineMetaClassAndStructors) | hits the K60 soft patch (patches/xnu/zzzz…-pong-duplicate-class-soft.patch, series :85) → logs only and skips the second registration, no panic; boot-ab2.img, which reaches launchd, has 2 duplicate log lines | ruled out |
| First introduction of IONetworkStack | instantiation only happens inside the worker after coldLink → pong_wifi_net_prepare() (PongWifiNet.cpp:860), i.e. after the console gate | ruled out |
| 0003 RSC probe | only runs on the stage 4 path inside the worker | ruled out |

### 6.3 Remaining suspects and the one missing cell of data

After elimination, the cause of death must come from the three items in §6.1. Three static leads:

1. **The worker itself, started by `pong_wifi=1`**: after 0011 the worker is theoretically harmless
   before the console comes up (only IOSleep), but `kernel_thread_start` preemption plus the timing of
   `IOLockAlloc` (immediately after registerService) cannot be further ruled out or confirmed with string evidence.
2. **The window arithmetic of DarwinBoot loading a 65.9 MB kernel** (§5.16): under a 4.75 GiB window the
   model threshold for 65.9 MB is 5116 MiB, leaving only 4 MB of the 5120 MiB arena. **This item should be
   looser for mhi4 (4.5 GiB, 260 MiB headroom), yet it died too** —
   unless the death is not at the window allocation step at all, but rather that after
   `ReadFile(Root, KernelPath, SIZE_128MB, …)` (DarwinBoot.c:558) swallows 65.9 MB into the DXE pool,
   UEFI itself is already unstable. String evidence cannot separate the two.
3. **The firmware .incbin of 11.19 MB into __TEXT,__const**: makes the kernel cross some UEFI/loader
   size threshold. z0 (54.2 MB) succeeds at 5104 MB in QEMU, a2 (65.9 MB) needs 5116 MB —
   on a phone arena of 5120 MB, any extra DXE allocation could push 65.9 MB over the line.

**Key gap**: the clean control `wifi-20261116a2` (65.9 MB kernel, pong_wifi=0, 30 args totalling
587 B, compliant `debug=0x140`/`epoch=1793709100`) **was never run on device** — a join across the whole evidence
library on imageSha256 gives zero hits. Its two siblings:
- wifi-20261115a (pong_wifi=0 but `epoch=1 debug=1`) 0 bytes — **invalid control**,
  `check-image-args.py:52-56` explicitly forbids both (debug=1 = DB_HALT silent halt; epoch=1 breaks the clock baseline);
- wifi-20261115h2 (pong_wifi=1 + k60_wifi_rsc=2, compliant) 0 bytes — a real driver sample.

That is: **the cell "65.9 MB + pong_wifi=0 + compliant args" is empty**. Only by filling it can
"driver live code (worker/locks/metaclasses)" and "kernel size / firmware residency" be separated as two classes of residual hypothesis.

### 6.4 a2's evidence grade (a P-199 candidate)

`wifi-20261116a2` is the filler for that cell, but its own `build-manifest.json` says
`"note": "trial build outside build-strict.sh (flash gate blocked by the touch line)"`,
and it has only four keys — `tag` / `note` / `components` / `kernel_args`: **no `series`, `repo`,
`frozen`, `gates`**. So it is not the same grade of evidence as the images in its own queue (mhi3/mhi4, which record
series 229 / `0076aa20…` in full): **the build input fingerprint cannot be re-verified**, only "what is actually in this image".

The reason for the bypass has now disappeared: the touch line is all green, the flash gate no longer blocks, and
`eight-step-gate.py --build` passes. From now on a comparable control image must go through
`scripts/build-strict.sh`, otherwise the manifest cannot prove "what series / board.toml / args actually were". That lesson
got its number as **P-201** in [docs/engineering/PITFALLS.md](../../engineering/PITFALLS.md) ("a control image built by bypassing
build-strict.sh drops one evidence grade automatically", main `1d10955`); when the judger and the reconciliation
scripts see a manifest with no `series` key, they demote the conclusion to "structural observation" and it may not be used as
evidence that "the variable has been isolated". a2's slot in the queue is taken by a formally rebuilt control image (the current tree, through
`build-strict.sh`, `pong_wifi=0`), and a2 is demoted to circumstantial evidence of "same size but unverifiable identity".

The parts of a2 that are still usable (measured, directly usable as criteria): `boot.img` sha256 `0a1c2ec0…`,
payload kernel `e273b649…` 65,978,368 B, 30 args 587 B (`pong_wifi=0`,
`debug=0x140`, `epoch=1793709100`), `Pong MHI` 0 occurrences (mhi4 has 11),
`PongWifi` 22 occurrences (mhi4 also 22: the force_load is there, the size is the same).

---

## 7. On-device criteria (if the Lead decides to fly again)

This section only gives criteria, it does not execute. Each image takes about 2 minutes, and between them you must return to fastboot
before flying the next one (`bash scripts/k60-device.sh boot <image>`).

| Criterion | Observation | Conclusion |
|---|---|---|
| C1 65.9 MB + `pong_wifi=0` (`wifi-20261116a2`) produces a console over 200 KB | console shows `K60 USBLOG st=` / `K60PREV none` | **the driver live code is the cause of death**: size is not; next step is to look only in the worker's early actions |
| C2 same as above but still 0 bytes | `capture.json` has `portSeen=false`, `bytes=0` | **kernel size / firmware residency is the cause of death**: unrelated to `pong_wifi`, go back to the arena model of §5.16, change the window or trim the firmware |
| C3 `PongWifi: console up after N ms; starting cold link` appears and then it dies | the stream stops after that line | death is in the worker's MMIO section (stage 1–10), bisect level by level with `k60_wifi_stage` |
| C4 `PongWifi: stage N (…) held back` appears and everything after is normal | the gate works, boot continues | the gate mechanism itself is healthy and can be used for further graded runs |

**Making the criteria executable**: C1–C4 are judged by `scripts/judge-wifi-boot.py`. Feed it one
`console.log` or a whole capture directory containing `capture.json`, and it outputs four states
`alive` / `driver-dead` / `silent` / `unknown` (exit codes 0/1/2/3) and prints the next step directly.
The verdict line itself carries `[exit N]`: pipelines (`| head`, `| tee`) replace `$?` with the last stage's status,
and `silent` was read as exit 0 that way once; for machine reading take `$?` from a bare call, or
`${PIPESTATUS[0]}` in bash, and when the output has been filtered trust the inline `[exit N]`:

```sh
python3 scripts/judge-wifi-boot.py E:/k60-work/evidence/usblog-20261116-xxxxxx
```

Self-test `python3 scripts/tests/test-judge-wifi-boot.py` (11 cases: two genuinely silent ones
`usblog-20261115-002243` (mhi4) / `usblog-20261115-002804` (mhi3), two that genuinely reached userland
`usblog-20261115-003922` (thermal-20261114f) and `usblog-20261115-012913`
(bt-s4a-20261114f, an older carrier family), plus worker stream-cut, worker failure string, stage gate blocked,
unlabelled console, pure fastboot noise and empty file as six synthetic samples, and one case of "the consumer drops the exit code
but the inline `[exit N]` still reads". Every case asserts the exit code itself, because the exit code is the whole API
of the judger when it enters an automated pipeline).

**Citation discipline**: when quoting a verdict, write the **usblog directory name**, the image only as a footnote. Evidence
directories and images are not named one-to-one — `usblog-20261115-012913` corresponds to `bt-s4a-20261114f`, and the bt line
is now running the s4b/s4c controlled pair; writing only "a healthy bt image" stops matching after a couple of rounds. Take the image
name from the `image` field of `boot.json` in the same directory, do not fill it in from memory.

**Test discipline** (the same class as P-202, "green without discriminating power"): the judger's tests must run real samples, and
when a real sample is missing they must not silently degrade to SKIP and still report green. This test suite used to hardcode the WSL path
`/mnt/e/k60-work/evidence`; when run on the MSYS host side all four real logs were SKIPped and the output was still
`TESTS OK` — the gate was there but no longer had any discriminating power. The path now probes three places in order
`K60_EVIDENCE` → `/mnt/e` → `E:/`, and both WSL and MSYS report `11 cases (0 failure(s), 0 skipped)`;
when any real sample cannot be found it must be an explicit SKIP with the skip count reported on the summary line, not a pretend pass.

Note that the window arithmetic of §5.16 gives a marginal verdict for "4.75 GiB + 65.9 MB" — **only 4 MB headroom**
(threshold 5116 MiB vs arena 5120 MiB); a2 is 4.75 GiB (`wifi-20261116a2w/a2q/a2r` are the three that change the window),
so C1/C2 use the same window and differ only in `pong_wifi`.
And precisely because the headroom is only 4 MB, if C2 holds it still has to be re-checked once with a 4.5 GiB version (`a2q`)
to fully separate "size" from "window" — that is exactly the cell missing in §6.3.

## 8. Approaches not recommended

- **Stop drawing phone conclusions from QEMU**. The QEMU model of §5.16 holds for "4.75 GiB + 65.9 MB",
  but it predicts mhi4 (4.5 GiB) should pass more easily, while measurement gives 0 bytes. Model and measurement have diverged;
  continuing to use QEMU quantitatively only amplifies the deviation.
- **Stop using mhi3/mhi4 as a window control pair**. Both carry `pong_wifi=1` + the same kernel,
  the window is the only variable and both values fail — that pair cannot separate "window" from "driver".
- **Do not use wifi-20261115a as `pong_wifi=0` evidence**. Its `debug=1` (DB_HALT,
  any debug trap halts silently) and `epoch=1` (resets the clock baseline) can produce 0 bytes on their own,
  and `scripts/check-image-args.py:52-56` already judges it an invalid image.

## 9. Limitations and evidence

**Limitations**

1. This whole document is a static verdict: no new build, no new on-device run. Every "ruled out" rests on
   one of two static arguments — "that code is unreachable before `k60_usblog_console_up()`" or "the same code is
   present in an image that boots" — not on a runtime proof.
2. The string evidence comes from `grep -a` on boot.img / kernel.macho and only proves "the symbol/format string is in
   the kernel", not "that path executed".
3. There is a race window between the call site of `pong_wifi_start_optional()` (ArmDTPlatform.cpp:228, after registerService)
   and where `kernel_thread_start` is actually scheduled; statically it cannot be eliminated.
4. This document does not cover behavioural differences on the UEFI side (`uefi-mondrian`); 0 bytes can come from the kernel dying
   or from UEFI never handing over. The way to tell them apart is C1/C2 in §7.
5. The "not the cause of death" conclusion for the six touch probes covers only the base-20261113d/f pair;
   if the probes interact with the wifi driver (for example the SPMI arbiter state being changed by a probe), statics cannot rule it out.

**Evidence list**

| Fact | Evidence path |
|---|---|
| mhi3/mhi4 both 0 bytes | `E:/k60-work/evidence/usblog-20261115-002804/{console.log,capture.json}`, `…/usblog-20261115-002243/` |
| base-20261113d/f reached userland | `E:/k60-work/evidence/usblog-20261113-basef2/console.log` (218,488 B), `…-basef4/console.log` (223,923 B) |
| touch-20261114a reached SpringBoard | `E:/k60-work/evidence/usblog-20261114-150931/console.log` (268,137 B) |
| wifi-20261115a invalid args | `E:/k60-work/artifacts/wifi-20261115a/build-manifest.json` (`epoch=1 debug=1`) + `scripts/check-image-args.py:52-56` |
| wifi-20261115h2 compliant but 0 bytes | `E:/k60-work/artifacts/wifi-20261115h2/build-manifest.json` (`pong_wifi=1 k60_wifi_rsc=2 debug=0x140 epoch=1793709100`, 602 B) |
| wifi-20261116a2 never run on device | join across the whole evidence library on imageSha256 gives zero hits; its 30 args total 587 B (`pong_wifi=0`, `debug=0x140`, `epoch=1793709100`) |
| series 229 in full | `git show backup/pre-rebase-aad0e6d:patches/xnu/series` (229 lines, sha256 `0076aa20…`) |
| current wifi branch series with the probes retired | `/mnt/e/hackios/k60-wifi/patches/xnu/series` = 224 lines `34cf51e4…` (e0825c6 retire the six one-off probe patches) |
| source of the MHI log injection | k60-wifi `6c99d35`; output `/opt/k60/trees/k60build/wifi/ath11k-mhiboot/` |
| kernel segment table and sizes | output in `/opt/k60/trees/k60build/out-wifi/…/.cache/xnu-work`; `components.kernel_built` in `build-manifest.json` |
| firmware .incbin | `/opt/k60/trees/k60build/wifi/native-mhiboot/PongWifiFirmware.s` (215 B) + `PongWifiFirmware.bin` (11,189,974 B) |
| duplicate-class logs are harmless, proven | `E:/k60-work/evidence/usblog-20261112-203710/console.log:125,134` (boot-ab2.img reaching launchd) |
| window QEMU quantitative model | k60-wifi `docs/research/wifi/LOCAL-VERIFICATION.md` §5.16 |

**Framing conflict record**: the Lead calls mhi4 "224-series" in m04661, but
`wifi-20261116mhi4/build-manifest.json` records `series.count = 229`,
`series.sha256 = 0076aa20…`; same for mhi3. 224 is the current line count of the wifi branch after its rebase
(`e0825c6` retiring the six probes), unrelated to the two built images. This document always follows the
manifest, and repeats that conflict in the body at §0.
