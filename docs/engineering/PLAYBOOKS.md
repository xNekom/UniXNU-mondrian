# Reusable procedures (HR-49: write it down once it works)

> Every Playbook is a complete set of steps that reproduces on copy-paste.

---

## PB-1 Build the kernel

```bash
# precondition: the patch is edited and its name is already in SERIES-FINAL.txt (P-90)
wsl -u root -e bash -c "tr -d '\r' < <workspace>/scratch/buildv15.sh > /tmp/bNNNNN.sh; \
  chmod +x /tmp/bNNNNN.sh; \
  pkill -9 -f 'unixnu build kernel'; sleep 2; \
  rm -f <workspace>/scratch/BUILD_V15.txt; \
  setsid nohup bash /tmp/bNNNNN.sh > /tmp/bNNNNN.out 2>&1 < /dev/null &"
```

**Acceptance**:
```bash
wsl -u root -e bash -c "grep -aE 'BUILD OK|BUILD FAILED' <workspace>/scratch/BUILD_V15.txt | tail -1; \
  grep -a 'patches applied' <workspace>/scratch/BUILD_V15.txt | tail -1; \
  grep -a 'sha256' <workspace>/scratch/BUILD_V15.txt | tail -1"
```
Expected: `BUILD OK` + `patches applied: <N>` + kernel sha256 (≈200 seconds)

---

## PB-2 Package + flash + capture the log

```bash
# package
wsl -u root -e bash -c "tr -d '\r' < <workspace>/scratch/packv15.sh > /tmp/pv.sh; bash /tmp/pv.sh | tail -1"
```

```powershell
# flash (confirm the device first)
$env:PATH='<android-sdk>\platform-tools;'+$env:PATH
fastboot devices        # if none, adb devices → adb reboot bootloader (HR-43)
& '<workspace>\usb-a-stage\scripts\boot-and-capture.ps1' `
  -Image '<workspace>\usb-a-stage\out\boot-v15-20261108.img' -Seconds 170 -WaitFastboot 90
```

**Read the log**:
```powershell
$d = Get-ChildItem '<workspace>\evidence' -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content (Join-Path $d.FullName 'console.log') | Where-Object { $_ -match '<keyword>' }
```

---

## PB-3 Get authoritative hardware data from Android

**For any question of "is this hardware actually good", do this before changing code.**

```powershell
$env:PATH='<android-sdk>\platform-tools;'+$env:PATH
# 1) get back into Android from fastboot/kernel
adb devices; adb reboot
Start-Sleep 45

# 2) full regulator table
adb shell 'for i in $(seq 0 94); do r=/sys/class/regulator/regulator.$i; n=$(cat $r/name 2>/dev/null); if [ -n "$n" ]; then echo "$i $n $(cat $r/state 2>/dev/null) $(cat $r/microvolts 2>/dev/null)"; fi; done'

# 3) device-tree properties (pins)
adb shell 'ls /proc/device-tree/soc/spi@990000/xiaomi_touch@0/'
adb shell 'cat /proc/device-tree/soc/spi@990000/xiaomi_touch@0/goodix,avdd-gpio | od -An -tx1'

# 4) subsystem driver state
adb shell 'cat /sys/devices/platform/goodix_ts.0/chip_info'
adb shell 'cat /proc/bus/input/devices'
```

---

## PB-4 Edit a patch and verify it

```bash
# 1) edit the patch (exact replacement with a python script, keep the '+' prefix)
# 2) structure check
python3 - <<'PY'
import io, re
P='<patch path>'
s = io.open(P, encoding='utf-8', errors='ignore').read()
body = '\n'.join(l[1:] for l in s.split('\n') if l.startswith('+'))
b2 = re.sub(r'//[^\n]*', '', body); b2 = re.sub(r'/\*.*?\*/', '', b2, flags=re.S)
print('braces {%d}/{%d} %s' % (b2.count('{'), b2.count('}'), 'OK' if b2.count('{')==b2.count('}') else 'BAD'))
print('parens (%d)/(%d) %s' % (b2.count('('), b2.count(')'), 'OK' if b2.count('(')==b2.count(')') else 'BAD'))
PY

# 3) fix the hunk counts (required, otherwise git apply fails)
python3 <workspace>/scratch/fix_hunk_counts.py
python3 <workspace>/scratch/fix_bare_lines.py

# 4) sync to the build tree
cp -f "$E/patches/xnu/<name>.patch" /tmp/usb-cdc-mainline/device/patches/xnu/
```

---

## PB-5 Inject a file into payload.img (method one)

See `DATA-VOLUME-DEPLOY.md` §method one. Core commands:
```bash
mmd -i "$PAY" ::/DIR
mcopy -o -i "$PAY" local_file "::/DIR/file"
mdir -i "$PAY" -/ ::/DIR          # verify
minfo -i "$PAY" ::                # check the free space
```

---

## PB-6 Build userland (Mac, no iPhoneOS SDK)

```bash
SSH="sshpass -p <password> ssh -o StrictHostKeyChecking=no <user>@<mac-host>"

# send the source
tar czf /tmp/k60-userland.tar.gz userland/
sshpass -p <password> scp /tmp/k60-userland.tar.gz <user>@<mac-host>:~/
$SSH 'cd ~ && rm -rf k60-ul && mkdir k60-ul && tar xzf k60-userland.tar.gz -C k60-ul'

# compile (no iPhoneOS SDK needed, it is freestanding)
$SSH 'cd ~/k60-ul/userland && clang -target arm64-apple-ios16.6.1 \
  -Os -static -nostdlib -ffreestanding \
  -fno-stack-protector -fno-stack-check -fno-builtin -Wall -Wextra \
  -Ilibmini -Wl,-e,_start -Wl,-pagezero_size,0x100000000 -Wl,-no_fixup_chains \
  libmini/start.S libmini/mini.c init.c -o /tmp/init.new'

# sign
$SSH 'cd ~/k60-ul/userland && codesign --force --sign - --pagesize 4096 \
  --entitlements init-entitlements.plist /tmp/init.new'

# fetch it back and generate the blob
sshpass -p <password> scp <user>@<mac-host>:/tmp/init.new /tmp/init.new
# then generate the C array header the way the scripts do
```

**Artefact 53,728 B (after signing)**; `strings` should contain the paths/strings you added.

---

## PB-7 Rewrite git history to drop a large file

```bash
cd <repo>
# 0) back up
git bundle create <workspace>/rollback/<repo>-$(date +%Y%m%d-%H%M%S).bundle --all

# 1) remove
git filter-repo --path <large-file-directory> --invert-paths --force

# 2) restore the remote (filter-repo deletes it)
git remote add origin <url>

# 3) the push must happen on the Windows side (HR-48)
```

```powershell
Set-Location '<repo>'; $env:GIT_TERMINAL_PROMPT='0'
git push --force --progress origin main
```

---

## PB-8 Diagnose "git push hangs"

**Verify authentication first, do not suspect the network first** (HR-48):
```bash
GIT_TERMINAL_PROMPT=0 git push origin main 2>&1 | head -5
```
- `No anonymous write access` appears → a credentials problem → **push from the Windows side**
- authentication passes but it hangs → only then check pack size / bandwidth

**How to tell**: `ls-remote` (GET, can pass) returns instantly while `push` (POST, needs authentication) hangs = a credentials problem.

---

## PB-9 Locate a patch that fails to apply

```bash
# 1) see which patch failed
grep -a 'error: patch failed' /tmp/build-v15.log | head -5
grep -a '== kernel: patch' /tmp/build-v15.log | tail -5   # the last one that succeeded

# 2) look at the patch's hunk headers
grep -n '^@@' <patch>

# 3) look at the target file's current content
sed -n '<line range>p' <build tree>/bsd/kern/xxx.c

# 4) decide: the context was changed by another patch → regenerate that patch, or fold it into a related patch we control
```
**Experience**: do not patch an incompatible old patch; folding the logic into a patch that covers the same region and that we fully control is steadier.

---

## PB-10 Full verification flow for writing / editing a patch

**Background**: 0404 was reworked 4 times for skipping these steps (P-96). **Follow this every time a patch changes.**

```bash
P=<patch path>
X=/opt/k60/trees/usb-cdc-mainline/out3/mondrian/ipados-16.6.1-20G81/mondrian/tree/.cache/xnu-work

# 1) structure check (C code brace balance)
python3 - "$P" <<'PY'
import io, re, sys
s = io.open(sys.argv[1], encoding='utf-8', errors='ignore').read()
body = '\n'.join(l[1:] for l in s.split('\n') if l.startswith('+'))
b2 = re.sub(r'//[^\n]*','',body); b2 = re.sub(r'/\*.*?\*/','',b2,flags=re.S)
print('braces {%d}/{%d} %s' % (b2.count('{'),b2.count('}'),
    'OK' if b2.count('{')==b2.count('}') else 'BAD'))
PY

# 2) auto-fix hunk line counts + bare blank lines (general script)
python3 <workspace>/scratch/fix_hunk_counts.py "$P"
python3 <workspace>/scratch/fix_bare_lines.py "$P"

# 3) verify with the same check the build uses
cd "$X" && git apply --check "$P"    # must print nothing

# 4) when the context is uncertain, read the real file first
sed -n '<from>,<to>p' "$X/<target>" | cat -A

# 5) sync to the build tree and build
cp -f "$P" /tmp/usb-cdc-mainline/device/patches/xnu/
```

**Three hard requirements (`git apply`)**:
1. the last line of an added-file section must not be a bare `+`
2. N in `@@ -0,0 +1,N @@` = the actual number of `+` lines
3. the context must match verbatim (including the lines skipped in between)

**Note**: `patches/xnu/series` is an artefact; the source of truth is
`<workspace>/scratch/SERIES-FINAL.txt` (P-90).
