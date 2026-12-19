# Touch ① Same-hardware project collection

> Status: ✅ complete (2026-11-08). Evidence level: documentation / measured.

## Usable implementations on the same SoC / same peripheral

| # | Project | Location / commit | Relation to this machine | Reusable content | Evidence |
|---|---|---|---|---|---|
| 1 | **UniXNU-pong** (ios16 branch) | `https://github.com/Chengdong-Yu/UniXNU-pong`, local `/mnt/e/hackios/UniXNU-pong`, `FETCH_HEAD` | same SoC family (SM8475/SM8550), Goodix Berlin-D protocol core | `bsd/dev/pong_goodix.c` (36 KB: SPI/GENI, DCS, firmware probe, report parsing), `pong_input.c` (ring queue) | `patches/xnu/zzzz…-pong-touch-console.patch` |
| 2 | **renoir_xnu_bluethooth** | `https://github.com/daimile2/renoir_xnu_bluethooth` commit `2b9d59c9` | Goodix implementation from another XNU port machine | `userland/renoir_bt_type0.c`, the userland injection method | referenced by `QcaBluetooth/tools/source-lock.json` |
| 3 | **HackiOS redwood** | upstream `redwood_goodix.c` (APSL 2.0) | the original source of the Goodix Berlin-D port | earliest version of the protocol core | header comment of `pong_goodix.c`: "Adapted from HackiOS redwood_goodix.c" |
| 4 | **official page marble / fuxi** | see `GOODIX-TOUCH-PORT.md §1.1` | Xiaomi's official open-source Goodix driver page | board-level constant reference (GPI/clock ID) | `docs/plans/GOODIX-TOUCH-PORT.md` |

## Conclusion

- **A same-hardware implementation exists, and more than one**: pong's protocol core + renoir's userland + the official marble/fuxi board-level reference.
- **Why it cannot be copied as-is** (see ⑥ deep dive): the K60 does not use RPMh (RSC/cmd-db), and AVDD is GPIO71.

## Not obtained

- K60 factory `dtbo_a_fdt15.dtb` (`K60-TOUCH-PARAMS.md §1.1` records: a full-disk scan found nothing, the directory no longer exists) → switched to the live merged FDT (see ③).
