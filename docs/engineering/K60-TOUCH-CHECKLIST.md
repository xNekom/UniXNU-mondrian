# K60 touch troubleshooting checklist — execute item by item, strictly per ruby §8

> Reference: `references/ruby-bringup/docs/touch-goodix-9916r.md`
> Iron rules behind it: HR-27 (copy the checklist and execute it item by item first), HR-28 (a change must have a documentary basis),
>           HR-29 (restore state from disk), HR-30 (do not retry an excluded hypothesis)
> **Changing code is forbidden until this checklist has been walked to the end. To change anything you must first point at item N FAIL.**

## Current state (updated every round, facts before narrative)

| item | field | status | measured value | criterion (document text) |
|---|---|---|---|---|
| 1 | I2C5 SCL/SDA idle = 1 | **PASS** | SPMI arbiter ver=0x70000000 apids=768 layout=v7; 326 PPID answered; PPID 0x013->apid 407 matches the code comment | §8-1 |
| 2 | Read LDO3/LDO2 EN/VOUT | **partial** | All 477 SPMI peripherals have been swept (corrected by P-84). But P-85 found that +0x40/+0x41/+0x46 are MT6360 offsets, they do not apply to pm8350c, the readings are invalid. **The RPMh write is confirmed successful** (see P-86/P-87) | old values usually `0x80/0xB0`, `0x80/0x40` |
| 3 | VOUT must read back `0x3A/0xD0`, `0xC4` after EN | **blocked** | the correct pm8350c offsets are unknown, no read-back possible | §8-3 |
| 4 | dev_confirm fails → check reset/IOVDD/SPI line order | **PASS** | `device confirm OK (0x10000 = 8 x 0xAA)` | §8-4 |
| 5 | version fails → check ROM BERLIN/checksum/sensor | **PASS** | `BERLIN / 9916R / 05.80.02.63 / sensor 255` | §8-5 |
| 6 | frame all 0 → check CS/CLK/MISO and sync clearing | **FAIL** | after the power fix `0x10308` is still static: `00 94 b7 56 4b b4 ce be` (CHANGED NO). SPI is proven working (version region 28B, IC_INFO, dev_confirm all OK), so this is not a line-order problem; the suspicion is that the scan engine never started or sync was never cleared | §8-6 |
| 7 | frames but no touch → check event/touch_num/point csum | **blocked** | item 6 has not passed, nothing to inspect | §8-7 |
| 8 | coordinate direction raw/10, no flip | blocked | — | §8-8 |

## Key conclusions (as of 2026-11-10 17:52)

**Items 2 and 3 are the main line of attack this round, and they are exactly the root cause recorded in ruby document §3.2:**

> "Writing only the enable bit leaves AVDD undervolted and the chip does not start at all;
>   this is also why P1f/P1g kept reading all 0."

**Our state is identical in shape to P1f/P1g:**
- dev_confirm OK (item 4 PASS)
- version OK (item 5 PASS)
- frames unreadable / static garbage (item 6 FAIL)

**This matches the signature of "AVDD undervolted, ROM answers but the scan engine does not work" exactly.**

## Item 2: read LDO3/LDO2 EN/VOUT — how to execute

ruby uses the MT6360's I2C5 (SCL GPIO132/SDA GPIO133, slave `0x64`),
CRC8-protected SMBus block access:

- write: `START, addr<<1, reg&0x3f, value, crc, dummy0, STOP`
- read: `START, addr<<1, reg, repeated START, addr<<1|1, value+ACK, crc+NACK, STOP`
- CRC8: poly `0x07`, init `0`, MSB-first, covering `[addr<<1, reg&0x3f, value]`

Registers:
- LDO3 (VMC/IOVDD 1.8V): EN `0x05` bit6, VOUT `0x09`
- LDO2 (VTP/AVDD 3.3V): EN `0x11` bit6, VOUT `0x15`

**K60 must do the same thing, but through the SM8475 PMIC path.**
Known (`docs/OPS-TWRP-DD.md:171-173`, Android on the real device):
```
regulator.27 name=pm8350c_l2  state=enabled  uV=1800000   ← touch IOVDD
regulator.29 name=pm8350c_l3  state=disabled uV=2700000   ← suspected AVDD; also disabled on Android
regulator.43 name=pm8350c_l12 state=enabled  uV=1800000
```

**Key doubt: `pm8350c_l3` is also `disabled` on Android,
which suggests the K60's AVDD may not come from the PMIC but from a GPIO load switch (GPIO71, the one we use).**
**And how many volts does GPIO71 actually output? Never measured.**

## Next steps (strictly in checklist order)

1. **Do item 1 first**: confirm the I2C/SPMI communication itself works (otherwise item 2 cannot be read)
2. **Then items 2 and 3**: use the RPMh read command (not write) to read back the actual ldoc2 voltage
3. Until items 2 and 3 PASS, do not touch frame parsing again

## Excluded hypotheses (registered under HR-30, do not retry)

| hypothesis | measured counter-evidence | log |
|---|---|---|
| `0x10308` is writable (to clear sync) | the write is accepted but reads back `unchanged`, still `static` after 200ms | `usblog-20261110-164538` |
| `0x10400` is the formatted frame | `[3..7]` fixed at `e8 08 e8 08 01`, value range `0x26fe..0x2719` is DC offset plus noise | `usblog-20261110-174720` |
| GENI SE4 FIFO works | `status 0, sent 13, received 0` | several rounds |
| `pm8350c` ppid = `0x2c2` | not found on SPMI | `usblog-20261110-143619` |
| TLMM window 0x20000 is enough | gpio71 cfg reads back 0 (out of bounds) | `usblog-20261110-151747` |


---

## 2026-11-10 19:13 power breakthrough (kernel 9ea06001 / image 6ac1d7b1 / usblog-20261110-191312)

```
goodix: RPMh caps=0x800c8104 count=8 ncpt=16 ver=0x20700 tcs4_idle=1
goodix: rails written iovdd=0x42c00 avdd=0x40f00 (ldoc3)
goodix: rails on (ldoc2=0x42c00, AVDD gpio71=1)     <- no more timeout
K60S19: bitbang dev_confirm -> OK
K60S19: bitbang goodix_probe -> OK (SPI by GPIO path)
```

**Three fixes confirmed in effect:**
1. P-82 TLMM window 0x80000 -> gpio71 cfg=0x280 output enable
2. P-86 TCS slot slot0 -> ACTIVE TCS4 (0xd00+4*0x2a0)
3. P-87 completion criterion IRQ_STATUS -> CMD_STATUS(&0x10100)==0x10100 && idle

**Still unresolved:** frame region 0x10308 static (`CHANGED NO`), `int=0` appeared only 3 times in 1200 polls.

**Next hypothesis (to be verified):** Goodix BerlinD needs an explicit "scan enable" command,
the vendor `goodix_core.ko` loads the immediate `0xc900` at `0x1728c` / `0x172b8`;
that context must be disassembled to determine the full command frame — no guessing.

---

## 2026-11-10 19:50 honest assessment: powered up but no report generated

### Facts confirmed to hold (with log evidence)

| # | item | evidence |
|---|---|---|
| 1 | TLMM window fixed | P-82, gpio71 cfg=0x280 out_en=1 |
| 2 | RPMh power really on | P-86/P-87, TCS4+CMD_STATUS, no timeout |
| 3 | SPI bit-bang works | dev_confirm OK, goodix_probe OK |
| 4 | 0xc900=0x01 handshake OK | rb=01, the chip confirms SPI mode |
| 5 | **0x10400+ is a live heat map** | `0x10420-0x10760` CHANGED every frame, value range 0x2600-0x2a00 |
| 6 | **0x10308 is static garbage** | never changed in 200+ rounds, 00 94 b7 56 ... |

### Still unresolved

| item | status |
|---|---|
| **formatted report not generated** | 0x10308 static, reports=0 |
| **INT (gpio21) not pulled low on touch** | POLL hb int=1 constant, int=0 only ×2 on reset |

### Core contradiction

When the Goodix BerlinD firmware detects a touch it writes the report to
`0x10308` **itself** (that is what ruby §5.3 says, and that is how it works on MTK).
But on the K60 `0x10308` is completely static.

**Two possibilities:**
1. **The report-enable register is never written** (0xc900 is only SPI mode; report output has to be enabled separately)
2. **INT polarity/pin is wrong**, or the touch never reaches the chip (the heat-map change is power-supply noise)

### The next decisive test (no more guessing)

**Heat-map peak tracking**: keep tracking the position of the maximum value in the `0x10400` region while polling,
and have the user touch the screen with a finger:
- if the peak position moves with the finger → the touch physically reaches the chip and only the report is missing → look at report-enable
- if the peak does not move, or max only drifts slowly → the touch never reaches the chip → look at the INT pin/polarity/sync sequence

**This test separates "the chip does not sense it" from "it senses it but does not report", and it is the cheapest step available.**


---

## 2026-11-10 20:10 decisive breakthrough: the complete config-download protocol found (official brl_hw.c)

### Chip confirmed
```
goodix: chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255
```
**The K60 touch part is a GT9916R BerlinD (same as ruby); the protocol layer should follow ruby/the official driver.**

### Complete official driver source found locally
`<workspace>/impl/touch-protocol/refs/`
- goodix_brl_hw.c (1474 lines)  ← hardware + config download
- goodix_brl_fwupdate.c (35KB) ← firmware update
- goodix_ts_core.c (61KB)
- goodix_cfg_bin.c (9KB, read in full)
- plus this machine's config/firmware bins!
  `<workspace>/scratch/goodix-fw/goodix_cfg_group_m11a.bin` (1627B)
  `<workspace>/scratch/goodix-fw/goodix_firmware_m11a.bin` (223744B)

### 🎯 three-stage config download protocol (brl_hw.c:493-560 read in full)
```c
#define CONFIG_CMD_START  0x04
#define CONFIG_CMD_WRITE  0x05
#define CONFIG_CMD_EXIT   0x06
#define CONFIG_CMD_STATUS_PASS  0x80
#define CONFIG_CND_LEN    4        // cmd buffer, 4 bytes

1. send_cmd(CONFIG_CMD_START=0x04) -> wait status 0x80 (20x20ms)
2. write(fw_buffer_addr, cfg, len)      // cfg comes from the actual data section of the config bin
3. read(fw_buffer_addr, tmp) read back and compare   // verify
4. send_cmd(CONFIG_CMD_WRITE=0x05) -> notify the firmware
5. send_cmd(CONFIG_CMD_EXIT=0x06) -> finish
6. msleep(100)
```

### The earlier core misjudgement (corrected under HR-30)
**We assumed the config is already in the chip from the factory (ruby §7 "do not download when version/config match").
In fact brl_send_config proves the config must be actively downloaded back into the chip,
otherwise the AFE cannot calibrate with the default configuration -> exactly the signature of node=72 permanently saturated / no report / no INT.**

### Known / missing
- command_address = 0x10174 (have it)
- cfg data = the parsed data section of goodix_cfg_group_m11a.bin (to be extracted via goodix_cfg_bin.c)
- **fw_buffer_addr = missing** (read from cd->ic_info.misc.fw_buffer_addr; need to check brl_read/read in goodix_ts_core)

### Next steps (decisive, not blind changes)
1. Look at brl_read in goodix_ts_core.c to read fw_buffer_addr out of the misc structure
2. Parse the actual cfg data section out of the config bin (length < fw_buffer_max_len)
3. Implement the three-stage brl_send_config download (bit-bang SPI already has write/read)
4. A report should appear after the download — that is what really means touch works

---

## 2026-11-10 21:05 milestone: firmware command path open (ack=0x80 OK)

**kernel 66abb3f2 / image 9900cc30 / usblog-20261110-210508**

```
goodix: CMD-FIX frame 00 00 05 90 81 16 01 00
goodix: CMD-FIX ack=80 OK      ← the firmware accepted the command!
```

### What this proves
1. The command frame format is correct: `[state=00][ack=00][len=05][cmd=90][d0=81][cs low=16][cs high=01]`
2. The checksum algorithm is correct: official `goodix_ts_utils.c:36-60`
   - `checksum = sum(&buf[2], len-2)`, `buf[5]=low, buf[6]=high`
   - the earlier ack=0x04 CHECKSUM-ERR (f[6] should be 01 not 00)
3. The firmware service loop is alive and responds to commands
4. bit-bang SPI writes/reads are all correct

### Key conclusion
- every earlier "0x10308 static / int not pulled low" was because **the command protocol was not being driven correctly**
- the firmware is not dead; we were waiting for the wrong thing
- `0x10400` = fw_buffer (writable RAM), not a heat map

### Next steps (GBP)
1. read-coordinate command: `GOODIX_CMD_COORD = 0` (brl_hw.c:1359)
2. config download: three-stage `brl_send_config` (brl_hw.c:493, must be chunked because fwmax=16)
3. the touch report should appear after config download + scan enable

### Solved vs outstanding
| item | status |
|---|---|
| power (P-82/86/87)| ✅ |
| SPI bit-bang | ✅ |
| command path (ack=0x80)| ✅ this milestone |
| read coordinates | to do: cmd=0 |
| config download | to do: chunked three stages |
| touch report | pending the above |

---

## 2026-11-11 00:13 decisive diagnosis: the chip is not scanning at all (verdict=chip-static)

**kernel 385c7d5d / image b1b88195 / usblog-20261111-001337**

### IC_INFO walk-through verification passes

```
goodix: ICINFO len=193 off=49
goodix: ICINFO vendor+138=+140: 14400 x 32000   <- 10x our 1440x3200, consistent with the GT9916 sub-pixel convention
goodix: ICINFO ours+52=+54: 1440 x 3200
goodix: ICINFO cmd=0x10174 touch=0x10308 alt=0x10400
```

**Conclusion: after walking the five 16-bit lists, off=49 is correct and `touch_address=0x10308` is the
correct address produced by the formula** (not copied from the ruby document; we computed it ourselves from the vendor formula).

The verification method comes from the Goodix driver that works on a real PHK110
(`Seanding1998/hakios-xnu-kernel` @ phk110-port, `drivers/input/hakios.goodix.c:713-745`):
it uses `max_x = le16(info+offset+122+16)` / `max_y = le16(info+offset+122+18)`
as the criterion for whether the walk-through is correct. We get 14400/32000, exactly 10x the panel's 1440x3200.

### Three-region sampling result: only 0x10400 is moving

```
SCAN touch  0x10308 changed=0/12   0094b756 4bb4ceba
SCAN frame  0x30084 changed=0/12   19461305 4553efc0
SCAN fwbuf  0x10400 changed=12/12  801900e8 08e80801
SCAN int=1 verdict=chip-static
```

| region | change | meaning |
|---|---|---|
| `0x10308` touch_data_addr | **0/12** | no touch report |
| `0x30084` frame_data_addr | **0/12** | **no raw frame data** |
| `0x10400` fw_buffer_addr | 12/12 | just a diagnostic counter (byte1 increments, `08e80801` constant)|

**`0x30084` is also static = the chip does not even produce a raw heat map = the scan engine never started at all.**

### Key contrast: the driver that works on a real device does not download a config

PHK110's `drivers/input/hakios.goodix.c` L603-902 has only 5 SPI calls in the whole span:
- `:699` read version
- `:713/:717` read IC_INFO
- `:774/:778` command buffer (used only when touch_rate=480)
- `:866/:872` read report
- `:875` write 0 to clear sync

**Zero config download, zero scan-enable command, zero sleep/doze — and it works on a real device.**

And its main loop (`:1516-1548`) **does not depend on the INT line**:
`idle_looks = 16000 / poll_us`; even with the line permanently high it reads unconditionally every 16 ms.
So "INT permanently 1" is not an independent symptom, only the consequence of "no report waiting to be read".

### Next steps (ordered by the strength of the evidence)

1. **Take the bare path**: power_on → reset → 0xc900 handshake → read 0x10308 directly,
   **skipping the config download and the 0xAA write of dev_confirm**.
   Hypothesis: one of those two steps leaves the chip in a test state.
2. If the bare path is still static: disassemble the vendor `goodix_core.ko` and find the real scan-start sequence.
3. Add the escape valve "read every 16 ms even with INT permanently high" (their approach, zero risk).

---

## 2026-11-11 01:31 GPU scanout is connected

```
PONG SCANOUT: actual framebuffer handoff available sequence=0 status=0x0
PONG ADRENO: all 22 init steps pass (42 entries result=0)
```

After adding `pong_gpu_scanout=1` to boot-args, framebuffer handoff succeeds.
boot-args is currently 595/600 (limit 600, hard limit 608, see HR-45).

**Full GPU switch combination:**
```
pong_adreno_start=1   driver master switch (PongAdrenoPlatform.cpp:392)
pong_metal=1          Metal bridge (PongAdrenoClient.cpp:202)
pong_gpu_scanout=1    scanout (PongAdrenoScanout.cpp:44)
```

---

## 2026-11-11 01:45 GPU/Metal: root cause of the missing dock blur located

### Symptom
User reports: the dock has no blur effect, it is a flat colour.

### Root cause (three layers, all backed by code)

**Layer one: the Metal plug-in is never called**

The log has only:
```
PONG METAL: real IOAcceleratorES provider published for20G81 discovery
PONG METAL: NativeAdreno complete runtime publication status=0x0
```
but there is **no** `real device returned to stock20G81 discovery`, and no `runtime refused device`
— which means `- [PongAdrenoMetalDevice initWithAcceleratorPort:]` was never called.

**Layer two: the system cannot find the plug-in bundle**

`drivers/PongAdreno/PongAdrenoAccelerator.cpp:44-45` already sets it correctly:
```c
service->setProperty("MetalPluginName","PongAdrenoMetal");
service->setProperty("MetalPluginClassName","PongAdrenoMetalDevice");
```
and the system looks for `/System/Library/Extensions/PongAdrenoMetal.bundle` accordingly.
**That bundle is not on the device, and no mount mechanism is in effect** → the system has nothing to load.

**Layer three: even with the bundle present, two root-owned seed files are still required**

`drivers/PongMetal/PongMetalPlugin.mm:170-199 selectedClient()`:
```c
for(const char *directory: {"/System/Library/Extensions", "/private/var/pong"}) {
    // publish: regular file + st_uid==0 + (st_mode & 022)==0 + first character of content is '1'
    if(lstat(marker,&st) || !S_ISREG(st.st_mode) || st.st_uid || (st.st_mode&022)) continue;
    const bool publish=fgetc(file)=='1'; if(!publish) return false;
    // clients: same permissions + the current process name must be in the list
    while(fgets(line,...)) if(!strcmp(line,process)) { selected=true; break; }
    return selected;
}
return false;
```
Inside `initWithAcceleratorPort`: `if(!self || !port || !selectedClient()) return nil;`
**Missing any one condition → returns nil → the system falls back to software rendering → the dock blur becomes a flat colour.**

`scripts/build-pong-metal-plugin.py:40-41` generates these two files;
the `clients` list is:
```
backboardd, SpringBoard, CollectionsPoster, WidgetRenderer_Default,
PosterBoard, Weather, WeatherPoster, GradientPosterExtension
```

### The mount patch exists but is incompatible

`patches/xnu/zzy-native-gpu-addon-mount.patch` does exactly this:
- mounts the Metal bundle supplied by the owner at `/System/Library/Extensions` with MNT_RDONLY|MNT_UNION
- requires boot-arg `sheng-gpu-addon=1`
- **but the patch is not in SERIES-FINAL.txt** (and P-90: editing the repository series has no effect, SERIES-FINAL.txt must be edited)

Adding it makes the build fail:
```
error: patch failed: bsd/kern/kern_exec.c:7193
patches applied: 197
```
**Its context is based on an old kern_exec.c and is incompatible with the current patch stack (0394/0398 and others also touch kern_exec.c).**

### Two repair paths

**A. Regenerate the addon patch** (redo the diff against the current kern_exec.c)
**B. Fold the mount logic into the 0398 patch we already control**
   (0398-k60-pong-runtime-directories.patch already edits
   `native_owner_data_prepare` in kern_exec.c; adding the bindfs union mount of
   `/System/Library/Extensions` in the same place is the most natural)

**B is safer**, because 0398 is already in the right place and we fully control it.

### Prerequisites still needed

1. `/private/var/pong/PongAdrenoMetal.bundle/` must exist on the Data volume
   (produced on the Mac by `scripts/build-pong-metal-plugin.py`, which needs xcrun + Xcode)
2. `/private/var/pong/PongAdrenoMetal.publish` content `1`, owned by root, mode with no group/other write bits
3. `/private/var/pong/PongAdrenoMetal.clients` contains at least `backboardd`
4. boot-arg `sheng-gpu-addon=1`

---

## 2026-11-11 01:50 GPU/Metal: deployment chain mapped, what remains is engineering

### Verified present and working

```
<workspace>/impl/gpu-mac-build/out/metal-plugin/
├── PongAdrenoMetal.bundle/
│   ├── Info.plist                  695 B    NSPrincipalClass = PongAdrenoMetalDevice ✓
│   ├── PongAdrenoMetal             94,896 B Mach-O arm64 dylib ✓
│   ├── PongMetalBridge.dylib       33 MB
│   └── libvulkan_freedreno.dylib   18 MB
├── PongAdrenoMetal.publish         "1\n" ✓
└── PongAdrenoMetal.clients         backboardd/SpringBoard/... ✓
```

The same artefact is also at `~/k60-build/out/metal-plugin/` on the Mac.

### The existing deployment mechanism does not apply

`0340-k60-uilib-deploy.patch` deploys `libpong-ui.dylib` with a **C array embedded in the kernel**
(629 KB patch ≈ 100 KB binary):
```c
static const unsigned char k60_uilib_blob[] = { ... };
vnode_open("/private/var/pong/libpong-ui.dylib", O_CREAT|O_WRONLY|O_TRUNC, 0644, 0, &vp, ctx);
vn_rdwr(UIO_WRITE, vp, (caddr_t)k60_uilib_blob, sizeof(k60_uilib_blob), ...);
```
**The Metal bundle totals 51 MB; as a C array that is roughly 300 MB of patch text — not viable.**

### Three viable paths (ordered by engineering effort)

**① Write the bundle straight into the Data volume image (simplest)**
- the Data volume (`/dev/disk4s1`) is built/written by us
- put `PongAdrenoMetal.bundle/` and the two seed files into the
  `private/var/pong/` tree during the offline stage
- pros: one-off, no kernel involvement, no size limit
- cons: the build/write script for the Data volume image has to be found

**② Chunked kernel deployment (medium)**
- reuse the 0340 pattern but embed only `PongAdrenoMetal` (94 KB) + Info.plist
- handle the two large dylibs separately (they can stay at an ordinary path on the Data volume
  and be resolved through the dylib's `@rpath`)
- note that `PongMetalBridge.dylib` and `libvulkan_freedreno.dylib` are runtime dependencies;
  the `@loader_path` of `PongAdrenoMetal` needs them in the same bundle directory

**③ Read from UFS at runtime and write (most complex)**
- read the bundle from some UFS partition during init and write it into Data
- needs an extra source location

### Mount steps (required for all three paths)

1. `/System/Library/Extensions/PongAdrenoMetal.bundle` must be visible
   → bindfs MNT_RDONLY|MNT_UNION from `/private/var/pong/PongAdrenoMetal.bundle`
2. the two seed files in `/private/var/pong/`:
   - `PongAdrenoMetal.publish` content `1`, **uid=0**, mode with no group/other write bits (e.g. 0644)
   - `PongAdrenoMetal.clients` same permissions, contains `backboardd`
3. boot-arg `sheng-gpu-addon=1` (already in packv15.sh)

### The mount patch has to be regenerated

`patches/xnu/zzy-native-gpu-addon-mount.patch` does step 1,
**but its context is based on an old `kern_exec.c` and is incompatible with the current patch stack**:
```
error: patch failed: bsd/kern/kern_exec.c:7193
```

**Recommendation: fold this logic into `0398-k60-pong-runtime-directories.patch`** —
0398 already edits `native_owner_data_prepare` (creating the `/private/var/pong/*` directories),
so adding the bindfs union mount in the same function is the most natural and also avoids
introducing another standalone patch that conflicts easily.

### The P-90 lesson

Editing `patches/xnu/series` has no effect; the build overwrites it with
`scratch/SERIES-FINAL.txt` (`buildv15.sh:12`).

## 2026-11-11 18:20 status correction: the chip is scanning, the report address has not been found

### Facts already established

| criterion | conclusion | evidence |
|---|---|---|
| SPI bidirectional | ✅ works | `device confirm OK (0x10000 = 8 x 0xAA)` |
| chip identity | ✅ correct | `chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255` |
| **scan engine** | ✅ **running** | in the full capture **INT drops twice** (`int=0`), which can only be caused by a real touch |
| `misc` packed decode | ✅ fields match | `fwbuf=0x1205c/4200 frame=0x10400 touch=0x10308`, `head=8 point=8` |
| config download | ✅ to the official address | `CFG-DL start, 1488 bytes -> fwbuf 0x1205c (max 4200)` / `bad=0` |
| **report address** | ❌ **the wrong one** | `0x10308` reads the same 8 bytes every time; the last byte advances by +2 across boots = a counter |

### Why "reports=0" does not mean the chip is idle

The first line of `goodix_poll()`:
```c
if (!goodix_read(touch_address, report, first) || report[0] == 0) return;
```
`report[0] == 0` and it returns without counting. If the report region is not `0x10308`,
the first byte read is always 0, `reports` stays 0 forever — **even when INT drops normally**.

### Next step: touch differential scan

Stop deriving addresses from structure offsets; instead **scan and print "the addresses whose values change"**:
when idle the firmware updates counters/status, when a finger touches the report region changes,
the two hit different bytes, so the report region exposes itself.

`k60_touchmap_scan()` has been added to `zzzz...-pong-touch-console.patch`;
every heartbeat it samples 16 addresses at 16-byte strides in each of `0x10000/0x10200/0x10400/0x30000`,
and prints only the bytes that changed.

### Does dev_confirm pollute the chip (undecided)

The version that works on a real PHK110 does not do `dev_confirm` (writing 8×0xAA to `0x10000`).
`k60_touch_minimal=1` can skip it, for comparison. The current build is minimal and
INT still drops, which says **`dev_confirm` is not what blocks scanning**.
