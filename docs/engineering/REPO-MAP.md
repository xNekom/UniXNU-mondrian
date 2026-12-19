# Repository and directory registry

> Why this table exists: context compaction loses the paths remembered in a session, and then you go looking for files in the wrong
> place, edit the wrong copy, or practise "version control" on a directory that is not a git repository.
> This table is an address book. It does not depend on the memory of any one conversation.
>
> Last verified: 2026-11-12

---

## 1. The three component repositories (we maintain these)

| component | repository path | remote | path used at build time |
|---|---|---|---|
| device repository | `E:\hackios\UniXNU-mondrian` | `Emilelu/UniXNU-mondrian` | source; `/opt/k60/trees/usb-cdc-mainline/device` is its mirror |
| framework / `unixnu` CLI | `E:\hackios\UniXNU` | `UniXNU/UniXNU` | **`/opt/k60/trees/k60build`** is the runtime copy (**not** a git repository)|
| UEFI firmware | `E:\hackios\uefi-mondrian` | `Emilelu/uefi-mondrian` | same path, built directly |

**The key difference**: `/opt/k60/trees/k60build` is a **copy** of `E:\hackios\UniXNU`, with no `.git`.
Every `./unixnu ...` command runs in that copy, but it is not the source of truth under version control.
Changing the copy without changing the repository = drift (see iron rule 5, P-148).

---

## 2. yibiya's reference mirrors (read-only, followed automatically)

| mirror | corresponding remote | branches |
|---|---|---|
| `/mnt/e/k60-work/references/yibiya-upstream` | `yibiya/UniXNU-mondrian` | 8 |
| `/mnt/e/k60-work/references/yibiya-unixnu-upstream` | `yibiya/UniXNU` | 4 |
| `/mnt/e/k60-work/references/yibiya-uefi-upstream` | `yibiya/uefi-mondrian` | 1 |

`scripts/track-upstream-branches.py` follows all branches of these three every hour,
storing the state in `/mnt/e/k60-work/.upstream-branches.json`.

---

## 3. Build input and workspace

| purpose | path | note |
|---|---|---|
| build input (device)| `/opt/k60/trees/usb-cdc-mainline/device` | mirror of `E:\hackios\UniXNU-mondrian`, synced one way by `scripts/sync-device-input.py` |
| build tree (framework copy)| `/opt/k60/trees/k60build` | copy of `E:\hackios\UniXNU`, **no .git** |
| build output | `/opt/k60/trees/k60build/out-baseline/mondrian/ipados-16.6.1-20G81/mondrian` | kernel / payload / device-tree all live here |
| image artefacts | `/mnt/e/k60-work/usb-a-stage/out` | `boot-*.img`, `keep-*.img` |
| serial log evidence | `/mnt/e/k60-work/evidence/usblog-*` | one directory per `boot-and-capture.ps1` run |
| scratch | `/mnt/e/k60-work/scratch` | **drafts only**; anything that works moves into the repository in the same turn |
| upstream mirror root | `/mnt/e/k60-work/references` | all `*-upstream` reference mirrors |

---

## 4. Which DTB you must use when building an image

```
✅ the kernel DTB (ours):
   /opt/k60/trees/k60build/out-baseline/mondrian/ipados-16.6.1-20G81/mondrian/device-tree/hardware.dtb
   ~2,925 B

❌ do not use (UEFI's full DTB, 480 KB, it stops the image from booting):
   E:\hackios\uefi-mondrian\Platforms\Xiaomi\mondrianPkg\FdtBlob\sm8475-xiaomi-mondrian.dtb
```

**Criterion**: the DTB passed to `./unixnu bootimg --dtb` ends up as the tail of the kernel area inside boot.img.
gunzip the kernel area of the two images and compare tail lengths; a difference of a few hundred KB means the wrong file was passed (P-149).

---

## 5. Firmware volume

```
E:\hackios\uefi-mondrian\Build\mondrianPkg\DEBUG_CLANGPDB\FV\SILICIUM_UEFI.fd
3,145,728 B (fixed at 3 MiB, [uefi_fd] size in board.toml enforces it)
last build: 2026-11-02 18:04
```

`unixnu build firmware` checks that it is exactly `size` bytes and errors out otherwise.

---

## 6. Flashing and capturing logs

```powershell
# flash and capture (official script, reopens the serial port to catch the panic)
E:\k60-work\usb-a-stage\scripts\boot-and-capture.ps1 -Image <img> -Seconds 140 -ReopenSeconds 100

# enter fastboot
wsl -u root -e bash -c "cd /mnt/e/hackios/UniXNU-mondrian && bash scripts/k60-device.sh bootloader"

# flash only, no capture
wsl -u root -e bash -c "cd /mnt/e/hackios/UniXNU-mondrian && bash scripts/k60-device.sh boot <img>"
```

The serial port is **COM5** (USB CDC-ACM, VID_1209). Resetting back to fastboot = panic (`k60_panic_reset=1`).
