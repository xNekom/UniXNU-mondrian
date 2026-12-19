# Porting status and change log

> This file holds the detailed status tables and the per-stage change summaries that used to sit in the README.
> The README keeps only device identity, eight-step progress, repository layout and build entry points.

Updated this round: 2026-11-16

---

> The SHAs in this file are **the record of work already taken**, each with the date it was taken.
> To-dos and plans never hard-code an upstream SHA (★37 / HR-72) — upstream moves every hour,
> and a hard-coded SHA is stale by the next day. For the current state use `scripts/track-upstream-branches.py`.


### Flashable image (2026-11-14 15:09, verified on device)

```
/mnt/e/k60-work/artifacts/touch-20261114a/boot.img
201,887,744 B
sha256 0b2003f45603449b28194e29def3302d84f1de508895581c0cd0417dcf9d88e9
kernel c78a5cc93c3ec6e24de34a4a31e1b7639607fb45c2b024cb78b32753b8451b09
```

This build carries the GPU addon (Metal plugin 51,278,451 B), the iOS `buttons` node and
the touch coordinate enable. On-device log `E:\k60-work\evidence\usblog-20261114-150931\console.log`:
3,870 lines, SpringBoard 254, eight real touch points, four HID dispatches, no panic marker.
`MAIN-BASELINE.toml` records it under the `0143b46` entry; from there up to `143f3ff` only docs,
gates and test scripts changed, the kernel input is byte-identical.

Contains every change from that day:

| Change | Log criterion |
|---|---|
| touch boot-option handshake | `device confirm OK` / `FAILED` |
| touch SPI mode select | `SPI mode select failed` |
| touch config request detection | `chip requested a config` |
| touch config download | `CFG-DL wrote=N/1488 bad=0` |
| touch coordinate enable | `COORD-ON ack=80` must appear after `RAW-OFF ack=80` |
| buttons per-condition diagnostics | `Pong keys: missing <prop>` |
| GPU eight publish diagnostics | `accelerator not published` / `publish skipped` |
| UFS three-mode wait | `native-ufs-wait` |
| GPU startup switch | `pong_adreno_start=1` |
| GPU Metal switch | `pong_metal=1` |
| audio DT nodes | `pong-audio` (the nine items still to be measured are written 0) |

> The table above is the criteria of the 2026-11-12 build. The current (2026-11-14) image is
> `touch-20261114a`, kernel `c78a5cc9…`, 223 patches; the criteria are those of round 7 in
> [`docs/research/touch/08-on-device.md`](../research/touch/08-on-device.md).

**The previous newest image is `boot-v15-20261108.img` (2026-11-11) and carries none of the above.**

## 1. Hardware status detail

| Item | Status | Evidence |
|---|---|---|
| Boot chain (UEFI → UniXNU loader → XNU → launchd) | ✅ | `Pong init: exec original /sbin/launchd`, max pid 196 |
| UFS / APFS three windows (OS / SystemOS / Data) | ✅ | `PONG APFS: OS root binding PASS`, `K60DATA mounted ro=0 fstype=apfs` |
| Display first frame (1440x3200) | ✅ | `K60 DISPLAY: first frame presented (swap 1)` |
| Backlight (DCS 0x11/0x29/0x51) | ✅ | `K60 PANEL: bring-up complete` |
| Lock screen / SpringBoard | ✅ | `Pong UI: 20G81 compatibility library entered SpringBoard` |
| launchd stable | ✅ | the `0394` curated cache (22 core jobs) folded into `0391`, writes `/private/var/pong/xpc/launchd.plist` |
| Buttons (power/volume) | 🔄 | driver compiled/linked/called (`bsd_init.o` carries `_pong_buttons_init`), the result of `configuration()` is not observable |
| Touch | ✅ | single finger verified on device, see the Touch section below |
| GPU (Adreno 730v3) | 🔄 | see the GPU section below |
| Bluetooth (QCA6490 / SE20) | 🔄 | kernel side works: `[bluetooth] QCA controller version 0x12110201` + the `addon: serving` shards (`usblog-20261116-064150`, P-219); userland lacks the ADT `bluetooth` node |
| WiFi / Audio / Camera / Sensors | 📋 | planned, see `porting.toml` |

### Touch

- **Protocol**: BRL. `0x10000` reads `BERLIN 9916R 05.80.02.63` back reliably; the GTP registers
  `0x8140` / `0x8047` / `0x804E` / `0x814E` all return 0 (measured 2026-11-11,
  see P-129).
- **2026-11-14 conclusion: single-finger touch has passed on device.** After the image
  `touch-20261114a` (`boot.img` `0b2003f4…`, kernel `c78a5cc9…`) boots, `goodix: COORD-ON ack=80`,
  then eight `goodix: type=1 finger=0 raw=… normalized=…` lines and four
  `Pong touch HID: type=1|3` dispatches; log 268,137 B / SpringBoard 254 lines /
  no panic marker, and the user present confirmed the screen responds. Evidence
  `E:\k60-work\evidence\usblog-20261114-150931\console.log`, record in
  [`docs/research/touch/08-on-device.md`](../research/touch/08-on-device.md) round 7.
- **Real cause**: the old code only sent `0x90/0x00` (raw frames off) and never sent the
  second `0x91/0x01` (coordinate reporting enable) that this machine's Android
  `goodix_htc_enable(false)` sends; and config completion was judged on `ack[1]` alone,
  without waiting for `reply[0] == 0x80`, so a half-written config looked finished.
- **Not yet accepted**: touch-point ID stability and independent release for two fingers
  pressed at once, edge gestures, sustained frame rate while a finger moves, `tap-to-wake`
  from screen off; taking the `0x10308` header length from `misc+48` is still an inference
  (the retained module only proves `misc+44` and `misc+50`).
- **2026-11-12 change**: the touch driver was swapped wholesale for the clean implementation on
  yibiya's `fix/touch-gpu-bringup` branch (47,040 B / 1,039 lines, replacing the previous
  239,781 B / 5,452-line diagnostic version). The new implementation uses the real touch
  coordinate range `14400×32000`, explicit `bitbang-pins` role tuples,
  `k60_touch_se=5 k60_touch_rcg=1`.

### GPU

- **Kernel side**: the whole Adreno chain, 42 lines of `result=0` (parent ARC, CX clocks,
  GMU firmware/HFI, GMU power handshake, GMU native4K context,
  CP ready, CP/user-client startup).
- **Metal plugin**: 94,928 B, written to
  `/private/var/pong/PongAdrenoMetal.bundle/`, owner uid=0.
- **Current blocker**: with `pong_metal=1` backboardd crashes
  (`-[NSURL fileURLWithPath:]` nil); with `pong_metal=2` the system is stable
  but `IOAcceleratorES` publishes 0 times, `native Metal entry` 0 times, frame rate 0.
- **Unverified**: ⑧ on device.

---

## 2. 2026-11-11 change summary

### Ported from `yibiya/fix/ui-startup-blob`

The upstream mirror's refspec tracked only the single branch `upstream-fix`; the other branches
had never been fetched. After the refspec was fixed, that branch turned out to hold 319 commits
`main` does not have.

| Fix | Commit | Date taken | Problem solved |
|---|---|---|---|
| `userland/ui_compat.c` | `f291b52` | 2026-11-11 | `CFPreferencesSetAppValue` called inside `__attribute__((constructor))` blocks the main thread → backboardd crash. Moved to `present_home()` (runs on the main queue). |
| `patches/xnu/0394` | `5198a67` | 2026-11-11 | the original launchd service cache referenced an App-cryptex program this port does not carry (`webbookmarksd`), launchd SIGSEGV → kernel panic `initproc exited`. Replaced with a curated cache of 22 core jobs. |
| `patches/xnu/0340` | `c6e555c` | 2026-11-11 | UI library swapped for the upstream 95,856 B version (carrying the fix above). |

The `0394` call site is folded into `0391` — the two contend for the same `kern_exec.c`
anchor, and applying them separately conflicts.

### Touch protocol: a correction overturned by measurement

`docs/engineering/ANDROID-HW-TRUTH.md` once inferred from the module name `goodix_ts` that the
K60 speaks the GTP protocol. The 2026-11-11 measurement overturned that:

```
same boot usblog-20261111-233246
line 710: goodix: chip "BERLIN", firmware "9916R" 05.80.02.63   ← BRL 0x10000 OK
line 805: GTP 0x8140 id=.... fw=0000                            ← GTP all 0
line 807: GTP 0x804E status=0
line 808: GTP 0x814E buffer_status=0 points=0
```

The probe runs after `resume sequence done`, with the chip in its working state, and GTP is
still all zero → **BRL is the correct protocol**. `goodix_ts` is only a module name; in vendor
kernels the Goodix Berlin family loads under it too (internally it goes through
`goodix_brl_hw.c`).

The real clue came from the same-SoC sibling port (`Seanding1998/hakios-xnu-kernel`,
OnePlus Ace 2 / PHK110 / SM8475): `docs/phk110/waves/wave12c-electrical.md`
records that the touch controller on this SoC **emits only one response block per CS frame,
and the block re-arms on a ~20 ms beat**; reading on in the microsecond range lands in an
unarmed window and reads back misaligned padding.

### Other

- **goodix resume**: came from `pong-goodix-resume.patch`, which never entered the series;
  reset + probe + clear the report bytes, to wake the sleep/gesture state Android left behind.
- **Metal plugin deployment**: 94,928 B, rebuilt and signed on the Mac from the 2026-11-11
  sources, written to `/private/var/pong/PongAdrenoMetal.bundle/` through the same mechanism
  as `0340`.
- **Tooling**: `scripts/track-upstream-branches.py` (tracks every upstream branch),
  `scripts/research-gate.py` (research completeness), `scripts/eight-step-gate.py`
  (the eight-step process), `scripts/porting-gate.py` (porting.toml schema).

---

## 3. 2026-11-12 change summary

### Touch/GPU drivers taken from `yibiya/fix/touch-gpu-bringup`

| Commit | Date taken | Content |
|---|---|---|
| `2994f1f` | 2026-11-12 | `fix(input): supply actual K60 touch metadata` |
| `6565837` | 2026-11-12 | `fix(gpu): use monitor access for K60 RSC` |
| `4eb8395` | 2026-11-12 | `fix(gpu): map only consumed GCC pages` |
| `c80e0e1` | 2026-11-12 | `fix(input): adapt real Goodix and HID to K60` (touch driver rewritten) |

### Process and gates

- `docs/engineering/EIGHT-STEP-SPEC.md`: the full definition of the eight-step process
  (purpose / what must be done / evidence format / pass condition / anti-patterns).
- `docs/research/EIGHT-STEPS.toml`: eight-step evidence per piece of hardware.
- `docs/research/SOURCES.toml`: research completeness checklist.
- `CREDITS.md`: contributors and external sources.

---

## 6. 2026-11-16 change summary

### The Bluetooth ladder runs end to end for the first time and reads the QCA6490 version register (P-219)

`ml_io_map`'s `io_submap` is only 8 MiB (`osfmk/arm/io_map.c:65`), while the kernel's 37
`ml_io_map` call sites already occupy 7.23 MiB (measured by `scripts/check-io-map-budget.py` on
the applied tree). The full Bluetooth ladder wants another 1 MiB TLMM window
(`K60_TLMM_SIZE = 0x00100000`), which is bound to break through, and the `kmem_alloc` at `:128`
ignores the return value under `KMA_NOFAIL` — so `kmem_alloc(... 0x100021):
failed with 3` becomes a panic **before** the console comes up, and the symptom is a 0-byte log,
completely indistinguishable from "the driver never ran".

`patches/xnu/0621-k60-io-submap-budget.patch` raises `IO_MAP_SIZE` to 32 MiB (the submap only
reserves virtual addresses, the unmapped part costs no physical pages). Single-variable
verification `bt-d5-iomap` (series 233, the same recipe with only this one extra) on device
`usblog-20261116-064150`: 3,241 lines / 224,863 B / SpringBoard 132 / panic 0, the
ladder runs all the way through the firmware download — `:486 smmu plan sid 0x483 slot 110 bank 72 action install
dma 0x90bc20000`, `:488 dma buffer and smmu bypass ready`,
`:493 clocks vote cbcr core=0x4220`, `:494 full: qbt_boot enter`, **`:707 [bluetooth] QCA controller version
0x12110201`**, `:708 addon: serving 146068 0`, `:724 addon: serving 6442 0`.

The next gap down is in userland: `:1345 marconi-bt: Unable to match bluetooth service in device tree.`
and `:1346 Not a valid MAC address (all 00s)` — but in the same log `:186 K60 BT: published local
address ee:98:c5:8a:6b:4e` and `:1347 bluetooth: Got local-mac-address` prove that 0509's identity
publication does take effect; what is missing is the `bluetooth` service node in the ADT.

### Firmware volume rebuild: it works, but it is not reproducible (P-216, P-154 closed)

Same checkout, same pin, no uncommitted changes: three rebuilds of the firmware volume gave three
hashes (`ce12d145a71e` / `77ad2474a468` / `9f20de15388a`). Root cause: the CodeView build-id
derived by LLD is not affected by `SOURCE_DATE_EPOCH`, and the firmware volume is compressed, so
one changed GUID rewrites the whole compressed section — 453,604 B of 3,145,728 B differ, in
1,739 non-contiguous ranges.

**Same payload, only the volume swapped, on device** (`fdtest-20261116a`, `boot.img 51d20538…`,
evidence `usblog-20261116-025525`): 3384 lines / 230,107 B / SpringBoard 129 / `Early boot complete`
once / `K60DATA mounted` once / panic 0 / `menu:` and `config: no boot entry` 0 times.
⇒ **P-154 closed**: a volume rebuilt from the current pin finds the payload. The FD sha256 is from
now on only "the identity of this one build", not an identity. New gate
`scripts/check-firmware-volume.py` (9 test cases).

### The firmware volume build depends on a commit that exists only on this machine (P-217)

`[firmware].patches` in `board.toml` was an empty list, and the comment claimed the recorded pin
`6f805f2` already carried all six K60 fixes and that the local `3d2a9fa` was its ancestor.
**Neither claim holds**: `git merge-base 3d2a9fa 6f805f2` returns nothing; `3d2a9fa`'s parent
commit `3c9c7b2` is on no remote branch; comparing the 11 files one by one, only
`AsmMacroLib.h` is fixed at the pin (and upstream fixed it a different way), the other 10 are in
their original state. `Mu_Basecore` is a nested repository and the build reads the worktree
contents rather than the gitlink — which is why this machine could always build, **a clean clone
builds a broken volume**.

Fix: the worktree moves to `6f805f2`, and the five fixes are applied through `[firmware].patches`
instead (`Resources/MuPatches/{Auth-Service,Boot-Manager,K60-Exception-Image,Timer,Usb-Bus}.patch`,
all tracked by `origin/main`, all passing `git apply --check` against the pin; after applying,
10 of the 11 files are byte-identical to `3d2a9fa`). New gate
`scripts/check-basecore-pin.py` (10 test cases) pins three things: the worktree HEAD equals the
recorded pin, every patch exists and applies, and a deliberate deviation must be written down in
the manual.

### The real cause of the wifi family's seven 0-byte images (P-215)

`wifi-20261116c3` (`patches/wifi/0012` makes `pong_smmu_lease_lock()` build its own lock lazily)
on device `usblog-20261116-015128`: 221,429 B / 3,202 lines / **SpringBoard 132** / panic 0 /
`:482 K60DATA mounted` / `:972 Early boot complete`.

Real cause: UFS's `hostBringUp()` takes the same Apps SMMU lock, but the lock is allocated only in
`pong_rpmh_init()`, which is called by `pong_wifi_start_optional()` — and UFS comes first. With the
lock NULL, `pong_smmu_lease_lock()` returns false, UFS gives up the transport with
`transportFailure("Apps SMMU lease unavailable")`, and with no root device the kernel dies before
the console worker comes up, leaving not one byte of log.

### The series fingerprint's two namespaces (P-214)

`build-strict.sh` measures the series **file bytes** (64 hex), `porting-gate.py` /
`record-boot.py` measure `names+sizes` (16 hex); the two can never be equal, so iron-4/hard-33 is
permanently red on main. Fix: a single implementation `scripts/series-fingerprint.py` + a manifest
carrying `"namespace": "names+sizes"` + readers that refuse to compare across namespaces.

### Other

- P-212 (a log that prints the configuration as evidence) and P-213 (a gate that reads only
  literals and not variable propagation) are on the books.
- all eight images of the bt bisect matrix actually flown: `h34` (h3+h4, without h1/h2) comes up
  (SB 128), overturning both the inference "the fatal set is h3×h4" and "h2 is a prerequisite";
  the only statement that holds is **only the full 0005, with all four present, is silent**.
- the absence of `probe: armed` and `[bluetooth] power=` is an observability side effect caused by
  **h3 alone**.

## 5. 2026-11-15 change summary

### The battery entry point and the ADSP publisher were dead code (P-208)

`adsp-20261115d` (`pong_handoff_publish=1`) reached SpringBoard 132 on device with panic 0, yet
`K60Handoff:` matched 0 times. `nm -u IOKitBSDInit.cpo` shows that TU never referenced
`k60_adsp_handoff_publish` / `k60_physical_battery_start`: `-DXNU_K60_PHYSICAL_BATTERY=1`
was attached only to `KernelConfigTables.cpo`, the guard block in
`iokit/bsddev/IOKitBSDInit.cpp` compiled to nothing, and `-force_load` keeps the symbol in the
kernel anyway, so P-190 was falsely green all along. The define is now in the global
`EXTRA_CFLAGS`, and a new P-208 gate was added (it requires `IOKitBSDInit.cpo` to reference that
symbol, and only judges when `--kernel` is given explicitly). The stub path of
`baseline-20261115a` (no carrier) has been verified as well.

### The ADSP firmware carrier merged into main (the first step in unlocking PAS1)

- `feat/adsp-carrier` (27 commits) merged no-ff (`996aac6`): the 26-record / 23,506,184 B
  ADSP image container is embedded into the kernel via `0620-k60-adsp-blob.patch` +
  `osfmk/arm64/k60_adsp_blob.s` (P-197's carrier workaround); `build-strict.sh --adsp-blob`
  generates it, validates it, and supplies the input pin and manifest keys.
- verified on device `adsp-20261115c` (kernel `402f8cb1…` 128,991,232 B): on real hardware
  `usblog-20261115-213413` reaches the desktop cleanly (SpringBoard 128 lines, panic 0); the
  publisher sleeps by design (that image carries no `pong_handoff_publish=1`). The functional
  image `adsp-20261115d` is built (30 args / 598 B) and waiting for an on-device window.
- follow-up `f760086`: a build without `--adsp-blob` writes a one-byte stub + `len=0`, otherwise
  the `.s` that 0620 registers unconditionally makes the kernel make fail on a missing source.

### The refmine judging tools merged into main

- `feat/judge-tools` was based on `9176f5c` (old main), and merging it directly would have deleted
  six charger documents, P-205/P-206 and the identity seed files; the Lead rebased onto main first
  and then merged no-ff (`4f56970`). Adds `scripts/judge-z0.sh`, `scripts/judge-wifi-boot.py`
  and two test suites (11 + 14 cases), plus a correction to the `docs/wifi` verdict ledger (P-201
  wording).

### The platform identity seed lands and is verified on device

- `[payload."adt"]` in `board.toml` gains `"unique_chip_id" = "required"`;
  `build-strict.sh` defaults `UNIXNU_UNIQUE_CHIP_ID=4B36305400000001` and forwards
  `--unique-chip-id` (`3ea8d71` / `dafa502` / `2f9f991`).
- offline payload check: `unique-chip-id` 5 occurrences, `chip-id` 9 (previously 0).
- `seed-20261115a` (kernel `a07e9565…`, boot.img `1fc1169e…`) on device:
  `usblog-20261115-155741`, 247,731 B / SpringBoard 183 / no panic /
  `no platform identity` 0 matches → `3ea8d71` recorded `state="booted"` (`3e59ba5`).

### On-device windows (2026-11-15)

- `wifi-20261116t2` (firmware moved to `__DATA,__const`): port-not-observed → the
  firmware-resident hypothesis is disproved, and the only direction left for wifi is the
  DarwinBoot pool/window channel.
- `bt-s4c-20261115c` (negative, empty blob): reaches the desktop, the
  `addon: no GpuAddon property` criterion hits, `K60 BT: published local address ee:98:c5:8a:6b:4e`
  (identity in effect); new crash family C: backboardd `getBytes:range:` (root cause = `0509`
  sends three properties as OSString, filed in
  `docs/research/display/BACKBOARD-CRASH-FAMILIES.md`).
- `bt-s4b-20261115c` (positive, with blob): port-not-observed → the only variable is
  the combination of `patches/bt/0005` and the blob; the bt line's four-hunk bisect matrix
  (h1–h4) is ready and waiting to fly.
- `usb-20261115c` (mode-2): the whole boot-and-echo flow PASS (COM5 9.5 s,
  sent=64 received=64); `usb-20261115d` (mode-1): 265,561 B / SB 133 /
  five self-issued `K60BEACON` beacons, host side MI_00=COM6, MI_02=vendor with no driver (expected).
  P1+P2 together verified on device, the usb line is done.
- `thermal-20261115b` (bias=85000): 22 passed / 0 failed, tsens zone publishes
  `Thermal_Level_Warning=3`; the final cooling ranking is ddr core-parking > cpufreq-cdev
  (EPSS is read-only).

### Process and gates

- P-203: `git worktree prune` run inside a linked worktree wipes every admin directory under the
  main repository's `.git/worktrees/` (19 trees dead, irreversible) — the guard refuses
  shared-metadata verbs, plus `scripts/repair-worktrees.py`, a general repair tool (29 host test
  cases).
- P-204: a criterion cannot rest on "some string appears N times" (three same-shaped errors in one
  day); a criterion must prove itself, point at a specific object, and copy its format string from
  the source.
- P-205 strengthened (`2152c6e`): `check-readme.py` gains a fifth reconciliation — the eight-step
  table block in both READMEs must equal what `render-eight-step-table.py` renders live from
  EIGHT-STEPS.toml. From now on "merging a branch that adds a `[hardware.*]` row without
  regenerating the eight-step diagram" goes red straight in check-rules (10 self-test cases).
- `feat/charger` 11 commits merged no-ff into main (`fd6adeb`): the subscription ACK is pinned to
  the ADSP firmware opcode-4 handler (type=1, 16 B), `build-k60-physical-battery.py` emits
  `MEASURED_NOTIFY_REPLY=(1,16)` and a capture can only confirm it, never override it; the GLINK
  contract is aligned with the `K60Battmgr` whitelist; the 104-byte handoff publication spec is on
  record. The eight-step table gains a charging row
- P-206 (`c97a4cf`): `check-build-env.py` no longer hard-codes the `mondrian` board directory — it
  derives it from the out tree by mtime (the wifi line's `mondrian_wifi` first build died on
  `Availability.h` file not found while the gate kept validating the old tree and stayed falsely
  green); `FAKEROOT_FILES` 2→5 (three Availability headers + two firehose files).
  (①–⑦ ✅, ⑧ awaiting device), on-device verification is queued after ADSP PAS1.
- P-205 + ★36 item 7: the README's dates, numbering and gate names must reconcile against STATUS /
  HARD-RULES / PITFALLS / build-strict.sh; new gate `scripts/check-readme.py`.

---

## 4. Related documents

| Document | Content |
|---|---|
| `docs/engineering/EIGHT-STEP-SPEC.md` | eight-step process spec |
| `docs/engineering/HARD-RULES.md` | iron rules ★1–★35 |
| `docs/engineering/PITFALLS.md` | pitfall log P-01–P-130 |
| `docs/engineering/ANDROID-HW-TRUTH.md` | Android on-device hardware truth |
| `docs/engineering/TOUCH-STATEMACHINE.md` | official Goodix driver state machine |
| `docs/engineering/K60-TOUCH-CHECKLIST.md` | touch eight-step checklist |
| `porting.toml` | records for the 14 subsystems (data source for the site's device page) |
| `CREDITS.md` | contributors and sources |

## GPU / Metal: the seed is in place, no one loads the plugin (measured 2026-11-13 06:16)

Three `K60SEED` lines prove the kernel-side delivery succeeded, and the permissions match the
criteria exactly:

```
K60SEED /private/var/pong/PongAdrenoMetal.publish          bytes=2   resid=0 error=0 uid=0 mode=0x81a4
K60SEED /private/var/pong/PongAdrenoMetal.clients          bytes=122 resid=0 error=0 uid=0 mode=0x81a4
K60SEED /private/var/pong/PongAdrenoMetal.bundle/Info.plist bytes=555 resid=0 error=0 uid=0 mode=0x81ed
```

`0x81a4` = 0644, `0x81ed` = 0755, `uid=0`, satisfying the three conditions in
`PongMetalPlugin.mm:191-200`: `S_ISREG` / `st_uid == 0` / `(st_mode & 022) == 0`.

In the same boot `PONG METAL: … publication status=0x0`, so `IOAcceleratorES` was published too.

**But the UI still decides on the software path**, and the cause can be located: `userland/ui_compat.c:510`
prints `optional camera-filter GPU prewarm skipped (software-only platform)` only when
`MTLCreateSystemDefaultDevice()` returns nil —
so that is not a "policy choice", it is **that this process really has no Metal device**.

In the same log the three words `DYLD_INSERT`, `PongMetal` and `libpong` have zero matches, and the
MetalPluginName reader counter in `NativeAdrenoPublish.cpp` prints nothing either, which means
`PongAdrenoMetal.bundle` was deployed to `/private/var/pong/` by 0340,
**yet no process has ever dlopen'd it**. Apple's Metal loader only looks at
`/System/Library/Extensions/<MetalPluginName>.bundle`, and our root volume is sealed (P-27),
so "put the bundle in the right place" is not a path that can work at all.

Conclusion: what is left is not a permissions problem and not a GPU hardware problem, it is a
**load path** problem —
userland itself must `dlopen("/private/var/pong/PongAdrenoMetal.bundle/PongAdrenoMetal", RTLD_NOW|RTLD_GLOBAL)`
before it calls `MTLCreateSystemDefaultDevice()`, so the ObjC classes register in the process first
and Metal can then go and match IOAcceleratorES.

## GPU / Metal state (measured 2026-11-13, correcting the earlier conclusion)

Three lines from `E:\k60-work\evidence\usblog-20261113-055021\console.log`:

```
616: PONG METAL: real IOAcceleratorES provider published for20G81 discovery
618: PONG METAL: NativeAdreno complete runtime publication status=0x0
622: PONG ADRENO: startup COMPLETE; hardware armed result=0 a=0x40000007 b=0x20010000
712: Pong init: native Metal entry enabled for backboardd
1557: Pong UI: optional camera-filter GPU prewarm skipped (software-only platform)
```

1. **`pong_metal=1` no longer crashes backboardd.** The note recorded earlier in this file —
   "`pong_metal=1` → backboardd crash `-[NSURL fileURLWithPath:]` nil, only
   `pong_metal=2` is stable" — no longer holds: that crash happened while the Data volume and
   `libSystem` still failed to load, and its coincidence with the value was only in time. `=1` now
   publishes the provider and reaches `Early boot complete`.
2. **With `pong_metal=2` that publication code never executes at all**, so "no Metal visible" was
   long misread as a failure; in fact `PongAdrenoNativeGlue.cpp:43-49` calls
   `PongAdrenoPublishMetalAccelerator()` only when `metal==1`.
3. **Userland still decides software-only** (line 1557). The cause is file deployment, not the
   kernel: the log's `K60METALPLUGIN deploy bytes=94928` is only the bundle's **executable**,
   missing `Info.plist`, `PongAdrenoMetal.publish`, `PongAdrenoMetal.clients`,
   plus `PongMetalBridge.dylib` and `libvulkan_freedreno.dylib`. `PongMetalPlugin.mm:191-200`
   requires `.publish` to contain `1`, to be owned by uid 0, and group and other bits unwritable,
   otherwise `selectedClient()` returns false — which is exactly where software-only comes from.

Missing files and sizes: `Info.plist` 695 B, `PongAdrenoMetal.publish` 2 B,
`PongAdrenoMetal.clients` a few tens of bytes (these three are tiny and can be deployed as a kernel
blob); `PongMetalBridge.dylib` ≈33 MB, `libvulkan_freedreno.dylib` ≈18 MB (these must go through the
filesystem, they cannot possibly be made into C arrays).
