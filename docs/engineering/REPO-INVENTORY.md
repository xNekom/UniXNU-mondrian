# Local repository inventory (full-disk scan result, do not ask again)

> Scan time: 2026-11-10 21:45
> Scan scope: **E:\hackios, <workspace>, E:\k60-archive, <android-sdk>, <android-sdk>\k60-ios, <android-sdk>\wsl, F:\k60-archive**
> Iron rule: HR-39 (check the index before debugging). **For any question about where a repository lives, read this document first, do not ask the user.**

## 1. E:\hackios (main workspace, 14 git repositories)

| Repository | Branch | HEAD | Dirty files | origin |
|---|---|---|---|---|
| **UniXNU-mondrian** ← current main repo | fix/k60-measured-high-window | da9d98d | 14 | Emilelu/UniXNU-mondrian |
| **UniXNU-zizhan** | main | 034a0b0 | 0 | qiumochen/UniXNU-zizhan |
| **UniXNU-pong** | main | e0ee6df | 387 | Chengdong-Yu/UniXNU-pong |
| **UniXNU-sheng** | main | a68ee4e | 0 | UniXNU/UniXNU-sheng |
| **UniXNU** (official main repo) | main | 75ae626 | 0 | UniXNU/UniXNU |
| UniXNU-docs | (no branch) | 066c8d8 | 576 | UniXNU/UniXNU |
| UniXNU-liuqin | main | 907b8e9 | 105 | 1696108518/UniXNU-liuqin |
| UniXNU-sm8475-common | main | c5b50c3 | 1 | Emilelu/UniXNU-sm8475-common |
| QcaBluetooth | main | 22ff97f | 0 | UniXNU/QcaBluetooth |
| QcomGeniSpi | main | eac47ba | 0 | UniXNU/QcomGeniSpi |
| Device-Binaries | main | 9f4dbfd | 0 | Project-Silicium/Device-Binaries |
| pong-power | main | c37179e | 0 | Chengdong-Yu/pong-power |
| pong-wifi | main | d2e33ca | 0 | Chengdong-Yu/pong-wifi |
| uefi-mondrian | main | 1a7afe7 | 0 | Emilelu/uefi-mondrian |
| uefi-pong | main | 997ae23 | 0 | Chengdong-Yu/uefi-pong |

**Non-git directories**: acpi-mondrian-submodule-backup, artifacts, k60, work-display, xnu-src

## 2. <workspace>\references (20+ repositories of the pong ecosystem)

| Repository | Branch | HEAD | Dirty | origin |
|---|---|---|---|---|
| **UniXNU-pong-upstream** | main | e0ee6df | 0 | Chengdong-Yu/UniXNU-pong |
| UniXNU-pong | latest | e0ee6df | 144 | Chengdong-Yu/UniXNU-pong |
| **UniXNU-sheng-upstream** | main | ba66a66 | 0 | UniXNU/UniXNU-sheng |
| UniXNU-sheng | main | 08cde20 | 1 | UniXNU/UniXNU-sheng |
| **UniXNU-upstream** | main | c1ecc5b | 0 | UniXNU/UniXNU |
| UniXNU | feat/ipados27-gpu-parity | c93e965 | 0 | UniXNU/UniXNU |
| UniXNU-sm8550-common | main | 23b2049 | 1 | UniXNU/UniXNU-sm8550-common |
| **ios-sweet** | main | 45263be | 1 | dipa-studio/ios-sweet |
| darwin-xnu-build | main | 6639065 | 1 | blacktop/darwin-xnu-build |
| pong-adreno-metal | main | 418c550 | 106 | Chengdong-Yu/pong-adreno-metal |
| pong-adreno | main | 3e8ffa2 | 116 | Chengdong-Yu/pong-adreno |
| pong-arm-cpu | main | ac65513 | 6 | Chengdong-Yu/pong-arm-cpu |
| pong-arm-dt-platform | main | 09ecfcf | 5 | Chengdong-Yu/pong-arm-dt-platform |
| pong-boot-capture | main | af2c5ca | 4 | Chengdong-Yu/pong-boot-capture |
| pong-darwin-boot24 | main | 86d300d | 20 | Chengdong-Yu/pong-darwin-boot24 |
| pong-metal | main | ccdbc29 | 24 | Chengdong-Yu/pong-metal |
| pong-power | main | c37179e | 36 | Chengdong-Yu/pong-power |
| pong-ram-block | main | eebcdb6 | 8 | Chengdong-Yu/pong-ram-block |
| pong-ufs | main | 3c7e354 | 13 | Chengdong-Yu/pong-ufs |
| pong-unixnu-upstream | main | 1a01c2a | 0 | Chengdong-Yu/UniXNU |
| pong-usb | main | 6070a99 | 8 | Chengdong-Yu/pong-usb |
| pong-wifi | main | d2e33ca | 13 | Chengdong-Yu/pong-wifi |
| uefi-pong | main | 87c10fd | 0 | Chengdong-Yu/uefi-pong |

**Non-git**: UniXNU-ruby, ruby-bringup, ios-sweet-0155 (empty), unixnu-site, upstream-watch, **yibiya-fork**

## 3. <workspace>\forks-review

| Repository | HEAD | origin |
|---|---|---|
| UniXNU | afad1a2 | Emilelu/UniXNU |
| hakios-xnu-kernel | 96ffbc532 | oosexgang/hakios-xnu-kernel |
| ios-sweet | 45263be | dipa-studio/ios-sweet |

**Non-git**: diffs, patches

## 3b. The 6 git repositories under <android-sdk>\k60-ios (important!)

| Repository | Branch | HEAD | origin |
|---|---|---|---|
| **ios-sweet-k60** ← named by the user, not the same as ios-sweet | main | 886101c | **XTOM0706/ios-sweet-k60** |
| UniXNU-fork | k60 | 48331ff | Emilelu/UniXNU |
| UniXNU | main | 33da813 | UniXNU/UniXNU |
| UniXNU-liuqin | main | 907b8e9 | 1696108518/UniXNU-liuqin |
| UniXNU-sheng | main | 08cde20 | UniXNU/UniXNU-sheng |
| uefi-pong | main | 87c10fd | Chengdong-Yu/uefi-pong |

## 4. <android-sdk> (3 entries, not git)

| Directory | Entries | Notes |
|---|---|---|
| **k60-ios** | 34 | **Important! Holds ios-sweet-k60, UniXNU, UniXNU-fork, UniXNU-liuqin, UniXNU-sheng, uefi-pong and more** |
| platform-tools | 14 | adb/fastboot |
| wsl | 1 | Ubuntu-24.04 (WSL distribution data)|

### Full contents of <android-sdk>\k60-ios (34 entries)
```
AGENT-COORDINATION.md  INDEX.md  README.md
UniXNU/                UniXNU-fork/     UniXNU-liuqin/   UniXNU-sheng/
ios-sweet-k60/         uefi-pong/       work-display/    work-persaudit/
agents/  archive/  build-artifacts/  cache/  config/  deliverables/
docs/  dual_sys/  evidence/  firmware/  gha-logs/  logs/  out/
patches/  payload/  scripts/  seed/  smp/  tools/
boot.json  hardware.dtb  repack.sh  robocopy.log
```

## 5. <android-sdk>\wsl
- Ubuntu-24.04/ (WSL distribution root, not a repository)

## 6. F:\k60-archive

| Entry | Notes |
|---|---|
| backups/ | backups |
| dtb/ | device tree |
| uefi-sheng/ | sheng UEFI |
| k60-work-scripts-2026-10-31.zip | script snapshot |

## 7. E:\k60-archive (not git)

```
README.md
backups/
bootimg-history/
seed256/
```

---

## Totals

| Location | git repositories |
|---|---|
| E:\hackios | 15 |
| <workspace>\references | 23 |
| <workspace>\forks-review | 3 |
| <android-sdk>\k60-ios | 6 |
| **Total** | **47 git repositories** |

**The scheduled sync task must cover all 47.**

---

## Scope of the scheduled sync task (user requirement)

**Twice a day**, sync the following repositories to their upstream head:
1. **all 15 git repositories under E:\hackios** (the ones with an origin)
2. **all 23 git repositories under <workspace>\references**
3. **the 3 under <workspace>\forks-review**
4. **the repositories under <android-sdk>\k60-ios** (which of them are git still has to be confirmed)

**Extra**: the useful commits of the yibiya fork (https://github.com/yibiya/UniXNU-mondrian/commits/upstream-fix/)
must be cherry-picked into the main repository.

**Note**: a repository with dirty files (e.g. UniXNU-pong dirty=387, pong-adreno dirty=116)
must be stashed or skipped before syncing; a forced pull that loses changes is forbidden.


---

## 8. WSL internal filesystem (inside the vhdx of <android-sdk>\wsl)

> **Important**: a large amount of work is scattered around WSL, and the scan must include `/root`, `/home`, `/opt`, `/tmp`.

### 8.1 git repositories inside WSL

| Repository | Branch | HEAD | Dirty | origin |
|---|---|---|---|---|
| /root/linux-apfs-rw | master | 949677e | 0 | linux-apfs/linux-apfs-rw |

### 8.2 Working directories inside WSL (not git)

| Path | Entries | Notes |
|---|---|---|
| /home/emilelu/k60-work | 35 | **k60 working directory on the WSL side** |
| /home/emilelu/smp-core | 20 | SMP related |
| /home/emilelu/k60tmp | 5 | temporary |
| /home/emilelu/dsh-sync-logs | 10 | sync logs |
| /home/emilelu/acpica-local | 1 | ACPICA |
| /home/emilelu/bin | 1 | tools |
| /opt/k60/trees | 3 | **build trees (k60build lives here)** |
| /opt/k60/archive | 1 | archive |
| /opt/unixnu-linux | 6 | **Xcode/LLVM toolchain** (CommandLineTools, llvm, include, lib, bin)|

### 8.3 Temporary artefacts inside /tmp (220 .patch files + a large number of directories)

**Note: /tmp is volatile, yet it holds a large number of hand-written patches and intermediate artefacts.**

220 `.patch` files under `/tmp` (such as `0301-part1.patch`, `6c-patches-0210-k60-display-native-canvas.patch` and others).

Key directories under `/tmp`:
```
/tmp/gpu-rebase/       (183 entries)  ← GPU patch rebase work
/tmp/bt-test/          (46 entries)   ← Bluetooth testing
/tmp/ar-full/ (20)  /tmp/ar-regen/ (20)  ← APFS reference
/tmp/bt-regen/         (20 entries)
/tmp/init-v3/ (15)  /tmp/init-v10guard/ (12)  ← init related
/tmp/apfs/             (8 entries)
```

---

## 9. Scheduled sync task coverage (final)

**Twice a day (09:00 / 21:00 suggested), sync all of the following repositories:**

| Location | git repositories |
|---|---|
| E:\hackios | 15 |
| <workspace>\references | 23 |
| <workspace>\forks-review | 3 |
| <android-sdk>\k60-ios | 6 |
| **WSL /root/linux-apfs-rw** | **1** |
| **Total** | **48** |

**Sync script**: `<workspace>\scripts\sync-all-repos.sh`

**Extra task**: check `yibiya/UniXNU-mondrian`'s `upstream-fix` branch for new commits and
cherry-pick the useful ones into the main repository `<repo>`.

**Safety constraint**: a repository with uncommitted changes is always skipped (no stash, no
forced pull), listed in the log, and left for a human to handle.
