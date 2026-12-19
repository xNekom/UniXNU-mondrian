# Reusable tools master list (HR-49: log a tool when you find it, do not wait for the user to remind you)

> **Two scripts directories, do not mix them up:**
> - `<workspace>/scripts/` — locally added tools (inject-payload-files, sync-all-repos, fix-git-proxy)
> - `<repo>\scripts\` — **in-repo** tools (build-pong-*, data2g-*, reshuangroot, audit-*)

> How to use: before doing something, search this list for a tool; do not reinvent the wheel or run `find` over the whole disk.

---

## 1. Images / filesystems

| tool | path | purpose | usage example |
|---|---|---|---|
| **mcopy / mdir / mmd** | built in (mtools) | **read and write a FAT image without mounting it** | `mcopy -o -i payload.img file "::/DIR/file"` |
| minfo | same as above | check FAT free space | `minfo -i payload.img ::` |
| **apfsck** | `/usr/sbin/apfsck` | APFS volume check | `apfsck -q image.img` |
| **linux-apfs-rw** | `/root/linux-apfs-rw/` | **complete APFS read/write kernel module** (compression included) | `make && insmod apfs.ko` |
| Python APFS | `<workspace>/impl/bt-8step/_work/apfs.py` | parse APFS structures | `python3 apfs.py <img>` |
| reshuangroot | **in-repo** `scripts/reshuangroot.py` | rebuild unixnu's SHNGROOT header | see `docs/OPS-DATA-REBUILD.md` |
| diff-physical-vs-apfs | `k60-work/apps/diff-physical-vs-apfs.py` | physical vs logical comparison | — |
| data2g-install.sh | **in-repo** `<repo>\scripts\data2g-install.sh` | stream-install 2 GiB of Data with dd from the Android side | `sh data2g-install.sh /dev/block/by-name/unixnu` |
| data2g-stream.sh | **in-repo** `<repo>\scripts\data2g-stream.sh` | stream-write the Data seed | — |
| **inject-payload-files.sh** | `<workspace>/scripts/inject-payload-files.sh` | **inject arbitrary files/directories into the payload.img FAT** (creates directories, checks free space) | `inject-payload-files.sh --src DIR --dest /METAL` |

## 2. APFS checkers (4 of them, different purposes)

| script | what it checks |
|---|---|
| `scripts/check-apfs-component-checkpoints.py` | component checkpoints |
| `scripts/check-native-apfs-file-checkpoints.py` | native APFS files |
| `scripts/check-original-apfs-checkpoints.py` | original APFS |
| `scripts/check-original-apfs-root-checkpoints.py` | original APFS root |
| `scripts/audit-pong-root-compression.py` | APFS compression audit |

## 3. Build / pack / flash

| tool | path | purpose |
|---|---|---|
| **build-strict.sh** | `scripts/build-strict.sh` | **the only permitted entry point for an experimental build** (P-181): runs `eight-step-gate.py --build` first and stops outright when that goes red; then propagates `unixnu`'s real exit code; `--fd` is mandatory and gets archived; requires `kernel.macho` to be newer than this run's marker; writes `build-manifest.json`. Usage `scripts/build-strict.sh <tag> --fd <file.fd> [--kernel-arg K=V]` |
| **verify-boot-image.py** | `scripts/verify-boot-image.py` | post-build **physical verification**: reads kernel/FD/DTB/payload kernel back out of boot.img and compares each against the manifest SHA; `--manifest <tag>/build-manifest.json`. Self-test `python3 scripts/tests/test-verify-boot-image.py` |
| buildv15.sh | `<workspace>/scratch/buildv15.sh` | build the kernel (≈200s) |
| packv15.sh | `<workspace>/scratch/packv15.sh` | pack boot.img |
| **SERIES-FINAL.txt** | `<workspace>/scratch/SERIES-FINAL.txt` | **source of truth for patch order** (P-90: editing the repo's series has no effect) |
| boot-and-capture.ps1 | `<workspace>\usb-a-stage\scripts\boot-and-capture.ps1` | flash + capture the serial log |
| patch-armcpu-validate.py | build tree `tree/scripts/` | ARMCPU validation patch (required by P-24) |
| build-pong-metal-plugin.py | `scripts/` | build the Metal bundle (**needs a Mac + Xcode**) |
| build-pong-adreno-platform.py | `scripts/` | build the PongAdreno static library |

## 4. Userland build (Mac required)

> **The iPhoneOS SDK is at `/Users/emilelu/ios-sdk/iPhoneOS16.5.sdk`** ——
> `xcrun --sdk iphoneos` **cannot find it**; `-isysroot` must be passed explicitly.
> Details in ENVIRONMENT.md and P-95.

| tool | path | purpose |
|---|---|---|
| userland/build.py | repo `userland/` | compile init + libpong-ui |
| **freestanding build command** | see `ENVIRONMENT.md` §2 | **can build init without the iPhoneOS SDK** |
| codesign | ships with the Mac | `codesign --force --sign - --pagesize 4096 --entitlements ...` |

## 5. Patch maintenance scripts (scratch/)

| script | purpose |
|---|---|
| **`fix_hunk_counts.py`** | automatically fixes the N in `@@ -0,0 +1,N @@` (**by default scans every file in `patches/xnu/*.patch`**; a path can also be passed) |
| **`fix_bare_lines.py`** | turns bare blank lines in a new-file hunk into `+` and recomputes N (also scans everything by default) |

**The fixed procedure after hand-writing or editing any patch**:
```bash
python3 <workspace>/scratch/fix_hunk_counts.py
python3 <workspace>/scratch/fix_bare_lines.py
cd <xnu-work> && git apply --check <patch>   # must print nothing
```
**A passing `patch --dry-run` does not count** —— the build uses `git apply`, which judges more strictly (see P-96).

## 6. Environment / network

| tool | path | purpose |
|---|---|---|
| fix-git-proxy.sh | `scripts/fix-git-proxy.sh` | HR-41: automatically fixes the git proxy when the WSL gateway changes |
| sync-all-repos-v2.sh | `scripts/sync-all-repos-v2.sh` | categorised sync of 48 repos (A mirror / B working / C third-party) |
| git-filter-repo | `/usr/local/bin/git-filter-repo` | rewrite history to strip large files |

## 7. Device interaction

| tool | purpose | note |
|---|---|---|
| fastboot | flash | `<android-sdk>\platform-tools` |
| adb | talk to Android | **`adb reboot bootloader` gets you into fastboot** (HR-43) |
| TWRP | partition-level dd | slow; prefer method one in `DATA-VOLUME-DEPLOY.md` |
| sshpass | SSH to the Mac | `sshpass -p <password> ssh <user>@<mac-host>` |

## 8. Information gathering on the Android side (a valuable reference data source)

```bash
# the whole regulator table (to judge whether the power is right)
adb shell 'for i in $(seq 0 94); do r=/sys/class/regulator/regulator.$i; \
  n=$(cat $r/name 2>/dev/null); [ -n "$n" ] && \
  echo "$i $n $(cat $r/state) $(cat $r/microvolts)"; done'

# device-tree (authoritative source for the pin/panel parameters)
adb shell 'ls /proc/device-tree/soc/*/'
adb shell 'cat /proc/device-tree/soc/spi@990000/xiaomi_touch@0/goodix,avdd-gpio | od -An -tx1'

# touch driver internal state (the real firmware/config values)
adb shell 'cat /sys/devices/platform/goodix_ts.0/chip_info'
adb shell 'cat /sys/devices/platform/goodix_ts.0/read_cfg'
```

**These are the authoritative basis for judging "is the hardware broken"; they are more reliable than any document.**

## 9. Serial port / logs

| tool | purpose |
|---|---|
| COM5 | K60 kernel serial port (`boot-and-capture.ps1` attaches it automatically) |
| `<workspace>\evidence\usblog-*\console.log` | the log of each boot |
| **judge-wifi-boot.py** | `scripts/judge-wifi-boot.py` | **a verdict within tens of seconds of one wifi image flying**: reads `console.log` (or a whole `capture.json` directory) and prints `alive` / `driver-dead` / `silent` / `unknown` (exit codes 0/1/2/3) plus the next step (continue the `k60_wifi_stage` bisect / add tracing / switch to the size direction). Where the criteria come from: `docs/research/wifi/BOOT-DEATH-BISECT.md` §7 C1–C4. Self-test `python3 scripts/tests/test-judge-wifi-boot.py` |
| **check-arg.py** | `scripts/check-arg.py` | **proves before the flight that the image really carries the argument**: reads the image bytes `boot.json` points at plus the neighbouring manifest's `kernel_args_requested`, confirms the one `pong_*` argument being isolated this run is present in the image, and refuses to issue a verdict when it is not (exit 4 = not a verdict, never read as silent). This is a criteria tool, not a build path. Self-test `python3 scripts/tests/test-check-arg.py` |
| **judge-z0.sh** | `scripts/judge-z0.sh <usblog-dir> [--expect-arg pong_wifi=0]` | **one-shot control-flight run**: first verifies image identity and arguments (check-arg.py), then calls the judge bare to get a verdict word + [exit N], and finally lists the markers and the log tail; exit 4 means the argument or the helper is missing (a dead path), never equal to silent. |
| **judge-battery.py** | `scripts/judge-battery.py --log <console.log\|usblog-dir> [--android samples.tsv|dmesg.txt --window-start S --window-end S]` | **a verdict within tens of seconds of one battery image flying**: reads `console.log` (or a whole usblog directory) and prints `PASS` / `FAIL` / `INVALID` per C1 subscription / C2 four properties / C3 Android same-window three-state (with no Android sample, C3 is `SKIP`; exit codes 0/1/2/4); every criterion carries `命中 N 次, 证据 :行号`; the last line is always `TOTAL: n PASS / n FAIL / n INVALID` (no TOTAL line means it did not run). `--android` accepts a transcribed TSV or Android's own dmesg (detected by content; dmesg has no status field, so `usb_present` stands in for the charging state and windows are counted in relative seconds); C3 is only evaluated when C1 and C2 both PASS, and when it passes it prints the largest measured delta for each quantity. Where the criteria come from: `docs/research/charger/07-DEVICE-CRITERIA.md`. Self-test `python3 scripts/tests/test-judge-battery.py` (20 cases) |

## 10. Disassembly / binaries

| tool | purpose |
|---|---|
| `strings` | look up symbols/paths in a Mach-O |
| `nm -a` | Mach-O symbol table |
| Ghidra | disassemble vendor .ko files (see `LOCAL-ASSETS.md`) |

## 11. Repo hygiene / gate paths

> **A checkout path must not be hardcoded in a script** (hard-39). The uniform form: Python `REPO = Path(os.environ.get('K60_REPO') or Path(__file__).resolve().parents[1])`;
> shell `REPO="${K60_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"`.
> With `K60_REPO` unset, the root is the checkout the script lives in: run it in the main checkout and you get the main checkout, run it in a worktree and you get the worktree.
> Sibling checkouts (`UniXNU`, `uefi-mondrian`) default to the parent directory of this repo's root and can be overridden with `K60_FRAMEWORK_REPO` / `K60_UEFI_REPO` respectively.
> Only `build-strict.sh:159-160` still hardcodes `uefi-mondrian`, in two places: that is the fixed path of the build entry point and changing it would distort the manifest, so the checker only reports WARN.

| tool | path | purpose |
|---|---|---|
| **check-repo-paths.py** | `scripts/check-repo-paths.py` | **scans `scripts/` for hardcoded checkout paths**: this repo's checkout (`UniXNU-mondrian`, `k60-*` worktrees) counts as ERROR; sibling checkouts (`UniXNU`, `uefi-mondrian`) count as WARN because their paths cannot be derived from this repo's root; comments / Python docstrings / shell comments and heredoc bodies are let through. `--repo DIR` checks another tree, `--strict` makes a WARN a failure too. Self-test `python3 scripts/tests/test-repo-paths.py` |

---

## init version library (★ everything that runs is in /tmp, not in git)

> **Important**: every historical version of `0391` in git is a different branch (its log contains `static 20G81 helper`) and
> **will panic**. What runs on the device is the `v10guard` line, which exists only at the paths below (`/tmp` is not storage;
> land them in the repo first when you need them).

| path | size | description |
|---|---|---|
| `/tmp/init-v10guard/init-v10guard` | 34,880 B | known to boot (launchd reaches pid 282) |
| `/tmp/init-v10guard/init.c` | 15,683 B | source (362 lines) |
| **`/tmp/initbuild/init-v24dp`** | **34,904 B** | **a strict superset of v10guard, currently used in 0391** |
| `/tmp/initbuild/init-v24dp.c` | 24,815 B | source (646 lines) |
| `/tmp/initbuild/init-v13..v23*` | ~34.9 KB | intermediate iterations |

**Telling the versions apart (30 seconds)**:
```bash
strings <init> | grep 'Pong init: HackiOS'
#   "HackiOS adapter [v10guard]"             → the line that runs
#   "HackiOS userland adapter / ... static"  → the line in git, panics

python3 -c "
import struct,sys
d=open(sys.argv[1],'rb').read()
n=struct.unpack_from('<I',d,16)[0]; off=32; cs=None
for i in range(n):
    c,s=struct.unpack_from('<II',d,off)
    if c==0x1d: cs=struct.unpack_from('<II',d,off+8)[1]
    off+=s
print('ncmds=%d cs=%s （正确形态：9 / ~408-416）' % (n,cs))" <init>
```

---

## Patch generation: use difflib, do not hand-write

Hand-writing the four numbers of `@@ -old,count +new,count @@` gets them wrong over and over (P-109, 6 rounds of rework measured).
**The fixed way**:

```python
import io, difflib
SRC = '<build tree>/bsd/kern/kern_exec.c'          # must be the tree the build uses (P-110)
orig = io.open(SRC, encoding='utf-8', errors='ignore').read().split('\n')
new = list(orig)
i = next(i for i, l in enumerate(orig) if l.strip() == '<the line used to locate it>')
new = new[:i] + NEW_LINES + new[i:]
d = list(difflib.unified_diff(orig, new, fromfile='a/x', tofile='b/x', lineterm='', n=3))
io.open(PATCH, 'w', encoding='utf-8', newline='\n').write(
    '\n'.join(['diff --git a/x b/x'] + d) + '\n')
```

**Verification (the same judgement the build makes)**:
```bash
T=/tmp/diff-test; rm -rf $T; mkdir -p $T/bsd/kern
cp <the build tree's kern_exec.c> $T/bsd/kern/
cd $T && git init -q . && git add -A && git commit -qm init
git apply --check <patch>        # must print nothing
```

**The difference between the three trees (P-110)**:
```
B=  /opt/k60/trees/k60build/.../xnu-work         ← the tree actually built (9322 lines)
D=  /tmp/usb-cdc-mainline/device                 ← the patch input directory
OLDSRC=/opt/k60/trees/usb-cdc-mainline/out3      ← only for fakeroot/sources (9236 lines)
```

---

## Mach-O signing: `scripts/sign-macho.py`

Gives an arm64 static Mach-O the minimal ad-hoc signature XNU will load.

```bash
python3 <workspace>/scratch/sign-macho.py <macho> [identifier]
# output: <path>: <size> B, ncmds=9, signature=~412 B, magic OK
```

It does three things (P-111):
1. drops `LC_DYLD_INFO_ONLY` (meaningless in a static executable, 48 B)
2. does `sizeofcmds += 16` to leave a slot for `LC_CODE_SIGNATURE`
3. hand-writes `CodeDirectory(0x20400)` + `SuperBlob(0xFADE0CC0)` and appends them at the tail

**Do not use**:
- `codesign` (any arguments produce 19 KB + ncmds=10 → boot panic)
- `ldid-lite.py` (the logic is right, but it needs a ready-made 16 B gap and clang output has none)

---

## What `userland/libmini/mini.h` provides (check before writing init)

| category | available | **not available** |
|---|---|---|
| strings | `strlen` `strcmp` `strncmp` `strcpy` `strchr` | **`snprintf` `sprintf` `strcat` `strlcpy` `strlcat`** |
| memory | `memcpy` `memset` `bzero` | — |
| files | `open` `close` `read` `write` `unlink` `mkdir` `chmod` `chown` `stat` `lstat` `getdirentries` | — |
| mount | `mount(type, dir, flags, data)` | — |
| constants | `O_RDONLY` `O_WRONLY` `O_CREAT` `S_IFMT` `MNT_RDONLY` `SEEK_SET` | **`O_TRUNC` `S_IFREG` `S_IFDIR` `SEEK_CUR`** |

**You have to write path joining yourself** (P-112):
```c
static void join_path(char *out, size_t cap, const char *dir, const char *name) {
    size_t d = strlen(dir), n = strlen(name);
    if (d + 1 + n + 1 > cap) { out[0] = 0; return; }
    memcpy(out, dir, d); out[d] = '/';
    memcpy(out + d + 1, name, n); out[d + 1 + n] = 0;
}
```
**Testing a file type**: `(st.st_mode & S_IFMT) == S_IFREG` → use `S_IFMT` + the literal
`0100000` (when `S_IFREG` is undefined) or your own `#define S_IFREG_ 0100000`.

---

## init segment table check (★27, must run on every init change)

```bash
python3 - init-signed <<'PY'
import struct, sys
d = open(sys.argv[1],'rb').read()
n = struct.unpack_from('<I', d, 16)[0]; off = 32
for _ in range(n):
    c, s = struct.unpack_from('<II', d, off)
    if c == 0x19:
        seg = d[off+8:off+24].split(b'\x00')[0].decode()
        fo, fs = struct.unpack_from('<QQ', d, off+40)
        if seg in ('__TEXT','__DATA','__LINKEDIT'):
            print('%-12s fileoff=%-6d filesize=%-6d' % (seg, fo, fs))
    off += s
PY
```

**`__TEXT` must be ≤ 16384.** Going over means "log is 0 bytes + automatic reset".
About 600 B of headroom is left (the 35.5 KB version already uses 15,751/16,384).

---

## track-upstream-branches.py — full upstream branch tracking (★32)

```bash
python3 <workspace>/scripts/track-upstream-branches.py           # report + update state
python3 <workspace>/scripts/track-upstream-branches.py --dry-run # report only
python3 <workspace>/scripts/track-upstream-branches.py --json    # machine-readable
```

It does three things: force a full-branch refspec, `fetch --all --prune`, and compare SHAs against
`.upstream-branches.json`.

It prints `[新分支]` (new branch) or `[更新]` (updated) and lists the commits. Already wired into
`sync-all-repos-v2.sh`.
