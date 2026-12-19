# Battery stack build integration (SA-01)

> Source: subagent SA-01, 2026-11-12
> Status: read-only research complete, conclusions recorded, the changes were made accordingly
> Related: `docs/research/battery/RESEARCH.md`, `drivers/PongPower/`, `patches/xnu/0602-k60-physical-battery.patch`

---

## 1. The 4 changes `scripts/build-xnu-4k-baseline.sh` needs

Upstream 1,293 lines vs our 1,244, 8 hunks, **4 of them battery-related**:

| # | Upstream line | Our location | Content |
|---|---|---|---|
| 1 | 576 | 558 | `bsd_init.o_CFLAGS_ADD` adds `-DXNU_K60_PHYSICAL_BATTERY=${XNU_K60_PHYSICAL_BATTERY:-0} ` |
| 2 | 625 | 607 | `IOKitBSDInit.cpo_CFLAGS_ADD` adds the same macro (**most critical**, 0602's call site is in this file) |
| 3 | 1112-1127 | 1094-1098 | bootstrap link block: `BOOT_ARCHIVES` + `if [ "${XNU_K60_PHYSICAL_BATTERY:-0}" = 1 ]` → `K60_BATTERY_ARCHIVE=${XNU_K60_PHYSICAL_BATTERY_ARCHIVE:-$ROOT/build/k60-physical-battery/libK60PhysicalBattery.a}` → force_load → `EXTRA_MAKE_ARGS+=("LD_KERNEL_ARCHIVES=$BOOT_ARCHIVES")` |
| 4 | 1170-1184 | between the `fi` at 1140 and 1141 | final link block: `echo K60DIAG` + the same check + the archive added to `PLATFORM_ARCHIVES`/`PLATFORM_DEPENDENCIES` |

**dtor lowering needs no script change** — neither version carries that flag; it lives in `CROSS_EXTRA_FLAGS` at `build-k60-physical-battery.py:313-317` and `unixnu/kernel.py:79`.

**Hunks not to copy**: `ditto`→`cp`(206), `installhdrs` host vars(238), blank line(438), trailing make host vars(1280). Those are upstream adapting to its own environment.

## 2. `configs/mondrian_defconfig`

Local 68 lines; append two lines after `CONFIG_XNU_BUILD_ARCHIVES=y` (matching upstream 69-70):

```
# K60 PMIC-GLINK battery: registers only after an authenticated PAS1 lease
CONFIG_XNU_K60_PHYSICAL_BATTERY=y
```

⚠️ **Do not copy** upstream's `OWNER_DATA_VOLUME_UUID` — that is its own seed.

## 3. The full chain from the `0602` patch to the macro

The patch touches only `iokit/bsddev/IOKitBSDInit.cpp`, hunk `@@ -109,8 +109,16 @@`, and the macro appears twice:
- `extern "C" void k60_physical_battery_start(void);` before `IOKitBSDInit()`
- the call after `publishResource("IOBSD")`

**Chain**:

```
configs/mondrian_defconfig
  CONFIG_XNU_K60_PHYSICAL_BATTERY=y
    ↓ unixnu/config.py:82-107  parse_config (strip the CONFIG_ prefix, y→True)
  XNU_K60_PHYSICAL_BATTERY = True
    ↓ unixnu/kernel.py:11-18   xnu_env (True→'1')
  environment variable XNU_K60_PHYSICAL_BATTERY=1
    ↓ build-xnu-4k-baseline.sh:576/625  ${...:-0}
  make adds -D to bsd_init.o / IOKitBSDInit.cpo
```

`patch -p1 --dry-run` passes **cleanly** on the xnu 8796 tree.

## 4. `scripts/build-k60-physical-battery.py`

345 lines, byte-identical to upstream.

**Arguments**: `--tree` / `--output-dir`(required) / `--framework` / `--hardware-dtb`(required) / `--battery-module`(required) / `--charging-wire` / `--discharging-wire` / `--notification-wire` / `--sdk-root` / `--emit-config-only`

**Outputs**: `K60BatteryConfig.generated.c`, `K60BatteryProtocol.generated.h`, `captured-board-config.bin`, `build-report.json`, `libK60PhysicalBattery.a`

**Timing** (critical): it must run **after** `installhdrs` at `build-xnu-4k-baseline.sh:233` has produced `.cache/fakeroot/.../IOPMPowerSource.h` (otherwise `ValueError 'Build the real Darwin22 Kernel SDK'`), and **before** the `make build` at 1231.

How it is actually done:
1. Run the main script once (it reports missing at 1119/1179 and exits 1; by then fakeroot is ready)
2. Run this script
3. Run the main script again

**Argument values**:
- `--framework` must point at a core containing `scripts/unixnu/devicetree.py` — our repository has no `scripts/unixnu`, so use `/opt/k60/trees/k60build`
- `--hardware-dtb` can use `/mnt/e/k60-work/reports/live-6033dbec-fdt.dtb` (all six required compatibles present)
- `--battery-module` (the AArch64 ELF of `qti_battery_charger_main_m81`) **was not found on this machine — hard gap**

## 5. Missing registration points

| What is missing | Evidence | Fix |
|---|---|---|
| The build input tree has no `drivers/PongPower` | `sync-device-input.py --check` reports 17 pending syncs | run the sync without `--check` |
| `series` inconsistent in three places | `porting-gate --quick` blocks | the three: `SERIES-FINAL.txt` (last entry 0600, missing 0602), `/tmp/usb-cdc-mainline/device/patches/xnu/series`, the repository `series` (already has it at line 216). Both device trees also lack the 0602 patch file itself |
| `porting.toml` power section paths lack `drivers/PongPower/**` | upstream has it at `porting.toml:153`; locally `check-porting-paths.py` reports 13 errors | add it |
| Nothing anywhere invokes the archive build script | a grep over our tree and upstream only hits the script itself | an explicit step must be added |
| **No need to add**: `board.toml` components/archives | upstream did not add it either | — |
| **No need to add**: `k60_battery=1` | the default is already 1 | — |
| Stale documentation | `EIGHT-STEPS.toml:402` says "our repository has no PongPower directory" | update it |

## 6. Runtime behaviour without a PAS1 lease (conclusion from reading the code)

`K60Battery.cpp:416-434`:

```
/chosen lacks k60-adsp-glink-handoff (spelling per K60BatteryConfig.h:17)
  → lease = K60ConfigNoOwnership (-4)
  → print "K60Battery: blocked rc=-4: no authenticated exclusive PAS1/SMEM/GLINK
     platform handoff; no MMIO, FIFO writes or power-source publication"
  → return
```

**Consequences**:
- `new K60Battery` / `attach` / `begin` / `IOPMPowerSource::start` **none of them run**
- **not a single battery object is created**
- the system has no battery power source (userland shows no battery / unknown)
- **no panic, no faked charge level**

`flags != 0xF` or `epoch == 0` also goes blocked.
Even with a valid lease, the RAM overlap check at `K60PmicGlink::open():112` and `115-120`,
and the SMEM item validation in `discover()`, will each reject and only print a log line.

**Nothing in the repository produces this property** (a grep hits only `K60BatteryConfig.h:17`),
and the dts has no ADSP node either — **the current runtime is necessarily blocked**.

## 7. Order of execution (by importance)

1. Add the two lines to `configs/mondrian_defconfig`
2. The 4 build script changes (**the IOKitBSDInit macro is the most critical**)
3. Sync the build input (`sync-device-input.py`)
4. `series` consistent in all three places + copy the 0602 patch file into both device trees
5. Add `drivers/PongPower/**` to the power section of `porting.toml`
6. The archive build step (`build-k60-physical-battery.py`)
7. **On the first enable, delete `IOKitBSDInit.cpo` / `bsd_init.o`** — make's stamp does not track the battery macro

## 8. Hard gap

`--battery-module` needs the AArch64 ELF of `qti_battery_charger_main_m81`, **which this machine does not have**.
That ELF is a required input of `build-k60-physical-battery.py`, used to extract the PMIC GLINK protocol constants.
Without it the archive cannot be built and the battery stack cannot be compiled in.

**How to obtain it**: from the K60's `/vendor/lib64/hw/` or the Android `qti_battery_charger` module,
or use `--emit-config-only` to generate the config first and see which fields are missing.
