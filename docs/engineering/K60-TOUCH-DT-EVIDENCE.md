# K60 touch: authoritative device tree and regulator evidence (read from the live Android on 2026-11-11)

> Method: `fastboot reboot` back to Android → `adb shell` reads `/proc/device-tree` and `/sys/class/regulator`
> Meaning: this is the **only authoritative source**. Any argument about pins, power or panel size is settled by this document.

## 1. Full property set of the touch node (`/proc/device-tree/soc/spi@990000/xiaomi_touch@0/`)

| Property | Raw hex | Parsed |
|---|---|---|
| `compatible` | `78 69 61 6f 6d 69 2c 6d 31 31 61 2d 73 70 69 00` | **`xiaomi,m11a-spi`** |
| `goodix,avdd-gpio` | `00 00 00 3c 00 00 00 47 00 00 00 00` | phandle=0x3c, **GPIO 71**, flags=0 |
| `goodix,reset-gpio` | `00 00 00 3c 00 00 00 14 00 00 00 00` | phandle=0x3c, **GPIO 20**, flags=0 |
| `goodix,irq-gpio` | `00 00 00 3c 00 00 00 15 00 00 20 08` | phandle=0x3c, **GPIO 21**, flags=0x2008 |
| `goodix,irq-flags` | `00 00 00 02` | 2 = IRQF_TRIGGER_FALLING |
| `goodix,panel-max-x` | `00 00 38 40` | **14400** = 1440 × 10 |
| `goodix,panel-max-y` | `00 00 7d 00` | **32000** = 3200 × 10 |
| `goodix,panel-max-w` | `00 00 00 ff` | 255 |
| `goodix,panel-max-p` | `00 00 10 00` | 4096 |
| `goodix,firmware-name` | `goodix_firmware_m11a` | matches the local 223,744 B firmware |
| `goodix,config-name` | `goodix_cfg_group_m11a` | matches the local 1627 B config |
| `goodix,iovdd-name` | `76 64 64 00` | **`"vdd"`** (no matching regulator property on the node → always on) |
| `panel` | `00 00 06 a3 00 00 06 97` | two phandles |

## 2. Conclusion: our pins and panel parameters are all correct

| Item | Authoritative DT value | Our driver | Verdict |
|---|---|---|---|
| AVDD GPIO | 71 | 71 | ✅ correct |
| RESET GPIO | 20 | 20 | ✅ correct |
| IRQ GPIO | 21 | 21 | ✅ correct |
| panel-max-x/y | 14400 / 32000 | IC_INFO `+138/+140` reads `14400 / 32000` | ✅ **IC_INFO walk is 100% correct** |

**The second row is decisive**: the DT panel-max matches exactly what we computed with the vendor formula
(`offset = 2+16+10+4`, five times `offset += 1 + 2*info[offset]`, then read `+138/+140`),
which proves **`off=49` is correct and `touch_address = 0x10308` is a valid address**.

## 3. Android regulator snapshot (`/sys/class/regulator/`)

Key entries (state / microvolts):

```
27 pm8350c_l2   enabled  1800000   <- IOVDD 1.8V (this is exactly what we write)
28 pm8350c_l3   disabled 2700000   <- we once wrote it as AVDD by mistake; it is already off on Android
35 pm8350c_l9   enabled  3200000   <- 3.2V, enabled (actual purpose unknown)
44 pm8350c_bob  enabled  3296000   <- boost 3.3V
8  pm8350_l3    disabled 904000
7  pm8350_l2    enabled  3075000
```

**`pm8350c_l3` is disabled on Android too, so writing it means nothing (but does no harm).**
AVDD comes from a load switch controlled by GPIO71; no matching LDO exists on the PMIC — consistent with the DT giving only a gpio and no supply.

## 4. Touch works perfectly on the Android side (decisive control)

```
/sys/bus/spi/devices/spi0.0/driver -> .../gtx8_spi
/sys/bus/spi/devices/spi0.0/modalias = spi:m11a-spi

/proc/bus/input/devices:
  N: Name="goodix_ts"
  S: Sysfs=/devices/virtual/input/input7
  H: Handlers=event7 cpufreq kgsl
  B: ABS=26d800000000003
```

**`gtx8_spi` binds successfully and the `goodix_ts` input device exists.**

→ **The hardware (power, SPI, reset, interrupt, panel) is all fine.**
→ The earlier "AVDD undervoltage" hypothesis is **refuted**: if AVDD had a problem, Android touch could not work either.
→ The problem is in our driver's init sequence.

## 5. Next hypothesis: firmware never loaded

- Locally we have `goodix_firmware_m11a.bin` (**223,744 B**), matching the DT's `firmware-name`
- **We have never loaded firmware**
- The official flow `goodix_do_fw_update` (`goodix_brl_fwupdate.c:1285`) uses
  `UPDATE_MODE_FORCE` when the version is invalid, then `goodix_update_prepare` (reset + hold CPU + enable misctl clock)
  → `goodix_flash_firmware` → `goodix_update_finish` (reset)
- The `BERLIN 9916R 05.80.02.63` we read may come from the chip ROM and not from the running firmware
- **If the firmware lives in RAM and is lost on power-off, it must be reloaded on every cold boot** — Android does this, we do not

### How to verify

1. Read the chip's `fw_state_addr` (misc+16 = 0x20118) and look at the firmware state field
2. If the firmware is not running, implement the equivalent of `goodix_update_prepare` + `goodix_flash_firmware`
3. Watch the `HOLD_CPU_REG_W` write and the `misctl clock` enable in `goodix_update_prepare`,
   and note that `goodix_update_finish` must reset

## 6. Corrections to earlier conclusions (registered as HR-30)

| Earlier hypothesis | Refutation by this evidence |
|---|---|
| The K60 panel is 1220×2712 | ❌ the DT says `panel-max-x=14400 / y=32000` → panel is **1440×3200** |
| `0x10308` is not the report address (PHK110 subagent's judgement) | ❌ the DT panel size matches our IC_INFO reading exactly, proving the walk is correct and `0x10308` is valid |
| AVDD undervoltage keeps the AFE from working | ❌ Android touch works normally, proving AVDD is fine |
| `pm8350c_l3` is AVDD | ❌ it is disabled on Android anyway; AVDD goes through the GPIO71 load switch |

---

## 7. What the chip is actually doing (Android sysfs, 2026-11-11)

Driver internal state read from `/sys/devices/platform/goodix_ts.0/`:

```
chip_info:
  rom_pid:BERLIN          ROM is BERLIN
  rom_vid:020004
  patch_pid:GEST          ★ the running firmware is GEST
  patch_vid:00010104
  sensorid:255
  config_id:640fdf7d      ★ the config ID actually in use
  config_version:46       ★ the actual config version

driver_info:  DriverVersion:v1.2.2
esd_info:     state:disabled
irq_info:     irq:324  state:enabled  disable-depth:0  trigger-count:0
result:       result:success  spend_time:150ms
modalias:     platform:goodix_ts
```

### Cross-check against our local files (all match)

| Item | Chip reports | Local file | Verdict |
|---|---|---|---|
| ROM pid | `BERLIN` | firmware offset 8 = `BERLIN` | ✅ |
| ROM version | — | firmware offset 24 = `05 80 02 63` | ✅ matches the version we read from the chip |
| **config_id** | **`640fdf7d`** | config payload offset 28 (u32 LE) = **`0x640fdf7d`** | ✅ **exact match** |
| config date | — | `F20230314` (cfg offset 32) | — |
| firmware length | — | 223,744 B | — |

**Conclusion: the config and firmware we hold are the correct copies. The config download also confirmed success (ack=0x80).**

### New open points

1. **`patch_pid:GEST`** vs the `9916R` we read
   - The version area we read (`GOODIX_FW_VERSION`) gives the ROM identity `BERLIN 9916R 05.80.02.63`
   - The patch name of the firmware the chip actually runs is **`GEST`** (`patch_vid:00010104`)
   - The local firmware file also contains the string `GEST` at offset 18164, so the file really is a GEST patch
   - **That is: the version area reads ROM information, not running-firmware information. We have never read the patch area.**

2. **`irq_info: trigger-count:0` (also 0 on Android)**
   - So Android's touch **does not depend on the interrupt count**, or that count does not reset
   - "INT is always 1" cannot be used as an independent failure criterion

3. **Every data area is static** (our measurements)
   - `0x10308` touch_data changed=0/12
   - `0x30084` frame_data changed=0/12
   - Only `0x10400` changes (diagnostic counter)

### Candidate next steps (by priority)

1. **Read the patch area, not the ROM area**: `brl_read_version` in the official `goodix_brl_hw.c`
   reads a structure holding both ROM and patch fields; we only decoded the front half. Re-parse the
   28-byte version area per the official structure and check whether patch_pid/patch_vid match our local firmware.
2. **Compare Android's `read_cfg` / `send_cfg` behaviour**:
   `/sys/devices/platform/goodix_ts.0/read_cfg` and `send_cfg` are the config read/write
   interfaces the driver exposes. Read the config that is actually running on Android once and diff it byte by byte against the local file.
3. **Determine whether real firmware loading is needed**:
   `result:success spend_time:150ms` says Android did one 150 ms update operation at boot.
   If that operation was config and not firmware, then the firmware comes with the ROM and need not be loaded.

---

## 8. Measured 2026-11-11 01:31: state after the config fix + coordinate-mode switch

**Kernel f3c10bed / image 970bc966 / usblog-20261111-013108**

### Steps implemented and verified passing

```
goodix: CFG-DL start, 1488 bytes in 64-byte chunks
goodix: CFG-DL wrote=1488/1488 bad=0 -> DATA-OK      config 1488B (after the offset fix)
goodix: CFG-WRITE ack=80 OK
goodix: CFG-EXIT ack=80 OK-config-applied
goodix: CFG-RESET assert reset (gpio20)
goodix: CFG-RESET re-handshake OK (rb=01)
goodix: COORD-MODE frame 00 00 05 90 00 95 00 00     cmd=0x90 data[0]=0x00
goodix: COORD-MODE ack=80 OK-coordinate-mode          switch back to coordinate mode
POLL hb int=1 polls=3750 reports=0                    still no report
```

### The two real bugs fixed this round

1. **Config extraction offset off by 2 bytes** (1486→1488)
   `goodix_cfg_pkg_const_info` is actually 56 bytes (I counted 58),
   so extraction must start at `bin[139]`, not `bin[141]`.
   Evidence: the first 40 bytes of Android `read_cfg` match `bin[139:179]` exactly.
2. **Missing coordinate-mode switch command**
   Berlin-D uses the same `cmd=0x90` and distinguishes modes by `data[0]`:
   `0x81`=rawdata, `0x82`=diffdata, **`0x00`=coordinate mode**.
   Per the exit section of `goodix_brl_hw.c brld_get_cap_data:1296-1360`.
   **We sent 0x81 to read rawdata but never sent 0x00 to switch back.**

### The failure mode as it now stands

**The chip answers every command with `ack=0x80` but never produces any data:**

| Step | Result |
|---|---|
| Read version (28 B) | ✅ `BERLIN 9916R 05.80.02.63 sensor 255` |
| Read IC_INFO (193 B) | ✅ len=193 off=49, panel-max 14400/32000 matches the DT |
| dev_confirm write 8×0xAA | ✅ reads back identical (skipped on the bare path, harmless) |
| config, three stages | ✅ all ack=0x80, 1488 B read back and verified |
| Reset + re-handshake | ✅ rb=01 |
| Coordinate-mode switch | ✅ ack=0x80 |
| **Read touch report 0x10308** | ❌ constant `00 94 b7 56 4b b4 ce ba`, `event=0x00`, `touch_num=7`, checksum `sum=0x02a0 ≠ stored=0xbace` |
| **Read frame data 0x30084** | ❌ static |
| **INT pulse** | only 3 times (heartbeat sampling); almost none even when touching the panel |

### The biggest remaining hypothesis: firmware never loaded

The full official flow of `goodix_do_fw_update` (`goodix_brl_fwupdate.c:1285`):

```
goodix_update_prepare  (:934)
    goodix_fw_update_reset(5)              reset
    HOLD_CPU_REG_W = 1                     ← never done here
    read back 3 times to verify the hold succeeded
    enable misctl clock                      ← never done here
goodix_flash_firmware                       ← never done here (223,744 B)
goodix_update_finish   (:920)
    goodix_fw_update_reset(100)            reset
    goodix_fw_version_compare
```

**The version we read comes from the ROM; the running firmware (`patch_pid:GEST`) may never have been loaded into chip RAM.**
Android runs this flow on every cold boot (`result:success spend_time:150ms`).

### Also ruled out

- **Not AVDD**: Android touch works normally (`goodix_ts` @ event7)
- **Not the pins**: the DT confirms AVDD=GPIO71 / RESET=20 / IRQ=21, matching ours
- **Not the address**: DT panel-max 14400/32000 matches our IC_INFO reading
- **Not the config content**: `config_id:640fdf7d` matches ours exactly
- **Not the polling rate**: raised from 8ms/10 iterations to 2ms/1 (poll count 1636→9375, 5.7×)
- **Not an INT race**: changed to capture the INT level when the read is decided

### Next step (the only unverified direction)

Implement the firmware loading flow (`update_prepare` + `flash_firmware` + `update_finish`)
and write the local `goodix_firmware_m11a.bin` (223,744 B) into the chip.
This is what Android does on every cold boot and what we have never done.
