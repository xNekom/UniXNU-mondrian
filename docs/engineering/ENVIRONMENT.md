# Authoritative table of environment facts (everything the user has repeated, all here, stop asking)

> **This document is the only authoritative source.** For any environment question, look here first.
> Every time the user repeats something = a process defect → it must be added here.
> Last updated: 2026-11-10

---

## 1. The phone (K60 / mondrian)

| Item | Value |
|---|---|
| Serial number | **`6033dbec`** |
| fastboot device name | `6033dbec  fastboot` |
| **ADB state can switch to fastboot** | ✅ **`adb reboot bootloader` goes straight in, no manual long-press** |
| Serial port (captures kernel log) | **COM5** (USB side), baud rate per boot-and-capture.ps1 |
| Auto reset | `k60_selftest_reboot=300` — **deliberate**, returns to fastboot by itself after 300 seconds, for the automated debug loop |
| Force power off | hold power 10 seconds (only when neither ADB nor fastboot is available) |

### State-transition matrix (probe liveness against this before every operation)

```bash
# 1) fastboot?
fastboot devices
# 2) not there → try adb
adb devices
# 3) in adb → switch to fastboot (preferred!)
adb reboot bootloader && sleep 8 && fastboot devices
# 4) neither → only then ask the user to hold power for 10 seconds
```

**Automated debug loop** (the 300s reset is the core):
```
fastboot boot <img> → capture 300s of serial → the kernel goes back to fastboot by itself → flash the next image
```

---

## 1b. git push must happen on the Windows side (important)

| Item | Fact |
|---|---|
| **git inside WSL** | **no GitHub credentials** → push hangs silently waiting for a password and never returns |
| **git on Windows** | ✅ `gh auth git-credential` + credential manager, push works |
| push command | `Set-Location '<repo>'; $env:GIT_TERMINAL_PROMPT='0'; git push --force --progress origin main` |
| Diagnosis | `ls-remote` is a GET (passes), `push` is a POST (needs auth) → **the first returns instantly, the second hangs = authentication problem** |

**WSL does only fetch / build / flash. Push always on the Windows side.**

## 2. The Mac (builds userland / GPU userland)

| Item | Value |
|---|---|
| Address | **`<user>@<mac-host>`** |
| Password | **`<password>`** |
| macOS | 26.7.3 |
| **CommandLineTools only, no full Xcode** | ⚠️ **`xcrun --sdk iphoneos` fails** |
| Available SDK | only `MacOSX*.sdk` (no iPhoneOS SDK) |
| clang | `/Library/Developer/CommandLineTools/usr/bin/clang` |
| Build directory | `~/k60-build` (contains metal2vulkan, metal2vulkan-k60, mesa-k60, drivers, patches, scripts, tools, out) |
| Home directory | `/Users/emilelu` |

### Using SSH

```bash
SSH="sshpass -p <password> ssh -o StrictHostKeyChecking=no <user>@<mac-host>"
$SSH 'command'
sshpass -p <password> scp -o StrictHostKeyChecking=no <local> <user>@<mac-host>:~/
```

### ⚠️ The iPhoneOS SDK is on the Mac, outside the standard location (important, stop looking)

```
/Users/emilelu/ios-sdk/iPhoneOS16.5.sdk        ← the real path, complete and usable
```

| Item | Fact |
|---|---|
| **SDK path** | **`/Users/emilelu/ios-sdk/iPhoneOS16.5.sdk`** |
| Completeness | ✅ has `SDKSettings.plist`, `usr/lib/*.tbd`, `System/`, `Developer/` |
| **`xcrun --sdk iphoneos`** | ❌ **cannot find it** (the SDK is not under `/Library/Developer/CommandLineTools/SDKs/`) |
| **Correct usage** | **you must pass `-isysroot /Users/emilelu/ios-sdk/iPhoneOS16.5.sdk` explicitly** |
| Xcode | not installed (and not needed; this SDK is enough to build userland) |

**Do not conclude "the Mac has no SDK" just because `xcrun --sdk iphoneos` fails** —
it sits at a custom path and `xcrun` only searches the standard directories.

### The correct command to build init (with this SDK)

```bash
SSH="sshpass -p <password> ssh -o StrictHostKeyChecking=no <user>@<mac-host>"
SDK=/Users/emilelu/ios-sdk/iPhoneOS16.5.sdk

$SSH "cd ~/k60-ul/userland && \
clang -target arm64-apple-ios16.6.1 -isysroot \"$SDK\" \
  -Os -static -nostdlib -ffreestanding \
  -fno-stack-protector -fno-stack-check -fno-builtin -Wall -Wextra \
  -Ilibmini -Wl,-e,_start \
  -Wl,-pagezero_size,0x100000000 -Wl,-no_fixup_chains \
  libmini/start.S libmini/mini.c init.c -o /tmp/init.new"
```

**Acceptance criteria (must be checked, see P-94/P-95)**:
```bash
python3 -c "
import struct
d=open('/tmp/init.new','rb').read()
print('ncmds=%d sizeofcmds=%d size=%d' % (
    struct.unpack_from('<I',d,16)[0],
    struct.unpack_from('<I',d,20)[0], len(d)))"
# the build artefact (unsigned) must be  ncmds=9  sizeofcmds=1088  size=34704
```

---

### Old content: building init on the Mac (no iPhoneOS SDK needed)

Because it is `-nostdlib -ffreestanding` with its own syscalls, **it compiles without the SDK**:

```bash
cd ~/k60-ul/userland
clang -target arm64-apple-ios16.6.1 \
  -Os -static -nostdlib -ffreestanding \
  -fno-stack-protector -fno-stack-check -fno-builtin -Wall -Wextra \
  -Ilibmini -Wl,-e,_start \
  -Wl,-pagezero_size,0x100000000 -Wl,-no_fixup_chains \
  libmini/start.S libmini/mini.c init.c -o /tmp/init.new
# there will be one sysroot warning, that is normal
codesign --force --sign - --pagesize 4096 \
  --entitlements init-entitlements.plist /tmp/init.new
```

The artefact is about **53,728 bytes** (after signing), Mach-O arm64.

---

## 3. WSL (the main build environment)

| Item | Value |
|---|---|
| Distro data | `<android-sdk>\wsl` (ubuntu 24.04 vhdx) |
| **The gateway changes** | historic value `172.27.64.1` / now `198.18.0.2` → **a hard-coded git proxy stops working** |
| DNS | `github.com` → `198.18.0.150` (hijacked by the proxy software's fake-ip) |

### git proxy (HR-41)

```bash
# symptom: Proxy CONNECT aborted
# fix: clear the wrong proxy, a direct connection was measured to work
git config --global --unset http.proxy
git config --global --unset https.proxy
# or run <workspace>/scripts/fix-git-proxy.sh to probe it automatically
```

### Important paths inside WSL

| Path | Contents |
|---|---|
| `/opt/k60/trees` | build trees (`k60build` lives here) |
| `/opt/unixnu-linux` | Xcode/LLVM toolchain copy |
| `/root/linux-apfs-rw` | APFS driver (git repository) |
| `/home/emilelu/k60-work` | WSL-side working directory |
| `<workspace>` | **main workspace** (Windows E: drive) |

---

## 4. Build and flash flow

| Step | Command/script |
|---|---|
| Build the kernel | `<workspace>/scratch/buildv15.sh` (≈200 seconds) |
| Pack the image | `<workspace>/scratch/packv15.sh` |
| Flash + capture log | `<workspace>\usb-a-stage\scripts\boot-and-capture.ps1` |
| Build tree output | `/opt/k60/trees/k60build/out-baseline/mondrian/ipados-16.6.1-20G81/mondrian/` |
| Image output | `<workspace>\usb-a-stage\out\boot-v15-20261108.img` |

### Background build (to avoid a timeout)

```bash
setsid nohup bash /tmp/bNNNNN.sh > /tmp/bNNNNN.out 2>&1 < /dev/null &
```

### Acceptance standard

```
patches applied: 211    ← patch count
BUILD OK
kernel.macho sha256 <hash>
```

---

## 5. Repository locations (details in REPO-INVENTORY.md)

| Location | Repositories |
|---|---|
| `E:\hackios` | 15 |
| `<workspace>\references` | 23 |
| `<workspace>\forks-review` | 3 |
| `<android-sdk>\k60-ios` | 6 |
| WSL `/root` | 1 |
| **Total** | **48** |

**Main repository**: `<repo>` (branch `fix/k60-measured-high-window`)

---

## 6. External reference sources

| Source | Purpose |
|---|---|
| `<workspace>\UniXNU-zizhan` | **same-SoC SM8475 superset, first-priority reference** |
| `<workspace>\references\yibiya-upstream` | fork, `upstream-fix` branch (adoption analysis in YIBIYA-PICK.md) |
| `<workspace>\impl\touch-protocol\refs\` | **complete official Goodix BerlinD driver source** |
| `<workspace>\references\ruby-bringup` | GT9916R touch (same chip as the K60) |

---

## 7. Hard facts the user has repeated and you must remember

1. **K60 = SM8475**, same SoC as zizhan, same touch chip GT9916R as ruby
2. **zizhan touch is ST FTS, not Goodix** — only the bus/power is a reference, use ruby for the protocol layer
3. **The 300-second auto reset is the automated debug design, do not turn it off**
4. **An ADB state can `adb reboot bootloader`**
5. **The Mac is reachable over SSH** (credentials above), used to build userland/GPU userland
6. **The WSL gateway changes**, so the git proxy must be probed dynamically
7. **This repository's `yibiya/UniXNU-mondrian` is the fork reference source**, cherry-pick from it regularly
8. **Pull every repository to latest before starting work** (a scheduled task already runs twice a day)
