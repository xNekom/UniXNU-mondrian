# pmic_glink service-layer contract (L1)

> This document answers one question: what exactly is missing between `qti_battery_charger_main_m81.ko` and `drivers/PongPower/`.
> Answer: it is not the SMEM allocator, not the PAS1 loader and not the codec — all three already exist in this repository;
> it is the "caller that strings them together", plus the "firmware load of the pmic_glink server on the ADSP side".
>
> The upstream reference implementation (Linux `qcom_battmgr`) and the physical module (`.ko`) are aligned field by field,
> opcode by opcode and frame length by frame length in this document, each with a reproducible command and a raw output excerpt.

---

## 0. Conclusion summary

1. **Two layers**: the 104-byte `k60-adsp-glink-handoff` describes only L0 (SMEM partition + GLINK rings + SMP2P ready bits).
   The `.ko` runs on L1: the `pmic_glink` service layer. Neither replaces the other; the 104-byte blob is **neither changed nor deleted**.
2. **The L1 server lives in the ADSP firmware**, not in the AP kernel. Inside the ADSP firmware `adsp.b14`/`adsp.b17` you can find
   `PMIC_RTR_ADSP_APPS`, `/dev/ipc_router`, `pmic_glink.c` and the error strings of the `xm_*` property handlers directly.
3. **Client parameters are settled**: client name = `battery_charger` (`.rodata+0x259a`), client id = `0x800a`
   (= upstream `PMIC_GLINK_OWNER_BATTMGR` = 32778).
4. **The L1 codec is already implemented in this repository**: `K60Battmgr.c` (254 lines) already encodes/decodes
   24 B requests / 16 B notifications / 24 B responses / the 16+128 B Model special case in full, and `K60Battery.cpp`
   wires it into IOPMPowerSource.
5. **Two real gaps** (not "there is no code", but "the code is not connected"):
   - **Gap A**: no kernel code calls `k60_handoff_build()` and publishes the result to the `/chosen`
     `k60-adsp-glink-handoff` property; `K60Battery.cpp:426` consumes that property, but the producer is missing.
   - **Gap B**: the generated `K60_BATTERY_NOTIFY_REPLY_TYPE/BYTES` values are always `0`, which makes `subscribe_due=0`,
     so the current implementation **never sends a subscription request** and therefore never receives a `0x07` notification.
6. **"The asymmetric fourth header word" is solved** (it had been listed as an open question): in the request frame
   `{owner,type,opcode,battery=0,property,value}` `+0xc` is the `battery` slot and `+0x10` is `property`; in the response
   frame `{owner,type,opcode,property,value,result}` `+0xc` *is* `property`. They are not the same field, so there is no asymmetry.

---

## 1. The two-layer model

```
      ┌───────────────────────────── AP side (XNU) ─────────────────────────────┐
 L1   │ K60Battery.cpp  ──►  K60Battmgr.c  ──►  K60PmicGlink.cpp                │
      │  (IOPMPowerSource)   (24/16/28 B frames)    (PMIC_RTR_ADSP_APPS channel)│
      └─────────────────────────────────────┬───────────────────────────────────┘
                                            │ GLINK FIFO (tx/rx rings, in SMEM)
 L0   │ K60PmicGlink.cpp discover():  k60_smem_find(desc/tx/rx/smp2p)           │
      │ K60HandoffBuild.c:            k60_smem_alloc + 104 B blob               │
      │ K60AdspPas.c / K60AdspBoot.c: AUTH_AND_RESET / INIT_IMAGE / ...         │
      └─────────────────────────────────────┬───────────────────────────────────┘
                                            │ SMC (PAS1)
                                      ┌─────┴─────┐
                                      │  ADSP FW  │  pmic_glink server (adsp.b14/b17)
                                      └───────────┘
```

- **L0 (`docs/research/battery/GLINK-HANDOFF.md`)**: field-by-field validation of the 104-byte blob. It guarantees that "the SMEM
  partition holds a 32 B GLINK desc, the tx/rx rings, a 20–340 B SMP2P entry, and the host-side head/tail start at 0".
- **L1 (this document)**: the 12 B header + business payload running on top of that channel. L0 passing only means "the pipe is open",
  it does not mean "the peer will answer a `0x30` property request".
- Therefore: **L1 needs a new contract, not a bigger 104 bytes**. Changing the 104 bytes would break both the shipped
  `K60BatteryConfig.c` parser and the consumer in `patches/xnu/0611`.

---

## 2. What is already implemented in this repository (all in git, branch `feat/charger`)

| Component | File | Role | Status |
|---|---|---|---|
| L1 codec | `drivers/PongPower/K60Battmgr.c` (254 lines) / `.h` (74 lines) | 24 B property request, 28 B subscription, 16 B notification, 24 B response, 16+128 B Model | implemented, wired in |
| channel transport | `drivers/PongPower/K60PmicGlink.cpp` (130 lines) | `qcom_glink_channel(&native,"PMIC_RTR_ADSP_APPS",256,4,...)` | implemented |
| SMEM allocation | `drivers/PongPower/K60Smem.c:113` `k60_smem_alloc()` | allocates an item from the SMEM partition (adapted from pong-power `QcomSmem.c`) | implemented |
| 104 B assembly | `drivers/PongPower/K60HandoffBuild.c:33` `k60_handoff_build()` | `plan_ok()` validation + field-by-field write | implemented, **no kernel caller** |
| PAS1 load | `drivers/PongPower/K60AdspPas.c` (90 lines) | `AUTH_AND_RESET`/`INIT_IMAGE`/`MEM_SETUP`/`SHUTDOWN` | implemented |
| boot orchestration | `drivers/PongPower/K60AdspBoot.c:178` `k60_adsp_probe_from_handoff()` | map ramdisk → FAT → map carveout → `k60_adsp_bring_up()` | implemented, needs boot-arg `pong_adsp` |
| consumer | `drivers/PongPower/K60Battery.cpp:347` `begin()` | read `/chosen` property → parse → open transport → publish power | implemented, blocked by the two gaps above |

Key line numbers:

- `K60Battmgr.h:12` `#define K60_BATTMGR_OWNER 32778u` (= `0x800a`)
- `K60Battmgr.h:13-16` `REQUEST_BYTES 24` / `NOTIFY_BYTES 28` / `MODEL_BYTES 128`
- `K60HandoffBuild.h:14` `#define K60_HANDOFF_BYTES 104u`
- `K60BatteryConfig.h:17` `#define K60_ADSP_HANDOFF_PROPERTY "k60-adsp-glink-handoff"`
- `K60PmicGlink.cpp:84` `qcom_glink_channel(&native, "PMIC_RTR_ADSP_APPS", 256, 4, intents, &callbacks, this, 1)`
- `K60AdspBoot.c:185` `PE_parse_boot_argn("pong_adsp", &enabled, sizeof(enabled))` (default 0, does not run)
- `patches/xnu/0614-k60-adsp-call-site.patch:13` calls `k60_adsp_probe_from_handoff()`

---

## 3. L1 contract

### 3.1 Client registration

The `.ko`'s registration site `0xa90–0xad4` (inside `battery_chg_probe`):

```
$ llvm-objdump -dr --start-address=0xa90 --stop-address=0xad8 qti_battery_charger_main_m81.ko
     a90: adrp x9, ...      R_AARCH64_ADR_PREL_PG_HI21  .rodata+0x259a
     a94: adrp x10, ...     R_AARCH64_ADR_PREL_PG_HI21  battery_chg_callback....cfi_jt
     a98: adrp x11, ...     R_AARCH64_ADR_PREL_PG_HI21  battery_chg_state_cb....cfi_jt
     a9c: mov  w23, #0x1
     aa0: mov  w8, #0x800a                    ; client id
     aa4: add  x9, x9, #0x0
                            R_AARCH64_ADD_ABS_LO12_NC   .rodata+0x259a
     aa8: add  x10, x10, #0x0
                            R_AARCH64_ADD_ABS_LO12_NC   battery_chg_callback....cfi_jt
     aac: add  x11, x11, #0x0
                            R_AARCH64_ADD_ABS_LO12_NC   battery_chg_state_cb....cfi_jt
     ab0: add  x1, sp, #0x8                   ; &client (on stack)
     ab8: str  w23, [x20, #0x240]             ; bcdev->state = 1
     abc: str  x19, [x20]                     ; bcdev->dev
     ac0: str  w8,  [sp, #0x10]               ; client.id   = 0x800a
     ac4: str  x9,  [sp, #0x8]                ; client.name = "battery_charger"
     ac8: stp  x20, x10, [sp, #0x18]          ; client.priv + client.callback
     acc: str  x11, [sp, #0x28]               ; client.state_cb
     ad0: bl   ...          R_AARCH64_CALL26  pmic_glink_register_client
```

> Note: the client struct is built on the stack (`add x1, sp, #0x8` is passed as the first argument to
> `pmic_glink_register_client`); its five words are name / id / priv / callback / state_cb in that order.
> That explains why the `.ko` has no need for `devm_pmic_glink_client_alloc()` — it manages the lifetime itself.

Bytes at `.rodata+0x259a`:

```
$ llvm-readelf -x .rodata qti_battery_charger_main_m81.ko | grep -A1 '0x00002590'
0x00002590 5f63616c 6c626163 6b006261 74746572 _callback.batter
0x000025a0 795f6368 61726765 72004572 ...      y_charger.Er
```

| Field | Value | Source |
|---|---|---|
| client name | `battery_charger` | `.rodata+0x259a` |
| client id | `0x800a` (32778) | `mov w8,#0x800a` → `[client+0x8]` |
| channel name | `PMIC_RTR_ADSP_APPS` | **not in the .ko** (`grep -c PMIC_RTR_ADSP_APPS` = 0); it is in `dts/mondrian.dts:174,191` and in the ADSP firmware |

### 3.2 Frame format

A 12-byte common header, `__le32 × 3`: `{owner, type, opcode}`. `owner` is always `0x800a`; `type` 1 = request/response,
2 = notification. The frame length is decided by the opcode:

| Direction | opcode | Frame length | Layout |
|---|---|---|---|
| Request | `0x30`/`0x32`/`0x34`/`0x50` and other property GETs | 24 B | `{owner,1,opcode,battery=0,property,value}` |
| Request | `0x04` subscribe to notifications | 28 B | `{owner,2,0x04,battery_id,power_state,low_cap,high_cap}` |
| Request | `0x36` ship mode | 16 B | `{owner,1,0x36,battery_id}` |
| Request | `0x02` subsys-up | 28 B | `{owner,2,0x02,...}` |
| Response | `0x30` property value | 24 B | `{owner,1,0x30,property,value,result}` |
| Response | `0x30` Model | 144 B | `{owner,1,0x30,property,model[128]}` |
| Notification | `0x07` | 16 B | `{owner,2,0x07,notification_code}` |

**`+0xc` is not the same field in requests and responses**: in a request `+0xc` holds `battery` (always 0) and `+0x10`
is `property`; in a response `+0xc` holds `property` directly. This is exactly how the upstream structs differ:

```c
/* drivers/power/supply/qcom_battmgr.c (upstream) */
struct qcom_battmgr_property_request {   /* :99-104, 24 B */
    struct pmic_glink_hdr hdr;           /* +0x00 owner/type/opcode */
    __le32 battery;                      /* +0x0c */
    __le32 property;                     /* +0x10 */
    __le32 value;                        /* +0x14 */
};
struct qcom_battmgr_message {            /* :125-136 */
    struct pmic_glink_hdr hdr;
    union {
        struct { __le32 property; __le32 value; __le32 result; } intval; /* +0x0c/+0x10/+0x14 */
        struct { __le32 property; char model[128]; } strval;             /* 132 B payload */
    };
};
```

Confirmed by measurement on the `.ko` side (`battery_chg_callback`'s `0x30` branch copies the 128 B Model from `data+0x10`):

```
$ llvm-objdump -d --start-address=0x21cc --stop-address=0x2238 qti_battery_charger_main_m81.ko
    21cc: cmp  x2, #0x90              ; 144 B = 12 B header + 128 Model + 4
    21d0: b.ne 0x234c                 ; length mismatch → takes the 24/32/52 B branch at 0x234c
    21d4: ldr  x8, [x19, #0x140]      ; bcdev->model_buf
    21d8: cbz  x8, 0x234c
    21dc: ldp  x10, x9,  [x20, #0x20]
    21e0: ldp  x12, x11, [x20, #0x10] ; from data+0x10 (skips the 12 B header + property)
    21ec: stp  x10, x9,  [x8, #0x10]
    21f0: stp  x12, x11, [x8]
    ...                               ; 8 ldp/stp pairs in total = 128 B
    2224: ldr  x0, [x19, #0x140]
    2228: bl   strcmp                 ; second argument .rodata+0x1aee = "Debug_Board"
    222c: cmp  w0, #0x0
    2230: cset w8, eq
    2234: strb w8, [x19, #0x30e]      ; +0x30e = (board name == "Debug_Board")
```

### 3.3 Completion semantics

Every request waits for a response with the same opcode; otherwise it times out after 250 jiffies and returns `-110` (`-ETIMEDOUT`):

```
$ llvm-objdump -dr --start-address=0x6d0 --stop-address=0x74c qti_battery_charger_main_m81.ko
     6d0: add  x19, x20, #0xa8            ; bcdev+0xa8 = request mutex
     6d4: mov  x0, x19
     6d8: bl   ...   R_AARCH64_CALL26  mutex_lock
     6dc: str  wzr, [x20, #0xd8]!         ; clear completion (bcdev+0xd8)
     6e0: ldur x0, [x20, #-0x38]          ; pmic_glink client handle
     6e4: mov  w2, w21                    ; len
     6e8: mov  x1, x22                    ; data
     6ec: bl   ...   R_AARCH64_CALL26  pmic_glink_write
     6f0: mov  w21, w0
     6f4: cbnz w0, 0x708                  ; write failed → unlock and return directly
     6f8: mov  w1, #0xfa                  ; 250 jiffies
     6fc: mov  x0, x20
     700: bl   ...   R_AARCH64_CALL26  wait_for_completion_timeout
     704: cbz  w0, 0x72c                  ; timeout → 0x72c
     708: mov  x0, x19
     70c: bl   ...   R_AARCH64_CALL26  mutex_unlock
     710: mov  w0, w21
     ...
     72c: adrp x0, ...  R_AARCH64_ADR_PREL_PG_HI21  .rodata+0xe75
     730: adrp x1, ...  R_AARCH64_ADR_PREL_PG_HI21  .rodata+0x1c26
     73c: bl   ...   R_AARCH64_CALL26  printk
     744: bl   ...   R_AARCH64_CALL26  mutex_unlock
     748: mov  w21, #-0x6e                ; -110 = -ETIMEDOUT
```

The response side always goes through the completion tail at `0x2464`:

```
$ llvm-objdump -d --start-address=0x2464 --stop-address=0x2488 qti_battery_charger_main_m81.ko
    2464: bti j
    2468: add x0, x19, #0xd8
    246c: bl  complete
    2470: bti j
    2474: ldp x20, x19, [sp, #0x10]
    2478: mov w0, wzr
```

> Corollary (a requirement on the L1 implementation): **there is no transaction id**. An unanswered request desynchronises
> the whole channel, so `k60_battmgr_timeout()` in `K60Battmgr.c:194` marks the channel `poisoned` and nothing may be sent
> again until CLOSE/ACK/OPEN. That and the `.ko`'s 250-jiffy hard timeout are two expressions of the same constraint.

### 3.4 Notifications

The `.ko`'s `0x07` branch (`0x24c8`) first prints the notification code it received unconditionally, then goes through a second jump table:

```
$ llvm-objdump -dr --start-address=0x24c8 --stop-address=0x2514 qti_battery_charger_main_m81.ko
    24c8: bti  j
    24cc: cmp  x2, #0x10                 ; payload must be 16 B
    24d0: b.ne 0x25b0
    24d4: ldr  w2, [x20, #0xc]           ; notification code is at +0xc
    24d8: adrp x0, ...  R_AARCH64_ADR_PREL_PG_HI21  .rodata+0x2489
    24dc: adrp x1, ...  R_AARCH64_ADR_PREL_PG_HI21  .rodata+0x14cc
    24e8: bl   ...   R_AARCH64_CALL26  printk   ; prints the notification code unconditionally first
    24ec: ldr  w9, [x20, #0xc]
    24f0: sub  w8, w9, #0x30             ; index = code - 0x30
    24f4: cmp  w8, #0x20                 ; 0x30..0x50
    24f8: b.hi 0x2660                    ; >0x50 takes the other path
    24fc: adrp x9, ...  R_AARCH64_ADR_PREL_PG_HI21  .rodata+0x57  ; second table
    2500: add  x9, x9, #0x0
    2504: adr  x10, 0x2470               ; table base 0x2470
    2508: ldrb w11, [x9, x8]
    250c: add  x10, x10, x11, lsl #2
    2510: br   x10
```

`0x2660` accepts only `0x80`:

```
$ llvm-objdump -d --start-address=0x2660 --stop-address=0x2678 qti_battery_charger_main_m81.ko
    2660: cmp w9, #0x80
    2664: b.ne 0x2470                ; everything else is ignored
    266c: ldr w8, [x19, #0x23c]
    2670: add x20, x19, #0x138
```

This matches the dispatch in upstream `qcom_battmgr_notification()` (`:933-964`): `0x81`/`0x80`/`0x30` → `bat_psy`,
`0x32` → `usb_psy`, `0x34` → `wls_psy`. **The notification frame is 16 B, not 24 B**; the `bytes != 16` rejection at
`K60Battmgr.c:152` agrees with that.

### 3.5 opcode table

| opcode | Direction | Meaning | Evidence |
|---|---|---|---|
| `0x04` | Request | subscribe to notifications (type=2) | `0x2168`; upstream `:1291-1292` |
| `0x07` | Notification | property group changed | `0x24c8`; upstream `:951-957` |
| `0x30` | Request/response | battery property GET | `0x21cc`; upstream `:1096` |
| `0x32`/`0x34` | Request/response | usb / wireless property GET | 02 §4; upstream `:1199`/`:1240` |
| `0x36` | Request | ship mode (16 B) | `0x27fc` template |
| `0x40` | Response | sets `bcdev+0x30f` (only when `data+0xc==1`) | `0x22ac` |
| `0x42` | Response | completes `bcdev+0x118` | `0x22cc` |
| `0x43` | Response | completes `bcdev+0xf8` | `0x22ec` |
| `0x44` | Response | stores `data+0xc` → `bcdev+0x314` | `0x230c` |
| `0x48` | Response | completes (same tail as 0x04) | 02 §4 |
| `0x50` | Request→response | Xiaomi extension GET (XM prop map, 187 entries); response 52 B → copy 32 B to `+0x620`, 32 B → copy 16 B to `+0x628`, 116 B → copy 96 B to `+0x1f0` | `0x2324` |
| `0x51` | Request→response | Xiaomi extension SET; the response takes the generic ack branch | `0x2168` |

The raw fragment at `0x22ac`:

```
$ llvm-objdump -d --start-address=0x22ac --stop-address=0x22c8 qti_battery_charger_main_m81.ko
    22ac: bti  j
    22b0: cmp  x2, #0x10                 ; payload must be 16 B
    22b4: b.ne 0x255c
    22b8: ldr  w8, [x20, #0xc]           ; data+0xc
    22bc: cmp  w8, #0x1
    22c0: b.ne 0x2464                    ; completes anyway when it is not 1
    22c4: strb w8, [x19, #0x30f]         ; only sets it when ==1
```

### 3.6 Property domains: the wire `prop_id` is the "map index", not the value in the map

The probe builds one 5-field record per domain at `0x7c4`–`0x83c`:

| Domain | map pointer (read-only) | runtime copy | Entry count | GET | SET |
|---|---|---|---|---|---|
| battery | `bcdev+0x150` ← `.rodata+0x2d68` | `+0x158` | `+0x160` = 25 | `+0x164` = `0x30` | `+0x168` = `0x31` |
| usb | `bcdev+0x188` ← `.rodata+0x2dcc` | `+0x190` | `+0x198` = 13 | `+0x19c` = `0x32` | `+0x1a0` = `0x33` |
| wireless | `bcdev+0x1c0` ← `.rodata+0x2e00` | `+0x1c8` | `+0x1d0` = 7 | `+0x1d4` = `0x34` | `+0x1d8` = `0x35` |
| xiaomi | `bcdev+0x1f8` ← `.rodata+0x2e1c` | `+0x200` | `+0x208` = 187 | `+0x20c` = `0x50` | `+0x210` = `0x51` |

`battery_psy_get_prop` (`0x32a8`) first does a **linear search** for the psy property enum in the map, then sends the
request with the **index** as the `prop_id`:

```
$ llvm-objdump -dr --start-address=0x32e4 --stop-address=0x3374 qti_battery_charger_main_m81.ko
    32e4: ldr  w8, [x0, #0x160]        ; entry count (battery = 25)
    32fc: ldr  x9, [x20, #0x150]       ; map pointer
    3304: ldr  w10, [x9, x22, lsl #2]  ; map[i]
    3308: cmp  w10, w21                ; == the psy property the caller passed?
    330c: b.eq 0x3344                  ; hit, i is the index
    3318: b.ne 0x3304                  ; keep scanning
    3344: tbnz w22, #0x1f, 0x33a8
    3348: mov  x8, #0x800a
    334c: movk x8, #0x1, lsl #32       ; {owner=0x800a, type=1}
    3350: stp  wzr, w22, [sp, #0xc]    ; +0xc = 0, +0x10 = index
    335c: ldr  w8, [x20, #0x164]       ; GET opcode
    3364: mov  w2, #0x18               ; 24 B
    336c: str  w8, [sp, #0x8]          ; +0x8 = opcode
    3370: bl   battery_chg_write
```

The reply side is symmetric: `+0xc` is bounds-checked as the index and `+0x10` is written into `*_prop_cache` as the
value (`0x23a4`–`0x23bc`):

```
    23a4: ldr  w8, [x20, #0xc]         ; prop_id = index
    23a8: ldr  w9, [x19, #0x198]       ; entry count of that domain
    23ac: cmp  w8, w9
    23b0: b.hs 0x2470                  ; out of range, dropped
    23b4: ldr  w9, [x20, #0x10]        ; value
    23b8: ldr  x10, [x19, #0x190]      ; runtime copy
```

Conclusion:

1. **The wire `prop_id` = the index into that domain's map array** (`0..count-1`); the value in the map is the `enum power_supply_property`.
2. When the server answers `0x30`/`0x32`/`0x34`, `+0xc` must **echo the index from the request unchanged**; `.ko` uses it
   for the bounds check and then writes `bcdev+0x158/0x190/0x1c8/0x200[index]`.
3. The enum values in the map follow the ordering of the **Xiaomi-extended `power_supply.h`**, not the values in upstream
   `sm8350_*_prop_map` (for example battery `map[4] = 0x2e`, `map[13] = 0x33`, indices the upstream enum does not have).
   Pinning "index → property name" down needs the Xiaomi kernel's `power_supply.h`, which this repository does not have - that
   is the evidence boundary of `04-PROP-MAP.md`.

---

## 4. Three-way comparison

| Dimension | Upstream `qcom_battmgr` | Physical `.ko` | This repo's `K60Battmgr.c` |
|---|---|---|---|
| owner | `PMIC_GLINK_OWNER_BATTMGR` = 32778 | `0x800a` | `K60_BATTMGR_OWNER 32778u` |
| client name | `battmgr` | `battery_charger` | not applicable (no pmic_glink core) |
| request frame | 24 B `{hdr,battery,property,value}` | 24 B, same shape | 24 B, same shape (`out+16=property`) |
| subscription frame | 28 B, type=2 | 28 B, type=2 | 28 B, type=2 |
| notification frame | 16 B | 16 B | 16 B (`bytes != 16` rejected) |
| Model response | 132 B payload | 144 B total (12+128+4 alignment) | `16 + 128` |
| battery prop map | 19 entries (`sm8350_bat_prop_map`, `:401-421`) | 25 entries | 18 fields |
| usb prop map | 7 entries | 13 entries | 5 fields |
| wls prop map | 5 entries (`sm8350_wls_prop_map`, `:839-845`) | 7 entries | 1 field |
| Xiaomi extension | none | `xm_prop_map` 187 entries + `0x50`/`0x51` | none |
| timeout | by the `pmic_glink` core | 250 jiffies → `-110` | `poisoned` flag |

**Key difference**: Xiaomi added `xm_prop_map` (187 entries) and two private opcodes `0x50`/`0x51` to battmgr in the AOSP
kernel. That explains why the `.ko`'s prop map is wider than upstream, and it also means **the upstream map must not
overwrite the `.ko`'s map**. `K60Battmgr.c` implements only 18 fields (enough for `IOPMPowerSource`); that is a deliberate
narrowing, not an omission.

---

## 5. ADSP firmware evidence

`/mnt/e/k60-work/firmware/adsp/` (23.5 MB, `adsp.b00`–`b25` + `adsp.mdt`):

```
$ for f in adsp.b*; do echo "$f $(strings -a -n 5 $f | grep -c pmic_glink)"; done
adsp.b14 20
adsp.b17 12
(the rest 0)
```

Strings inside `adsp.b14`/`adsp.b17` (decisive):

```
PMIC_RTR_ADSP_APPS
/dev/ipc_router
IPCRTR_RDR
pmic_glink
pmic_glink.c
Info: %s: pmic_glink_open(): openning brand new glink
Info: %s: pmic_glink_open() succeeds
Info: %s: pmic_glink_deinit(): glink closed
ERROR: %s: pmic_glink_tx(): glink handle is NULL
ERROR: %s: pmic_glink_state_change::glink_queue_rx_intent() returns error %d
pmic_glink.c:ERROR: xm_set_power_supply_properties property_id:%d, val:%d
pmic_glink.c:ERROR: xm_get_power_supply_ss_auth
pmic_glink.c:ERROR: xm_set_power_supply_push_wls_fw_bin: property_id:%d total_length:%d ...
```

Conclusion:

1. The **pmic_glink server lives inside the ADSP firmware**; the `.ko` is only a client.
2. The channel name `PMIC_RTR_ADSP_APPS` is registered under the same name on the ADSP side — consistent with
   `dts/mondrian.dts:174` (`qcom,glink-channels = "PMIC_RTR_ADSP_APPS"`) and `:191` (`qcom,pmic-glink-channel`).
3. Therefore "route A (a real pmic_glink server)" **really exists** at the protocol layer; it is not speculation.
4. Still missing: the ipc_router port number/GUID that corresponds to `PMIC_RTR_ADSP_APPS` in the AP-side `pmic_glink.c`;
   the opcode implementation of the battery service on the ADSP side (the firmware is binary and has not been disassembled).

> Note: `adsp.b14`/`adsp.b17` are PIL segments, so string offsets **cannot** be used as VAs. To actually locate the
> `pmic_glink_open` implementation you have to concatenate them per the `adsp.mdt` program headers and then do ELF parsing.

---

## 6. Gaps and order of work

### Gap A: the 104 B blob has no producer

```
$ grep -rn "k60_handoff_build(" --include=*.c --include=*.h --include=*.patch .
drivers/PongPower/K60HandoffBuild.c:33   (definition)
drivers/PongPower/K60HandoffBuild.h:35   (declaration)
patches/xnu/0611-k60-smem-handoff.patch  (comment/declaration/definition)
scripts/tests/test-k60-handoff-build.c   (test)
```

The consumer `K60Battery.cpp:426` waits for `k60-adsp-glink-handoff` on `/chosen`, but no kernel code calls
`k60_handoff_build()` and writes it to `/chosen`. **This is the only blocker on L0**.

### Gap B: the subscription parameters are always 0

```
$ sed -n '277,280p' scripts/build-k60-physical-battery.py
    (out / 'K60BatteryProtocol.generated.h').write_text(
        '/* Zero until exact subscription ACK wire capture qualifies it. */\n'
        f'#define K60_BATTERY_NOTIFY_REPLY_TYPE {notify_type}u\n'
        f'#define K60_BATTERY_NOTIFY_REPLY_BYTES {notify_bytes}u\n')
```

`notify_type`/`notify_bytes` come from `qualification()` and are 0 without a wire capture → `K60Battmgr.c:66`
`subscribe_due = 0` → the `0x04` subscription is never sent → the `0x07` notification is never received.
**This does not break property reads** (property polling still works), but it turns "charging / unplugged" into
something that reflects at most one refresh cycle late.

> Candidate values can now be derived straight from §3.2 of this document: the subscription request is 28 B, so if the
> reply is "four zero words starting at +0xc" then `notify_reply_bytes = 28`. `type` needs one on-device capture to
> confirm (the `.ko`'s `0x04` branch dispatches on length, not on a fixed type). **Do not write a guessed value into the
> generator before that capture** - the comment at `K60Battmgr.c:163-166` states plainly that a vague ACK is rejected
> rather than accepted.

### Order of work

1. **(L0) add the producer**: on the AP side call `k60_smem_partition` → `k60_handoff_build()` → publish the `/chosen`
   property. Only after this step does the `blocked rc=` branch in `K60Battery.cpp` disappear.
2. **(L0) add the firmware load**: concatenate `adsp.b00`–`b25` per `adsp.mdt` into the ramdisk and let
   `k60_adsp_probe_from_handoff()` (boot-arg `pong_adsp=1`) load it.
3. **(L1) capture the subscription ACK**: once the channel works, capture one `0x04` reply and fill in `notify_type`/`notify_bytes`.
4. **(L1) verify the property path**: get `0x30`/`0x32`/`0x34` working one by one and check the dimensional ranges of
   `value_valid()` at `K60Battmgr.c:106`.

---

## 7. Open questions

| # | Question | Current state |
|---|---|---|
| 1 | `+0xc` has a different meaning in requests and responses | **solved**: `battery` slot in a request, `property` in a response (§3.2) |
| 2 | channel name / GUID / IPCRTR port | name settled as `PMIC_RTR_ADSP_APPS`; port number/GUID still missing (in the AP kernel `pmic_glink.c`) |
| 3 | full meaning of the `type` field values 1/2 | 1 = REQ_RESP, 2 = NOTIFY (upstream `pmic_glink.h`); whether the `.ko`'s `0x40`–`0x44` also use 2 needs a capture |
| 4 | meaning of `0x37`/`0x48` | still unknown (02 §4 lists them as "same tail, complete"; no business action located) |
| 5 | the four requests in `check_status_work` | not expanded one by one (owned by the charger-ko phase two 05 document) |
| 6 | what the 187 `xm_prop_map` entries mean | all-zero placeholders; needs a disassembly of the ADSP-side `xm_*` |
| 7 | the opcode implementation of the battery service on the ADSP side | firmware not disassembled |

---

## 8. Reproduction commands

```bash
KO=/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko

# client name and id
llvm-objdump -dr --start-address=0xa90 --stop-address=0xad8 $KO
llvm-readelf -x .rodata $KO | grep -A1 '0x00002590'  # 0x259a = battery_charger

# the channel name is not in the module
strings -a $KO | grep -c PMIC_RTR_ADSP_APPS        # 0

# request template / completion semantics
llvm-objdump -dr --start-address=0x688 --stop-address=0x74c $KO
llvm-objdump -d  --start-address=0x2464 --stop-address=0x2488 $KO

# callback jump tables
llvm-objdump -d  --start-address=0x211c --stop-address=0x2170 $KO
llvm-objdump -d  --start-address=0x24c8 --stop-address=0x2514 $KO

# notification branch
llvm-objdump -d  --start-address=0x2660 --stop-address=0x2678 $KO

# the server in the ADSP firmware
for f in /mnt/e/k60-work/firmware/adsp/adsp.b*; do
  printf '%s %s\n' "$(basename $f)" "$(strings -a -n 5 $f | grep -c pmic_glink)"
done

# the gaps in this repository
grep -rn "k60_handoff_build(" --include=*.c --include=*.h .
sed -n '277,280p' scripts/build-k60-physical-battery.py
```

---

## Related documents

- [01-SYMBOL-MAP.md](../charger/01-SYMBOL-MAP.md) — the `.ko`'s 675 symbols and 232 functions
- [02-GLINK-CONTRACT.md](../charger/02-GLINK-CONTRACT.md) — client registration, 16 B header, opcode table, four prop maps
- [03-REVERSE.md](../charger/03-REVERSE.md) — the key probe / write / callback paths
- [GLINK-HANDOFF.md](GLINK-HANDOFF.md) — the 104-byte L0 contract
- [ADSP-PAS1.md](../audio/ADSP-PAS1.md) — PAS1 call sequence and image facts
