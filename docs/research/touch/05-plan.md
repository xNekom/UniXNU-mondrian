# Touch ⑤ Plan (update: K60 board layer implemented)

> Updated 2026-11-08 21:15. All three conflicts in plan C have landed.

## Implemented (this round)

| # | Conflict | Document basis | Implementation |
|---|---|---|---|
| 1 | **First RSC read kills the machine** | `GOODIX-TOUCH-PORT.md §2.4` (findings 0246/0248), `0x17a20000` dies on the first TCS read | in `touch_thread` `rsc=0; cmd_db=0`, **no more `ml_io_map`**; the null check dropped with it |
| 2 | **AVDD is GPIO71** | live FDT `goodix,avdd-gpio = <&tlmm 0x47 0x0>` | `io_supply_on()` becomes `gpio_output(71, true, PULL_NONE, 6); sleep_ms(15); return true;`, all `rpmh_address/rpmh_write` deleted |
| 3 | GCC 448 KB allocation | `kmem_alloc(…,458752)` log | split into two 4 KB mappings, `GCC_QUP_OFFSET 0x27000` + `GCC_VOTE_OFFSET 0x62000` |
| 4 | boot-arg gate | `PE_parse_boot_argn` returns FALSE when the argument is missing | `(void)PE_parse_boot_argn(...)` |

## Still open

| # | Item | Impact | Plan |
|---|---|---|---|
| A | max-x/max-y asserts 1080/2412 vs the original 14400/32000 | touch coordinates get compressed | first make the device node appear; then change the driver assertion to 14400/32000 and scale from raw |
| B | firmware `goodix_firmware_m11a` / config group not extracted | may fail to probe the chip id | needs a `/vendor/firmware` dump from K60 Android |
| C | cold-boot IOVDD | only warm boot has 1.8 V | first pass is warm boot only (doc §2.4) |

## Failure modes and fallbacks

- If `ml_io_map(SE_PHYS)` also hangs → switch to bitbang (the driver already carries a `bitbang_transfer` path).
- If probe still fails after GPIO71 is driven high → go back to Android, warm-reboot, then `fastboot boot` (keeps IOVDD).
- Rollback image: the image from the previous kernel `5c3b9602`.
