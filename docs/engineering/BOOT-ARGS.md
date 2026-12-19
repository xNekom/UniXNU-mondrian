# Boot argument reference

> Generated 2026-11-12. Purpose: put "what every boot-arg accepts, what the default is,
> and what happens when it is wrong" in one place. P-144 (`pong_metal=2` does not publish)
> and P-145 (`pong_adreno_start` was never set) were both caused by unclear argument
> semantics.

**Hard limit: arm64 boot-args cap at 608 bytes** (space separators included). Currently 30 entries at 591 bytes, 17 left.

## At a glance

| Argument | Area | Accepted values | When unset | Pitfall |
|---|---|---|---|---|
| `k60bt_delay` | Bluetooth | seconds, cap `K60_PROBE_MAX_DELAY_SECS` | `K60_PROBE_DELAY_SECS` | `0507-k60-bt-readonly-probe.patch:251`; only takes effect while `k60.stage == 1`, so the probe waits for the CDC console to start draining before it touches SE/GCC registers, otherwise the first access dies and no log survives |
| `k60bt_step` | Bluetooth | 1..`K60_PROBE_MAX_STEP` | `K60_PROBE_MAX_STEP` | `0507:252`; below 1 or above the cap is clamped back into range, used to park the probe at a given step instead of running it to the end |
| `k60bt_warm` | Bluetooth | boolean | off | `0510-k60-bt-firmware-addon.patch:221`; declares PM8350 S10/S11/S12, PM8350C S1, PMR735A L7 as already powered, and the driver stops voting for them itself |
| `pong_adreno_start` | GPU platform | must == 1 | unset = does not start | without it the whole GPU stack never runs, yet the log carries no error (P-145) |
| `pong_metal` | GPU / Metal | must == 1 | unset = does not publish | set to 2 it is stable but does not publish; judging Metal from a 2 log means Metal was never tested (P-144) |
| `pong_gpu_scanout` | GPU / display | must == 1 | unset = software path | the official next_action requires confirming the accelerator has published before turning it on |
| `pong_gpu_pool_mib` | GPU | any uint | code default | — |
| `pong_metal_opens` | GPU / Metal | any uint | code default | — |
| `pong_ufs_readwrite` | storage | boolean | read-only | writing to disk modifies the Data volume |
| `native-ufs` | storage | any | code default | board.toml already sets native-ufs=1 |
| `native-ufs-probe` | storage | any | code default | — |
| `native-ufs-wait` | storage | 0=Paced 1=Spin 2=Sleep | 1 (Spin) | >2 is ignored and falls back to the default |
| `sheng-data-reset` | storage | 1 or 2 | no reset | wipes Data |
| `k60_touch_se` | touch | 0..7 | 6 | set explicitly to 6 on 2026-11-12; <6 does not publish the device |
| `k60_touch_rcg` | touch | 0 or 1 | 0 | — |
| `k60touchhz` | touch | ≤ 15000000 | 4000000 | out of range is rejected as a whole |
| `k60touchdelay` | touch | ≤ 60 (seconds) | 8 | out of range is rejected as a whole |
| `touch_flip` | touch | 0..3 | 0 | above 3 is rejected as a whole |
| `pong_touch` | touch | boolean | 1 | 0 and the whole touch line never runs |
| `pong_init_path` | boot chain | path | code default | — |
| `k60_autoreset` | self-test | seconds | no reboot | used for unattended loops when there is no watchdog; the bootable image of 2026-11-11 carried 300; give it plenty while debugging, otherwise a userland crash resets immediately and no log is captured |
| `applog` | debug | boolean | off | routes userland logs to the kernel console; without it the reason SpringBoard crashed stays kernel-side only, `cs_invalid_page` is visible but the process log is not |
| `k60_selftest_reboot` | self-test | seconds | no reboot | 23 wasted bytes for a manual test, can give way to a GPU switch |
| `k60_console_export` | debug | boolean | off | `0243-k60-console-export.patch` exports the kernel console to USB EP0 | works together with `k60_usblog` |
| `k60_usblog` | debug | 0/1/2 | code default | `0300-k60-usblog-ep0.patch` USB log level | the main log channel when flashing |
| `k60_usbvend` | debug / USB | 0/1/2 | 0 (= 0409 as-is) | `0410-k60-usb-vendor-loopback.patch`: 0 = 67-byte two-interface CDC-ACM, no loopback; 1 = 98-byte composite descriptor (IAD + IF2 vendor 0xff/0xfe, EP 0x03 OUT / 0x83 IN) + EP6→EP7 loopback; 2 = console descriptor unchanged, loopback runs on the CDC data pair EP2→EP3 (verifiable with an ordinary COM port) | mode 1's IF2 has no host-side driver, open it with libusb directly; mode 2 requires `k60_usblog` to be on at the same time (the console gives way to the loopback) |
| `pong_modem` | uint32 | 0 | `patches/xnu/0621-k60-modem-pas.patch:325` | `bsd/dev/pong_modem_pas.c` | 0 = quiet; 1 = modem image stage; 2 = image + QRTR verdict `K60MODEM qrtr: verdict ok` (cellular L3). |
| `k60_wallpaper_reset` | uint32 | 0 | `userland/ui_compat.c:677` | `select_initial_wallpaper()` | 1 = SpringBoard restores the stock 7410 wallpaper through the native setter on the next boot (springboard F1). |
| `k60_backlight` | uint32 | 1 | `drivers/PongAdreno/K60Backlight.cpp:399` | `k60_backlight_start()` | 0 = never start the backlight service (panel keeps the DBV bring-up left, 0xff). |
| `k60_backlight_control` | uint32 | **1** | `drivers/PongAdreno/K60Backlight.cpp:292` | `K60Backlight::publishFirst()` | 1 = impersonate AppleARMBacklight and publish `backlight-control`; 0 = publish the level only, never claim the control property (int-236 escape hatch). |
| `k60_backlight_invert` | uint32 | 0 | `drivers/PongAdreno/K60Backlight.cpp:346` | `K60Backlight::start()` | 1 = invert the level-to-DBV mapping when the panel is wired the other way round. |
| `pong_thermal_bias` | int32 (mC) | 0 | `drivers/PongThermal/pong_thermal.c:277` | `pong_thermal_start()` | Synthetic offset added to every sensor reading so a cold device can be pushed up the zone ladder: 50000 = level 1, 75000 = level 2, 85000 = level 3. |
| `gprobe` | uint32 | 0 | `drivers/PongAdreno/PongDsiPanel.cpp:330` | `pong_panel_bring_up()` / `pong_panel_sample()` | 1 = arm the bounded 120 s panel-cadence observation window (GCC_DISP_AHB gate, DISPCC, MDSS) and let `K60 CADENCE:` lines print; 0 = the sample hook stays silent unless the one-shot post-bring-up check is still pending. |
| `k60_fontscale` | display | integer | code default | `0214-k60-console-font-scale.patch` console font scale | — |
| `k60_textonly` | display | boolean | code default | run the text console only, never initialise the graphics framebuffer | use it to isolate display problems |
| `fb_threads` | display | integer | code default | `zzzz…-pong-hackios-ui-foundation.patch` framebuffer thread count | — |
| `k60_init_blob` | boot chain | boolean | off | `0391-k60-embedded-init.patch` enables the embedded init blob | off means no `/private/var/pong/init` |
| `k60_launchd_cache` | boot chain | boolean | off | `0391-k60-embedded-init.patch` deploys the launchd cache (22 jobs)| depends on `k60_init_blob` |
| `launchd_unsecure_cache` | boot chain | boolean | code default | allow an unsigned launchd cache | used together with `k60_launchd_cache` |
| `k60_tolerate_cache_loader` | boot chain | boolean | off | `0314-k60-kern-exit-tolerate-and-clean.patch` tolerate cache loader failures | — |
| `k60_entitlement_allow` | security | boolean | off | `0330-k60-entitlement-allow.patch` relaxes entitlement checks | — |
| `k60_skip_iosurface` | GPU/IOKit | boolean | off | `0332-k60-skip-prelinked-load.patch` skips the prelinked IOSurface load | P-13x: avoids a second IOSurfaceRoot |
| `k60_skip_firmware_mount` | storage | boolean | off | `0320-k60-skip-firmware-mount.patch` skips mounting the firmware partition | speeds up boot |
| `k60_panic_reset` | diagnostics | boolean | off | `0334-k60-panic-reset-fastboot.patch` reboots automatically after a panic | for debug loops |
| `pong_allow_unauthenticated_root` | security | boolean | off | `zzzz…-pong-development-root-policy.patch` | — |
| `pong_software_keybag` | security | boolean | off | `0211-k60-display-startup.patch` software keybag | — |
| `pong_data_mount` | storage | boolean | off | `offline-owner-systemos-mount.patch` mounts the Data volume | used together with `pong_data_rw` |
| `pong_data_rw` | storage | boolean | read-only | `offline-owner-systemos-mount.patch` Data volume writable | writing to disk modifies Data |
| `xpcproxy_idversion` | boot chain | boolean | off | `zzzz…-pong-hackios-launchd-exec.patch` xpcproxy version compatibility | — |

## Argument by argument

### `pong_adreno_start`

- **Area**: GPU platform
- **Accepted values**: must == 1
- **When unset**: unset = does not start
- **Effect**: PongAdrenoPlatform.cpp:479 starts the Adreno platform thread; otherwise it returns straight away
- **Pitfall**: without it the whole GPU stack never runs, yet the log carries no error (P-145)
- **Source**: `drivers/PongAdreno/PongAdrenoPlatform.cpp:479`

### `pong_metal`

- **Area**: GPU / Metal
- **Accepted values**: must == 1
- **When unset**: unset = does not publish
- **Effect**: PongAdrenoNativeGlue.cpp:30 sets PongMetal20G81Enabled; :44 publishes the IOAcceleratorES provider
- **Pitfall**: set to 2 it is stable but does not publish; judging Metal from a 2 log means Metal was never tested (P-144)
- **Source**: `drivers/PongAdreno/PongAdrenoClient.cpp:202`
- **Source**: `drivers/PongAdreno/PongAdrenoNativeGlue.cpp:30`
- **Source**: `drivers/PongAdreno/PongAdrenoNativeGlue.cpp:62`

### `pong_gpu_scanout`

- **Area**: GPU / display
- **Accepted values**: must == 1
- **When unset**: unset = software path
- **Effect**: PongAdrenoScanout.cpp:44 is what lets the GPU scanout path run
- **Pitfall**: the official next_action requires confirming the accelerator has published before turning it on
- **Source**: `drivers/PongAdreno/PongAdrenoScanout.cpp:44`

### `pong_gpu_pool_mib`

- **Area**: GPU
- **Accepted values**: any uint
- **When unset**: code default
- **Effect**: PongAdrenoCp.cpp:312 GPU pool size (MiB)
- **Source**: `drivers/PongAdreno/PongAdrenoCp.cpp:312`

### `pong_metal_opens`

- **Area**: GPU / Metal
- **Accepted values**: any uint
- **When unset**: code default
- **Effect**: NativeAdrenoAccelerator.cpp:31 concurrent open limit
- **Source**: `drivers/PongAdreno/submit/NativeAdrenoAccelerator.cpp:31`

### `pong_ufs_readwrite`

- **Area**: storage
- **Accepted values**: boolean
- **When unset**: read-only
- **Effect**: PongUfsTransport.cpp:389 allows UFS writes
- **Pitfall**: writing to disk modifies the Data volume
- **Source**: `drivers/NativeUfs/PongUfsTransport.cpp:389`

### `native-ufs`

- **Area**: storage
- **Accepted values**: any
- **When unset**: code default
- **Effect**: NativeUfs.cpp:147 enables the UFS driver
- **Pitfall**: board.toml already sets native-ufs=1
- **Source**: `drivers/NativeUfs/NativeUfs.cpp:147`

### `native-ufs-probe`

- **Area**: storage
- **Accepted values**: any
- **When unset**: code default
- **Effect**: NativeUfs.cpp:144 probe mode
- **Source**: `drivers/NativeUfs/NativeUfs.cpp:144`

### `native-ufs-wait`

- **Area**: storage
- **Accepted values**: 0=Paced 1=Spin 2=Sleep
- **When unset**: 1 (Spin)
- **Effect**: PongUfsTransport.cpp:174 completion wait policy (ported from the official CompletionWait.h on 2026-11-12)
- **Pitfall**: >2 is ignored and falls back to the default
- **Source**: `drivers/NativeUfs/PongUfsTransport.cpp:174`

### `sheng-data-reset`

- **Area**: storage
- **Accepted values**: 1 or 2
- **When unset**: no reset
- **Effect**: NativeRamBlock.cpp:79 Data volume reset
- **Pitfall**: wipes Data
- **Source**: `drivers/NativeRamBlock/NativeRamBlock.cpp:79`

### `k60_touch_se`

- **Area**: touch
- **Accepted values**: 0..7
- **When unset**: 6
- **Effect**: touch stage: 1 maps only 2 GPIO/AVDD 5 identify 6 publish /dev/pong-touch 7 GPIO identify
- **Pitfall**: set explicitly to 6 on 2026-11-12; <6 does not publish the device

### `k60_touch_rcg`

- **Area**: touch
- **Accepted values**: 0 or 1
- **When unset**: 0
- **Effect**: forces the RCG clock path

### `k60touchhz`

- **Area**: touch
- **Accepted values**: ≤ 15000000
- **When unset**: 4000000
- **Effect**: SPI frequency
- **Pitfall**: out of range is rejected as a whole

### `k60touchdelay`

- **Area**: touch
- **Accepted values**: ≤ 60 (seconds)
- **When unset**: 8
- **Effect**: how long to wait after boot before touching the touch controller
- **Pitfall**: out of range is rejected as a whole

### `touch_flip`

- **Area**: touch
- **Accepted values**: 0..3
- **When unset**: 0
- **Effect**: coordinate flip: bit0 flips X, bit1 flips Y
- **Pitfall**: above 3 is rejected as a whole

### `pong_touch`

- **Area**: touch
- **Accepted values**: boolean
- **When unset**: 1
- **Effect**: master switch for touch
- **Pitfall**: 0 and the whole touch line never runs

### `pong_init_path`

- **Area**: boot chain
- **Accepted values**: path
- **When unset**: code default
- **Effect**: path where init lives

### `k60_selftest_reboot`

- **Area**: self-test
- **Accepted values**: seconds
- **When unset**: no reboot
- **Effect**: automatic reboot after an unattended self-test
- **Pitfall**: 23 wasted bytes for a manual test, can give way to a GPU switch

## How the three GPU switches depend on each other

```
pong_adreno_start=1    -> platform thread starts -> CP backend -> native_adreno_publish
                          -> PongAdrenoConfigureService
pong_metal=1           -> only after all of the above succeeds does it publish the IOAcceleratorES provider
pong_gpu_scanout=1     -> should only be turned on once the accelerator has published
```

The dependency between the three is serial: if the previous one did not succeed, turning the next one on means nothing.

## Byte budget

```
cap 608
current 30 entries at 591, 17 left
pong_metal=1        needs 13  -> over by 7
pong_gpu_scanout=1  needs 19  -> over by 14
```

Candidate to give way: `k60_selftest_reboot=300` (23 bytes, not needed for a manual test).

## Current state (2026-11-12)

Enabled:

```
pong_adreno_start=1   platform thread
pong_metal=1          accelerator publish
k60_touch_se=6        touch publish
```

Not enabled (dependency order says these come later):

```
pong_gpu_scanout=1    needs 19 bytes, 17 left —— the official path requires confirming the accelerator has published first
```

To make room for `pong_metal=1`, `k60_selftest_reboot=300` was removed (23 bytes).
It is the auto-reboot watchdog after an unattended self-test: not needed for a manual
on-device test, and it reboots the device mid-observation.

---

### `k60_battery`

| Item | Value |
|---|---|
| Type | uint32 |
| Default | 1 (enabled) |
| Source | `drivers/PongPower/K60Battery.cpp:420` (`PE_parse_boot_argn("k60_battery", &enabled, sizeof(enabled))`)|
| Effect | 0 = never start the battery service; non-zero = allow it to start |

**Note**: non-zero only means "allowed to try". `k60_physical_battery_start()` then requires
the `k60-adsp-glink-handoff` property in `/chosen`, with all four flags in that record true
(Authenticated / ResourcesHeld / GlinkExclusive / FreshHostFifos).
Without this PAS1 lease it prints
`K60Battery: blocked rc=N: no authenticated exclusive PAS1/SMEM/GLINK platform handoff`
and returns, **it publishes no fake battery level**.

So `k60_battery=0` is off outright, and `k60_battery=1` (the default) is "start only with a
lease". There is no third state —— there is no "force start" switch.

### `pong_rail_probe`

| Item | Value |
|---|---|
| Type | uint32 |
| Default | 0 (no probe, no boot maps RSC) |
| Values | 0 / 1 |
| Source | `patches/xnu/0614-k60-adsp-call-site.patch` (`PE_parse_boot_argn("pong_rail_probe", &pong_rail_probe, sizeof(pong_rail_probe))`), implemented in `drivers/PongPower/K60PmicRail.c` |
| Effect | 1 = after the Data volume mounts, **read-only** once, the RPMh `cmd-db` and DRV-2's `0x17a20000`, printing three `K60RAIL` lines (cmd-db magic, ldoc2 address and level, RSC layout) |

**Why it is off by default**: HR-01 in `docs/ops/HARD-RULES.md` forbids touching RSC by
default —— on 2026-11-09 two early-boot first reads killed the whole device immediately
(zero console). The 2026-11-14 `rail-20261114h` run proves that **read-only after the Data
mount** does not die
(`E:\k60-work\evidence\usblog-20261114-railh\console.log:477-479`, 3,366 lines, 129 lines of
SpringBoard, `panicMarker=null`), but one survival is not enough to make it the default. So:
read-only, single-shot, and it must be enabled explicitly; **writing TCS and
`CONTROL_TRIGGER` stays banned outright**, supply voting waits on the ABL route.

### `pong_handoff_publish`

| Item | Value |
|---|---|
| Type | uint32 |
| Default | 0 (does not publish) |
| Values | 0 / 1 |
| Source | `patches/xnu/0619-k60-adsp-glink-handoff.patch` (`iokit/bsddev/IOKitBSDInit.cpp`, `PE_parse_boot_argn("pong_handoff_publish", …) == 1u`)|
| Effect | 1 = run `k60_adsp_handoff_publish()` early in IOKitBSDInit: claim owner=1 → parse the battery board configuration → range overlap check → `/chosen` lookup → `k60_adsp_owner_acquire` (stages 1–4: PAS1 bring-up / discovery / build / self-parse) → publish the 104-byte authenticated lease. On success it prints `K60Handoff: published authenticated PAS1 epoch=%u bytes=104 flags=15`, on failure `K60Handoff: PAS1 bring-up/retained ownership failed rc=%d`. |

**Current state (2026-11-15)**: after owner=1 claims first, `kern_exec.c`'s legacy
`k60_adsp_startup_claim(2u)` fails and prints
`K60PAS legacy startup excluded by earlier ADSP owner/attempt` —— under this argument that
line is the **expected output**, proof that the publisher ran first.
The payload is the kernel-embedded `k60_adsp_blob` (26-record container, the P-197
workaround), unrelated to `pong_adsp`'s md0 dead end.

### `pong_adsp`

| Item | Value |
|---|---|
| Type | uint32 |
| Default | 0 (no probe) |
| Values | 0 / 1 |
| Source | `drivers/PongPower/K60AdspBoot.c` (`PE_parse_boot_argn("pong_adsp", &enabled, sizeof(enabled))`)|
| Effect | 1 = start the ADSP PAS1 probe: read the 24-segment image, compute the SMC parameters, print the `rc` of every segment |

**Current state (2026-11-13)**: the probe gets md0's geometry from `memdev`, but `vmd0`
records a firmware virtual address that XNU cannot read (`esr 0x96000010`, see
`docs/research/audio/ADSP-MD0.md`). So `pong_adsp=1` is diagnostic only for now and cannot be
treated as a working prerequisite for audio or battery.

### `sheng-gpu-addon`

| Item | Value |
|---|---|
| Type | uint32 |
| Default | 0 (no union mount at all) |
| Values | 0 / 1 |
| Source | `patches/xnu/zzy-native-gpu-addon-mount.patch` (`PE_parse_boot_argn("sheng-gpu-addon", &enabled, sizeof(enabled))`, `native_gpu_addon_prepare()`), implemented in `bsd/kern/kern_exec.c` |
| Effect | 1 = once the Data volume has mounted and **before** launchd starts, union `/private/var/ngpu/addons` read-only onto `/System/Library/Extensions`, and union `/private/var/ngpu/daemons` onto `/System/Library/LaunchDaemons` |

**Why it is needed**: `0610-k60-metal-plugin-deploy.patch` writes the 51,278,451-byte Metal
plugin (`PongAdrenoMetal.bundle`, containing `PongMetalBridge.dylib` 33,146,048 B and
`libvulkan_freedreno.dylib` 18,036,688 B) from the kernel into `/private/var/ngpu/addons`, but
Metal's native discovery path only looks at `/System/Library/Extensions/<name>.bundle`. Without
this union the plugin sits on the Data volume and is never loaded, and userland keeps printing
`software-only platform` (`userland/ui_compat.c:510`).

**Why it is off by default**: it rewrites the visibility of a sealed system directory, and any
anomaly affects launchd and every process; verify it on device as opt-in first (criteria:
`native_gpu_addon_prepare` prints the mount succeeded + `software-only platform` no longer
appears + `[direct scanout]` appears), then decide whether it becomes the default once there
are no side effects. A missing directory or a refused mount only prints a failure, it does not
panic.

### `gprobe`

| Item | Value |
|---|---|
| Type | uint32 |
| Default | 0 |
| Values | 0 / 1 |
| Source | `drivers/PongAdreno/PongDsiPanel.cpp:330` (`PE_parse_boot_argn("gprobe", &probe, sizeof(probe)) && probe == 1`), set at the end of `pong_panel_bring_up()`; consumed by `pong_panel_sample()` (called every frame from `PongAdrenoScanout.cpp:171`) |
| Effect | 1 = start the bounded (120 s) panel-cadence observation: read the `GCC_DISP_AHB` clock gate, the `DISPCC` and `MDSS` counters, and print a `K60 CADENCE:` line every 5 seconds; 0 = only the one automatic check right after bring-up still runs, all other sampling is silent |

**Why it is needed**: the display line has to answer "is the panel really refreshing at 120 Hz,
are frames being dropped", and the only source is the `DISPCC`/`MDSS` cadence counters; those
registers sit outside the `IO_MAP_SIZE` 8 MiB window (P-63) and must be mapped separately with
`ml_io_map`, so it can only be enabled on demand, never left on permanently.

**Pitfall**: the window is **bounded** (it closes itself once
`elapsed >= 120 * NSEC_PER_SEC`), do not expect `K60 CADENCE:` lines for the whole boot; a
`GCC_DISP_AHB off` line means the clock gate is still closed and `DISPCC`/`MDSS` are not read at
all (no MMIO to an unpowered block, the same shape as P-161/HR-01). With the mapping missing it
prints `no GCC mapping` / `no DISPCC mapping` and returns, it does not panic.
