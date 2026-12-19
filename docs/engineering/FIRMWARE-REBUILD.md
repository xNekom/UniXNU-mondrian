# Firmware volume (FD) rebuild manual

The firmware volume is the part of the 3 MiB that `fastboot boot` packs into the boot image kernel
slot: a 112 B shim + the 3,145,728 B UEFI firmware volume + one bare DTB. It decides everything on
the UEFI side — whether it can find the payload, how the ADT is written, whether there are drivers
beyond the vendor AO ones. This document only covers **how to rebuild, how to judge whether a
rebuilt volume is usable**, and where the 2026-11-12 entry "the rebuilt volume cannot find the
payload" (P-154) stands now.

## 1. Who builds it

- Entry point: the firmware step of `unixnu build` (framework repo `scripts/unixnu/cli.py:63`),
  implemented in `scripts/unixnu/firmware.py`.
- Configuration: the `[firmware]` section of this repo's `board.toml` —
  `dsc = "Platforms/Xiaomi/mondrianPkg/mondrian.dsc"`, output
  `fd = "Build/mondrianPkg/{target}_CLANGPDB/FV/SILICIUM_UEFI.fd"`, `packages`,
  `[firmware.defines]` (`DEVICE_MODEL` / `ENABLE_SECUREBOOT` / `MEMORY_PROTECTION` / `SHIP_MODE` /
  `BUILDID_STRING`).
- Command shape (`firmware.py:60-80`): `build -p <dsc> -a AARCH64 -b <target> -t CLANGPDB -n <jobs>`
  plus `-D FD_BASE=… -D FD_SIZE=… -D FD_BLOCKS=…` and every entry of `[firmware.defines]`,
  `WORKSPACE=<uefi checkout>`, `PACKAGES_PATH=<colon list of the joined packages>`,
  `CONF_PATH=<work>/edk2-conf`.
- `board.toml`'s `[firmware].patches` lists five K60 fix patches, applied during the build and
  reversed in `firmware.py`'s `finally`. They live under the uefi repo's `Resources/MuPatches/`, are
  already tracked by `origin/main`, and each one passes `git apply --check` against pin `6f805f2`.
- **The sixth fix (`AsmMacroLib` segment naming) is not here**: upstream solved it differently in
  `6f805f2` (an `#ifdef __ELF__` branch, `.text$ ## Name` on the PE side), so the old patch no
  longer applies.

### 1.1 `Mu_Basecore` must sit on the pin the repo records (P-217)

`Mu_Basecore` is a **nested repo**: the main repo only records a gitlink, but the build reads the
current contents of the working tree. Before 2026-11-16 that working tree sat on a commit, `3d2a9fa`,
that **exists only on this machine**, while the comment in `board.toml` claimed the recorded pin
`6f805f2` already contained those six fixes and that `3d2a9fa` was its ancestor. Neither statement
holds:

- `git merge-base 3d2a9fa 6f805f2` returns empty — the two histories share no ancestor;
- `3d2a9fa`'s parent is `3c9c7b2` (`[DROP on REBASE]`), which is on no remote branch;
- of the 11 files, only `AsmMacroLib.h` is fixed on `6f805f2` (and fixed a different way); the other
  10 are in their original state.

The consequence: local builds kept succeeding (the working tree really did carry those fixes), but
**a clean clone builds a broken firmware volume**.

Current state (fixed): the working tree is switched to `6f805f2` and the five fixes are applied by
`[firmware].patches` instead. It has been verified that "pin + five patches" is **byte-for-byte
identical** to 10 of `3d2a9fa`'s 11 files, the only difference being `AsmMacroLib.h`, which upstream
had already fixed itself. The gate `scripts/check-basecore-pin.py` (P-217) pins down three things:
the working tree HEAD must equal the recorded pin, every `[firmware].patches` entry must exist and
apply, and if the working tree deliberately diverges it must be written down in this file.

## 2. It is **not** deterministic (same source must not mean same bytes)

`firmware.py:85` does pin `SOURCE_DATE_EPOCH` to the time of the uefi repo's last commit
(`git -C <uefi> log -1 --format=%ct`), but that only affects the fields that actually use it
(`__DATE__`/`__TIME__`, the PE header timestamp). **It does not affect the CodeView build-id LLD
derives on its own**, and the firmware volume is compressed, so one GUID changing rewrites the whole
compressed section.

Measured 2026-11-16 02:31–02:47 (same checkout, same pin, no uncommitted changes):

| run | `SOURCE_DATE_EPOCH` | FD sha256 (first 12) |
| --- | --- | --- |
| baseline (verified on device) | natural value | `4bbe76017eb4` |
| rebuild 1 | natural value | `ce12d145a71e` |
| rebuild 2 | explicitly pinned `1794541119` | `77ad2474a468` |
| rebuild 3 | natural value | `9f20de15388a` |

Byte-by-byte diff of `4bbe7601` against `ce12d145`: same size 3,145,728 B, **453,604 B differ across
1,739 disjoint runs**, first difference `0xc8b8`, last `0x8dbce`. The first difference is a CodeView
record — both sides carry `RSDS` + a 16-byte build-id, but the GUIDs differ
(`c61b6000b5826a234c4c44205044422e` vs `0b5c83d97f72b6714c4c44205044422e`, the last 8 bytes
`4c4c44205044422e` = `"LLD PDB."` being identical).

Two consequences, written here so they are not repeated (P-216):

1. **A FD's sha256 is not "identity", it is "the identifier of this one build".** Any inference of
   the form "the two volumes hash differently ⇒ the source differs" is wrong.
2. **The only way to judge whether a rebuilt volume is usable is on device.** See §5 step 4.

## 3. Volumes that exist in the field

| sha256 (first 12) | size | appears in | verdict |
| --- | --- | --- | --- |
| `cf4485712c29` | 3,145,728 B | almost every image after 2026-11-12 (`/mnt/e/k60-work/artifacts/old-fd-cf448571.fd`, the default archive for `--fd`) | verified: finds the payload |
| `4bbe7601 7eb4` | 3,145,728 B | `audio-probe-20261114j` / `-k` / `20261115l` / `-m` | a rebuilt volume; j/k reached SpringBoard on device |
| `9f20de15388a` | 3,145,728 B | `fdtest-20261116a` (`/mnt/e/k60-work/artifacts/fd/fresh-9f20de15388a.fd`) | rebuilt from the current pin, **on device it reached SpringBoard 129** |

The third row is the closing evidence for P-154: same payload (`fbc87102…`), only the FD swapped,
`boot.img` repacked as `51d20538…`, on device `E:\k60-work\evidence\usblog-20261116-025525`: 3384
lines / 230,107 B / SpringBoard 129 / `Early boot complete` 1 time / `K60DATA mounted` 1 time / panic
markers 0 / `menu:` and `config: no boot entry` **0 times**.

## 4. P-154 is closed

P-154 records the 2026-11-12 measurement: the rebuilt volume reported
`UNIXNU: config: no boot entry found` / `menu: default 0 'exit'`, i.e. the UEFI side did not find
`unixnu.toml` in the payload. Nobody knew why at the time, so the workaround "archive
`bootimg --fd /tmp/old-fd-cf448571.fd`" was established.

P-176 found the root cause: `[firmware].packages` put `{tree}/package` before
`{uefi}/Platforms/Xiaomi`, so EDK II compiled the stale `UniXNUPkg` from the framework, and the
`UniXNURamDiskDxe` it carries does not publish the initrd as a filesystem — the payload naturally
could not reach it. `board.toml:66-75` now has the fixed order.

**The single-variable on-device run of 2026-11-16 closes it** (§3 third row): a volume rebuilt from
the current pin finds the payload and reaches the desktop. So `--fd` no longer needs to point at an
archived volume; `build-strict.sh` can use a rebuilt volume, and the manifest's `components.fd` only
answers "which build's volume does this image carry", not "is it the same firmware".

Exactly which step the old failing volumes differed at can no longer be verified — no copy of the
original failing volume survives, and `4bbe7601`'s first appearance (11-13 15:08:56) predates the
P-176 fix (15:13:07) by about four minutes. Stop treating this as an open case.

## 5. How to do the next rebuild (experiment protocol)

1. Record the baseline: `git -C /mnt/e/hackios/uefi-mondrian rev-parse HEAD`, the `[firmware]`
   section of `board.toml`, the edk2 checkout path and version.
2. `unixnu build` (with the firmware step) → get `SILICIUM_UEFI.fd`, `sha256sum` it, and archive a
   copy to `/mnt/e/k60-work/artifacts/fd/<tag>-<first 12>.fd`.
3. Pack with a **payload known to boot**: `unixnu bootimg --kernel <payload> --fd <new FD> --out <img>`,
   and run it through `scripts/check-image-args.py` and `scripts/verify-boot-image.py` as well.
4. On device, two criteria: the console shows `Early boot complete` (the payload was found and the
   kernel came up), and the SpringBoard line count is ≥ 100. If either fails, "the volume is
   unusable": keep the raw `menu:` and `config:` lines.
5. Order of discrimination on failure: first check whether
   `UNIXNU: config: no boot entry found` appears (payload lookup failed, the P-176 family), then check
   whether `UniXNURamDiskDxe` printed its initrd trace line — comparing that one line between two
   volumes with `strings` is the fastest knife for this job.

Once step 4 passes, `build-strict.sh --fd` can use the rebuilt volume (P-154 was closed on
2026-11-16). `components.fd` still records the hash of every run — but per §2 it is only "the
identifier of this one build", not a comparable identity.

## 6. Why this matters now

- **The modem carrier** (cellular line): the modem image is 27 files, 109,060,761 B copied, and does
  not fit in the payload. The capacity table below is measured (`[payload] size_mib`,
  `build-manifest.json`'s `kernel_bytes`, `gen-modem-table.py`'s `bytes-copied`):

  Measured inside the volume (`mdir`, not arithmetic): payload 201,326,592 B, of which `kernel.macho`
  105,508,864 B + `kernel.macho.adt` 16,056 B + `unixnu.toml` 966 B, leaving **94,990,336 B**; the 27
  files are 109,060,761 B raw and need **109,105,152 B** once aligned to FAT 4 KiB clusters (pad
  44,391), a **shortfall of 14,114,816 B**. Packed in manifest order it overflows at the 21st file,
  `modem.b23`; it and the 7 files after it have nowhere to land.

  | payload capacity | kernel 129 MB | kernel 66 MB | note |
  |---|---|---|---|
  | 192 MiB = 201,326,592 B (current) | **short 43,501,040 B** | 91,765,264 B free | cannot fit the 129 MB kernel tier |
  | 256 MiB = 268,435,456 B | 23,607,824 B free | 89,668,112 B free | see the hard ceiling below |

  256 MiB is a **hard ceiling**, not a number picked at random:
  `Platforms/Xiaomi/DarwinBootPkg/Driver/PackedRamdisk.h:16` is
  `if ((InputSize > SIZE_256MB) || …) { return FALSE; }`, i.e. once the ramdisk exceeds 256 MiB
  `RamdiskLayout()` refuses outright and `DarwinBoot.c:675` immediately does `goto Fail`. So "raise
  the payload to 256 MiB" is viable but leaves only 23.6 MB of headroom (and the kernel keeps
  growing), so it **cannot be the long-term plan**.

  **The cost of the four ways out** (measured on the cellular line 2026-11-16,
  `15-FIRMWARE-CARRIER-LOADER.md` §1.7):

  - **A grow the payload**: 208 MiB is the smallest whole tier that fits (free 111,767,552, +2,662,400
    left over); the cost is boot.img 201,887,744→218,664,960, ABL headroom 37.6 MB→**20.8 MB**.
    205 MiB is 472 KiB short and does not fit. The ABL lower wall `0xA8300000` is unchanged.
  - **B compile it into the kernel**: **no**. It is not a segment span problem, it is the
    `ReadFile (Root, Request->KernelPath, SIZE_128MB, …)` ceiling at `DarwinBoot.c:699`: kernel
    105,524,920 + 27 files 109,060,761 = 214,585,681, over the ceiling by 80,367,953; even
    whole-window xz compression gives 154,571,836, still over by 20,354,108. **This 128 MiB ceiling
    is hit before the 254 MiB segment span, and it is the general ceiling for the "embed in the
    kernel" route on the whole K60** (embedding the GPU addon hits the same wall).
  - **C read it from elsewhere**: **no**. The firmware side has no block device stack — `UfsDxe`
    appears only in `Silicon/Samsung/SamsungPkg/SamsungPkg.dsc.inc:64`, and `mondrian.dsc:35` only
    includes PalimaPkg; what exists is DiskIoDxe/PartitionDxe/FatPkg/EnglishDxe (`DXE.inc:26-29`) +
    RamPartitionDxe (`:6`) + UniXNURamDiskDxe (`:33`), which cannot attach to `modem_a`
    (`/dev/block/sde7`, 380 MiB). The kernel cannot read it on its behalf either (`hostRead4k` is
    static).
  - **D compress it into the payload**: 48,591,795 B after lzma (ratio 0.446), +46,398,541 left
    under 192 MiB, **no change to ABL, no change to boot.img size**. The precondition is that EDK2's
    `LzmaUefiDecompress` can decompress straight to the target physical address inside the window
    (otherwise it needs a 39 MiB contiguous bounce buffer, which 192 MiB does not have); largest
    single file `modem.b23` at 40,935,488 B. Gates A3/A4 must become "decompressed size == segment
    table bytes".

  **Current decision: verify D first; if it does not verify, go with A-208.** The reason for D is
  that A-208 eats the ABL safety margin (37.6→20.8 MB), and the GPU addon (51 MB) or audio may need
  that headroom later.

  Either way, A or D, the modem carrier must be placed by the firmware at a fixed physical address
  and published as `/chosen/memory-map/K60ModemImage`. That matches the conclusion of the cellular
  line's `15-FIRMWARE-CARRIER-LOADER.md`; the difference is that there are now capacity numbers.
- **ADSP already uses a kernel-embedded blob** (0620 + `--adsp-blob`, 23,506,184 B), so it does
  **not** depend on this route; that also shows "embed in the kernel" is a workable approach, it just
  does not fit the modem on capacity.
- **Firmware-side tracing for BT / wifi**: one line in the firmware is far cheaper than a round of
  guessing in the kernel.

## 7. One hard constraint: DarwinBoot only recognises fixed property names

The scanner in `Platforms/Xiaomi/DarwinBootPkg/Driver/DarwinBoot.c:225-300` only recognises these
names under `/chosen` and `/chosen/memory-map`: `name`, `RAMDisk`, `PackedRAMDisk`,
`darwinboot-memory-ranges`, `pong-allocatable-ram`, `pong-audio-dma`, `TrustCache`,
`darwinboot-memory-size`. It is **not** a generic copier that moves every property under memory-map
into the ADT.

So any new property (for example `K60ModemImage`) must change three places at once: the producer
(firmware/DXE), the DarwinBoot scanner (recording the value into the ADT), and the consumer (kernel).
Miss one and you get the shape "the firmware published it, the ADT does not have it, the kernel says
there is no carrier", which is exactly the pitfall P-197 taught once already (GpuAddon permanently
all zero).

## 7.1 Two hard facts about wiring a library into the firmware (measured 2026-11-16)

While wiring in `ImageCarrierLib` (the read-only half of the modem carrier) two things came up, and
both make you think the change took effect:

1. **A line in the DSC's `[LibraryClasses]` alone compiles nothing in EDK2.** It only builds a
   library that some component links. After the first rebuild the FD size did not change by a byte
   and not even the `Build/…/AARCH64/DarwinBootPkg/Library/ImageCarrierLib/` object directory
   existed — "the config changed" and "the code compiled" are two different things. It has to be
   referenced from some `.inf`'s `[LibraryClasses]`.
2. **`DarwinBootPkg` has no `.dec` file**, so `#include <Library/ImageCarrierLib.h>` has no include
   path to resolve against and reports `fatal error: 'Library/ImageCarrierLib.h' file not found`.
   The library's own header must be included with quotes (`#include "ImageCarrierLib.h"`).

Verification: `ImageCarrierLib.obj` came out at 29,036 B, the FD was still exactly 3,145,728 B, and
an image packed with this volume flew on the real device to SpringBoard 128 / `Early boot complete` /
`K60DATA mounted` / panic 0 / `no boot entry` 0 times (`usblog-20261116-052044`). **"A library linked
into the firmware with no call site does not change boot" is therefore a measured conclusion.**

## 8. Related pitfalls

- **P-154**: the rebuilt volume cannot find the payload (**closed**: the root cause was P-176's
  package order, verified on device with `9f20de15388a`).
- **P-176**: the `[firmware].packages` order made EDK II compile the stale `UniXNUPkg`.
- **P-197**: the firmware has no GpuAddon loader, so `/chosen/memory-map/GpuAddon` is permanently all
  zero — the "let the firmware carry it" assumption cannot hold without a loader.
