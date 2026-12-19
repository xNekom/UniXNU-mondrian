# qca6490 WiFi firmware inventory

> Extracted read-only from the device at `/vendor/firmware_mnt/image/qca6490/`, 2026-11-12
> Device: Redmi K60 (23013RK75C) / mondrian / SM8475
> Method: `adb pull`, device not modified

---

## Files

| File | Size | sha256 |
|---|---|---|
| `amss.bin` | 5470128 | `a626cfc1882b3e386154fac655652005e8f20ff0176b4c63de99cd082d5d75c2` |
| `amss20.bin` | 5296128 | `903c378a972b4294fef5c926e34c2cfb03eb042f6a1e38101f0073b33792df86` |
| `Data.msc` | 889524 | `31d5fee12d94bf86841c4c06d3460959373f3468ea4ca0f13d7da67de739a0cc` |
| `Data20.msc` | 916071 | `3c87a16e6c6814b5356ead716b87af5c14c32efba113fe51b2600e44ad126c41` |

**Total 12,571,851 B**

> 2026-11-14 recheck: for these four files in the local copy under `firmware/qca6490/`, the sizes and sha256 are **byte-identical** (recomputed, passed).
> But **the device could not be compared again**: it was in fastboot at the time, `adb devices` was empty, and `/vendor/firmware_mnt/image/qca6490/` could not be read.
> So "matches the device" is only the record of that 2026-11-12 extraction, not a measurement from this session.

## The rest of the directory (measured 2026-11-14)

| File | Size | sha256 |
|---|---|---|
| `m3.bin` | 266,684 | `ad234ac8879e29a113893b87dc90335cff8eb89717580d5a06a49e7b9e322ed7` |
| `regdb.bin` | 24,278 | `06810e85c94c8f412c4e72cb38546cac90db7fdbadd45aae00f977f862d38a7b` |
| `regdb_xiaomi.bin` | 24,278 | `b7647cde6c6b157c11d2ed54f4da74abce653a3d70456e52665292369e560588` |
| `bdwlan.elf` | 59,932 | `2ddf43c01f2ef490cd5128c56e6ef0f8704dbc675a351ea37d8ae6eb93404231` |
| `bdwlang.elf` | 59,936 | `895d5028b5a40f9e0ca84c0f3ac9619d5f99f97d0f36031310f2638f4c7e002b` |

**The "six files" idea is void**: the build script (`patches/wifi/0009`) actually asserts
`amss.bin` + `amss20.bin` + `m3.bin` + `regdb.bin`, plus any one `bdwlan.*` having to exist (board data);
`Data.msc`/`Data20.msc` are not asserted.

Local location (not in the repo, the files are too large): `<workspace>/firmware/qca6490/`

---

## Use

| File | Use |
|---|---|
| `amss.bin` | ath11k main firmware (`fw_get("amss.bin")`)|
| `amss20.bin` | spare / second firmware version |
| `Data.msc` | calibration / board data |
| `Data20.msc` | spare board data |

The PWF2 packaging format (magic `0x32465750`) is parsed by `PongWifiFirmware.cpp`.
`build-k60-wifi` packs them into `PongWifiFirmware.bin`.

---

## What is still missing

~~`bd_*.elf`, 42 of them (Bluetooth firmware, about 60 KB each), were never extracted — those are for the Bluetooth port, WiFi does not need them.~~

**That does not hold (corrected 2026-11-14)**: `bdwlan.elf` / `bdwlang.elf` are **WiFi board data**, not Bluetooth.
`build.patch:937` in `patches/wifi/0009` states plainly `if not any(f['name'].startswith('bdwlan.') for f in inventory): raise RuntimeError('Missing board data')`,
and `build.patch:110` also picks the prefix between `bdwlang` / `bdwlan` on `chip_id & 0x10`. Both are already in the local copy.

---

## How to verify

```bash
sha256sum <workspace>/firmware/qca6490/*
```
Compare against the table above.

On the device the original location has permissions `-r--r----- system system`, readable by ordinary adb.
