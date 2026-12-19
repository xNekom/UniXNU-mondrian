# Disk hygiene (space gate and reclamation procedure)

This rule was only written down after the same thing had to be pointed out three times: a build
running out of disk halfway, `/opt/k60/trees` keeping one stale `out-*` of 17–18 GiB per line, and
`E:\k60-work\scratch` sitting on a 24,141,365,248 B `data-window.img` (a one-off copy the build
never referenced). Cleanup always started only once the user spoke up.

The current approach: **the gate looks for itself**. `scripts/check-disk-space.py` runs with the
other gates (`hard-41`) and prints `❌ 阻断` when it fails, without anyone having to remind it.

## 1. Gate criteria

| Location | Block line | Warn line |
| --- | --- | --- |
| `E:` (repository, `k60-work`) | free < 8 GiB | free < 25 GiB |
| `D:` (where the WSL virtual disk lives) | free < 10 GiB | free < 30 GiB |
| WSL root partition `/` | free < 12 GiB | free < 30 GiB |
| WSL virtual disk vs data inside it | — | virtual disk more than 30 GiB larger than the data (which means deleted files were never given back to Windows) |

```bash
python3 scripts/check-disk-space.py            # everything
python3 scripts/check-disk-space.py --vhdx-only
python3 scripts/tests/test-check-disk-space.py # 16 cases
```

The "virtual disk vs data" row is the key one: on 2026-11-17 the WSL side held only 60 GiB of data
while the virtual disk was 161.53 GB — the space was not held by data, it was held by blocks that
were deleted and never reclaimed.

## 2. Reclamation order (cheapest first)

1. **`fstrim`**: `wsl -u root -e bash -lc 'fstrim -av'`. Tells the virtual disk about the deleted
   blocks.
2. **Delete regenerable artefacts**: directories under `/opt/k60/trees/*-out`,
   `/opt/k60/trees/k60build/out-*` other than the current `K60_OUT`; in `E:\k60-work\artifacts`
   keep only the newest one or two images of a series. The criterion is "can this be rebuilt from
   the repository + `build-strict.sh`", not "it looks useless".
3. **Delete one-off copies**: any `*.img` / `*.bin` can go as long as neither the build nor a gate
   references it; before deleting, run
   `grep -rn '<filename>' --include=*.py --include=*.sh --include=*.toml` to confirm zero
   references, and note the deletion date in a register such as `docs/YIBIYA-FORK-REFERENCE.md`.
4. **Compact the virtual disk** (see the next section). This is the step that actually gives the
   space back to Windows.

## 3. Compacting the WSL virtual disk (needs administrator)

The virtual disk is at `D:\Android\wsl\Ubuntu-24.04\ext4.vhdx`. `diskpart` must be elevated; run
without administrator it **fails silently and leaves the disk attached**, after which
`wsl --manage --set-sparse` keeps reporting `ERROR_SHARING_VIOLATION` and even WSL will not start
(hit for real on 2026-11-17).

The script `compact-vhdx.txt` (one command per line):

```
select vdisk file="D:\Android\wsl\Ubuntu-24.04\ext4.vhdx"
detach vdisk
select vdisk file="D:\Android\wsl\Ubuntu-24.04\ext4.vhdx"
attach vdisk readonly
compact vdisk
detach vdisk
```

Run it (UAC will prompt):

```powershell
Start-Process -FilePath diskpart -ArgumentList '/s','<path>\compact-vhdx.txt' -Verb RunAs -Wait
```

Then turn on sparse and trim:

```powershell
wsl --shutdown
wsl --manage Ubuntu-24.04 --set-sparse true
```

```bash
wsl -u root -e bash -lc 'fstrim -av'
fsutil sparse queryflag "D:\Android\wsl\Ubuntu-24.04\ext4.vhdx"
```

Measured: 161.53 GB → 62.05 GB, `D:` free 83.6 → 183 GiB.
(`--set-sparse` prints "Sparse VHDs are currently experimental"; that is normal.)

## 4. Common pitfalls

- `ls -la` gives the logical size; to judge the real occupancy look at `fsutil sparse queryflag`
  and `Get-PSDrive`.
- Under MSYS, `powershell -NoProfile -Command` swallows `$_`
  (`Missing argument in parameter list`); always write a complex script as a `.ps1` and run it with
  `-ExecutionPolicy Bypass -File`.
- `wsl --manage --set-sparse` must run after `wsl --shutdown` and while the virtual disk is not
  attached.
- Before deleting, confirm it is not the FD of `build-strict.sh --fd`, not the current `K60_OUT` /
  `K60_DEVICE_INPUT`, and not the evidence directory of the image just booted on device.
