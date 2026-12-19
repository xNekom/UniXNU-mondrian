# 04 — prop mapping and wire prop_id semantics (charger .ko decompilation)

> Target artefact: `/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko`
> 247,776 B, ELF64 LSB aarch64 relocatable, BuildID `e852b83c589f773d7cb09e6793ac59fd33086c58`
> All addresses are **in-section offsets** (every VMA is 0), consistent with `01-SYMBOL-MAP.md` §1.2.
> Evidence comes only from the raw output of `llvm-objdump -d/-dr`, `llvm-readelf -x .rodata`, `llvm-nm -S`.

## 0. Conclusion summary

1. In `battery_chg_probe` the `.ko` builds one **five-field record** per property domain (`0x7c4–0x844`):
   `{map pointer, runtime-copy pointer, entry count, GET opcode, SET opcode}`. The four domains are battery / usb / wireless / xiaomi.
2. The four maps in `.rodata` are at `0x2d68`(25 entries) / `0x2dcc`(13 entries) / `0x2e00`(7 entries) / `0x2e1c`(187 entries, all zero).
3. **The `prop_id` on the wire is the index into that domain's map array**, not the value in the map. Three independent pieces of evidence: `battery_psy_get_prop`(0x3348–0x3370), `battery_psy_set_prop`(0x35e0/0x3654), and the rx reply side(0x2448/0x23a4/0x23c8).
4. The value inside the map is the `enum power_supply_property` (the xiaomi vendor version), used to match the `psy` property table.
5. The reply direction is the other way around: **the server must echo the index from the request unchanged**; the `.ko` bounds-checks the index and then writes `bcdev->*_prop_cache[index]`, dropping anything out of range outright (`b.hs 0x2470`, and it **does not complete**, so the requester times out after 250 jiffies).
6. Three real values in `check_status_work` have been used to anchor three indices in the reverse direction: idx4 = CAPACITY, idx7 = VOLTAGE_NOW, usb/wls idx0 = ONLINE.

## 1. Evidence method

```bash
K=/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko
llvm-nm -S --defined-only  "$K" | grep -iE 'prop_map|psy_get|psy_set'
llvm-readelf -x .rodata    "$K" | sed -n '2,12p'      # jump table + map raw bytes
llvm-objdump -d --start-address=0x7c4  --stop-address=0x8b0 "$K"
llvm-objdump -d --start-address=0x32a8 --stop-address=0x34b8 "$K"
llvm-objdump -d --start-address=0x34b8 --stop-address=0x372c "$K"
llvm-objdump -d --start-address=0x234c --stop-address=0x2464 "$K"
```

Symbol sizes (`llvm-nm -S`):

| Symbol | Offset | Size |
| --- | --- | --- |
| `battery_prop_map` | `0x2d68` | `0x64` = 100 B = 25×4 |
| `usb_prop_map` | `0x2dcc` | `0x34` = 52 B = 13×4 |
| `wls_prop_map` | `0x2e00` | `0x1c` = 28 B = 7×4 |
| `xm_prop_map` | `0x2e1c` | `0x2ec` = 748 B = 187×4 |
| `battery_psy_get_prop` | `0x32a8` | `0x210` |
| `battery_psy_set_prop` | `0x34b8` | `0x274` |
| `usb_psy_get_prop` | `0x2d68`→in fact `0x2d68` is the map; the function lies after `0x2d68` | `0x1bc` |
| `wls_psy_get_prop` | `0x3110` | `0x198` |
| `usb_psy_set_prop` | `0x2f24` | `0x1d8` |
| `wls_psy_set_prop` | `0x38d8` | `0x10` (empty implementation) |

> Note: the `llvm-nm` address of `usb_psy_get_prop` and that of `usb_prop_map` are both `0x2d68`, because the map is in `.rodata` and the function in `.text`, and both sections are numbered from 0. Do not mix the two when writing documentation.

## 2. The four-domain record layout (raw asm from probe `0x7c4–0x844`)

```
    7c4: 90000008     	adrp	x8, 0x0 <__cfi_check>          ; R_AARCH64_ADR_PREL_PG_HI21 .rodata+0x2d68
    7c8: 91000108     	add	x8, x8, #0x0                  ; R_AARCH64_ADD_ABS_LO12_NC .rodata+0x2d68
    7cc: f900a808     	str	x8, [x0, #0x150]              ; bcdev+0x150 = battery map pointer
    7d0: d2800328     	mov	x8, #0x19                     ; 25 entries
    7d4: f2c00608     	movk	x8, #0x30, lsl #32            ; high half = 0x30 -> +0x164 = GET opcode
    7d8: f900b008     	str	x8, [x0, #0x160]              ; bcdev+0x160 = {count=25, get=0x30}
    7dc: 52800628     	mov	w8, #0x31                     ; 0x31 = SET
    7e0: b9016808     	str	w8, [x0, #0x168]              ; bcdev+0x168 = SET opcode
    7e4: 90000008     	adrp	x8, 0x0 <__cfi_check>          ; .rodata+0x2dcc
    7e8: 91000108     	add	x8, x8, #0x0
    7ec: f900c408     	str	x8, [x0, #0x188]              ; bcdev+0x188 = usb map
    7f0: d28001a8     	mov	x8, #0xd                      ; 13 entries
    7f4: f2c00648     	movk	x8, #0x32, lsl #32            ; GET 0x32
    7f8: f900cc08     	str	x8, [x0, #0x198]
    7fc: 52800668     	mov	w8, #0x33                     ; SET 0x33
    800: b901a008     	str	w8, [x0, #0x1a0]
    804: 90000008     	adrp	x8, 0x0 <__cfi_check>          ; .rodata+0x2e00
    808: 91000108     	add	x8, x8, #0x0
    80c: f900e008     	str	x8, [x0, #0x1c0]              ; bcdev+0x1c0 = wls map
    810: d28000e8     	mov	x8, #0x7                      ; 7 entries
    814: f2c00688     	movk	x8, #0x34, lsl #32            ; GET 0x34
    818: f900e808     	str	x8, [x0, #0x1d0]
    81c: 528006a8     	mov	w8, #0x35                     ; SET 0x35
    820: b901d808     	str	w8, [x0, #0x1d8]
    824: 90000008     	adrp	x8, 0x0 <__cfi_check>          ; .rodata+0x2e1c
    828: 91000108     	add	x8, x8, #0x0
    82c: f900fc08     	str	x8, [x0, #0x1f8]              ; bcdev+0x1f8 = xiaomi map
    830: d2801768     	mov	x8, #0xbb                     ; 187 entries
    834: f2c00a08     	movk	x8, #0x50, lsl #32            ; GET 0x50
    838: f9010408     	str	x8, [x0, #0x208]
    83c: 52800a28     	mov	w8, #0x51                     ; SET 0x51
    844: b9021008     	str	w8, [x0, #0x210]
```

Tabulated:

| Domain | map pointer | Runtime copy | Entries | GET | SET |
| --- | --- | --- | --- | --- | --- |
| battery | `bcdev+0x150` ← `.rodata+0x2d68` | `+0x158` | `+0x160` = 25 | `+0x164` = 0x30 | `+0x168` = 0x31 |
| usb | `+0x188` ← `.rodata+0x2dcc` | `+0x190` | `+0x198` = 13 | `+0x19c` = 0x32 | `+0x1a0` = 0x33 |
| wireless | `+0x1c0` ← `.rodata+0x2e00` | `+0x1c8` | `+0x1d0` = 7 | `+0x1d4` = 0x34 | `+0x1d8` = 0x35 |
| xiaomi | `+0x1f8` ← `.rodata+0x2e1c` | `+0x200` | `+0x208` = 187 | `+0x20c` = 0x50 | `+0x210` = 0x51 |

## 3. Runtime copies (probe `0x848–0x8ac`)

The map itself is a read-only constant; `probe` opens four separate writable caches with `devm_kmalloc`, **the map is only used to search property number→index**, and the values land in the copy.

```
    848: 52800c81     	mov	w1, #0x64                     ; 100 B = 25x4 (battery copy)
    84c: 5281b802     	mov	w2, #0xdc0                    ; GFP flags
    850: aa1303e0     	mov	x0, x19
    854: 94000000     	bl	0x854                          ; R_AARCH64_CALL26 devm_kmalloc
    858: f900ae80     	str	x0, [x20, #0x158]
    85c: b40014c0     	cbz	x0, 0xaf4                      ; allocation failed -> probe error path
    860: b9419a88     	ldr	w8, [x20, #0x198]              ; usb entry count 13
    86c: d37ef501     	lsl	x1, x8, #2                     ; 13×4
    870: 94000000     	bl	0x870                          ; devm_kmalloc
    874: f900ca80     	str	x0, [x20, #0x190]
    87c: b941d288     	ldr	w8, [x20, #0x1d0]              ; wls entry count 7
    888: d37ef501     	lsl	x1, x8, #2
    88c: 94000000     	bl	0x88c
    890: f900e680     	str	x0, [x20, #0x1c8]
    898: b9420a88     	ldr	w8, [x20, #0x208]              ; xiaomi entry count 187
    8a4: d37ef501     	lsl	x1, x8, #2                     ; 748 B
    8a8: 94000000     	bl	0x8a8
    8ac: f9010280     	str	x0, [x20, #0x200]
```

## 4. `battery_prop_map` (25 entries, `.rodata+0x2d68`)

Raw bytes (`llvm-readelf -x .rodata`, from the `0x2d60` row):

```
0x2d60  .......... 00 02 03 01 2e 00 0e 0c 08 11 21 22 1d 33 06 1c 07 16 18 48 3e 3c 00 14 15
```

| idx | Value | Semantics provable inside the `.ko` | Basis for the call |
| --- | --- | --- | --- |
| 0 | 0x00 | STATUS | `battery_psy_get_prop` `33b0: cbnz w21` takes a separate branch for property 0 and reads the cache; `K60Battmgr.c:23` also uses `{0x30,0}` |
| 1 | 0x02 | undetermined | — |
| 2 | 0x03 | PRESENT | `K60Battmgr.c:24` `{0x30,2}`; map value 0x03 matches mainline `PRESENT` |
| 3 | 0x01 | undetermined | — |
| 4 | **0x2e** | **CAPACITY** | `check_status_work` `1638: bl battery_chg_write` (+0x10=4) then `1644: ldr w8,[x8,#0x10]` reads cache[4] and `1648: cmp w8,#0x63` (99) compares against it → it can only be a charge percentage |
| 5 | 0x00 | undetermined | — |
| 6 | 0x0e | undetermined | — |
| 7 | **0x0c** | **VOLTAGE_NOW** | `check_status_work` `16e4: bl battery_chg_write` (+0x10=7) then `170c: ldr w8,[x8,#0x1c]` reads cache[7], then `1704/1708/1710/1714` use the magic number `0x10624dd3` + `lsr #38` to **divide by 400** and compare against the `bcdev+0x23c` threshold → voltage |
| 8 | 0x08 | undetermined | — |
| 9 | 0x11 | CURRENT_NOW | `K60Battmgr.c:27` `{0x30,9}`; map value 0x11=17 matches mainline `CURRENT_NOW` |
| 10 | **0x21** | see §7.2 (SET special case) | `battery_psy_set_prop` `3548: b.eq 0x3608` hits property 0x21, and that branch hard-codes `+0x10 = 0x0a` (=10) |
| 11 | 0x22 | undetermined | — |
| 12 | **0x1d** | see §7.2 (SET special case) | before `3548`, `battery_psy_set_prop` `3544: cmp w21,#0x1d` → the `0x35b4` branch |
| 13 | 0x33 | TEMPERATURE | `K60Battmgr.c:28` `{0x30,13}` |
| 14 | 0x06 | undetermined | — |
| 15 | 0x1c | undetermined | — |
| 16 | 0x07 | CYCLE_COUNT | `K60Battmgr.c:29` `{0x30,16}`; map value 7 matches mainline |
| 17 | 0x16 | CHARGE_FULL_DESIGN | `K60Battmgr.c` `{0x30,17}`; map value 22 matches mainline |
| 18 | 0x18 | CHARGE_FULL | `{0x30,18}`; map value 24 matches mainline |
| 19 | **0x48** | **MODEL_NAME** | `battery_chg_callback` `21cc: cmp x2,#0x90` (144 = 12 header + 128 + alignment) copies 128 B from `data+0x10` to `bcdev+0x140` and `strcmp`s it against `"Debug_Board"`; map value 72 matches mainline |
| 20 | 0x3e | TIME_TO_FULL_AVG | `{0x30,20}` |
| 21 | 0x3c | TIME_TO_EMPTY_AVG | `{0x30,21}` |
| 22 | 0x00 | undetermined | — |
| 23 | 0x14 | undetermined | — |
| 24 | 0x15 | undetermined | — |

**Important**: the map values are xiaomi's vendor `enum power_supply_property`. The anchored 0x00/0x04/0x07/0x0c/0x16/0x18/0x48 match the mainline numbers, but **CAPACITY is 0x2e(46) while mainline has 41**, and **TEMPERATURE is 0x33(51) while mainline has 44** — the vendor enum inserts entries in between, so the mainline enum cannot be used to look values up directly. The complete enum needs xiaomi's `include/linux/power_supply.h` (absent from both this repository and the reference sources).

## 5. `usb_prop_map` / `wls_prop_map` / `xm_prop_map`

`usb_prop_map` (13 entries): `04 0c 08 11 10 25 00 40 00 00 33 00 00`

| idx | Value | Semantics |
| --- | --- | --- |
| 0 | 0x04 | **ONLINE** (`check_status_work` `15f8: ldr w8,[x8]` reads usb cache[0], `15fc: cbnz` means online; map value 4 = mainline `ONLINE`) |
| 1 | 0x0c | VOLTAGE_NOW (`K60Battmgr.c` `{0x32,1}` UsbVoltage) |
| 2 | 0x08 | undetermined |
| 3 | 0x11 | CURRENT_NOW |
| 4 | 0x10 | CURRENT_MAX (`{0x32,4}` UsbMaxCurrent; mainline 16) |
| 5 | 0x25 | INPUT_CURRENT_LIMIT (`{0x32,5}` UsbInputLimit) |
| 6 | 0x00 | undetermined |
| 7 | 0x40 | ADAP_TYPE (`{0x32,7}` UsbAdapter; mainline `USB_TYPE` is around 0x40) |
| 8–9 | 0x00 | undetermined |
| 10 | 0x33 | undetermined |
| 11–12 | 0x00 | undetermined |

`wls_prop_map` (7 entries): `04 0c 08 11 10 00 03`

| idx | Value | Semantics |
| --- | --- | --- |
| 0 | 0x04 | **ONLINE** (`check_status_work` `1604: ldr w8,[x8]` reads wls cache[0]) |
| 1 | 0x0c | VOLTAGE_NOW |
| 2 | 0x08 | undetermined |
| 3 | 0x11 | CURRENT_NOW |
| 4 | 0x10 | CURRENT_MAX |
| 5 | 0x00 | undetermined |
| 6 | **0x03** | **read straight through, no request**: `wls_psy_get_prop` `314c: cmp w19,#0x3` → `3158: ldr w8,[x22,#0x364]` returns `bcdev+0x364` directly, **sends no 0x34 request** (the only local property in this domain) |

`xm_prop_map` (187 entries): **all zero** inside `.rodata`, filled at runtime through the `0x50/0x51` interaction, so the semantics cannot be determined statically.

## 6. Core conclusion: wire `prop_id` = map index

### 6.1 Send side (`battery_psy_get_prop` `0x32a8`)

```
    32d8: 94000000     	bl	0x32d8          ; R_AARCH64_CALL26 power_supply_get_drvdata
    32dc: 12800788     	mov	w8, #-0x3d      ; -61 = -ENODATA, the default return value
    32e0: b9000268     	str	w8, [x19]
    32e4: b9416008     	ldr	w8, [x0, #0x160]     ; 25 entries
    32e8: 7100f6bf     	cmp	w21, #0x3d           ; property == 61 ?
    32ec: 528007c9     	mov	w9, #0x3e            ; 62
    32f4: 1a950135     	csel	w21, w9, w21, eq     ; 61 is rewritten to 62
    32f8: 34000128     	cbz	w8, 0x331c
    32fc: f940aa89     	ldr	x9, [x20, #0x150]    ; map pointer
    3300: aa1f03f6     	mov	x22, xzr              ; x22 = index
    3304: b876792a     	ldr	w10, [x9, x22, lsl #2]   ; map[i]
    3308: 6b15015f     	cmp	w10, w21             ; == the property the user asked for?
    330c: 540001c0     	b.eq	0x3344
    3310: 910006d6     	add	x22, x22, #0x1
    3314: eb16011f     	cmp	x8, x22
    3318: 54ffff61     	b.ne	0x3304
    331c: ...                                       ; not found -> printk + -2
    3344: 37f80336     	tbnz	w22, #0x1f, 0x33a8  ; guard against a bad index
    3348: d2900148     	mov	x8, #0x800a          ; owner 32778
    334c: f2c00028     	movk	x8, #0x1, lsl #32    ; type = 1 (REQ_RESP)
    3350: 2901dbff     	stp	wzr, w22, [sp, #0xc] ; +0xc = 0, +0x10 = index
    3354: b90017ff     	str	wzr, [sp, #0x14]     ; +0x14 = value = 0
    3358: f90003e8     	str	x8, [sp]
    335c: b9416688     	ldr	w8, [x20, #0x164]    ; GET opcode（battery = 0x30）
    3364: 52800302     	mov	w2, #0x18            ; 24 B
    336c: b9000be8     	str	w8, [sp, #0x8]       ; +0x8 = opcode
    3370: 94000000     	bl	0x3370               ; R_AARCH64_CALL26 .text+0x688 = battery_chg_write
```

→ request frame = `{owner@+0, type=1@+4, opcode@+8, 0@+0xc, index@+0x10, 0@+0x14}`, 24 B.

### 6.2 Receive side (the `battery_chg_callback` reply branches)

```
   2440: b9401684     	ldr	w4, [x20, #0x14]     ; result
   2444: 35000fe4     	cbnz	w4, 0x2640           ; result != 0 -> printk then drop
   2448: b9400e88     	ldr	w8, [x20, #0xc]      ; ★ +0xc = prop_id (index)
   244c: b9416269     	ldr	w9, [x19, #0x160]    ; 25 entries
   2450: 6b09011f     	cmp	w8, w9
   2454: 540000e2     	b.hs	0x2470           ; out of range -> return without completing
   2458: b9401289     	ldr	w9, [x20, #0x10]     ; value
   245c: f940ae6a     	ldr	x10, [x19, #0x158]   ; runtime copy
   2460: b8287949     	str	w9, [x10, x8, lsl #2]    ; cache[index] = value
   2464: d503249f     	bti	j
   2468: 91036260     	add	x0, x19, #0xd8       ; &bcdev->wait
   246c: 94000000     	bl	0x246c               ; R_AARCH64_CALL26 complete
   2470: d503249f     	bti	j                    ; return 0 (not completed)
```

Three isomorphic copies (usb 13 entries / wls 7 entries):

```
   23a4: b9400e88     	ldr	w8, [x20, #0xc]     ; usb reply prop_id
   23a8: b9419a69     	ldr	w9, [x19, #0x198]   ; 13
   23b0: 54000602     	b.hs	0x2470
   23b4: b9401289     	ldr	w9, [x20, #0x10]
   23b8: f940ca6a     	ldr	x10, [x19, #0x190]
   23bc: 14000029     	b	0x2460
   23c8: b9400e88     	ldr	w8, [x20, #0xc]     ; wls reply prop_id
   23cc: b941d269     	ldr	w9, [x19, #0x1d0]   ; 7
   23d4: 540004e2     	b.hs	0x2470
   23d8: b9401289     	ldr	w9, [x20, #0x10]
   23dc: f940e66a     	ldr	x10, [x19, #0x1c8]
   23e0: 14000020     	b	0x2460
```

### 6.3 Consequences (what the server must do)

1. When the server handles `0x30/0x32/0x34/0x50`, **the reply's `+0xc` must equal the request's `+0x10` byte for byte**.
2. An out-of-range index raises no error, it is only **silently dropped without completing** → the requesting thread gets `-110` after 250 jiffies (`battery_chg_write` `748: mov w21,#-0x6e`).
3. A non-zero `result` (`+0x14`) is dropped the same way (`2444: cbnz w4`), though it does go through 0x2640 to print the error, and it **does not complete**.
4. The lengths must be exact: `24` (ordinary property), `32` (usb/wls may also be 32, see `2248/2280`), `52` (`0x34`=`0x50` domain, 52 B), `144` (battery Model). Other lengths go through the second dispatch at `0x234c/0x2380/0x23e4` or are simply dropped with a printk.

## 7. GET / SET consumption points

### 7.1 GET: request → cache → special case

After issuing the request at `3370` (blocking until completion), `battery_psy_get_prop` continues:

```
    3374: 37f80800     	tbnz	w0, #0x1f, 0x3474    ; battery_chg_write failed -> return the error
    3378: 510086a8     	sub	w8, w21, #0x21       ; property - 0x21
    337c: 71009d1f     	cmp	w8, #0x27            ; 0..39 -> use the .rodata jump table
    3380: 54000188     	b.hi	0x33b0
    3384: 90000009     	adrp	x9, 0x3000
    338c: 1000008a     	adr	x10, 0x339c
    ; table entry example:
    339c: d503249f     	bti	j
    33a0: b9423288     	ldr	w8, [x20, #0x230]   ; read bcdev+0x230 directly (a local field)
    33a4: 14000033     	b	0x3470
    ; property == 0 (STATUS) branch:
    33b0: 35000155     	cbnz	w21, 0x33d8
    33b4: f940ae88     	ldr	x8, [x20, #0x158]
    33b8: b8767908     	ldr	w8, [x8, x22, lsl #2]   ; cache[index]
    33bc: 7100051f     	cmp	w8, #0x1
    33c0: b9000268     	str	w8, [x19]
    33c4: 54000581     	b.ne	0x3474
    33c8: 395bea88     	ldrb	w8, [x20, #0x6fa]   ; the flag set by check_status_work
    33cc: 34000548     	cbz	w8, 0x3474
```

→ Some of the properties 0x21–0x48 **send no request** and read a local field directly (for example `+0x230`); property 0 (STATUS) is overridden by `+0x6fa`.

`usb_psy_get_prop` / `wls_psy_get_prop` are isomorphic, only the domain records differ:

```
    2d98: 94000000     	bl	0x2d98       ; power_supply_get_drvdata
    2d9c: 12800788     	mov	w8, #-0x3d   ; -ENODATA
    2da4: b9419808     	ldr	w8, [x0, #0x198]   ; usb entry count 13
    2db0: f940c6c9     	ldr	x9, [x22, #0x188]  ; usb map
    2db8: b874792a     	ldr	w10, [x9, x20, lsl #2]
    2dc0: 540001c0     	b.eq	0x2df8
    ; wls: property == 3 reads a local field directly
    314c: 71000e7f     	cmp	w19, #0x3
    3154: 540000a1     	b.ne	0x3168
    3158: b94366c8     	ldr	w8, [x22, #0x364]  ; bcdev+0x364
    3160: b9000288     	str	w8, [x20]
    3164: 14000043     	b	0x3270
    3168: b941d2c8     	ldr	w8, [x22, #0x1d0]  ; wls entry count 7
    3170: f940e2c9     	ldr	x9, [x22, #0x1c0]  ; wls map
```

### 7.2 SET: only two properties are writable

`battery_psy_set_prop` (`0x34b8`, `0x274` B):

```
    34e8: 94000000     	bl	0x34e8            ; power_supply_get_drvdata
    34ec: b9416008     	ldr	w8, [x0, #0x160]      ; 25
    34f8: f940aa89     	ldr	x9, [x20, #0x150]     ; map
    3500: b873792a     	ldr	w10, [x9, x19, lsl #2] ; map[i]
    3504: 6b15015f     	cmp	w10, w21
    3508: 540001c0     	b.eq	0x3540
    3538: 12800033     	mov	w19, #-0x2            ; not found -> -2
    3540: 37f800d3     	tbnz	w19, #0x1f, 0x3558
    3544: 710076bf     	cmp	w21, #0x1d            ; property 0x1d
    3548: 54000360     	b.eq	0x35b4
    354c: 710086bf     	cmp	w21, #0x21            ; property 0x21
    3550: 540005c0     	b.eq	0x3608
    3554: 128002b3     	mov	w19, #-0x16           ; everything else -22 (EINVAL, read-only)
    ; ---- property 0x1d ----
    35b4: b94002d5     	ldr	w21, [x22]            ; val
    35d0: 710002bf     	cmp	w21, #0x0
    35dc: 5a9fa2a9     	csinv	w9, w21, wzr, ge     ; clamp negatives to 0
    35e0: 2901cfff     	stp	wzr, w19, [sp, #0xc]  ; +0xc=0, +0x10 = index (found at runtime, =12)
    35e4: b90017e9     	str	w9, [sp, #0x14]       ; value
    35ec: b9416a88     	ldr	w8, [x20, #0x168]     ; SET opcode 0x31
    35f4: 52800302     	mov	w2, #0x18             ; 24 B
    35fc: b9000be8     	str	w8, [sp, #0x8]
    3600: 94000000     	bl	0x3600               ; battery_chg_write
    ; ---- property 0x21 ----
    3608: b94002d5     	ldr	w21, [x22]
    360c: b9423a83     	ldr	w3, [x20, #0x238]     ; limit field
    3628: b9423a88     	ldr	w8, [x20, #0x238]
    362c: 340004a8     	cbz	w8, 0x36c0            ; limit is 0 -> return success directly
    3634: 128002b3     	mov	w19, #-0x16           ; start at -22
    3638: 37fff915     	tbnz	w21, #0x1f, 0x3558   ; val < 0 → -22
    363c: 6b15011f     	cmp	w8, w21
    3640: 54fff8cd     	b.le	0x3558            ; val >= limit -> -22
    3648: d2c00148     	mov	x8, #0xa00000000      ; ★ hard-coded +0x10 = 0x0a = 10
    3650: b90017f5     	str	w21, [sp, #0x14]      ; value = val
    3654: f800c3e8     	stur	x8, [sp, #0xc]        ; +0xc = 0，+0x10 = 10
    365c: b9416a88     	ldr	w8, [x20, #0x168]     ; SET 0x31
```

**That hard-coded `0x0a` is the decisive evidence that "index = wire prop_id"**: `battery_prop_map[10] = 0x21`, and the code in the property 0x21 SET branch writes `10` into `+0x10` directly, not `0x21`.

`usb_psy_set_prop` (`0x2f24`) is isomorphic; `wls_psy_set_prop` (`0x38d8`, `0x10` B) is an **empty implementation** (returns 0 directly), i.e. the wireless properties are not writable.

## 8. Cross-check against the `drivers/PongPower/K60Battmgr.c` field table

The `fields[K60BmFields]` at `K60Battmgr.c:23-29` uses `{opcode, property}`, where `property` is exactly the **index** described here:

| Field | `{opcode, idx}` | map value | Consistent with the byte table here? |
| --- | --- | --- | --- |
| Status | `{0x30, 0}` | 0x00 | ✅ |
| Present | `{0x30, 2}` | 0x03 | ✅ |
| Capacity | `{0x30, 4}` | 0x2e | ✅ (also independently confirmed by `check_status_work`) |
| Voltage | `{0x30, 7}` | 0x0c | ✅ (independently confirmed by the divide by 400) |
| Current | `{0x30, 9}` | 0x11 | ✅ |
| Temperature | `{0x30, 13}` | 0x33 | ✅ |
| UsbOnline | `{0x32, 0}` | 0x04 | ✅ (independently confirmed by `check_status_work`) |
| UsbVoltage | `{0x32, 1}` | 0x0c | ✅ |
| UsbAdapter | `{0x32, 7}` | 0x40 | ✅ |
| UsbMaxCurrent | `{0x32, 4}` | 0x10 | ✅ |
| UsbInputLimit | `{0x32, 5}` | 0x25 | ✅ |
| WirelessOnline | `{0x34, 0}` | 0x04 | ✅ (independently confirmed by `check_status_work`) |
| Full | `{0x30, 18}` | 0x18 | ✅ |
| Design | `{0x30, 17}` | 0x16 | ✅ |
| Cycles | `{0x30, 16}` | 0x07 | ✅ |
| TimeToFull | `{0x30, 20}` | 0x3e | ✅ |
| TimeToEmpty | `{0x30, 21}` | 0x3c | ✅ |
| Model | `{0x30, 19}` | 0x48 | ✅ (independently confirmed by the 144 B length) |

Conclusion: the field table in `K60Battmgr.c` and the `.ko` map indices are **fully consistent**, and it can serve as the authoritative property index for the L1 server implementation.

## 9. Comparison with upstream Linux `qcom_battmgr.c`

| Item | Upstream (`E:/k60-work/scratch/power-work/assets/linux/drivers_power_supply_qcom_battmgr.c`) | This .ko |
| --- | --- | --- |
| battery map entries | `sm8350_bat_prop_map[]` `:401-421` = 19 entries | 25 entries |
| usb map entries | `sm8350_usb_prop_map[]` `:715-723` = 7 entries | 13 entries |
| wls map entries | `sm8350_wls_prop_map[]` `:839-845` = 5 entries | 7 entries |
| extra domain | none | xiaomi 187 entries (`0x50/0x51`) |
| wire prop_id semantics | the `property` field is the enum value itself | **the enum value's index inside the map** |
| request struct | `qcom_battmgr_property_request` `:99-104` `{hdr; battery; property; value}` | `{owner,type,opcode,0,index,value}`, same layout |
| reply struct | `qcom_battmgr_message.intval` `:125-136` `{property; value; result}` | `+0xc=index, +0x10=value, +0x14=result`, same layout |

→ The upstream implementation **cannot be copied directly**: it puts the enum value straight on the wire, while the xiaomi version adds a layer of indirection "enum value → index". That is the easiest thing to get wrong in this repository's L1 server.

## 10. Undetermined

1. The enum names of 14 indices in `battery_prop_map` (1/3/5/6/8/11/14/15/22/23/24 and so on) need xiaomi's `power_supply.h`.
2. The exact property names of 0x08/0x11/0x33 and so on in `usb_prop_map`, and of 0x08/0x11/0x10 in `wls_prop_map`.
3. `xm_prop_map` is 187 zero entries, undecidable statically; needs a `0x50/0x51` capture on a real device.
4. The `.rodata` jump table (`0x3384/0x338c`) in `battery_psy_get_prop` covers 40 properties; its entry targets were not expanded one by one.
5. The intent of the property 61→62 rewrite (`32e8/32f4`) is undetermined (suspected vendor compatibility alias).

## 11. Reproduction commands

```bash
K=/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko
# 1) map sizes
llvm-nm -S --defined-only "$K" | grep -E 'prop_map$'
# 2) map raw bytes (25/13/7 entries)
llvm-readelf -x .rodata "$K" | sed -n '/0x00002d60/,/0x00002e20/p'
# 3) probe records for the four domains
llvm-objdump -dr --start-address=0x7c4 --stop-address=0x848 "$K"
# 4) runtime copy allocation
llvm-objdump -dr --start-address=0x848 --stop-address=0x8b0 "$K"
# 5) GET index -> request frame
llvm-objdump -dr --start-address=0x32a8 --stop-address=0x3390 "$K"
# 6) both SET branches (including the 0x0a hard-code)
llvm-objdump -dr --start-address=0x34b8 --stop-address=0x372c "$K"
# 7) reply cache[index] = value
llvm-objdump -dr --start-address=0x234c --stop-address=0x2464 "$K"
```
