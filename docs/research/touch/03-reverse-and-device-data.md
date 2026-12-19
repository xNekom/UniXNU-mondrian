# Touch ③ Decompiled material + device data

> Status: ◐ partially complete. Evidence level: measured (FDT/logs) + documentation (kext strings).

## Decompile / binary extraction

| # | Target | Command | sha256 / result | Purpose |
|---|---|---|---|---|
| 1 | K60 live merged FDT | `adb shell "cat /proc/device-tree/..."` → `live-6033dbec-fdt.dtb` | `95c02052b773a1b8df8ec20f6368ba80c87717206ed40682046e2ad6f29fdac8` (919,210 B, FDT v17) | ground truth for every property of the touch node |
| 2 | 20G81 kernelcache | `img4` decompress | 48,644,096 B, `/mnt/e/hackios/UniXNU/out/ipsw/20G81/kernelcache.decompressed` | confirmed there is no `IOHIDEventSystemClientCreateWithType` (userland goes through HID.framework) |
| 3 | pong protocol core | `git show FETCH_HEAD:bsd/dev/pong_goodix.c` | 36,603 B original patch `scratch/pong-drivers/…pong-touch-console.patch` | source of the protocol core |

## Device data

| # | Data | Value | Source |
|---|---|---|---|
| 1 | touch SPI controller | `spi@990000`, QUPV3_1 SE0 | live FDT |
| 2 | interrupt number | GPIO 21 → GIC SPI **605** | `GOODIX-TOUCH-PORT.md §3.4` |
| 3 | display panel | 1440×3200, DSI0 `0x0ae94000` | kernel log `K60 PANEL: DSI0 version=0x20060000` |
| 4 | first on-device log | `Pong touch: missing/incompatible Pong DT; SKIP` (no ADT node) → after adding the node `Pong touch HID: real touch device unavailable (Operation timed out)` (userland waited 30 s on `/dev/pong-touch` and timed out) | `evidence/usblog-20261108-180257`, `usblog-20261108-210018` |

## Gaps

- ❌ K60 Android's `goodix_ts.ko` (the factory driver) was not decompiled, because this machine has no Android partition dump.
- ❌ the `goodix_firmware_m11a` firmware binary was not extracted.

## 2026-11-09 00:05 — firmware extracted from the device (major addition)

Once the device was back on Android it was pulled directly over adb, and **the sha256 matches the device exactly**:

| File | Size | sha256 | Device path |
|---|---|---|---|
| `goodix_firmware_m11a.bin` | 223,744 B | `1e647510cdc4c0293aa06fa7cb5d0a2f3558fcc151ac2785786fa6c31b560509` | `/vendor/firmware/` |
| `goodix_cfg_group_m11a.bin` | 1,627 B | `a730e3f1238d651c531bc375fb477c6036f7112570cbc98220bf5e50a6f8af79` | `/vendor/firmware/` |

Local copies: `/mnt/e/k60-work/scratch/goodix-fw/`

**Header parse**:
```
offset 0x00: f8 69 03 00   (length?)
offset 0x04: 67 54 5b 78
offset 0x08: "BERLIN"       ← chip family confirmed
offset 0x0E: 02 00
offset 0x10: 04 39 39 31 36 52   ← "9916R" = GT9916
```
→ **Goodix Berlin-D / GT9916**, matching the protocol target of the pong driver.

**Significance**: the earlier `goodix: no valid firmware version: 00 00 ...` happened because the chip was never correctly initialised (clock/SE mode), but **the firmware itself is now in hand**, so a firmware download path can be added to the driver (cf. `goodix_firmware_download` in Linux `goodix.c`).

**Other Android measurements (they also confirmed other sub-agents' hypotheses)**:
- `/vendor/firmware_mnt/image/slpi.b00…b08` **exists** → the sensors-porter's SLPI hypothesis holds
- `/vendor/firmware/wlan/qca_cld/qca6490/` **exists** → the wifi-porter's firmware path hypothesis holds
- `/vendor/etc/sensors/config/{lsm6dso,qmc6308,stk3bcx}_0.json` **exists** → the sensors-porter's part numbers are right
