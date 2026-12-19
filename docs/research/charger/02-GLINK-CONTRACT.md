# 02 · GLINK contract — the channels / services / opcodes / properties the .ko expects

> Goal: answer "what must the K60 side provide for `qti_battery_charger_main_m81.ko` to run".
> Address convention as in 01: offsets inside `.text` are written bare as `0x...`, other sections as `section:0x..`; an inline `\x01` is a printk level byte.
> The opcode/property details here have been refined and corrected by `04-PROP-MAP.md` and `05-OPEN-QUESTIONS.md`; the L1 service-layer contract is in `../battery/PMIC-GLINK-SERVICE.md`.

## 0. Conclusion summary

1. **The .ko does not touch the GLINK ring / SMEM / SMP2P at all.** It calls only 3 `pmic_glink_*` kernel symbols and is a standard **pmic_glink client** (dynamically registered); the protocol messages are just the buffer handed to `pmic_glink_write()`.
2. Client identity: **name=`battery_charger`** (`.rodata:0x259a`), **id=`0x800a`** (u32); after probe registers successfully it immediately sets `bcdev->state` to 1 and only queues `battery_chg_subsys_up_work` once `state_cb(1)` arrives.
3. Message = **16-byte header + payload**: `+0 owner(u32)`, `+4 type(u32)`, `+8 opcode(u32)`, `+0xc` is always 0 on the request side and is `prop_id` on the response side. The rx side checks only `opcode(+8)` and the total length, **it does not check owner/type**.
4. The opcode space is small: `0x04` (subsys up / subscription), `0x30/0x32/0x34/0x50` (GET property, by domain), `0x31/0x33/0x35/0x51` (SET property), `0x36` (ship mode), `0x37` (shutdown), `0x40` (wireless firmware handshake), `0x41` (firmware chunk, **send only, never received**), `0x42/0x43` (the two stages of wireless upgrade completion), `0x44` (firmware version read); everything else falls into the Unknown opcode / Incorrect response length branches. Per-opcode semantics in `05-OPEN-QUESTIONS.md`.
5. **The existing 104-byte `k60-adsp-glink-handoff` covers only the L0 transport layer (GLINK ring + SMEM + SMP2P) and has no L1 pmic_glink service layer** (client registry, routing by id, request/response completion semantics, notification delivery). To make this .ko work on the K60, an L1 contract has to be defined as well (§7 gives the minimum field set and opcode set).

## 1. Fact: no trace of "raw GLINK"

| Check | Command | Result |
|---|---|---|
| Any GLINK/IPCRTR/SMEM/SMP2P symbols | `llvm-nm -u` | **no** `glink_*`, `ipc_router_*`, `qcom_smem_*`, `smp2p_*` symbols at all |
| Any pmic_glink symbols | `llvm-nm -u` | only 3: `pmic_glink_register_client`, `pmic_glink_unregister_client`, `pmic_glink_write` |
| Module dependencies | `.modinfo` | `depends=panel_event_notifier,pmic_glink` |
| Any channel-name/GUID strings | scan every printable string in `.rodata`/`.data` | no `IPCRTR`, `glink`, `smp2p`, `adsp` or GUID-shaped strings; the only transport-related ones are `.rodata:0x25aa` `Error in registering with pmic_glink %d` and `.rodata:0x1aa8` `Error unregistering from pmic_glink, rc=%d` |

**Conclusion**: the channel name, service name and port number are decided inside the kernel `pmic_glink` core (`drivers/soc/qcom/pmic_glink.c` + `pmic_glink_rpmsg`), **not in the .ko**; the .ko only knows the client handle returned by `pmic_glink_register_client()`. So the .ko alone cannot reveal the GLINK channel name/GUID — that needs separate evidence in the L1 contract (see §8).

## 2. Client registration (the only entry point)

`battery_chg_probe` builds a client struct on the stack at `0xa90–0xad4` and registers it:

```asm
     a90: adrp  x9, .rodata+0x259a          ; name = "battery_charger"
     a94: adrp  x10, battery_chg_callback.cfi_jt
     a98: adrp  x11, battery_chg_state_cb.cfi_jt
     a9c: mov   w23, #0x1
     aa0: mov   w8, #0x800a                 ; client id
     aa4: add   x9, x9, #0x0
     aa8: add   x10, x10, #0x0
     aac: add   x11, x11, #0x0
     ab0: add   x1, sp, #0x8                ; &client
     ab4: mov   x0, x19                     ; dev
     ab8: str   w23, [x20, #0x240]          ; bcdev->state = 1 (set up first)
     abc: str   x19, [x20]                  ; bcdev->dev = dev
     ac0: str   w8, [sp, #0x10]             ; client+0x8 = 0x800a
     ac4: str   x9, [sp, #0x8]              ; client+0x0 = "battery_charger"
     ac8: stp   x20, x10, [sp, #0x18]       ; client+0x10 = bcdev, client+0x18 = msg_cb
     acc: str   x11, [sp, #0x28]            ; client+0x20 = state_cb
     ad0: bl    pmic_glink_register_client
     ad4: cmn   x0, #0xfff                  ; not an error pointer = success
     ad8: str   x0, [x20, #0xa0]            ; bcdev->client
     adc: b.lo  0xb34                       ; success -> strb w23,[x20,#0x618]
```

The resulting client structure (5 words):

| Offset | Value | Meaning |
|---|---|---|
| `+0x00` | `.rodata:0x259a` → `battery_charger` | client name (also the debugfs directory name) |
| `+0x08` | `0x800a` (u32, written into the low half of an 8-byte slot) | client id / owner field |
| `+0x10` | `bcdev` | priv, the first callback argument |
| `+0x18` | `battery_chg_callback.cfi_jt` | message callback `(priv, data, len)` |
| `+0x20` | `battery_chg_state_cb.cfi_jt` | state callback `(priv, state)` |

Error handling (`0xad4–0xaec`): when the return value is an error pointer, `-517`(EPROBE_DEFER) is passed through unchanged, anything else becomes `-12`(ENOMEM). `battery_chg_remove` (`0x10a4`) tears down in reverse order: `device_init_wakeup(0)` → `debugfs_remove` → `class_unregister` → `unregister_reboot_notifier`×2 → `pmic_glink_unregister_client`.

## 3. Message format

### 3.1 The 16-byte header

| Offset | Field | Evidence |
|---|---|---|
| `+0x00` | `owner` (u32): `0x800a` or `1` | every send site; the callback does not check it |
| `+0x04` | `type` (u32): observed values `1` (ordinary request), `2` (first subsys-up frame) | §3.4 |
| `+0x08` | `opcode` (u32) | `0x2138: ldr w8,[x1,#8]` — the callback takes the opcode only from here |
| `+0x0c` | always 0 on the request side; **`prop_id` on the response side** | request: see `usb_psy_set_prop` `0x2fcc`; response: see `0x23a4` (`[msg+0xc]` used as prop_id) |

Callback entry (`0x2130–0x2164`):

```asm
    2130: ldrb  w8, [x0, #0x618]     ; is the client registered?
    2134: cbz   w8, 0x2470           ; no -> return 0 directly
    2138: ldr   w8, [x1, #0x8]       ; opcode = data[8]
    213c: mov   x20, x1
    2140: sub   w9, w8, #0x4
    2144: cmp   w9, #0x4d            ; opcode ∈ [4, 0x51]
    2148: b.hi  0x24a8               ; out of range -> error branch
    214c: adrp  x10, .rodata+0x9     ; 78-byte jump table
    2154: adr   x11, 0x2168
    2158: ldrb  w12, [x10, x9]
    215c: add   x11, x11, x12, lsl #2
    2164: br    x11
```

### 3.2 Request template (driver → peer)

The property request in `usb_psy_set_prop` (`0x2fb8–0x2fe8`, 24 bytes):

```asm
    2fb8: mov   x9, #0x800a
    2fc0: movk  x9, #0x1, lsl #32     ; x9 = {owner=0x800a, type=1}
    2fc4: ldr   w22, [x22]
    2fc8: str   wzr, [sp, #0x14]      ; +0x14 = 0
    2fcc: stur  x8, [sp, #0xc]        ; x8 = 0x7<<32 → +0xc = 0, +0x10 = 7 (prop_id)
    2fd0: str   x9, [sp]              ; +0x00 = 0x800a, +0x04 = 1
    2fd4: ldr   w8, [x20, #0x19c]     ; bcdev->usb_get_opcode = 0x32
    2fe4: str   w8, [sp, #0x8]        ; +0x08 = opcode
    2fdc: mov   w2, #0x18             ; len = 24
    2fe8: bl    battery_chg_write
```

→ **24 bytes = `{owner, type=1, opcode, 0, prop_id, value}`** (`+0xc` always 0, `prop_id` at `+0x10`, `value` at `+0x14`).

Other lengths from the same template:

| Scenario | Length | Contents | Evidence |
|---|---|---|---|
| ship mode | 16 | `{0x800a, 1, 0x36, 0}` | `0x279c–0x2808`: `mov x8,#0x800a; movk x8,#1,lsl#32; mov w9,#0x36; stp x8,x9,[sp,#8]; mov w2,#0x10` |
| first subsys up frame | 28 | `{0x800a, 2, 0x04, 0, 0, 0, 0}` | `0x11d8–0x1204`: `mov x9,#0x800a; movk x9,#2,lsl#32; mov w10,#4; str x9,[sp,#8]; str w10,[sp,#0x10]; mov w2,#0x1c` |
| property GET | 24 | `{owner, 1, opcode, 0, prop_id, 0}` | same template in `battery_psy_get_prop` / `usb_psy_get_prop` |
| wireless firmware header | 116 | `0x74` bytes | `wireless_chip_fw_store` `0xacf8` (`mov w2,#0x74`) |
| wireless firmware chunk | 148 | `0x94` bytes | `wls_bin_store` `0xade4` (`mov w2,#0x94`) |
| wireless debug passthrough | 220 | `0xdc` bytes | `wls_debug_store` `0xbb28` (`mov w2,#0xdc`) |

### 3.3 Response/notification template (peer → driver)

The rx side uniformly reads `prop_id` from `data+0xc`, `value` from `data+0x10`, `rc` from `data+0x14`:

| opcode | Expected length | Parsing | Evidence |
|---|---|---|---|
| `0x30` | must be `0x90`(144) | copy 128 B from `data+0x10` → compare with `"Debug_Board"` → `bcdev+0x30e` | `0x21cc–0x2234` |
| `0x31`/`0x33`/`0x35` | `0x18` reads rc; `0x20`/`0x34` only complete | `rc=data+0x14`; a non-zero value prints `Error in response for opcode %#x prop_id %u, rc=%d` | `0x216c–0x21a0` |
| `0x32` | `0x18` (and `data+0x14==0`) / `0x20` / `0x34` | `prop_id=data+0xc` (`>=13` is dropped); `value=data+0x10` → `usb_prop_cache[prop_id]` | `0x223c–0x23a4` |
| `0x34` | same as above | → `wls_prop_cache[prop_id]` (7 entries) | `0x2274` |
| `0x40` | `0x10` | `data+0xc==1` → `bcdev+0x30f = 1` | `0x22ac` |
| `0x42` | `0x10` | `data+0xc==1` → `complete(bcdev+0x118)` | `0x22cc` |
| `0x43` | `0x10` | `data+0xc==1` → `complete(bcdev+0xf8)` | `0x22ec` |
| `0x44` | `0x10` | `bcdev+0x314 = data+0xc` | `0x230c` |
| `0x50` | `0x34`(52)→copy 32 B to `+0x620`; `0x20`(32)→copy 16 B to `+0x628`; `0x74`(116)→copy 96 B to `+0x1f0` | `memcpy(…, data+0x10, …)` | `0x2324` |
| `0x51` | `0x18`(24)→read rc; `0x20`/`0x34`→only complete | generic SET reply | `0x2168` |
| `0x04`/`0x36`/`0x37`/`0x47` | any | only `complete(bcdev+0xd8)` | `0x2464` |
| `0x48` | any | **unrecognised**: prints `Unknown opcode: %u.` and returns 0, **does not complete** | `0x24a8` |

The `0x30` branch verbatim (proving a 16-byte header + 128-byte payload):

```asm
    21cc: cmp   x2, #0x90            ; len must be 144
    21d0: b.ne  0x234c
    21d4: ldr   x8, [x19, #0x140]    ; bcdev->debug_board_buf
    21d8: cbz   x8, 0x234c
    21dc: ldp   x10, x9, [x20, #0x20]
    21e0: ldp   x12, x11, [x20, #0x10]
    21ec: stp   x10, x9, [x8, #0x10]
    21f0: stp   x12, x11, [x8]        ; copy 0x80 bytes starting at data+0x10
    ...
    2224: ldr   x0, [x19, #0x140]
    2228: bl    strcmp                ; strcmp(buf, "Debug_Board")
    2230: cset  w8, eq
    2234: strb  w8, [x19, #0x30e]     ; 1 = not a Debug_Board
```

Completion semantics: **every request ends in `complete(&bcdev->wait)`** (the generic tail at `0x2464`); `battery_chg_write` returns 0 as soon as the wait returns and returns `-110` on timeout (250 jiffies). So the L1 server **must answer any request with a message of the same opcode**, otherwise the calling thread stalls for 250 jiffies and prints `Error, timed out sending message`.

### 3.4 Observed values of the `type` field

| Value | Where it appears | Notes |
|---|---|---|
| `1` | every request except the first subsys-up frame | ordinary request |
| `2` | the first frame of `battery_chg_subsys_up_work` (opcode `0x04`, len 28) | the only occurrence, semantics undetermined (§8) |

The rx side never reads `data+0`/`data+4`, so a peer can simply copy the request's owner/type into its reply — that is the safest thing to do.

## 4. Opcode table

| opcode | Direction | Length the driver expects | Driver action | Notes |
|---|---|---|---|---|
| `0x04` | send→recv | any (sends 28) | only complete | subsys-up handshake, type=2 |
| `0x30` | send→recv | recv must be 144 | stores the 128 B board name → `bcdev+0x30e` | GET battery info class |
| `0x31` | send→recv | recv 24/32/52 | reads rc for errors, no data stored | SET battery prop reply |
| `0x32` | send→recv | recv 24/32/52 | `prop_id` → `usb_prop_cache[]` | GET usb prop |
| `0x33` | send→recv | recv 24/32/52 | reads rc for errors | SET usb prop reply |
| `0x34` | send→recv | recv 24/32/52 | `prop_id` → `wls_prop_cache[]` | GET wireless prop |
| `0x35` | send→recv | recv 24/32/52 | reads rc for errors | SET wireless prop reply |
| `0x36` | send→recv | sends 16 | ship mode request | rx side same as `0x04` |
| `0x40` | send→recv | sends 24 / recv 16 | `bcdev+0x30f = (data+0xc == 1)` | wireless firmware handshake (version + result code); the reply sets the go-ahead flag |
| `0x41` | send only | 144 | none (calls `pmic_glink_write` directly, waits on `bcdev+0xf8`) | wireless firmware chunk push: 12 B header + 128 B chunk + 4 B chunk index |
| `0x42` | recv only | 16 | `complete(bcdev+0x118)` | notification: firmware/VDM event |
| `0x43` | recv only | 16 | `complete(bcdev+0xf8)` | notification |
| `0x44` | send→recv | sends 12 / recv 16 | `bcdev+0x314 = data+0xc` | wireless firmware version read (debugfs `wireless_fw_version`) |
| `0x48` | — | — | **unrecognised** (the main jump table lands on the default entry) | does not exist; `0x47` is the one that only completes |
| `0x50` | send→recv | recv 52 → copy 32 B to `+0x620`; recv 32 → copy 16 B to `+0x628`; recv 116 → copy 96 B to `+0x1f0` | GET xiaomi prop (187 entries, filled at runtime) |
| `0x51` | send→recv | recv 24 → read rc; recv 32/52 → only complete | SET xiaomi prop reply (goes through the generic `0x2168` branch) |
| other | — | — | `.rodata:0x24b0` `Unknown opcode: %u`, `.rodata:0xa1c` `Incorrect response length %zu for opcode %#x` | default branch |

The jump table is at `.rodata:0x9` (78 bytes, indexed by `opcode-4`, target = `0x2168 + byte*4`); the entry-by-entry conversion is in 03 §4.

## 5. Property (prop_id) space

probe builds one `{read-only map pointer, kmalloc runtime copy, entry count, GET opcode, SET opcode}` record per domain:

| Domain | map location | Entries | GET | SET | Runtime copy |
|---|---|---|---|---|---|
| battery | `.rodata:0x2d68` | 25 | `0x30` | `0x31` | `bcdev+0x158` |
| usb | `.rodata:0x2dcc` | 13 | `0x32` | `0x33` | `bcdev+0x190` |
| wireless | `.rodata:0x2e00` | 7 | `0x34` | `0x35` | `bcdev+0x1c8` |
| xiaomi | `.rodata:0x2e1c` | 187 | `0x50` | `0x51` | `bcdev+0x200` |

`battery_prop_map` (25 u32 values, in wire prop_id order):

```
0x00 0x02 0x03 0x01 0x2e 0x00 0x0e 0x0c 0x08 0x11 0x21 0x22 0x1d
0x33 0x06 0x1c 0x07 0x16 0x18 0x48 0x3e 0x3c 0x00 0x14 0x15
```

`usb_prop_map` (13 entries): `0x04 0x0c 0x08 0x11 0x10 0x25 0x00 0x40 0x00 0x00 0x33 0x00 0x00`

`wls_prop_map` (7 entries): `0x04 0x0c 0x08 0x11 0x10 0x00 0x03`

`xm_prop_map` (187 entries): all zero inside `.rodata`, filled at runtime from `0x50/0x51` responses.

These values are the sorted index of `enum power_supply_property` (the index into the `battery_props`/`usb_props`/`wls_props` arrays), i.e. the "wire prop_id → psy property enum" mapping. The server fills in `value` for each `prop_id`, the driver writes it into `bcdev->*_prop_cache[prop_id]`, and the `*_psy_get_prop` callbacks hand it back out.

## 6. Comparison with the 104-byte contract in `docs/research/battery/GLINK-HANDOFF.md`

### 6.1 The two-layer model

```
┌──────── this .ko (Linux 5.10 GKI, pmic_glink client) ───────────┐
│ power_supply / debugfs / state machine -> battery_chg_write()   │
│                                  └-> pmic_glink_write(...)      │  <- L1 service layer (the gap)
└─────────────────────────────────────────────────────────────────┘
              ▲ client registration / routing by id / completion notification
┌──────── pmic_glink core (built into the kernel) ────────────────────────┐
│ service name, channel, GUID and port are decided here, not in the .ko   │
└─────────────────────────────────────────────────────────────────────────┘
              ▲ GLINK messages (desc / tx / rx rings)
┌──────── 104 B k60-adsp-glink-handoff (the existing contract) ──┐
│ flags / epoch / smem / adsp / desc+tx+rx / smp2p               │
└────────────────────────────────────────────────────────────────┘
```

### 6.2 Item-by-item comparison

| Capability | Covered by the 104 B handoff | Notes |
|---|---|---|
| SMEM partition and writable range | ✅ `smem_base/smem_bytes` (`usable = smem_bytes-4096`) | L0 |
| GLINK desc/tx/rx three rings | ✅ `desc_offset/desc_bytes/tx_*/rx_*` | L0 |
| Per-end FIFO head/tail | ✅ `host_tx_head/host_rx_tail` (must be 0 for a new session) | L0 |
| Remote liveness/restart | ✅ `epoch`, `remote_pid=2`, `smp2p_item`, `remote_restart_flag` | L0 |
| **channel name / service name / GUID / port** | ❌ | does not exist inside the .ko, needs separate evidence |
| **client registry (name/id → callback)** | ❌ | must implement the server-side semantics of `pmic_glink_register_client` |
| **route uplink messages by client id** | ❌ | the driver expects messages for id=`0x800a` to reach it and nobody else |
| **opcode / prop_id semantics** | ❌ | §4/§5 are the L1 contract itself |
| **request-response pairing (completion + 250 jiffies)** | ❌ | every request must get a message with the same opcode back |
| **unsolicited notifications (0x40/0x42/0x43/0x44/0x51)** | ❌ | battery state changes are driven by them |

### 6.3 Conclusion (the handoff the Lead should publish)

1. **The existing 104-byte contract does not need changing and must not be deleted**: it correctly describes L0 (GLINK ring + SMEM + SMP2P) and `K60Battery`/`K60PmicGlink` depend on it.
2. **But it is not enough**: it only reaches "bytes can be sent and received", not "what those bytes mean". If the K60 side really ran this .ko, the missing L1 would show up directly as: `pmic_glink_register_client` has no implementation → probe fails (`.rodata:0x25aa`); and even with a successful registration, nobody answers opcode `0x04` from `battery_chg_subsys_up_work` → 250 jiffies timeout `-110`, after which every property read is an empty cache.
3. **Recommend publishing a second contract** (for example `docs/research/battery/PMIC-GLINK-SERVICE.md`, paired with a `k60-adsp-pmic-glink-handoff` lease) containing at least:
   - service/channel identity: the pmic_glink channel name on GLINK, or the IPCRTR port number;
   - client table: `{id(u32), name(char[32]), msg_cb, state_cb, priv}`, registered on the host side, routed by `id` on the K60 side;
   - state announcement: when `state_cb(1)` fires (server ready / replayed after a restart);
   - completion semantics: request → response with the same opcode → `complete()`; the 250 jiffies is hard-coded on the driver side;
   - message ceiling: the `.ko` sends at most 220 B (`wls_debug_store`), `0x30` receives 144 B, `0x51` receives 52 B → the L0 single-frame ceiling should be ≥ 256 B.
4. **Two implementation routes** (Lead decision, not settled here):
   - **A** implement a pmic_glink-compatible server (real GLINK/IPCRTR) and run the original .ko unchanged; needs the channel/GUID evidence from §8.
   - **B** provide the three symbols `pmic_glink_register_client/write/unregister_client` directly in `drivers/PongPower/K60PmicGlink.cpp` plus a "fake ADSP battery backend" (data from the K60's SMB/PMIC), bypassing the GLINK ring. Route B's contract is exactly §3–§5 of this document.

## 7. Minimum working server (L1)

Following the real probe sequence:

1. `pmic_glink_register_client(dev, {name="battery_charger", id=0x800a, priv, msg_cb, state_cb})` must return a non-error pointer.
2. After a successful registration, call `state_cb(priv, 1)` → the driver queues `battery_chg_subsys_up_work`.
3. Reply to `{0x800a, 2, 0x04, 0, 0, 0, 0}` (28 B) with a message of `opcode=0x04` (any length, 16/24 B recommended) → releases the first wait.
4. From then on answer every request with a message of the same opcode, fields per §3.3:
   - `0x30` → 144 B (a 128 B board-name string from `+0x10`, for example the real board name or `"Debug_Board"`);
   - `0x32`/`0x34` → 24 B `{owner,type,opcode,prop_id,value,rc=0}`;
   - `0x31`/`0x33`/`0x35`/`0x50` → 24 B (`+0xc=prop_id`, `+0x10=value`, `+0x14=0`);
   - `0x51` → 52 B or 32 B (a 32/16 B payload from `+0x10`);
   - `0x36` (ship mode) → 16 B (make sure `+0x1f` is not set).
5. Unsolicited notifications: `0x40` (`+0xc=1`), `0x42`/`0x43` (release the firmware/VDM waits), `0x44` (`+0xc=<value>` → `bcdev+0x314`), `0x51` (large block).
6. Disconnect/restart: `state_cb(0)` and `pmic_glink_unregister_client` must be re-entrant (the driver only unregisters in remove).

Smallest usable subset (enough for `battery_psy` to read non-zero data): `0x04` → `0x30` → `0x32` (usb 7 entries) → `0x34` (wireless 7 entries) → `0x50` (the key xiaomi entries) → a periodic `0x40/0x42/0x43/0x44`.

## 8. Open questions

1. ~~Header word 4 is asymmetric~~ → closed in `05-OPEN-QUESTIONS.md` §1: request `+0xc` is the `__le32 battery` slot of the upstream `struct qcom_battmgr_property_request` (always 0 on a single-battery device), `+0x10` is the **map index**; response `+0xc` is the index directly. The asymmetry is protocol design, not a parsing error.
2. ~~`type` semantics unknown~~ → closed: `1` = `PMIC_GLINK_REQ_RESP` (all property GET/SET plus 0x40/0x41/0x44/ship mode/shutdown), `2` = `PMIC_GLINK_NOTIFY` (subscribing with `{0x800a,2,0x04,…}` 28 B and subsys-up), byte-for-byte identical to upstream `qcom_battmgr_enable_worker()` (`05-OPEN-QUESTIONS.md` §3).
3. ~~Channel name / service name / GUID / port unknown~~ → **closed (see §10)**: on the ADSP side pmic_glink uses **neither a port number nor a GUID**, it addresses by the name triple `(transport="SMEM", remote_ss="apss", channel="PMIC_RTR_ADSP_APPS")`, with the configuration struct at `0x603cae78`. `/dev/ipc_router`+`IPCRTR_RDR` belong to a different QDI transport, not this path. Still missing: the ADSP-side battery service opcode dispatch table (not disassembled).
4. ~~`0x37`, `0x48` semantics unknown~~ → closed in `05-OPEN-QUESTIONS.md`: `0x37` is the **shutdown command** (`battery_chg_shutdown` 0x2830 sends 12 B, only on restart); `0x48` **is not an rx opcode**, the main jump table lands on the default entry `0x24a8` (`Unknown opcode: %u.`), and the one that "only completes" is `0x47`. `0x40/0x42/0x43/0x44/0x51` are closed item by item as well.
5. ~~The direction `prop_id → psy property` needs verification~~ → pinned down by `04-PROP-MAP.md`: **wire prop_id = the index into that domain's map array** (the decisive evidence is that the `battery_psy_set_prop` property `0x21` branch writes the constant 10 into `+0x10`, while `battery_prop_map[10] = 0x21`); the value in the map is the `enum power_supply_property`.
6. Route A requires the K60 kernel to provide the `pmic_glink`/`power_supply` symbols matching `vermagic 5.10.160-gki` (including the `__versions` CRCs); otherwise only route B is possible.

## 9. Reproduction commands

```bash
KO=/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko
llvm-nm -u "$KO"                                   # 85 undefined symbols, confirm only 3 are pmic_glink_*
llvm-readelf -p .modinfo "$KO"                     # depends=panel_event_notifier,pmic_glink
llvm-objdump -dr --start-address=0xa90 --stop-address=0xae0 "$KO"    # client registration
llvm-objdump -dr --start-address=0x2130 --stop-address=0x2170 "$KO"  # callback header + jump table
llvm-objdump -dr --start-address=0x21c8 --stop-address=0x2240 "$KO"  # opcode 0x30
llvm-objdump -dr --start-address=0x2fb8 --stop-address=0x2ff0 "$KO"  # 24 B request template
llvm-objdump -dr --start-address=0x279c --stop-address=0x280c "$KO"  # ship mode 16B
llvm-objdump -dr --start-address=0x11d8 --stop-address=0x1208 "$KO"  # subsys up 28B
llvm-objdump -s -j .rodata "$KO" | head -40         # jump table bytes at .rodata+0x9
```

## 10. Addressing evidence on the ADSP firmware side (answer: what is the port number / GUID)

### 10.1 Conclusion (the answer first)

1. **There is no port number and no GUID.** On the ADSP side `pmic_glink` addresses by a **name triple**: `transport = "SMEM"`, `remote_ss = "apss"`, `channel = "PMIC_RTR_ADSP_APPS"`. All three are `const char *` stored at `+0x0 / +0x4 / +0x8` of the configuration struct `0x603cae78`.
2. This also explains why `grep PMIC_RTR_ADSP_APPS` in the .ko gives 0: the channel name exists only in the **ADSP firmware** and in the server; the client registers with `pmic_glink_register_client(name="battery_charger", id=0x800a)` and the kernel pmic_glink core routes by id, not by looking up a channel by name.
3. The `/dev/ipc_router` + `IPCRTR_RDR` strings are indeed in b14, but that is the **QDI transport** of `glink_qdi_user.c` (the family of logs `"QDI channel open failed: %d"`), **not the SMEM transport pmic_glink uses**. So "look up the ipc_router port number" is the wrong direction in itself.
4. Across the whole firmware (23.5 MB) there is exactly one GUID-shaped string, `892cd3c8-f513-35c4-8397-b5d21fccb491`, in a region unrelated to pmic_glink/battery; it does not take part in this path.
5. The server is identified by a **protection domain string**: `"tms/servreg"` + `"msm/adsp/charger_pd"` (exactly matching `qcom,protection-domain` at `dts/mondrian.dts:192`), again not a GUID.
6. Still unproven: the **opcode dispatch table** of the battery service on the ADSP side (this pass only tracked down open and the rx intent, the service main loop was not disassembled); the AP-side kernel `pmic_glink.c` source is not in this repository, but the dts already hard-codes `transport = "smem"`, `qcom,glink-channels = "PMIC_RTR_ADSP_APPS"` and `qcom,pmic-glink-channel = "PMIC_RTR_ADSP_APPS"` for `glink-edge` (`dts/mondrian.dts:163-197`).

### 10.2 Evidence method (reproducible)

`adsp.mdt` is **ELF32 little-endian, e_machine=164 (EM_HEXAGON), e_type=2 (EXEC)**, with `e_phoff=52`, `e_phentsize=32`, `e_phnum=26`, of which 23 are `PT_LOAD`.

Segment 14 (=`adsp.b14`): `p_vaddr = 0x60000000` (link address space), `p_paddr = 0x86f00000` (load address), `p_filesz = 0x3055a4`. **Therefore a file offset inside b14 = link address − 0x60000000** (the b14 file is itself 0x3055a4 bytes, verified).

Disassembly: concatenate the file data of the segments in order into a flat image, `llvm-objcopy -I binary -O elf32-hexagon -B hexagon`, then `llvm-objdump -D --arch-name=hexagon --start-address=... --stop-address=...` (`-D` is mandatory, `.data` is not an executable section).

### 10.3 The configuration struct `0x603cae78` (init function `0x7c9170`)

Entry `0x7c9170: allocframe(#0x10)`; `0x7c918c/0x7c9190: memw(##0x603cae60) = #0x1` (ready flag); then `0x7c91a4-0x7c91c4` clears 0x48 bytes with `memset(cfg=0x603cae78, 0, 0x48)`:

```
  7c91a0: b9 72 03 06 060372b9 { 	immext(#0x603cae40)
  7c91a4: 02 c7 00 78 7800c702   	r2 = ##0x603cae78 } 
  7c91a8: 03 c0 00 78 7800c003 { 	r3 = #0x0 } 
  7c91ac: 04 c9 00 78 7800c904 { 	r4 = #0x48 } 
  7c91b0: 00 c0 62 70 7062c000 { 	r0 = r2 } 
  7c91b4: 01 c0 63 70 7063c001 { 	r1 = r3 } 
  7c91b8: fd e2 9e a7 a79ee2fd { 	memw(r30+#-0xc) = r2 } 
  7c91bc: 02 c0 64 70 7064c002 { 	r2 = r4 } 
  7c91c0: fc e3 9e a7 a79ee3fc { 	memw(r30+#-0x10) = r3 } 
  7c91c4: 6e d0 ff 5b 5bffd06e { 	call 0x7c32a0 } 
```

Three string-pointer writes (`r2 = ##0x603cae80`, then `memw(r2+#0x0) = ##0x602bfdeb`, i.e. `cfg+0x8`; `0x603cae7c` → `cfg+0x4`; `0x603cae74` → `cfg+0x0`):

```
  7c91c8: ba 72 03 06 060372ba { 	immext(#0x603cae80)
  7c91cc: 02 c0 00 78 7800c002   	r2 = ##0x603cae80 } 
  7c91d0: f7 6f 02 06 06026ff7 { 	immext(#0x602bfdc0)
  7c91d4: 2b c0 42 3c 3c42c02b   	memw(r2+#0x0) = ##0x602bfdeb } 
  7c91dc: 82 c7 00 78 7800c782   	r2 = ##0x603cae7c } 
  7c91e4: 04 c0 42 3c 3c42c004   	memw(r2+#0x0) = ##0x602bfc04 } 
  7c91ec: f0 6f 02 06 06026ff0 { 	immext(#0x602bfc00)
  7c91f0: 09 c0 42 3c 3c42c009   	memw(r2+#0x0) = ##0x602bfc09 } 
```

The actual string values (read directly at the `link-0x60000000` offset of `adsp.b14`):

| Link address | Contents | Config field |
|---|---|---|
| `0x602bfc09` | `"SMEM"` | cfg+0x0 (transport) |
| `0x602bfc04` | `"apss"` | cfg+0x4 (remote_ss) |
| `0x602bfdeb` | `"PMIC_RTR_ADSP_APPS"` | cfg+0x8 (channel name) |

The same function then writes three callbacks: `0x7c91f8/0x7c9200: memw(##0x603cae8c) = ##0x60154a70`, `0x7c9208/0x7c9210: memw(##0x603cae98) = ##0x60154ab0`, `0x7c9218/0x7c9220: memw(##0x603cae9c) = ##0x60154ad0` (i.e. cfg+0x14 / +0x20 / +0x24).

### 10.4 `pmic_glink_open()` itself, `0x7c95b0`

```
  7c95b0: 02 c0 9d a0 a09dc002 { 	allocframe(#0x10) } 
  7c95c0: bb 72 03 06 060372bb { 	immext(#0x603caec0)
  7c95c4: 80 c2 00 78 7800c280   	r0 = ##0x603caed4 } 
  7c95c8: 01 c0 00 78 7800c001 { 	r1 = #0x0 } 
  7c95cc: 82 e1 00 78 7800e182 { 	r2 = #0x10c } 
  7c95d0: 68 ce ff 5b 5bffce68 { 	call 0x7c32a0 } 
```

That is, first `memset(0x603caed4, 0, 0x10c)` (268 B of runtime state). Then a logging gate (reads `0x6032a140` bit1, `0x6031ec98` bit2, `0x6031ec94 > 2`), then **the single open call**:

```
  7c9664: b9 72 03 06 060372b9 { 	immext(#0x603cae40)
  7c9668: 00 c7 00 78 7800c700   	r0 = ##0x603cae78 } 
  7c966c: bf 72 03 06 060372bf { 	immext(#0x603cafc0)
  7c9670: 01 c4 00 78 7800c401   	r1 = ##0x603cafe0 } 
  7c9674: 70 c8 13 5a 5a13c870 { 	call 0x862754 } 
  7c9678: fb e0 1e a7 a71ee0fb { 	memb(r30+#-0x5) = r0 } 
```

`r0 = cfg(0x603cae78)`, `r1 = output handle(0x603cafe0)` → `call 0x862754`. On a return of 0 it takes the negative branch of `7c9688: if (p0) jump:nt 0x7c9698`, i.e. `7c9690: call 0x7c9750` (sets up the rx intent); on non-zero it does `7c969c: r0 = memw(##0x603caed0)` + `call 0x862c80` (teardown). The success log is at `0x7c9714/0x7c9718: memw(r2+#0x0) = ##0x602bfe34` (`"pmic_glink_open"`) + `0x7c9720: r2 = ##0x602bfe44` (`"Info: %s: pmic_glink_open() succeeds"`).

### 10.5 The `glink_open` wrapper `0x862754` (independent evidence for the field order)

The wrapper first does `memcpy(stack, cfg, 0x48)` (`862760: r2 = #0x48` + `862768: call 0x6947a0`), then null-checks `cfg+0x4 / +0x8 / +0x24`:

```
  862774: a2 c0 0b 10 100bc0a2   	p0 = cmp.eq(r19,#0x0); if (p0.new) jump:nt 0x8628b4 } 
  86277c: 22 40 93 91 91934022 { 	r2 = memw(r19+#0x4)
  862780: 9c c0 02 24 2402c09c   	if (cmp.eq(r2.new,#0x0)) jump:nt 0x8628b4 } 
  862784: 42 40 93 91 91934042 { 	r2 = memw(r19+#0x8)
  862788: 98 c0 02 24 2402c098   	if (cmp.eq(r2.new,#0x0)) jump:nt 0x8628b4 } 
  86278c: 22 41 93 91 91934122 { 	r2 = memw(r19+#0x24)
  862790: 94 c0 02 24 2402c094   	if (cmp.eq(r2.new,#0x0)) jump:nt 0x8628b4 } 
```

The field order is pinned directly by a log format string in the same file: `0x602e43e6` = `"glink_open cfg: xport=0x%x, remote_ss=0x%x, name=0x%x"` — **xport = cfg+0x0, remote_ss = cfg+0x4, name = cfg+0x8**. The real low-level open is at `0x862870: call 0x67b9a8` (arguments `r1:0 = combine(r23,#0x8)`, `r3:2 = combine(r19,##0x100)`, `r4 = add(r29,#0x10)`, `r5 = r22`).

### 10.6 rx intent spec: 100 × 8192 bytes

```
  7c9750: 07 c0 9d a0 a09dc007 { 	allocframe(#0x38) } 
  7c9760: 50 e2 00 5a 5a00e250 { 	call 0x7cdc00 } 
  7c9764: 13 70 02 06 06027013 { 	immext(#0x602c04c0)
  7c9768: 01 c0 00 78 7800c001   	r1 = ##0x602c04c0 } 
  7c9774: 81 cc 00 78 7800cc81 { 	r1 = #0x64 } 
  7c977c: 92 e2 00 5a 5a00e292 { 	call 0x7cdca0 } 
  7c9780: 02 c0 10 78 7810c002 { 	r2 = #0x2000 } 
  7c9788: 01 c0 62 70 7062c001 { 	r1 = r2 } 
  7c9790: 98 e2 00 5a 5a00e298 { 	call 0x7cdcc0 } 
  7c9798: ec f9 d5 5b 5bd5f9ec { 	call 0x678b70 } 
  7c979c: c0 72 03 06 060372c0 { 	immext(#0x603cb000)
  7c97a0: 28 c0 80 48 4880c028   	memw(##0x603cb028) = r0 } 
```

That is: initialise the intent descriptor (`0x7cdc00`), write the 16 B name (`0x602c04c0`), set count=`0x64`=**100** (`0x7cdca0` writes descriptor `+0x12`), set size=`0x2000`=**8192** (`0x7cdcc0` writes `+0x18`), then `0x678b70` allocates 8192 B and queues it. Compare the AP side `drivers/PongPower/K60PmicGlink.cpp:84` `qcom_glink_channel(&native,"PMIC_RTR_ADSP_APPS",256,4,...)` (256 B × 4): **the ADSP side uses more and larger intents**, so do not copy the AP-side numbers when implementing the server.

### 10.7 What this means for route A

- Route A (a real pmic_glink server) needs: a glink channel of the same name `PMIC_RTR_ADSP_APPS` registered on the AP side (the dts already does), and the three symbols `pmic_glink_register_client/write` provided (the AP-side transport is already carried by `K60PmicGlink.cpp`); it does **not** need an ipc_router port number or a GUID.
- `qcom,protection-domain = "tms/servreg", "msm/adsp/charger_pd"` is the server lookup key; inside the ADSP firmware this string set sits near `0x87178774` (`ClockDriver` / `tms/servreg` / `msm/adsp/charger_pd`).
- Still unproven (must be filled in before writing an implementation): the opcode dispatch table and property table indexing of the battery service on the ADSP side; the client routing implementation of the AP-side kernel `pmic_glink.c` (no source in this repository).
