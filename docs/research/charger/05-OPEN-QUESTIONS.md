# 05 — Open questions closed one by one (charger .ko decompilation)

> Target artefact: `/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko`
> 247,776 B, ELF64 LSB aarch64 relocatable, BuildID `e852b83c589f773d7cb09e6793ac59fd33086c58`
> Addresses are **in-section offsets** (every VMA is 0). All evidence comes from `llvm-objdump -dr` / `llvm-readelf -p` / `llvm-nm -S`.
> This document closes the 5 questions left in `02-GLINK-CONTRACT.md` §8 and `03-REVERSE.md`, and adds a bcdev field table.

## 0. Closing summary

| # | Original open question | Conclusion | Key evidence |
| --- | --- | --- | --- |
| 1 | Header word 4 (`+0xc`) asymmetric between request and response | **solved**: request `+0xc` is the `battery` slot (always 0), `+0x10` is the prop_id; response `+0xc` is the prop_id directly | `0x3350` `stp wzr,w22` + `0x3648` hard-coded `0x0a` |
| 2 | Semantics of `0x37` / `0x48` | `0x37` = **shutdown command**, 12 B, only sent when `(x1 & ~2) == 1` (restart); `0x48` **is not an rx opcode** — the main jump table maps it to `0x24a8` (`Unknown opcode: %u.`), send-only | `0x2850`, `.rodata+0x9` table entry, `0x24a8` |
| 3 | Semantics of the type field 1/2 | `1` = REQ_RESP (property GET/SET, 0x40/0x41/0x44, ship mode, shutdown); `2` = NOTIFY (subscription 28 B, subsys-up 28 B) | frame-by-frame comparison at `0x11dc`, `0x15a0`, `0x4120` |
| 4 | The 4 requests of `check_status_work` | ① usb GET idx0(ONLINE) ② wls GET idx0(ONLINE) ③ either one online → battery GET idx4(CAPACITY) ④ charge ≤99% → battery GET idx7(VOLTAGE_NOW), compared against the DT `qcom,shutdown-voltage` and then `+0x6fa` is set | the whole `0x156c` function, all 4 relocations are `.text+0x688` |
| 5 | Semantics of `0x40/0x42/0x43/0x44/0x51` | **none of them is a notification**, they are REQ_RESP: `0x40`=wireless firmware handshake (24 B out/16 B in, `+0xc==1` sets `+0x30f`), `0x41`=firmware chunk (144 B, direct `pmic_glink_write`), `0x42/0x43`=the two completion stages (`+0x118`/`+0xf8`), `0x44`=version read (12 B request, reply stored in `+0x314`), `0x50`=xiaomi domain GET (replies of 52/32/116 B copied to `+0x620`/`+0x628`/`+0x1f0`), `0x51`=xiaomi domain SET reply (goes through the generic `0x2168`) | per-branch asm |

New findings:

- `0x41` is missing from the opcode table in 02 — because it lands on the unrecognised branch in the main jump table (**send only, never received**).
- The wireless upgrade uses `+0x30f` as the go-ahead flag and `+0xf8`/`+0x118` as the two completion stages; it is the only send path in the module that bypasses `battery_chg_write`.
- `wls_prop_map[6]` (value `0x03`) is fetched via `0x34` and cached in `bcdev+0x364`; `wls_psy_get_prop` reads it straight through as property 3, **sending no request**.

## 1. Open question 1: header word 4 is asymmetric (solved)

### 1.1 Request side: `+0xc` is the battery slot

```
    3344: 37f80336     	tbnz	w22, #0x1f, 0x33a8
    3348: d2900148     	mov	x8, #0x800a            // =32778
    334c: f2c00028     	movk	x8, #0x1, lsl #32      ; type = 1
    3350: 2901dbff     	stp	wzr, w22, [sp, #0xc]   ; +0xc = 0, +0x10 = index
    3354: b90017ff     	str	wzr, [sp, #0x14]       ; +0x14 = value = 0
    3358: f90003e8     	str	x8, [sp]               ; +0x0 = owner，+0x4 = type
    335c: b9416688     	ldr	w8, [x20, #0x164]      ; GET opcode（battery = 0x30）
    3364: 52800302     	mov	w2, #0x18              // =24
    336c: b9000be8     	str	w8, [sp, #0x8]         ; +0x8 = opcode
    3370: 94000000     	bl	0x3370                 ; R_AARCH64_CALL26 .text+0x688
```

The decisive counter-example: the property `0x21` branch of `battery_psy_set_prop` **writes the constant 10 into `+0x10`**, not `0x21`:

```
    3648: d2c00148     	mov	x8, #0xa00000000       // =42949672960 (low word 0, high word 0x0a)
    3650: b90017f5     	str	w21, [sp, #0x14]       ; value = val
    3654: f800c3e8     	stur	x8, [sp, #0xc]         ; +0xc = 0，+0x10 = 10
```

`battery_prop_map[10] = 0x21` (see `04-PROP-MAP.md` §4), so `+0x10` carries the **map index**, and `+0xc` is the `__le32 battery` slot of the upstream `struct qcom_battmgr_property_request` (always 0 on single-battery models).

### 1.2 Response side: `+0xc` is the prop_id directly

```
   2440: b9401684     	ldr	w4, [x20, #0x14]      ; result
   2444: 35000fe4     	cbnz	w4, 0x2640             ; non-zero -> printk then drop (no complete)
   2448: b9400e88     	ldr	w8, [x20, #0xc]        ; prop_id = index
   244c: b9416269     	ldr	w9, [x19, #0x160]      ; 25 entries
   2450: 6b09011f     	cmp	w8, w9
   2454: 540000e2     	b.hs	0x2470             ; drop when out of range, no complete
   2458: b9401289     	ldr	w9, [x20, #0x10]       ; value
   245c: f940ae6a     	ldr	x10, [x19, #0x158]     ; runtime copy
   2460: b8287949     	str	w9, [x10, x8, lsl #2]  ; cache[index] = value
```

This corresponds to upstream `struct qcom_battmgr_message.intval { property; value; result; }` (`drivers_power_supply_qcom_battmgr.c:125-136`): the request has one more `battery` slot than the reply. **The asymmetry is the protocol's own design, not a parsing error.**

## 2. Open question 2: `0x37` and `0x48`

### 2.1 `0x37` = shutdown command (12 B, no payload)

`battery_chg_shutdown` (`0x2830`):

```
    2850: d2900149     	mov	x9, #0x800a             // =32778
    2854: 927ef82b     	and	x11, x1, #0xfffffffffffffffd   ; x1 & ~2
    2858: f2c00029     	movk	x9, #0x1, lsl #32       ; type = 1
    285c: 528006ea     	mov	w10, #0x37              // =55
    2860: f100057f     	cmp	x11, #0x1
    2868: f90007e9     	str	x9, [sp, #0x8]          ; +0x0 = owner，+0x4 = type
    286c: b90013ea     	str	w10, [sp, #0x10]        ; +0x8 = 0x37
    2870: 540001a0     	b.eq	0x28a4                  ; send only when (x1 & ~2) == 1
    ; when not sending, return 0 directly:
    2894: 2a1f03e0     	mov	w0, wzr
    ; the send path:
    28a4: d10ce013     	sub	x19, x0, #0x338
    28b8: 94000000     	bl	0x28b8                  ; printk
    28bc: 910023e1     	add	x1, sp, #0x8
    28c0: 52800182     	mov	w2, #0xc                // =12
    28c8: 94000000     	bl	0x28c8                  ; R_AARCH64_CALL26 .text+0x688
```

Frame = `{owner=0x800a, type=1, opcode=0x37}`, 12 B in total. The trigger `(x1 & ~2) == 1` means the reboot notifier's `val` with `SYS_POWER_OFF` (bit1) removed equals `SYS_RESTART`: **it is sent only on restart, not on power-off (val==2)**.

### 2.2 `0x48` is not an rx opcode

Entry `0x48-4 = 0x44` of the main jump table (`.rodata+0x9`, indexed by `opcode-4`) is the default value `0xd0`, resolving to `0x24a8`:

```
    24a8: d503249f     	bti	j
    24ac: 90000000     	adrp	x0, 0x2000 <...>        ; R_AARCH64_ADR_PREL_PG_HI21 .rodata+0x24af
    24b0: 90000001     	adrp	x1, 0x2000 <...>        ; R_AARCH64_ADR_PREL_PG_HI21 .rodata+0xa0d
    24b4: 91000000     	add	x0, x0, #0x0            ; .rodata+0x24af = "Unknown opcode: %u."
    24b8: 91000021     	add	x1, x1, #0x0            ; .rodata+0xa0d  = "handle_message"
    24bc: 2a0803e2     	mov	w2, w8                  ; opcode
    24c0: 94000000     	bl	0x24c0                  ; printk
    24c4: 17ffffeb     	b	0x2470                  ; return 0, no complete
```

That is: if the ADSP really replied `0x48`, the `.ko` would only print `BATTERY_CHG: handle_message: Unknown opcode: 72.` and let the requester time out with `-110` after 250 jiffies. The 3 places in the whole binary with `mov #0x48` (`0xaf38`/`0xb058`/`0xb150`) are all inside `wls_bin_store` and are the **firmware chunk length field**, unrelated to opcodes.

> Correction: `02-GLINK-CONTRACT.md` §4 marked `0x48` as "receive (reserved) / only complete"; it should be "**unrecognised**". The one that "only completes" is `0x47` (main table entry `0x47-4` → `0x2464`).

## 3. Open question 3: the type field

| type | Where it appears | Frame length | Semantics |
| --- | --- | --- | --- |
| `1` | property GET/SET, ship mode, shutdown, 0x40, 0x41, 0x44, 0x50/0x51 | 12 / 16 / 24 / 52 / 144 | REQ_RESP: carries an opcode, waits for one completion |
| `2` | subscription `{0x800a,2,0x04,...}`, subsys-up | 28 | NOTIFY: no transaction, pushed by the ADSP on its own |

The subscription frame (`battery_chg_subsys_up_work` `0x11b0`):

```
    11d8: d2900149     	mov	x9, #0x800a             // =32778
    11dc: f2c00049     	movk	x9, #0x2, lsl #32       ; type = 2
    11e0: 5280008a     	mov	w10, #0x4               // =4（REQUEST_NOTIFICATION）
    11e4: 910023e1     	add	x1, sp, #0x8
    11e8: 52800382     	mov	w2, #0x1c               // =28
    11f4: f801c3ff     	stur	xzr, [sp, #0x1c]
    11f8: f80143ff     	stur	xzr, [sp, #0x14]
    11fc: f90007e9     	str	x9, [sp, #0x8]          ; +0x0 = owner，+0x4 = 2
    1200: b90013ea     	str	w10, [sp, #0x10]        ; +0x8 = 0x04
    1204: 94000000     	bl	0x1204                  ; battery_chg_write
    1208: 37f80980     	tbnz	w0, #0x1f, 0x1338
    120c: 52801900     	mov	w0, #0xc8               // =200
    1210: 94000000     	bl	0x1210                  ; msleep(200)
```

This is **byte-for-byte identical** to upstream `qcom_battmgr_enable_worker()` (`drivers_power_supply_qcom_battmgr.c:1286-1299`, `.hdr.type = PMIC_GLINK_NOTIFY`, `.hdr.opcode = BATTMGR_REQUEST_NOTIFICATION`).

**The reply side is now fixed**: the opcode 4 handler in the ADSP firmware (`0x60155910`) replies **not** with type 2 but with 16 B `{owner=0x800a, type=1, opcode=4, result}`. Hence `K60_BATTERY_NOTIFY_REPLY_TYPE = 1`, `_BYTES = 16` — instruction-by-instruction evidence and the exhaustive counter-proof are in `06-SUBSCRIPTION-CONSTANT.md`. The type 2 row above describes only the **request** direction.

## 4. Open question 4: the 4 requests of `check_status_work`

The function `battery_chg_check_status_work` `0x156c` (`0x1f8` B). The frame base is `sp`, `+0xc` is always 0, `+0x10` is the index; all 4 `bl`s relocate to `.text+0x688` (`battery_chg_write`).

```
    158c: d10aa013     	sub	x19, x0, #0x2a8         ; work → bcdev
    1594: 39514808     	ldrb	w8, [x0, #0x452]
    1598: 35000728     	cbnz	w8, 0x167c              ; already handled -> print and retry
    159c: d2900154     	mov	x20, #0x800a            // =32778
    15a0: f2c00034     	movk	x20, #0x1, lsl #32      ; type = 1
    15a4: f800c3ff     	stur	xzr, [sp, #0xc]         ; +0xc = 0
    15a8: b90017ff     	str	wzr, [sp, #0x14]       ; value = 0
    15ac: f90003f4     	str	x20, [sp]               ; owner/type
    15b0: b9419e68     	ldr	w8, [x19, #0x19c]      ; usb GET opcode 0x32
    15b8: 52800302     	mov	w2, #0x18               // =24
    15c0: b9000be8     	str	w8, [sp, #0x8]
    15c4: 94000000     	bl	0x15c4                  ; ① usb idx0（+0x10 = 0）
    ; ② wls idx0
    15d8: b941d668     	ldr	w8, [x19, #0x1d4]      ; wls GET opcode 0x34
    15e8: b9000be8     	str	w8, [sp, #0x8]
    15ec: 94000000     	bl	0x15ec
    ; continue only if one of them is online
    15f4: f940ca68     	ldr	x8, [x19, #0x190]      ; usb copy
    15f8: b9400108     	ldr	w8, [x8]                ; usb cache[0] = ONLINE
    15fc: 35000088     	cbnz	w8, 0x160c
    1600: f940e668     	ldr	x8, [x19, #0x1c8]      ; wls copy
    1604: b9400108     	ldr	w8, [x8]                ; wls cache[0] = ONLINE
    1608: 34000248     	cbz	w8, 0x1650             ; both offline -> return
    ; ③ battery idx4 = CAPACITY
    1610: d2c00088     	mov	x8, #0x400000000        // =17179869184（+0x10 = 4）
    1618: b90017ff     	str	wzr, [sp, #0x14]
    161c: f800c3e8     	stur	x8, [sp, #0xc]
    1620: f90003e9     	str	x9, [sp]
    1624: b9416668     	ldr	w8, [x19, #0x164]      ; battery GET 0x30
    162c: 52800302     	mov	w2, #0x18
    1634: b9000be8     	str	w8, [sp, #0x8]
    1638: 94000000     	bl	0x1638
    1640: f940ae68     	ldr	x8, [x19, #0x158]
    1644: b9401108     	ldr	w8, [x8, #0x10]        ; battery cache[4]
    1648: 71018d1f     	cmp	w8, #0x63               ; <= 99 ?
    164c: 54000369     	b.ls	0x16b8                  ; yes -> ④
    ; ④ battery idx7 = VOLTAGE_NOW
    16bc: d2c000e8     	mov	x8, #0x700000000        // =30064771072（+0x10 = 7）
    16c4: b90017ff     	str	wzr, [sp, #0x14]
    16c8: f800c3e8     	stur	x8, [sp, #0xc]
    16d0: b9416668     	ldr	w8, [x19, #0x164]
    16d8: 52800302     	mov	w2, #0x18
    16e0: b9000be8     	str	w8, [sp, #0x8]
    16e4: 94000000     	bl	0x16e4
    ; compared against DT qcom,shutdown-voltage
    16fc: f940ae68     	ldr	x8, [x19, #0x158]
    1700: b9423e62     	ldr	w2, [x19, #0x23c]      ; DT threshold
    1704: 5289ba69     	mov	w9, #0x4dd3             // =19923
    1708: 72a20c49     	movk	w9, #0x1062, lsl #16   ; 0x10624dd3
    170c: b9401d08     	ldr	w8, [x8, #0x1c]        ; battery cache[7]
    1710: 9b097d08     	mul	x8, x8, x9
    1714: d366fd08     	lsr	x8, x8, #38             ; / 400
    1718: 6b02011f     	cmp	w8, w2
    171c: 540000e9     	b.ls	0x1738
    1720: ...                                 ; printk(.rodata+0xb6a)
    1738: ...                                 ; printk(.rodata+0x138)
    174c: 52800c80     	mov	w0, #0x64               // =100
    1750: 94000000     	bl	0x1750                  ; msleep(100)
    1754: 52800028     	mov	w8, #0x1
    1758: 391bea68     	strb	w8, [x19, #0x6fa]      ; set the STATUS override flag
    175c: 17ffffbd     	b	0x1650
```

Semantic chain: **when either wired or wireless is online** it reads the charge; when the charge is ≤99% it reads the voltage, divides it by 400 and compares against the DT `qcom,shutdown-voltage` (written into `bcdev+0x23c` by `probe` `0xba8: of_property_read_variable_u32_array`); on a trigger it does `msleep(100)` and sets `bcdev+0x6fa`. That flag is read by the `get_prop` of all three psy devices (`0x2e8c` usb / `0x3208` wls / `0x33c8` battery) to override the reported STATUS.

## 5. Open question 5: `0x40/0x41/0x42/0x43/0x44/0x51`

### 5.1 `0x40` = wireless firmware handshake (24 B out, 16 B in)

`wireless_fw_update` (`0x3f44`):

```
    4110: 79412d09     	ldrh	w9, [x8, #0x96]         ; upper 16 bits of the firmware version
    4114: 79412908     	ldrh	w8, [x8, #0x94]         ; lower 16 bits of the firmware version
    4118: 7200029f     	tst	w20, #0x1              ; the force argument
    411c: d290014a     	mov	x10, #0x800a            // =32778
    4120: f2c0002a     	movk	x10, #0x1, lsl #32      ; type = 1
    4124: 33103d09     	bfi	w9, w8, #16, #16        ; compose the u32 version
    4128: 5280080b     	mov	w11, #0x40              // =64
    412c: 5a9f0128     	csinv	w8, w9, wzr, eq         ; force==0 -> ~version, otherwise 0
    4130: 390c3e7f     	strb	wzr, [x19, #0x30f]      ; clear the approve flag first
    4134: f90007ea     	str	x10, [sp, #0x8]         ; +0x0 = owner，+0x4 = 1
    4138: 290223eb     	stp	w11, w8, [sp, #0x10]    ; +0x8 = 0x40, +0xc = version
    413c: 79463268     	ldrh	w8, [x19, #0x318]       ; last result code
    4140: 910023e1     	add	x1, sp, #0x8
    4148: 290323e2     	stp	w2, w8, [sp, #0x18]     ; +0x10 = input w2, +0x14 = result code
    414c: 52800302     	mov	w2, #0x18               // =24
    4150: 94000000     	bl	0x4150                  ; battery_chg_write
    4178: 394c3e68     	ldrb	w8, [x19, #0x30f]      ; whether the reply is approved
    417c: 350000e8     	cbnz	w8, 0x4198
    4198: 52807d00     	mov	w0, #0x3e8              // =1000
    41a0: 94000000     	bl	0x41a0                  ; msleep(1000)
```

The reply branch `0x22ac`: `22b0: cmp x2,#0x10` (must be 16 B), `22b8: ldr w8,[x20,#0xc]`, `22bc: cmp w8,#0x1`, `22c0: b.ne 0x2464`, `22c4: strb w8,[x19,#0x30f]`. **`+0x30f` = the wireless firmware upgrade go-ahead flag.**

### 5.2 `0x41` = firmware chunk push (144 B, direct pmic_glink_write)

```
    41ec: f9400109     	ldr	x9, [x8]                ; firmware length
    41f0: d347fd3a     	lsr	x26, x9, #7             ; total chunks = length >> 7
    41f4: 350000ba     	cbnz	w26, 0x4208
    4220: 12001939     	and	w25, w9, #0x7f          ; remainder of the last chunk
    4228: f90007e8     	str	x8, [sp, #0x8]          ; owner/type
    422c: 52800828     	mov	w8, #0x41              // =65
    4234: b90013e8     	str	w8, [sp, #0x10]         ; +0x8 = 0x41
    4258: 1100077b     	add	w27, w27, #0x1         ; chunk index
    425c: b90097fb     	str	w27, [sp, #0x94]        ; +0x8c = chunk index
    4260-429c: ldp/stp ×8                          ; copy the 128 B chunk to +0xc
    42ac: f9405260     	ldr	x0, [x19, #0xa0]        ; client handle
    42b4: 52801202     	mov	w2, #0x90               // =144
    42bc: 94000000     	bl	0x42bc                  ; pmic_glink_write (bypasses battery_chg_write)
    423c: 52800fa1     	mov	w1, #0x7d               // =125
    4244: 94000000     	bl	0x4244                  ; wait_for_completion_timeout(+0xf8)
```

Frame = `12 B header + 128 B chunk + 4 B chunk index` = 144 B. **The only send path in the whole module that does not go through the three `battery_chg_write` gates**; completion is `bcdev+0xf8`, timeout 125 jiffies.

### 5.3 `0x42 / 0x43` = the two completion stages

```
    22cc: d503249f     	bti	j
    22d0: f100405f     	cmp	x2, #0x10
    22d4: 540014a1     	b.ne	0x2568                  ; length mismatch -> printk
    22d8: b9400e82     	ldr	w2, [x20, #0xc]
    22dc: 7100045f     	cmp	w2, #0x1
    22e0: 540015c1     	b.ne	0x2598
    22e4: 91046260     	add	x0, x19, #0x118         ; complete(&bcdev->wls_handshake)
    22e8: 14000061     	b	0x246c
    22ec: d503249f     	bti	j
    22f0: f100405f     	cmp	x2, #0x10
    22f4: 54001401     	b.ne	0x2574
    22f8: b9400e88     	ldr	w8, [x20, #0xc]
    22fc: 7100051f     	cmp	w8, #0x1
    2300: 54000b81     	b.ne	0x2470
    2304: 9103e260     	add	x0, x19, #0xf8          ; complete(&bcdev->wls_chunk)
    2308: 14000059     	b	0x246c
```

The two completions correspond to `0x40` in §5.1 (waits on `+0x118`) and the `0x41` chunks in §5.2 (waits on `+0xf8`); both require `data+0xc == 1`.

### 5.4 `0x44` = wireless firmware version read (12 B request)

```
    44a0: d1002015     	sub	x21, x0, #0x8           ; kobj → bcdev
    44a4: d2900149     	mov	x9, #0x800a             // =32778
    44ac: f2c00029     	movk	x9, #0x1, lsl #32       ; type = 1
    44b0: 5280088a     	mov	w10, #0x44              // =68
    44b8: 52800182     	mov	w2, #0xc                // =12
    44c4: f90007e9     	str	x9, [sp, #0x8]
    44c8: b90013ea     	str	w10, [sp, #0x10]        ; +0x8 = 0x44
    44cc: 94000000     	bl	0x44cc                  ; battery_chg_write
    44d4: b94316a3     	ldr	w3, [x21, #0x314]      ; read-back cache
    44e8: 94000000     	bl	0x44e8                  ; scnprintf("%#x.")
```

The reply branch `0x230c`: `2310: cmp x2,#0x10`, `2314: b.ne 0x2580`, `2318: ldr w8,[x20,#0xc]`, `231c: str w8,[x19,#0x314]` (stored unconditionally), `2320: b 0x2464`.

### 5.5 `0x50` = xiaomi domain GET (replies of 32/16/96 B), `0x51` = SET reply

```
    2324: d503249f     	bti	j
    2328: f100d05f     	cmp	x2, #0x34               ; 52 B
    232c: 540002a1     	b.ne	0x2380
    2330: f9431268     	ldr	x8, [x19, #0x620]       ; target buffer
    2334: b4000268     	cbz	x8, 0x2380
    2338: a942268a     	ldp	x10, x9, [x20, #0x20]   ; data+0x20..0x2f
    233c: a9412e8c     	ldp	x12, x11, [x20, #0x10]  ; data+0x10..0x1f
    2340: a901250a     	stp	x10, x9, [x8, #0x10]
    2344: a9002d0c     	stp	x12, x11, [x8]          ; 32 B in total
    2348: 14000047     	b	0x2464                  ; complete
```

`0x50` (GET) and `0x51` (SET) make up the xiaomi private property domain (`xm_prop_map` is 187 zeros, filled at runtime). **A minimal server implementation can skip both opcodes entirely** — property polling does not use them.

## 6. New: key bcdev field table

| Offset | Semantics | Evidence |
| --- | --- | --- |
| `+0x0` | `struct device *` | `0x26e0: ldr x0,[x19]` → `pm_wakeup_dev_event` |
| `+0x8` | debugfs kobj base | `0x46c0: add x1,x0,#0x305` (→ `+0x30d`), `0x44a0: sub x21,x0,#0x8` |
| `+0xa0` | `pmic_glink_client *` | `0x42ac: ldr x0,[x19,#0xa0]` → `pmic_glink_write` |
| `+0xa8` | send mutex | `0x6d0: add x19,x20,#0xa8` → `mutex_lock` |
| `+0xd8` | generic completion | `0x2468: add x0,x19,#0xd8` → `complete` |
| `+0xf8` | wireless chunk completion | `0x2304` |
| `+0x118` | wireless handshake completion | `0x22e4` |
| `+0x140` | Model buffer (128 B target) | `0x21d4` |
| `+0x150/158/160/164/168` | battery map / copy / entry count / GET / SET | `04-PROP-MAP.md` §2 |
| `+0x188/190/198/19c/1a0` | usb domain, as above | same as above |
| `+0x1c0/1c8/1d0/1d4/1d8` | wls domain, as above | same as above |
| `+0x1f8/200/208/20c/210` | xiaomi domain, as above | same as above |
| `+0x23c` | DT `qcom,shutdown-voltage` | written at `0xba8`, read at `0x1700` |
| `+0x240` | channel state (0 = not ready) | `0x6a4: ldar w8,[x8]` |
| `+0x2a8` | the `check_status` delayed_work | `0x158c: sub x19,x0,#0x2a8` |
| `+0x30c` | `block_tx` (debugfs bool, `.rodata+0x4d9`) | created at `0xea8` |
| `+0x30d` | `ship_mode_en` (debugfs bool) | written at `0x46c0`, read by `0x2794: ldurb w8,[x0,#-0x13]` |
| `+0x30e` | `is_debug_board` (Model == "Debug_Board") | `0x2234: strb w8,[x19,#0x30e]` |
| `+0x30f` | wireless firmware upgrade go-ahead flag | cleared at `0x4130`, set at `0x22c4`, read at `0x4178` |
| `+0x310` | wireless firmware CRC (u16) | `0x45a4: strh w8,[x20,#0x310]` |
| `+0x314` | wireless firmware version / upgrade elapsed ms | written at `0x231c`, read at `0x44d4`/`0x45e8` |
| `+0x318` | wireless firmware upgrade result code (u16) | read at `0x413c`, cleared by `0x40c0: strh wzr,[x19,#0x318]` |
| `+0x31c` | wireless upgrade timeout ms | `0x42dc: ldr w0,[x19,#0x31c]` → `__msecs_to_jiffies` |
| `+0x320/338` | reboot notifier ×2 (priority 0xff) | `0x28a4: sub x19,x0,#0x338` |
| `+0x358` | status code after subsys-up | `0x1214: ldr w20,[x19,#0x358]` |
| `+0x364` | `wls_prop_map[6]` cache (property 3 read straight through) | written at `0x1844`, read at `0x3158` |
| `+0x370` | the work of `generate_xm_charge_uvent` | `0x1784: sub x19,x0,#0x370` |
| `+0x620` | xiaomi GET/SET reply buffer (32 B) | `0x2330` |
| `+0x628` | second xiaomi reply block (32 B) | `0x2388` |
| `+0x6fa` | STATUS override flag | written at `0x1758`; read at `0x2e8c`/`0x3208`/`0x33c8` |
| `+0x708` | `xm_batt_update_work` | initialised at `0xa38` |

## 7. What is still genuinely open

1. Whether the 128 B from `+0xc` in a `0x41` chunk frame is **raw firmware bytes** or carries offsets/checksums needs a capture on device (`0x4260–0x429c` is a pure `ldp/stp` copy with no visible transformation).
2. The exact semantics of `+0x10` (the function argument `w2`) and `+0x14` (the `bcdev+0x318` result code) in the `0x40` frame.
3. The two words at `+0xc` and `+0x30` in the 52 B reply to a `0x50` GET that are never read.
4. `xm_prop_map` is 187 zeros; there is no static evidence for the order in which it is filled at runtime (the first `0x50` interaction).
5. The intent of the property 61→62 rewrite (`0x32e8/0x32f4`) in `battery_psy_get_prop` is still unclear (suspected vendor alias).
6. The write sites of `+0x452` (the `ldrb` at the entry of `check_status_work`) and of the `+0x23c` threshold outside `probe` have not been exhaustively enumerated.

## 8. Reproduction commands

```bash
K=/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko
# open question 1: the +0xc slot and the +0x10 index in a request
llvm-objdump -dr --start-address=0x3344 --stop-address=0x3378 "$K"
llvm-objdump -dr --start-address=0x3648 --stop-address=0x3664 "$K"
# open question 1: the reply cache[index]
llvm-objdump -dr --start-address=0x2440 --stop-address=0x2474 "$K"
# open question 2: the shutdown frame (12 B)
llvm-objdump -dr --start-address=0x2830 --stop-address=0x28d0 "$K"
# open question 2: 0x48 lands in an unidentified branch
llvm-objdump -dr --start-address=0x24a8 --stop-address=0x24c8 "$K"
llvm-readelf -p .rodata "$K" | grep -E '\[ *(24af|a0d)\]'
# open question 3: the subscription frame, type=2
llvm-objdump -dr --start-address=0x11d8 --stop-address=0x1214 "$K"
# open question 4: the four requests from check_status_work
llvm-objdump -dr --start-address=0x159c --stop-address=0x1760 "$K"
# open question 5: the whole wireless-upgrade flow
llvm-objdump -dr --start-address=0x3f44 --stop-address=0x43e4 "$K"
llvm-objdump -dr --start-address=0x44a0 --stop-address=0x44d8 "$K"
llvm-objdump -dr --start-address=0x2324 --stop-address=0x2350 "$K"
```
