# WiFi eight-step research (① same model / ② official / ③ reverse engineering)

> Target subsystem: WiFi (QCA6490 / WCN6855)
> Date: 2026-11-12
> Status: ①②③ done, ④⑤⑥ pending

---

## ① Same model: Pong's WiFi implementation

**Source**: `references/pong-wifi`, branch `origin/port/ios18e-native-302`

| File | Size | Role |
|---|---|---|
| `PongWifiPlatform.cpp` | 40,764 B | **Full PCIe0 cold start**: SPMI PMIC observer, GCC clocks, TLMM, PARF, DBI, PHY, ATU |
| `PongWifiNet.cpp` | 47,656 B | Network stack |
| `PongWifiPci.cpp` | 6,010 B | PCIe register definitions |
| `PongWifiPci.h` | 1,416 B | |
| `PongWifiFirmware.cpp` | 3,984 B | **PWF2 firmware pack loader** |

**Key: Pong is SM8475 + QCA6490, exactly the same as K60.**

Comment on line 2 of `PongWifiPlatform.cpp`:
```
/* Pong / SM8475 QCA6490 PCIe0 cold start. Board facts come from live DT. */
```

### Platform addresses (SM8475 ground truth)

| Block | Base | Size | Code location |
|---|---|---|---|
| GCC | `0x100000` | `0xa0000` | `PongWifiPlatform.cpp:184` |
| TLMM | `0xf100000` | `0xd0000` | `:184` |
| PARF | `0x1c00000` | `0x3000` | `:236` |
| DBI | `0x60000000` | `0x1000` | `:239` |
| PHY | `0x1c06000` | `0x2000` | `:239` |
| ATU | `0x60001000` | `0x1000` | `:239` |
| SPMI core | `0xc400000` | `0x3000` | `:91` |
| SPMI config | `0xc42d000` | `0x4000` | `:91` |
| SPMI observer | `0xc440000` | dynamic | `:94` |
| Register block | `0x80860000` | `0x20000` | `:163` |

### Key differences from Sheng (SM8550), stated in Pong's comments

```
:205  // 0x162128 bit0 in Pong's live DT, not Sheng's 0x152020 register.
:207  // SM8475 has a single PCIe0 GDSC at 7b004, no SM8550 PHY GDSC.
:226  // to vote bit11, not Sheng's SM8550 cnoc clock. Do not omit this path.
:339  // actual 0x60200000..0x63ffffff range rather than Sheng's 0x60300000.
:340  dbi.w(0x20,0x63f06020);
```

**These four comments show Pong already paid for the pitfall of copying SM8550 values onto SM8475. This is the highest-value information here.**

### Firmware loading mechanism (PWF2)

`PongWifiFirmware.cpp` does not read from a vendor partition; it reads **the machine's own root filesystem** at
`/pong/firmware/qca6490.pwf`:

```cpp
constexpr const char *path="/pong/firmware/qca6490.pwf";
constexpr uint64_t maximum=64u*1024u*1024u;
struct Entry {char name[32];uint32_t offset,bytes;};
// magic 0x32465750 = "PWF2"
// 8-byte header: [magic][entry count], then the entry array, payload loaded on demand
```

**Advantage**: the firmware depends on no vendor partition, no audio or other board-level input; it is self-contained inside the OS.
**Drawback**: a `.pwf` pack has to be produced (wrapping `amss.bin`, `bd_m11agf.elf` and the rest).

### Board configuration

`configs/pong-wifi-sm8475.json` (in the `UniXNU-pong` repository):

```json
{
  "format": "pong-qca6490-board-v1",
  "board": "pong",
  "soc": "SM8475",
  "pci": {
    "vendor": 6091,          // 0x17CB Qualcomm
    "device": 4355,          // 0x1103 QCA6490
    "subsystem_vendor": 6091,
    "subsystem_device": 264,
    "revision": 1,
    "bar0": { "base": 1612709888, "bytes": 2097152 }   // 0x60200000, 2 MiB
  }
}
```

**`subsystem_device` verified** — Pong is 264, K60 measures 264 as well (2026-11-14, `E:/k60-work/evidence/pci-id-20261114/pci-identity.txt`).

---

## ② Official: UniXNU component catalog

### `Ath12kWifi` (the only WiFi component)

| Field | Value |
|---|---|
| function | ath12k Wi-Fi transport with MHI and QRTR |
| hardware | `ath12k PCI devices`, `qcc2072`, `qcn9274`, `wcn7850` |
| os_abi | `nw_abi platform interface` |
| board_dependencies | PCI configuration, BAR, MSI, DMA operations |
| source_files | `include/nw_abi.h` |
| build_stage | embedded |
| revision | (see components.toml) |

**⚠️ Not applicable**: `Ath12kWifi` targets the **ath12k** driver family (`qcc2072` / `qcn9274` / `wcn7850`),
K60 is **QCA6490 / WCN6855** (the `ath11k` family). The two have different MHI/QRTR interfaces.

**Conclusion**: the official catalog has no component covering QCA6490. For WiFi the only references are
Pong's implementation plus the mainline Linux `ath11k/qca6490` driver.

### Official documentation

`https://unixnu.com/zh/porting/network` (not read yet, to be filled in at stage ④)

---

## ③ Reverse engineering: ground truth from the K60 itself

From `docs/engineering/ANDROID-HW-TRUTH.md` (Android measured 2026-11-10):

| Item | Ground truth |
|---|---|
| Driver | `qca6490` + `cnss2` + `wlan_firmware_service` |
| Firmware directory | `/vendor/firmware_mnt/image/qca6490/` |
| Link state | ✅ connected to 5G (`Connecting to Emilelu_5G rssi:-53 freq:5180`)|

### Firmware file inventory (all sizes measured)

| File | Size |
|---|---|
| `amss.bin` | 5,470,128 |
| `amss20.bin` | 5,296,128 |
| `Data.msc` | 889,524 |
| `Data20.msc` | 916,071 |
| `m3.bin` | 266,684 |
| `regdb.bin` / `regdb_xiaomi.bin` | 24,278 / 24,278 |
| `bdwlan.elf` / `bdwlang.elf` | 59,932 / 59,936 |
| `bd_m11agf.elf` (Bluetooth) | 60,000 |

> 2026-11-14 recheck: the local copy under `firmware/qca6490/` is actually **10 files** (each row of the table above measured, sha256 in `FIRMWARE.md`).
> **`bdwlan.elf` is not "not needed by WiFi"**: the build script in `patches/wifi/0009` hard-requires board data —
> `if not any(f['name'].startswith('bdwlan.') for f in inventory): raise RuntimeError('Missing board data')`,
> and `required=['amss.bin','amss20.bin','m3.bin','regdb.bin']`.

### Open ③ items

- [x] K60's **PCI device ID** — measured `0x17CB:0x1103` (sysfs `vendor/device`; `E:/k60-work/evidence/pci-id-20261114/pci-identity.txt`)
- [x] K60's **BAR0 base and size** — measured `0x60200000-0x603fffff`, 2 MiB (`resource.txt`, `iomem-pci.txt`)
- [x] K60's **subsystem_device** — measured `0x0108` (264), same as Pong (`pci-identity.txt`)
- [ ] K60's **PCIe0 GDSC offset** (Pong's comment says SM8475 uses `7b004`)
- [ ] K60's **PMIC SPMI channel number** (Pong reads it through the SPMI observer; K60 may differ)

---

## ④⑤⑥ pending

- ④ Wide search: read `unixnu.com/zh/porting/network`; look at mainline `ath11k` qca6490 support;
  look at zizhan (SM8475) and how it does WiFi
- ⑤ Plan: decide between a PWF2 pack and reading the vendor partition directly
- ⑥ Deep dive: the diagnostic path when PCIe training fails

---

## Risks and constraints

1. **PCIe cold start is the hard part**. Most of Pong's 40 KB is PCIe PHY training, PARF configuration,
   ATU mapping and DBI presets. The failure mode is "the link never comes up", with no log at all.
2. **The firmware must be extracted from K60's own Android partitions** (`amd.bin` / `amss.bin` / `bd_m11agf.elf`);
   Pong's cannot be used.
3. **`subsystem_device` measures identical** (`0x0108`/264); still check it when changing board or batch,
   because a difference makes PCIe device enumeration fail.
4. **The PWF2 packaging tool has to be written first** (Pong's packaging script is `scripts/build-pong-wifi-native.py`).

---

## Suggested priority

WiFi is P3 (new subsystem), below:
- P0 touch ⑦ verification (blocking flash)
- P1 GPU Metal catch-up
- P2 UFS alignment with the official architecture

**But WiFi's ① is done and of high quality** (same SoC, same chip, SM8550 pitfalls already paid for),
so if a new subsystem is going to be built, WiFi is the first choice.

---

## ④ Wide search: the full porting path the official docs give

Source: https://unixnu.com/zh/porting/network (read 2026-11-12)

### Hard prerequisite

> Finish [platform interrupts and DMA](/zh/porting/platform) first.

**WiFi sits after the platform work in the overall driver order.** Our UFS already provides DMA and
interrupts, which is an advantage here.

### Component interface (`include/nw_abi.h`)

Three groups of callbacks must be implemented:

| Structure | Contents |
|---|---|
| `lx_platform` | time, sleep, poll, log, memory allocation, DMA alloc/map/sync, `fw_get` |
| `nw_board` | BAR, PCI identity, config space access, MSI target |
| `nw_wifi_events` | event callbacks (run on the worker thread, must return promptly)|

Ownership rules (spelled out in the docs):
- `dma_alloc` returns zeroed CPU memory plus a bus address the endpoint can reach
- `dma_map` returns 0 for a buffer outside the range
- `dma_sync` syncs caches per transfer direction
- `fw_get` returns data and length for a file name, guaranteed valid while the component consumes it
- install `nw_wifi_events` before starting the worker thread; while `nw_wifi_step` is non-zero keep stepping
- if an RX callback hands data to an asynchronous OS path, it must copy into an OS-owned buffer before returning

### Stage selection

The reference probe selects a stage with the `wifi` boot-arg:

```
1  check the handoff state
2  bring up the link
4  check the endpoint
5+ enter the shared protocol stack (the stack performs MHI and firmware bring-up)
```

### The six steps of board bring-up (section 2 of the docs)

1. check the register state for rails already powered and clocks already enabled
2. run the target board's power, clock, PHY configuration and reset sequence
3. train the link and read the endpoint vendor/device ID
4. allocate and map BAR, check PCI capabilities, enable memory and bus-master
5. establish the endpoint DMA range and confirm the buffers are reachable under the chosen cache policy
6. wire up MSI and confirm interrupts arrive, then drive progress from interrupts

**Expected result**: correct endpoint, readable BAR, working DMA, interrupts arriving.

### Measured conclusions from the reference implementation (sheng / WCN7850 on SM8550 PCIe0)

| Aspect | Conclusion |
|---|---|
| Power | all six PMU rails need RPMh mode, voltage and enable requests; **without the mode request two rails stay unpowered and the link cannot train** |
| PCIe | PCIe0 trains to Gen2 x1; endpoint ID `17cb:1107` |
| Interrupts | the chip's MSI goes through PCIe0's own MSI receiver to **SPI 141**; the worker thread sleeps between interrupts |
| Firmware | `c7-00108` runs; `c2-00259` hangs in the demand pager |
| MAC | the firmware reports a zero MAC, so the board layer generates one from the chip ID |
| Scan | 6 GHz is not scanned (its 59 passive channels would eat most of the scan time)|
| Association | the peer entry uses the access point's own HT/VHT capabilities, not the local ones; join plus four-way handshake takes about 100 ms |
| Link | while frames still arrive within 5 s, the firmware's beacon loss is ignored; **frames at VHT MCS 10 and 11 are dropped** |
| System | network passwords cannot be stored, so the network is not treated as known |

### Where DMA and firmware come from

> The reference implementation uses `native_ufs_extra_*` to provide the DMA memory region, and `native_ufs_part_*` to read firmware.

**This means WiFi reuses UFS's DMA and partition-read services.** We already have `NativeUfs` and
`PongUfsTransport`, but it needs confirming whether they expose equivalent interfaces; if not, WiFi
needs its own DMA allocation path.

The firmware file names, board data and calibration data sources go into `proprietary-files.txt`.

### Differences from K60 (must be noted)

| Item | Official reference | K60 |
|---|---|---|
| SoC | SM8550 | **SM8475 (same as Pong)** |
| Chip | WCN7850 (ath12k family)| **QCA6490 / WCN6855 (ath11k family)** |
| Endpoint ID | `17cb:1107` | **measures `17cb:1103`** (2026-11-14; consistent with Pong's config device=4355; evidence `E:/k60-work/evidence/pci-id-20261114/`)|
| MSI | SPI 141 | to be measured |
| Board implementation | sheng's `WifiProbe.cpp` + `WifiNet.cpp` | **Pong's `PongWifiPlatform.cpp` (40,764 B, same SoC, same chip)** |

**Conclusion**: the official docs give the skeleton of "how to do it" plus sheng's measured
SM8550/WCN7850 values; K60's board numbers must come from Pong (same SoC, same chip) or from
measurement, never copied from sheng.

---

## ⑤ Plan (based on the evidence from ④)

Three steps, each with its own verification point:

### Step one: board-level PCIe0 cold start (only up to a readable endpoint)

Port Pong's `PongWifiPlatform.cpp` and do not touch the protocol stack:

- platform addresses (SM8475 ground truth, verified by Pong): GCC `0x100000`, TLMM `0xf100000`,
  PARF `0x1c00000`, DBI `0x60000000`, PHY `0x1c06000`, ATU `0x60001000`,
  SPMI core `0xc400000`, SPMI config `0xc42d000`
- the six steps in the official order, each with its own print and criterion
- **verification point**: link training succeeds and the endpoint vendor/device ID `17cb:11xx` reads back

### Step two: decide who owns the protocol stack

Two routes; measure first, then choose:

| Route | Condition | Cost |
|---|---|---|
| A. Use `Ath12kWifi` | only viable if it supports ath11k/WCN6855 | the official component targets ath12k, MHI/QRTR details differ |
| B. Build our own ath11k path | model it on Pong's `PongWifiNet.cpp` (47,656 B)| a lot of work, but does not depend on upstream support |

**Criterion**: read `nw_abi.h` and `nw_wifi.c` and check whether the endpoint protocol version and
firmware family cover WCN6855.

### Step three: firmware and calibration data

Pong uses a PWF2 pack (`/pong/firmware/qca6490.pwf`, magic `0x32465750`).
Either we replicate PWF2 packaging or we read straight from the vendor partition:

```
/vendor/firmware_mnt/image/qca6490/
  amss.bin 5.47 MB   amss20.bin 5,296,128 B
  Data.msc 889,524 B Data20.msc 916,071 B
  bd_m11agf.elf 60,000 B (Bluetooth)
```

**Criterion**: firmware bring-up succeeds + a scan produces BSS records (the two independent expected
results in the official docs).

---

## ⑥ Deep dive pending

- [x] K60's endpoint ID, BAR0, subsystem_device (measured: `17CB:1103` / `0x60200000` 2 MiB / `0x0108`; `E:/k60-work/evidence/pci-id-20261114/`)
- [ ] K60's MSI target (the official reference is SPI 141, K60 to be measured)
- [ ] K60's six PMU rails and RPMh requests (Pong uses the SPMI observer, K60 to be checked)
- [ ] whether `nw_abi.h` covers WCN6855 (decides whether step two takes A or B)
- [ ] whether UFS exposes equivalent `native_ufs_extra_*` / `native_ufs_part_*` interfaces

---

## ⑤ Step-two verdict: `Ath12kWifi` cannot drive QCA6490 — take the self-built ath11k path

Both component source files were read (2026-11-12):

- `include/nw_abi.h` (f6bf561)
- `src/nw_wifi.c` (f6bf561)

> Provenance status: **cannot be re-verified on this machine**. In `E:/hackios/UniXNU-zizhan` both `git log f6bf561` and `git show f6bf561:include/nw_abi.h` return nothing, and a whole-disk `find -name nw_abi.h` gives 0 hits. The verdicts below hold according to the official docs and `components.toml`, but the two source files themselves are "self-reported sources".

### Basis for the verdict

`nw_wifi.c`'s entry point and every internal implementation are bound to **ath12k WiFi 7**:

```c
int ath12k_wifi7_pci_init(void);     // the only driver entry
void ath12k_wifi7_pci_exit(void);

// diagnostic code operates on ath12k structures directly
struct ath12k_base *ab = ar->ab;
ath12k_hal_srng_src_num_free(ab, s, true);   // HAL srng
ab->ce.ce_pipe[p];                           // copy engine
dp->reo_except_ring / dp->wbm_idle_ring;     // REO / WBM
ATH12K_HTC_EP_2 / ath12k_pci_priv(ab);
```

`components.toml` also states the hardware is `qcc2072, qcn9274, wcn7850` — all WiFi 7 ath12k parts.

**K60 is QCA6490 / WCN6855, WiFi 6E, ath11k family.** The two differ in MHI channels, CE count,
HAL ring layout and WMI command set. `ath12k_wifi7_pci_init` will not drive it.

### Conclusion: take route B (self-built ath11k path)

Reference **Pong's `PongWifiNet.cpp` (47,656 B)** and mainline `ath11k`'s qca6490 support.

But `nw_abi.h` itself is a **clean, reusable, chip-agnostic boundary**, worth shaping our module after:

| Interface | Reusability |
|---|---|
| `lx_platform` (now_ms/sleep_ms/poll/log/halt/alloc/free/dma_*/fw_get)| ✅ fully reusable |
| `nw_board` (bar/device_id/msi_cap/irq_base/cfg_read/cfg_write/msi_target/map_phys)| ✅ fully reusable, `device_id` filled in by the board layer |
| `nw_wifi_events` (scan_done/connect_done/link_lost/rx)| ✅ fully reusable |
| the `nw_wifi_*` station API | ✅ the shape is reusable (scan/connect/tx/status)|

**Design our module after `nw_abi.h` and implement with ath11k.** That keeps the board code shaped
like sheng's, and if upstream ever supports WCN6855 the switch is smooth.

### Reusable knowledge that came along: MAC address generation

`nw_wifi.c`'s `nw_board_mac`:

1. try `wlan_mac.bin` first (**text**, take the 12 hex characters after the last `=`)
2. validate with `is_valid_ether_addr`
3. on failure generate a **locally administered address**: `made[0] = (made[0] & 0xfe) | 0x02`

**K60 almost certainly needs this too**: the official docs say "the firmware reports a zero MAC, so
the board layer generates one from the chip ID". Pong's approach is the one to compare against.

### Another reusable point: the semantics of `fw_get`

```c
int (*fw_get)(const char *name, const uint8_t **data, size_t *size);  // fetch firmware by the last path component
```

The component calls `fw_get("amss.bin", ...)`, `fw_get("wlan_mac.bin", ...)` — **file name only**,
no path. Our implementation has to look up by file name inside `/vendor/firmware_mnt/image/qca6490/`.

---

## ⑦ Provenance trace-back (2026-11-14, task B)

Each conclusion in this document checked back against "file:line". **No conclusion was overturned**,
but three kinds need flagging:

### 7.1 Conclusions traced to the line

| Conclusion | Provenance |
|---|---|
| Address table (GCC/TLMM/PARF/DBI/PHY/ATU/SPMI/cmd-db) | `references/pong-wifi/PongWifiPlatform.cpp` :184 / :236 / :239 / :91 / :94 / :163, every line hit |
| The four "SM8475 ≠ SM8550" comments | same file :205 / :207 / :226 / :339-340, hit word for word |
| PWF2 format (magic 0x32465750, 64 MiB ceiling, Entry 32+4+4) | `PongWifiFirmware.cpp`, matches the §① description |
| Board JSON (vendor 6091 / device 4355 / bar0 1612709888 / 2097152) | `UniXNU-pong/configs/pong-wifi-sm8475.json` and `UniXNU-zizhan/configs/pong-wifi-sm8475.json`, same 11,847 B file in both repos, every value hit |
| `Ath12kWifi` not applicable (ath12k family vs ath11k family) | `E:/hackios/UniXNU/components.toml:473-482`, `hardware = ["ath12k PCI devices", "qcc2072, qcn9274, and wcn7850 build inputs"]` |
| sheng's reference values 17cb:1107 / SPI 141 | `references/UniXNU-sheng/package/WifiProbe.cpp:7`, `:1065`, `:1068`, `:1091`, `:1236` |

### 7.2 Numeric corrections

- `amss.bin` was written as the placeholder "5,47x,xxx" → measured **5,470,128** (local copy + same value at `docs/engineering/ANDROID-HW-TRUTH.md:107`).
- The "six files" framing for the firmware does not hold: the build actually requires `amss.bin` + `amss20.bin` + `m3.bin` + `regdb.bin` + `bdwlan.*`; `Data.msc`/`Data20.msc` are not asserted by 0009.

### 7.3 No provenance / cannot re-verify

- **"MhiBoot 0 bytes = the window steals memory"**: neither this document nor `GAP-ANALYSIS.md` or `FIRMWARE.md` says this, and `MhiBoot` has 0 hits across the `E:/hackios` tree (it appears only as a component name in the official driver table `docs/porting/drivers.md:44`). That conclusion exists only in runtime memory and in the QEMU experiments under `E:/k60-work/evidence/wifi-trial/`, and **is not a conclusion of this document**.
- The f6bf561 versions of `nw_abi.h` / `nw_wifi.c`: cannot be re-verified on this machine (see the note at the start of ⑤ step two).
- K60's endpoint ID and subsystem_device were measured on 2026-11-14 (`17CB:1103`, `17CB:0108`/264; evidence `E:/k60-work/evidence/pci-id-20261114/`); **MSI INTID 172 still rests only on a derivation from the live FDT `interrupt-map`** (SPI140+32), while at runtime `/proc/interrupts` shows ITS-MSI 524289..524306 (32 vectors) in use by mhi/ce/dp — the real MSI routing is still to be re-checked.
