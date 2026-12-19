# Residency of the WiFi firmware blob: will 11.19 MB in `__TEXT,__const` hit any load boundary

Status: static verdict. No build, no on-device run. This document answers one question from task G:

> Will the 11.19 MB PWF2 firmware inside `__TEXT,__const` make the kernel's `__TEXT` segment
> trip some boundary on DarwinBoot's segment load path (segment size, alignment, or the kernelcache's
> `__TEXT` ceiling)?

Conclusions first (§0): **every hard boundary on this path is cleared by the measured values with room to spare, and the
tightest one (a 117 MB image vs `ReadFile`'s 128 MB) still has 1.14×.** This document does not conclude
"so size is not the cause of death" — that is the job of the on-device criteria C1/C2
([BOOT-DEATH-BISECT.md](BOOT-DEATH-BISECT.md) §7) — it only pins "where a boundary could be, where it is, how far away
it is" to file:line. §10 records the on-device verdict for cell E (`z0`) (silent) and the cell updates it brings to the openings in §7.

## 0. Conclusions first

| # | Candidate boundary | Measured value | Ceiling | Headroom | Verdict |
|---|---|---|---|---|---|
| 0.1 | single segment size vs `WINDOW_SIZE` (256 MB) | `__TEXT` vmsize **12,992,512** | 268,435,456 | 20.7× | not triggered ([DarwinBoot.c:168](../../../drivers/DarwinBoot22/DarwinBootPkg/Driver/DarwinBoot.c)) |
| 0.2 | kernel VA span vs `WINDOW_SIZE - 2 MB` (254 MB) | **129,642,496** (z0/mhi5) | 253,388,800 | 1.96× | not triggered (DarwinBoot.c:196) |
| 0.3 | kernel image file vs `ReadFile`'s `SIZE_128MB` | **117,305,344** (z0/mhi5) | 134,217,728 | 1.14× | not triggered (DarwinBoot.c:558) |
| 0.4 | `MAX_SEGMENTS` 64 | 15 (vmsize≠0) | 64 | 4.3× | not triggered (DarwinBoot.c:160) |
| 0.5 | VA segment overlap | prelink segments sit low, do not intersect `__TEXT` | no overlap | — | not triggered (DarwinBoot.c:190-191) |
| 0.6 | an XNU-side `__TEXT` size ceiling constant | whole-tree grep, 0 hits | does not exist | — | does not exist (§5) |
| 0.7 | page / 16 KB alignment | both kernels' `__TEXT` vmaddr is 0xfffffff007004000 | page aligned | — | unchanged (§2) |

The only real difference in what is resident is one line (§2): the firmware stretches `__TEXT` from 1.64 MiB to 12.39 MiB;
the size of the 105 MB alive family comes from `__DATA` at 52.9 MB, and its `__TEXT` equals the baseline's.
The "boundary triggered" hypothesis has no foothold on this path; §7 lists the three openings that are still there.

Framing reminder: every dead cell with `__TEXT` = 12,992,512 (mhi3/mhi4/z0) carries the same blob,
and every live cell with `__TEXT` = 1,720,320 carries none; but the 66 MB + blob tier (cell C) has not flown yet,
so "`__TEXT` residency follows death" is **the leading suspect, not a settled conclusion** (end of §2, §10.3).

### 0.1 What would overturn each judgement

Every judgement can be overturned by one measurement; it is written here so the next person knows what to look at.

- **0.1 overturned**: a kernel with `__TEXT` vmsize > 256 MB still passes `ParseKernel`; or this kernel measures
  `__TEXT` vmsize ≠ 12,992,512.
- **0.2 overturned**: a kernel measuring span > 253,388,800 passes :196; or z0/mhi5 span ≠ 129,642,496.
- **0.3 overturned**: a kernel image file > 134,217,728 bytes is still accepted by `ReadFile`; or z0/mhi5
  image ≠ 117,305,344 (16,912,384 B of headroom, the tightest item in this document).
- **0.4 overturned**: a kernel with ≥ 64 segments of vmsize≠0 is accepted.
- **0.6 overturned**: anything in xnu-work found whose input is the `__TEXT` size (rather than page alignment) as an assertion or
  ceiling — beyond grep, read `pmap_bootstrap` and the KTRR-related code.
- **The "boundary hypothesis" as a whole**: needs no extra overturning — §0 has already falsified it item by item; what stays alive is the pool
  channel of §7.1 (a question of "quantity", not "boundary").

## 1. How the firmware got into `__const`

- Build time: `/opt/k60/trees/k60build/wifi/native-mhiboot/PongWifiFirmware.s` (215 B)
  uses `.incbin` to place `PongWifiFirmware.bin` (11,189,974 B) into
  `.section __TEXT,__const`, symbols `_pong_wifi_firmware` / `_pong_wifi_firmware_end`.
- Link time: `patches/wifi/0010` uses `-Wl,-force_load` to pull the whole archive into the kernel
  (the wifi version has two hunks, adding to both `KERNEL_EXTRA_ARCHIVES` and `PLATFORM_ARCHIVES`;
  the main version only has the former — mondrian goes through `PLATFORM_ARCHIVES`, see
  [WIFI-REBUILD-CHECKLIST.md](../../plans/WIFI-REBUILD-CHECKLIST.md) §3 hard difference ①).
- Runtime parsing is in the k60-wifi tree at `drivers/PongWifi/PongWifiPlatform.cpp:554-556`:
  `memcmp(...,"PWF2",4)` → `memcpy(&count,...+4,4)` → entry by entry
  `pong_wifi_firmware+8+i*40` matched by name, rejecting on `off>total||len>total-off`.

**The PWF2 header does not match the actual payload (measured, mhi4 kernel)**: the header declares `count=6`,
but only entry[0] is non-empty (`amss.bin` offset 4096 bytes 5,470,128); entry[1..5]
are all empty. Yet `__const` actually holds 4 real firmware files (byte-identical to
`/mnt/e/k60-work/firmware/qca6490-wifi/`):

| File | bytes | offset within const |
|---|---|---|
| amss.bin | 5,470,128 | 581,632 |
| amss20.bin | 5,296,128 | 6,053,888 |
| m3.bin | 266,684 | 11,472,896 |
| regdb.bin | 24,278 | 11,743,232 |

The four files total 11,057,218 B; the PWF2 region is 11,189,974 B long. The header describing only the first file
means that at runtime, apart from `amss.bin` (and `amss20.bin` renamed when TCSR HW major==2,
PongWifiPlatform.cpp:553), `m3.bin` / `regdb.bin` **cannot be fetched** through the header's empty entries. That has no bearing on the question
"death happens before loading" (parsing only happens inside the worker, after the console gate), but it independently shows this blob's
packaging script and parser are mismatched — fixing the packaging or fixing the parser does not affect this document's residency verdict.

## 2. Segment-level comparison: the only thing that grew is `__TEXT`

payload kernel = the boot.img ramdisk slot `EFI/UniXNU/Payloads/kernel.macho`
(extracted by mtype). 18 `LC_SEGMENT_64`, of which the 15 with vmsize≠0 take part in loading.

| Segment | baseline (thermal-20261114f, alive) | mhi4 (0 bytes) | Delta |
|---|---|---|---|
| `__TEXT` vmaddr | 0xfffffff007004000 | same | — |
| `__TEXT` vmsize | 1,720,320 | **12,992,512** | **+11,272,192 (firmware)** |
| `__DATA_CONST` | 917,504 @0x…71a8000 | 933,888 @0x…7c68000 | +16,384 |
| `__TEXT_EXEC` | 8,355,840 @0x…7288000 | 8,765,440 @0x…7d4c000 | +409,600 |
| `__PRELINK_TEXT` | 7,421,952 @0x…4420000 | same | — |
| `__PLK_TEXT_EXEC` | 22,757,376 @0x…4b34000 | same | — |
| `__DATA` | 1,638,400 | 1,867,776 | +229,376 |
| span (Base→End) | 66,285,568 | 78,327,808 | +12,042,240 |

The key comparison (which overturns the crude phrasing "a big kernel segment"): the **105 MB alive family**
(springboard-20261114c 105,480,192 B, gpu-20261114n 105,476,096 B,
brightness-4 105,500,672 B) has the same `__TEXT` vmsize of 1,720,320 —
all of their size comes from `__DATA` at 52.9 MB. So "the kernel is big" was never the variable;
the variable is precisely "the `__TEXT` read-only segment +11.27 MB".

**But that is not a settled conclusion**: the dead cells supporting "follows death" are only mhi3/mhi4/z0, and all three use the same
blob layout; the C cell of 66 MB + blob + `pong_wifi=0` has never flown. So "__TEXT residency" is the
leading suspect: it is bound both to the blob and to the 12.39 MiB read-only segment size, and this document's static scan only proves
"it hits no load boundary", not "it is unrelated to the death" — the deciding cell is `t2` (§10.3 item 2).

Alignment unchanged: `__TEXT` vmaddr is 0xfffffff007004000 on both sides (kernel base 4 KB
aligned, DarwinBoot.c:194 checks `Base & EFI_PAGE_MASK`);
xnu-work `osfmk/arm64/arm_vm_init.c:2306`'s
`assert(segDATACONSTB == segTEXTB + segSizeTEXT)` still holds on mhi4
(0x7004000 + 12,992,512 = 0x7c68000 = `__DATA_CONST` vmaddr).

## 3. The four hard checks on the DarwinBoot path, one by one against the numbers

Load order (drivers/DarwinBoot22/DarwinBootPkg/Driver/DarwinBoot.c):
`ReadFile` pulls the whole thing into the DXE pool (:558, ceiling `SIZE_128MB`) → `ParseKernel` (:561)
→ read `.adt` for WindowSize (:568/:575/:580) → `AllocateWindow` (:607)
→ segment copy (:627-630) → `FreePool(Image)` (:656).

1. **Per-segment ceiling** (:168): `Segment->Size > WINDOW_SIZE`, i.e. 256 MB.
   `__TEXT` is 12.39 MB, headroom 20.7×. The firmware would have to be 20 times bigger to reach that line.
2. **Span ceiling** (:196): `End - Base > WINDOW_SIZE - SIZE_2MB`, i.e. 254 MB.
   The largest measurement is z0/mhi5's 129.6 MB (mhi4 78.3 MB, the 105 MB family 117.6 MB), headroom 1.96×.
   Note this check measures the **sum of vmsizes**, unrelated to the file size.
3. **Image file ceiling** (:558): `SIZE_128MB`. The largest measurement is z0/mhi5's 117.3 MB
   (mhi4 65.98 MB), headroom 16.1 MiB = 1.14× — the narrowest line in the document, still far from the ceiling.
4. **Segment count** (:160) and **overlap** (:190-191): 15/64; zero pairwise overlaps (§4 arithmetic).

`AllocateWindow` (:420-478) itself only looks at whether the largest
`EfiConventionalMemory` run in the memory map can hold WindowSize — it **does not read the kernel segments**.
The firmware blob's only influence on it is :619's `Used > WindowSize - BLOCK_SIZE`
(Used = kernel span + the 16 KB-aligned sum of args/tree/ramdisk/trustcache), which is far out of reach for a 4.5 GiB window.
The real failure mode of this step is "NO WINDOW" (memory fragmentation); the divergence between its quantitative model and measurement is recorded in
[BOOT-DEATH-BISECT.md](BOOT-DEATH-BISECT.md) §3.3, and this document does not extrapolate it.

## 4. VA layout: a grown `__TEXT` touches nobody

The vmaddr order of the new kcgen is in xnu-work
`osfmk/arm64/arm_vm_init.c:165-181`'s comment
(`__PRELINK_TEXT → __PLK_DATA_CONST → __PLK_TEXT_EXEC → __TEXT → …`).
Measured, both kernels:

- `__PRELINK_TEXT` is always 0xfffffff004420000, `__PLK_TEXT_EXEC` always
  0xfffffff004b34000 — **both sit at low addresses below `__TEXT`** (0x…4xxxxxxx < 0x…7004000).
- `__TEXT` grows from 0x…7004000 toward higher addresses: baseline ends at 0x…71a8000,
  wifi ends at 0x…7c68000. The neighbour toward higher addresses is `__DATA_CONST` (the adjacency assertion, §2),
  not a prelink segment.
- Arithmetic check: 0xfffffff007004000 + 12,992,512 = 0xfffffff007c68000 (=
  `__DATA_CONST` vmaddr); it can never overlap the low prelink segments, so the
  pairwise overlap check at :190-191 passes.

## 5. There is no `__TEXT` size ceiling constant on the XNU side

`grep -rn 'KERNEL_TEXT_MAX\|kPrelinkTextMax\|MAX_KERNEL_TEXT'` across
xnu-work's whole osfmk/pexpert/libsa/bsd tree gives **0 hits**. `arm_vm_init.c` does only three things with
`__TEXT`: take the segment base (:2087 `getsegdatafromheader("__TEXT",
&segSizeTEXT)`), set up read-only page tables (:1415 `arm_vm_page_granular_RNX`, with
`ARM64_GRANULE_ALLOW_BLOCK | ARM64_GRANULE_ALLOW_HINT`), and assert that
`__DATA_CONST` is adjacent (:2306). No size assertion; KTRR locks
`__PRELINK_TEXT` through `__LAST` (comment :165-181), which has nothing to do with whether the firmware lands in `__TEXT`
or elsewhere.

## 6. Discrimination matrix: which line the next image can overturn

This document's answer is "there is no boundary on this path", but "no boundary" does not mean "size is irrelevant" — the pool
channel of §7.1 still exists. Separating the two takes five control cells; only the cells and what each can overturn are listed here, with no schedule.
Cell E has flown (2026-11-15, verdict = silent), the verdict is in §10; the other four cells have not flown.

| Cell | Kernel | `__TEXT` | blob | `pong_wifi` | On-device record | What this cell can overturn |
|---|---|---|---|---|---|---|
| A | 54.2 MB stock (thermal / bt / …) | 1.64 MiB | none | 0 | flown, **alive** | baseline |
| B | 54.8 MB tiny (`t0c` / `t1c`) | 1.82 MiB | 4×23 B placeholder | 0 / 1 | **never flown** | `t1c` alive ⇒ the driver can be present and `pong_wifi=1` is harmless in itself, so the cause of death needs the real blob or something changing in step with it |
| C | 66 MB (`a2`, trial grade, **no** formal rebuild) | 12.39 MiB | 11.19 MB | 0 | **never flown** | C alive ⇒ blob, `__TEXT` size and the 65.9 MB image are all cleared at once (what is left against mhi4 is only `pong_wifi`) |
| D | 117 MB (`mhi5`) | 12.39 MiB | 11.19 MB | 1 | **never flown** | mainly probes `ReadFile`'s 128 MB ceiling and the span, unrelated to a blob boundary problem |
| E | 117 MB (`z0`, formal image, differs from `mhi5` only in `pong_wifi`) | 12.39 MiB | 11.19 MB | 0 | **flown, silent (0 B, `usblog-20261115-135859`; §10)** | driver vs blob: E silent while the 105 MB family is alive ⇒ the blob is pinned down, the driver is cleared; E alive ⇒ the driver is guilty |

How to read it: C is the deciding cell for the "size" question (66 MB + blob + `pong_wifi=0`) — C silent ⇒
the size direction stays alive (but the boundary has been ruled out, leaving only §7.1); C loud ⇒ this document's question is effectively
rejected and the cause of death goes back to the driver's runtime path. **C has never had a formal image**: `a2` is trial grade (P-201, manifest has no series
key), while the formally rebuilt `z0` measures not 66 MB — it is 117,305,344 B, the same size as `mhi5`, with only
`pong_wifi` turned off (§9's measurement table). So E cannot stand in for C: **E silent only proves "the blob (together with the
117 MB layout it sits in) differs fatally from the 105 MB alive family", and proves nothing about the 65.9 MB tier**;
by the same token E alive could not clear size for C either, it clears the driver.

B is C's control cell: B loud and C silent ⇒ the 11.19 MB blob is pinned as the only variable; B silent too ⇒
the cause of death does not need the blob. E is the "driver vs blob" control cell (differs from `mhi5` by only 46 bytes / 8 build
timestamps, see k60-wifi `docs/research/wifi/BOOT-DEATH-SUSPECT.md` §3b): **flown,
verdict = silent** (§10). By that reading, the driver branch is cleared (§10.2: with `pong_wifi=0` the
worker never starts), and the blob / 117 MB layout branch is pinned but not proven — its overturning conditions are written in
§10.3, the deciding cell being `t2`.

## 7. The openings that are still open (this document does not close them)

The cell changes for each opening after `z0` flew are in §10.4; this section keeps the static-verdict text as it was.

1. **DXE pool fragmentation** (:558 → :607 order): 65.9 MB (cell C) or 117.3 MB (cell E)
   goes in as one `AllocatePool` block, and only then is a 4.5–4.75 GiB contiguous window requested. The blob makes the pool occupy
   11.27 MB more, which may change the largest run `AllocateWindow` sees — cell E doubles that pool occupancy
   (117 MB), so it is more likely to hit the pool channel first than cell C; read E's result with that in mind.
   This can only be told apart by the on-device "NO WINDOW" line or by the C1/C2 criteria, statics cannot solve it.
2. **The 105 MB family's success cannot prove 65.9 MB must succeed**: the 105 MB sits in `__DATA`
   (writable, zero-filled on demand), the 65.9 MB excess sits in `__TEXT` (mapped read-only as a whole,
   a different page-table path at :1415). The segment properties differ, statics cannot vouch for each other.
3. **The PWF2 header mismatch** (§1) shows the blob packaging chain has a second author; until header and payload
   agree, any runtime judgement of "firmware loaded successfully" has to check consistency first.

## 8. Evidence list

| Fact | Evidence |
|---|---|
| segment-by-segment table scan (including the 105 MB family) | `E:/k60-work/scratch/refmine/probe-segs.py`, `probe-seg.py`, `probe-allwifi.py` (46 boot.img aggregated) |
| window value per image | `probe-window3.py`: ADT property `darwinboot-memory-size` decoded — thermal/springboard/gpu/base/touch=0x130000000 (4.75 GiB) alive; brightness-4=0x120000000 (4.5 GiB) alive; mhi3=0x130000000 dead; mhi4/mhi5/z0=0x120000000 (z0 judged silent); a2/t1/t1c=0x130000000 not flown |
| `z0` verdict | `judge-z0.sh usblog-20261115-135859 --expect-arg pong_wifi=0` → `wifi-boot-judge: silent (console.log, 0 bytes on disk, capture.json declares 0) [exit 2]`; `RC=2` on both MSYS and WSL; argument self-check manifest `["pong_wifi=0"]` + image bytes `pong_wifi=0 x1` |
| alive attribution (join image sha → evidence) | `probe-join2.py`: thermal adc796b6→usblog-20261115-003922 (232,670 B); springboard 3ada9562→003207; gpu ba783b74→212253; brightness e41eb797→013520 (185,701 B); a2/mhi5/z0/t1/t1c zero hits across the whole library (never flown) |
| firmware inside `__const` matched byte for byte | `probe-const.py` / `probe-const2.py`: all four files identical to `/mnt/e/k60-work/firmware/qca6490-wifi/`; non-zero bytes total 7,030,971 |
| DarwinBoot checks | drivers/DarwinBoot22/DarwinBootPkg/Driver/DarwinBoot.c:160,168,190-191,194-196,558,607,619 |
| no ceiling on the XNU side | xnu-work (`.cache/xnu-work`) grep `KERNEL_TEXT_MAX\|kPrelinkTextMax\|MAX_KERNEL_TEXT` = 0 hits |
| VA layout comment | xnu-work `osfmk/arm64/arm_vm_init.c:165-181` (order), :2087 (segment fetch), :1415 (RNX), :2306 (adjacency assertion) |
| parser | k60-wifi tree drivers/PongWifi/PongWifiPlatform.cpp:553-556 |
| PWF2 mismatch | mhi4 kernel file offset 589,824 header (count=6, entry[0] amss.bin, 1..5 all empty) vs the four files' measured offsets (§1 table) |

Framing note: every "alive / 0 bytes / not flown" in this document comes from joining evidence capture directories with
artefact `boot.json` on image sha256 (`probe-join2.py`), the same source as
[BOOT-DEATH-BISECT.md](BOOT-DEATH-BISECT.md) §3.

ADT framing (from 2026-11-15): main `3ea8d71` wired the identity seed into the board contract —
`board.toml [payload."adt"]` adds `unique_chip_id = "required"`, `build-strict.sh`
forwards `UNIXNU_UNIQUE_CHIP_ID` to the build payload, and newly built ADTs carry
`/chosen/unique-chip-id`. All the window values in the table above come from images **before** 3ea8d71 (their ADT
sha is only comparable within that batch of images); `t2` and later windows must be decoded per image, cannot reuse the table above, and old ADT shas
cannot serve as the property list of a new image.

## 9. Measurement comparison table (every number in this section comes from `mtype`-extracted payload kernels)

`__TEXT` / `__DATA` are segment vmsizes, span is `Kernel.End - Kernel.Base`; `PWF2` and
`Pong MHI` are the number of occurrences of those strings in the kernel image (used to tell whether the blob and the ath11k MHI log
were linked in), `pong_wifi` comes from `kernel_args_requested` in the `build-manifest.json` in the same directory.

| Image | kernel B | `__TEXT` | `__DATA` | span | PWF2 | Pong MHI | `pong_wifi` | On device |
|---|---|---|---|---|---|---|---|---|
| thermal-20261114f | 54,173,696 | 1,720,320 | 1,638,400 | 66,285,568 | 0 | 0 | 0 | **alive** (232,670 B) |
| springboard-20261114c | 105,480,192 | 1,720,320 | 52,920,320 | 117,600,256 | 0 | 0 | 0 | **alive** (220,944 B) |
| gpu-20261114n | 105,476,096 | 1,720,320 | 52,920,320 | 117,583,872 | 0 | 0 | 0 | **alive** (262,275 B) |
| brightness-4 | 105,500,672 | 1,720,320 | 52,920,320 | 117,616,640 | 0 | 0 | 0 | **alive** (185,701 B, 4.5 GiB window) |
| wifi-20261116a2 | 65,978,368 | 12,992,512 | 1,867,776 | 78,327,808 | 2 | **0** | 0 | never flown (trial grade) |
| wifi-20261116mhi4 | 65,978,368 | 12,992,512 | 1,867,776 | 78,327,808 | 2 | 11 | 1 | silent (0 B) |
| wifi-20261116mhi3 | 65,978,368 | 12,992,512 | 1,867,776 | 78,327,808 | 2 | 11 | 1 | silent (0 B) |
| wifi-20261115z0 | 117,305,344 | 12,992,512 | 53,149,696 | 129,642,496 | 2 | 11 | **0** | silent (0 B, `usblog-20261115-135859`; §10) |
| wifi-20261116mhi5 | 117,305,344 | 12,992,512 | 53,149,696 | 129,642,496 | 2 | 11 | 1 | never flown |

Three things read straight off this table (none of them a "conclusion", all overturnable facts):

1. **`z0` is not the 66 MB C cell**: it is 117,305,344 B, with `__DATA` at 53,149,696 in the same league as the 105 MB
   alive family; it is `mhi5`'s twin (differing only in `pong_wifi`). The C cell of §6 (66 MB +
   blob + `pong_wifi=0`) has no formal image to this day, only the trial-grade `a2`. `z0` has flown and is
   silent (§10), so this cell answers "driver vs blob", not "size".
2. **The only difference between `a2` and `mhi4` is `pong_wifi`**: kernel B, `__TEXT`, `__DATA` and
   span are completely identical, and the `Pong MHI` string counts are 0 and 11 (a2 did not link the ath11k MHI log, mhi4 did).
   But `a2` is P-201 trial grade — its manifest has no `series` key, so its identity cannot be re-verified.
3. **The 105 MB alive family's `__TEXT` is identical to the 54 MB baseline's (1,720,320 B)**, all its size
   comes from `__DATA`; the wifi family's `__TEXT` is 12,992,512 B. So "the kernel is big" and "`__TEXT`
   is big" are two things that do not imply each other; the former has been proven harmless by alive samples, the latter is what is unique to the wifi family.

How this table was produced: `mtype -i <boot.img's ramdisk volume> ::EFI/UniXNU/Payloads/kernel.macho`
then decode segments by `LC_SEGMENT_64`; script `E:/k60-work/scratch/refmine/probe-family.py`.
## 10. `z0` verdict: 117 MB layout + blob + `pong_wifi=0` on device (2026-11-15)

Cell E of §6 has flown. This section records the verdict, why it can be read, the three overturning conditions, and the cell changes it brings
to the three openings of §7. The wording follows the Lead's ruling: `__TEXT` residency is **the leading suspect, not a settled conclusion**.

### 10.1 One flight, one verdict

| Item | Value |
|---|---|
| Capture directory | `E:/k60-work/evidence/usblog-20261115-135859` |
| boot.img sha256 | `c2e069f0088a0728e24dbc89338edee2ba9d5f453265d63d42ccb64bc3303728` (container 201,887,744 B; payload kernel 117,305,344 B) |
| Time | 13:59:01.478 → 14:00:27.593, 86.114 s; `capture-events` 13:59:03.230 ready → 14:00:27.272 finished `port-not-observed` |
| console.log | **0 bytes**; `portSeen=false`, `portOpened=false`, `stopReason=fastboot-return` |
| Verdict | `wifi-boot-judge: silent (console.log, 0 bytes on disk, capture.json declares 0) [exit 2]` |
| Argument self-check | manifest `kernel_args_requested = ["pong_wifi=0"]`; image bytes `pong_wifi=0 x1` (both checks pass, not a trial that forgot to pass the argument) |

The death signature is field-for-field identical to mhi3 (`usblog-20261115-002804`, 86.746 s) / mhi4
(`usblog-20261115-002243`, 86.758 s): the same `port-not-observed`, the same `returnedToFastboot`,
the same `fastboot-return`. The judger gives `silent` / `RC=2` on both MSYS and WSL
(`judge-z0.sh`'s helper path now resolves relative to the script itself plus candidate-root
probing, and exits 4 refusing to judge when it cannot find one, never reading it as silent).

### 10.2 This empty reading can be read

With `pong_wifi=0` the driver **returns on purpose**: `pong_wifi_start_optional()` in
`patches/wifi/0001-drivers-PongWifi-vendor-
zizhan-087416a.patch:1939-1946` first calls
`PE_parse_boot_argn("pong_wifi", &enabled, sizeof enabled)`, and when `enabled != 1` it
`return`s, so the worker (PWF2 parsing / MHI / RSC voting) never calls `kernel_thread_start`. Therefore:

- all markers at 0 (`PongWifi:` 0, `held back by k60_wifi_stage` 0, `Pong MHI` 0) is the **expected reading** for
  "the driver did not execute", not "the driver was not linked in" — §1 has already shown the blob and the parser
  are both in the image.
- this cell differs from `mhi5` by the single switch `pong_wifi` (same series, same blob, same 117 MB layout,
  46 bytes / 8 build timestamps apart); it differs from mhi4 in both the layout (117 vs 66 MB) and the switch.
- so this cell can cleanly answer "is the driver runtime path the cause of death": **no**. What it cannot answer is
  written in §10.3.

### 10.3 Three overturning conditions

1. **Overturn "117 MB layout + blob is fatal"**: any image with 117 MB / `__TEXT` = 12,992,512 /
   `pong_wifi=0` reaching userland (even just one `SpringBoard` line) ⇒ this reading is void, and the
   difference must fall on the window, the pool or args.
2. **Overturn "`__TEXT` residency is the cause of death"**: `t2` (blob moved out of `__TEXT`, everything else unchanged) still
   silent ⇒ residency location is not the reason, and death falls back to a difference outside the driver; `t2` alive ⇒ residency location is
   pinned down. This is the deciding cell for "leading suspect", not a conclusion this document has proven.
3. **Overturn "the blob is the variable"**: 66 MB + blob + `pong_wifi=0` (§6's C cell, formal image)
   reaches userland while `z0` is silent ⇒ the cause of death falls on the 117 MB layout (`__DATA` / span / pool), and the blob
   itself is cleared.

None of the three involves a static quantity: they are all sentences one more flight can falsify, needing no new code.

### 10.4 Cell updates for the three openings of §7

1. **DXE pool fragmentation (§7.1) — downgraded, not closed**. `z0` puts 117.3 MB into the pool in one block,
   double cell C, with a 4.5 GiB window (about 223 MiB headroom), and is still silent; while mhi4 (65.9 MB,
   the same window) is silent too. The two cells differ by about 51 MB of pool occupancy with the same result, so pool occupancy
   itself did not push the 4.5 GiB window over the line. **But**: a 0-byte console has no `NO WINDOW`
   line to read, so how far `AllocateWindow` actually got is still a static blank, which is why this is only a downgrade.
2. **The 105 MB family cannot prove the converse (§7.2) — upgraded to the strongest control set**. `z0`'s `__DATA`
   at 53,149,696 is in the same league as brightness-4's 52,920,320; the difference is `__TEXT`'s 11.27 MB
   and the args; under the same 4.5 GiB window the 105 MB family is alive and the 117 MB `z0` is dead. Window and
   pool explanations are both weakened at once, and `__TEXT` residency becomes the only difference still standing.
3. **PWF2 header mismatch (§7.3) — unaffected**. With `pong_wifi=0` the parser does not run; this item
   is still pending for `t2` (or any `pong_wifi=1` flight).
