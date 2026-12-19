# 03 · Critical-path decompilation — init / probe / write / callback / state machine / ship mode

> Convention: address = in-section offset (details in 01 §1.2). Every `asm` fragment is the **raw output** of `llvm-objdump -dr` (relocation lines included) and reproducible byte for byte with the commands in §9.
> The open items in §8 have been closed one by one in `05-OPEN-QUESTIONS.md`; the property map is in `04-PROP-MAP.md`.

## 0. Conclusion summary

1. The module skeleton is extremely thin: `init_module` only does `__platform_driver_register(&battery_chg_driver)`, `cleanup_module` only does `platform_driver_unregister`; the driver name is `qti_battery_charger`, and of_match carries 4 groups including `qcom,battery-charger`.
2. `battery_chg_probe` (`0x754`, 0x950 B) is the only assembly point: `devm_kmalloc(0x738)` allocates bcdev → builds 4 prop maps → registers the pmic_glink client (id `0x800a`) → registers 3 power_supply devices (battery/usb/wireless) → thermal zone → reboot notifier×2 → class `qcom-battery` → debugfs `battery_charger` → queues 4 kinds of work.
3. **Every outgoing message has exactly one exit**: `battery_chg_write` (`0x688`). It has three gates (`state==0`, `bcdev+0x30e`, `bcdev+0x30c`), then `pmic_glink_write` + a 250-jiffy wait for completion, returning `-110` on timeout.
4. rx is dispatched by `battery_chg_callback` (`0x211c`) through the 78-byte jump table (`.rodata:0x9`) indexed by the opcode at `data+8`, into 11 effective branches; `0x04/0x36/0x37/0x47` all do `complete(&bcdev->wait)` (`0x48` is not among them — it lands on the unrecognised branch `0x24a8`, see `05-OPEN-QUESTIONS.md` §2.2), `0x32/0x34` write `prop_id/value` into the caches, `0x30` receives the 128 B board name.
5. The state machine is driven by `battery_chg_state_cb` (GLINK up → queue) into `battery_chg_subsys_up_work`, which sends 4 requests in a fixed order (subsys-up handshake → current limit → usb property → usb type); `chg_type/ffc/pd_verifed` and the like appear only in debug prints (`.rodata:0x400`, `.rodata:0x904`) and do not form a state machine of their own.
6. ship mode is a 16-byte request `{0x800a, 1, 0x36, 0}`, gated by `bcdev-0x13` (i.e. the `bcdev+0x30d` enable byte) and sent only when `x1 == 3`; shutdown is a **12-byte** request `{0x800a, 1, 0x37}`, sent only when `(x1 & ~2) == 1` (restart). Both hang off a reboot notifier (priority `0xff`).

## 1. Module skeleton

```asm
0000000000000000 <init_module>:                  ; .init.text
       0: paciasp
       8: stp   x29, x30, [sp, #-0x10]!
      10: adrp  x0, .data+0x68                   ; &battery_chg_driver
      14: adrp  x1, __this_module
      1c: add   x1, x1, #0x0
      20: bl    __platform_driver_register
      30: ret

0000000000000000 <cleanup_module>:               ; .exit.text
      10: adrp  x0, .data+0x68
      18: bl    platform_driver_unregister
      28: ret
```

The fields of `battery_chg_driver` (`.data:0x68`, 0xf0 B) are determined by relocations: `+0x00` probe→`battery_chg_probe.cfi_jt`, `+0x08` remove→`battery_chg_remove.cfi_jt`, `+0x28` name→`.rodata:0x755` `qti_battery_charger`, `+0x50` of_match_table→`.rodata:0x2bd8`, `+0x88` shutdown→`battery_chg_shutdown.cfi_jt`.

## 2. `battery_chg_probe` (0x754, 0x950 B)

### 2.1 Entry and bcdev allocation

```asm
     754: paciasp
     758: sub   sp, sp, #0xc0
     780: add   x19, x0, #0x10          ; dev = platform_device+0x10
     784: adrp  x1, .rodata+0x1e7f      ; "battery_chg_probe start\n"
     790: mov   x0, x19
     7a4: bl    _dev_err
     7a8: mov   w0, #0x32               ; 50
     7ac: bl    msleep                  ; sleep 50 ms first
     7b0: mov   w1, #0x738              ; sizeof(*bcdev) = 1848
     7b4: mov   w2, #0xdc0              ; GFP_KERNEL
     7bc: bl    devm_kmalloc
     7c0: cbz   x0, 0xaf4               ; failure -> -ENOMEM
     7c4: adrp  x8, .rodata+0x2d68      ; battery_prop_map
     7cc: str   x8, [x0, #0x150]
     7d0: mov   x8, #0x19               ; 25 entries
     7d4: movk  x8, #0x30, lsl #32      ; GET 0x30
     7d8: str   x8, [x0, #0x160]
     7dc: mov   w8, #0x31               ; SET 0x31
```

### 2.2 Key bcdev fields (cross-determined from probe's `str` offsets and the callbacks)

| Offset | Contents | First written at |
|---|---|---|
| `+0x00` | `dev` | `0xabc` |
| `+0x08` | `class` (`qcom-battery`) | the second argument of `__class_register` before `0xe34`, `.bss:0x18`; confirmed by `class_unregister(bcdev+0x8)` in `remove` |
| `+0xa0` | `pmic_glink_client *` | `0xad8` |
| `+0xa8` | `rw_lock` (mutex) | `0x924` `__mutex_init` |
| `+0xd8` | `completion wait` (per-request completion) | cleared at `0x6dc`, completed at `0x2468` |
| `+0xf8` / `+0x118` | the other two completions (firmware/VDM waiters) | `0x22ec` / `0x22cc` |
| `+0x140` | `debug_board_buf` (128 B) | read at `0x21d4`, allocated by probe |
| `+0x150/0x158/0x160/0x164/0x168` | battery `{map, copy, 25, GET 0x30, SET 0x31}` | `0x7c4–0x7e4` |
| `+0x188/0x190/0x198/0x19c/0x1a0` | usb `{map, copy, 13, GET 0x32, SET 0x33}` | from `0x80c` |
| `+0x1c0/0x1c8/0x1d0/0x1d4/0x1d8` | wireless `{map, copy, 7, GET 0x34, SET 0x35}` | from `0x870` |
| `+0x1f8/0x200/0x208/0x20c/0x210` | xiaomi `{map, copy, 187, GET 0x50, SET 0x51}` | from `0x8c8` |
| `+0x218` | `debugfs_root` | the result of `debugfs_create_dir` at `0xe68`; confirmed by `debugfs_remove(bcdev+0x218)` in `remove` |
| `+0x228` | `wireless_fw_name` (string) | `0xb74` `of_property_read_string` |
| `+0x23c` | `shutdown_voltage` (u32 array) | `0xb98` |
| `+0x240` | `state` (1 = up) | pre-set to 1 at `0xab8`, written by state_cb at `0x2744` |
| `+0x248` | `subsys_up_work` (delayed_work) | from `0x98c` |
| `+0x278` | `update_usb_type_work` | same as above |
| `+0x2a8` | `check_status_work` | same as above |
| `+0x30c` / `+0x30e` | `block_tx` / `is_not_debug_board` gate bytes | `0xea8` debugfs bool / `0x2234` strcmp |
| `+0x30f` | wireless firmware upgrade go-ahead flag (the `0x40` reply sets it to 1; `wireless_fw_update` clears it and then polls) | `0x4130` / `0x22c4` / `0x4178` |
| `+0x314` | wireless firmware version / upgrade elapsed ms (written by the `0x44` reply, read by debugfs) | `0x230c` / `0x44d4` |
| `+0x320` / `+0x338` | `reboot_notifier` (ship_mode / shutdown), priority `0xff` | `0xb54` / `0xb70` |
| `+0x358` / `+0x35c` | current limit / usb current limit (with dirty flags) | `0x121c` / `0x1274` |
| `+0x618` | client registered flag | `0xb34` `strb w23,[x20,#0x618]` |
| `+0x620` / `+0x628` | `0x51` bulk data buffers (32 B / 16 B) | `0x2324` |

### 2.3 pmic_glink registration (`0xa90–0xb40`)

```asm
     a90: adrp  x9, .rodata+0x259a        ; "battery_charger"
     a94: adrp  x10, battery_chg_callback.cfi_jt
     a98: adrp  x11, battery_chg_state_cb.cfi_jt
     a9c: mov   w23, #0x1
     aa0: mov   w8, #0x800a               ; client id
     ab0: add   x1, sp, #0x8
     ab4: mov   x0, x19
     ab8: str   w23, [x20, #0x240]        ; bcdev->state = 1
     abc: str   x19, [x20]                ; bcdev->dev = dev
     ac0: str   w8, [sp, #0x10]           ; client.id = 0x800a
     ac4: str   x9, [sp, #0x8]            ; client.name = "battery_charger"
     ac8: stp   x20, x10, [sp, #0x18]     ; priv, msg_cb
     acc: str   x11, [sp, #0x28]          ; state_cb
     ad0: bl    pmic_glink_register_client
     ad4: cmn   x0, #0xfff
     ad8: str   x0, [x20, #0xa0]
     adc: b.lo  0xb34                     ; success
     ae4: cmn   w25, #0x205               ; == -517 ?
     aec: mov   w25, #-0x205              ; pass EPROBE_DEFER through
     af4: mov   w25, #-0xc                ; anything else -> -ENOMEM
     b34: strb  w23, [x20, #0x618]        ; mark "registered"
     b38: add   x23, x20, #0x320          ; reboot_notifier #1
```

### 2.4 The remaining registration steps (in address order)

| Address | Action | Arguments/strings |
|---|---|---|
| `0xb74` | `of_property_read_string` | `qcom,wireless-fw-name` → `bcdev+0x228` |
| `0xb98` | `of_property_read_variable_u32_array` | `qcom,shutdown-voltage` → `bcdev+0x23c` |
| `0xbc0` | `of_property_count_elems_of_size` | `qcom,thermal-mitigation` |
| `0xc04` | `devm_power_supply_register` | `batt_psy_desc` (`.rodata:0x3188`, name `battery`) |
| `0xc98` | `thermal_zone_device_register` | `.data:0x250` `psy_tzd_ops` |
| `0xcb0` | `devm_power_supply_register` | `usb_psy_desc` (`.data:0x198`, name `usb`) |
| `0xcf4` | `of_property_read_variable_u32_array` | `qcom,thermal-mitigation` (on failure prints `.rodata:0xa5d`, %s=`battery_chg_parse_dt`) |
| `0xd40` | `devm_power_supply_register` | `wls_psy_desc` (`.rodata:0x31f0`, name `wireless`) |
| `0xd84/0xd8c` | `pmic_glink_unregister_client` / `unregister_reboot_notifier`×2 | error path |
| `0xdbc/0xddc/0xdfc` | `of_find_property` | `mi,support-2s-charging`, `mi,support-dual-panel`, `mi,support-soc-update` |
| `0xe34` | `__class_register` | `.data:0x158` groups, class name `.rodata:0x130a` `qcom-battery` |
| `0xe68` | `debugfs_create_dir` | `.rodata:0x259a` `battery_charger` (on failure `.rodata:0x584`, %s=`battery_chg_add_debugfs`) |
| `0xea8` | `debugfs_create_bool` | `.rodata:0x4d9` `block_tx` → `bcdev+0x30c` |
| `0xf08` | `battery_chg_write` | enable notification (on failure `.rodata:0x1a45`, %s=`battery_chg_notify_enable`) |
| `0xf34` | `device_init_wakeup(dev, true)` | — |
| `0xf48/0xf5c` | `queue_work_on` / `queue_delayed_work_on` | queues subsys_up / check_status |
| `0xf8c` | `queue_work` (blank state) | `notify_blankstate_changed_work` |
| `0xfb4` | `queue_work` (panel) | `qti_battery_register_panel_notifier_work` (there is also the sec version) |

The registration order is worth noting: **the pmic_glink client is registered first, then power_supply**, yet `bcdev->state` is set to 1 before either — so `battery_chg_write` can already be called before psy registration completes (debugfs/notify paths).

## 3. `battery_chg_write` (0x688, 0xc8 B) — the only exit

```asm
     688: paciasp
     690: stp   x29, x30, [sp, #-0x30]!
     6a0: add   x8, x0, #0x240
     6a4: ldar  w8, [x8]                  ; bcdev->state
     6a8: cbz   w8, 0x6c8                 ; state==0 -> return 0 directly
     6ac: ldrb  w8, [x0, #0x30e]           ; is_not_debug_board
     6bc: cbz   w8, 0x6d0
     6c0: ldrb  w8, [x20, #0x30c]          ; block_tx
     6c4: cbz   w8, 0x6d0
     6c8: mov   w21, wzr                   ; both gates non-zero -> return 0 (silently dropped)
     6d0: add   x19, x20, #0xa8
     6d8: bl    mutex_lock                  ; R_AARCH64_CALL26 mutex_lock
     6dc: str   wzr, [x20, #0xd8]!         ; clear completion
     6e0: ldur  x0, [x20, #-0x38]          ; client = bcdev+0xa0
     6e4: mov   w2, w21                    ; len
     6e8: mov   x1, x22                    ; data
     6ec: bl    pmic_glink_write           ; R_AARCH64_CALL26 pmic_glink_write
     6f0: mov   w21, w0
     6f4: cbnz  w0, 0x708                 ; do not wait if the send failed
     6f8: mov   w1, #0xfa                  ; 250 jiffies
     700: bl    wait_for_completion_timeout
     704: cbz   w0, 0x72c                 ; timeout
     708: mov   x0, x19
     70c: bl    mutex_unlock
     710: mov   w0, w21
     728: ret
     72c: adrp  x0, .rodata+0xe75          ; "BATTERY_CHG: %s: Error, timed out sending message\n"
     730: adrp  x1, .rodata+0x1c26          ; "battery_chg_write"
     73c: bl    printk
     748: mov   w21, #-0x6e                ; -110 = -ETIMEDOUT
     74c: b     0x710
```

Key points: `state` is read with `ldar` (acquire), forming a lock-free state machine with the `str` in `state_cb`; when `0x30e` (not Debug_Board) and `0x30c` (block_tx) are both 1 the message is **silently dropped** and 0 is returned (the caller believes it succeeded).

## 4. `battery_chg_callback` (0x211c, 0x614 B) — rx dispatch

### 4.1 Header and jump table

```asm
    211c: paciasp
    2128: stp   x20, x19, [sp, #0x10]
    2130: ldrb  w8, [x0, #0x618]          ; registered?
    2134: cbz   w8, 0x2470                ; no -> return 0
    2138: ldr   w8, [x1, #0x8]            ; opcode = data+0x8
    2140: sub   w9, w8, #0x4
    2144: cmp   w9, #0x4d                 ; 4 .. 0x51
    2148: b.hi  0x24a8                    ; out of range -> Unknown opcode
    214c: adrp  x10, .rodata+0x9          ; 78-byte table
    2154: adr   x11, 0x2168
    2158: ldrb  w12, [x10, x9]
    215c: add   x11, x11, x12, lsl #2
    2164: br    x11                       ; target = 0x2168 + byte*4
```

### 4.2 The jump table entry by entry (`.rodata+0x9`, 78 bytes, value = the target's multiple of 4 bytes relative to `0x2168`)

| opcode | Table byte | Target | Behaviour |
|---|---|---|---|
| `0x04` | 191 | `0x2464` | complete |
| `0x05–0x2f` | 208 | `0x24a8` | unknown opcode error |
| `0x30` | 24 | `0x21c8` | receives the 144 B board name |
| `0x31` | 0 | `0x2168` | SET reply (checks length/rc) |
| `0x32` | 53 | `0x223c` | usb prop → cache |
| `0x33` | 0 | `0x2168` | SET reply |
| `0x34` | 67 | `0x2274` | wireless prop → cache |
| `0x35` | 0 | `0x2168` | SET reply |
| `0x36` | 191 | `0x2464` | complete |
| `0x37` | 191 | `0x2464` | complete |
| `0x38–0x3f` | 208 | `0x24a8` | unknown |
| `0x40` | 81 | `0x22ac` | `bcdev+0x30f = (data+0xc==1)` |
| `0x41` | 208 | `0x24a8` | unrecognised (**this opcode is send-only**: `wireless_fw_update` pushes firmware chunks with a direct `pmic_glink_write`, 144 B) |
| `0x42` | 89 | `0x22cc` | `complete(bcdev+0x118)` |
| `0x43` | 97 | `0x22ec` | `complete(bcdev+0xf8)` |
| `0x44` | 105 | `0x230c` | `bcdev+0x314 = data+0xc` |
| `0x45`/`0x46` | 208 | `0x24a8` | unknown |
| `0x47` | 191 | `0x2464` | complete |
| `0x48` | 208 | `0x24a8` | **unrecognised**: prints `Unknown opcode: %u.`, does not complete (`0x47` is the one that only completes) |
| `0x49`/`0x4a`–`0x4f` | 208 | `0x24a8` | unknown |
| `0x50` | 111 | `0x2324` | xiaomi GET reply: 52 B→copy 32 B to `+0x620`, 32 B→copy 16 B to `+0x628`, 116 B→copy 96 B to `+0x1f0` |
| `0x51` | 0 | `0x2168` | xiaomi SET reply (generic ack) |

The table is padded with `0` at the end (no valid entry after `0x51`). The `0x2168` (SET reply) branch:

```asm
    2168: bti   j
    216c: cmp   x2, #0x18                 ; len == 24 ?
    2170: b.eq  0x21a0                    ; -> check rc
    2174: cmp   x2, #0x20                 ; len == 32 ?
    2178: b.eq  0x2464                    ; -> complete only
    217c: cmp   x2, #0x34                 ; len == 52 ?
    2180: b.eq  0x2464
    2184: adrp  x0, .rodata+0xa1c          ; "Incorrect response length %zu for opcode %#x"
```

### 4.3 Generic tail

```asm
    2464: bti   j
    2468: add   x0, x19, #0xd8            ; &bcdev->wait
    246c: bl    complete
    2470: bti   j
    2474: ldp   x20, x19, [sp, #0x10]
    2478: mov   w0, wzr                   ; always returns 0
    2488: ret
```

`complete` is **unconditional**: any recognised message (or one that falls to the default branch) wakes the `battery_chg_write` waiter. The default branch (`0x24a8`) prints `.rodata:0xa1c`/`.rodata:0x24b0` first and then falls through to `0x2464`, so an "unknown opcode" response releases the wait as well.

## 5. State machine

### 5.1 `battery_chg_state_cb` (0x2730): GLINK state → queue work

```asm
    2730: paciasp
    2740: cmp   w1, #0x1                  ; state == 1 (UP)
    2744: str   w1, [x0, #0x240]          ; bcdev->state = state
    2748: b.ne  0x2760
    274c: adrp  x8, system_wq
    2754: add   x2, x0, #0x248            ; &bcdev->subsys_up_work
    2758: mov   w0, #0x20                 ; WORK_CPU_UNBOUND
    275c: bl    queue_work_on
    2760: ret
```

### 5.2 `battery_chg_subsys_up_work` (0x11b0): 4 initialisation requests

```asm
    11b0: paciasp
    11d4: sub   x19, x0, #0x248           ; work → bcdev
    11d8: mov   x9, #0x800a
    11dc: movk  x9, #0x2, lsl #32          ; {owner=0x800a, type=2}
    11e0: mov   w10, #0x4                  ; opcode 4
    11e4: add   x1, sp, #0x8               ; buf
    11e8: mov   w2, #0x1c                  ; len 28
    11f4: stur  xzr, [sp, #0x1c]
    11f8: stur  xzr, [sp, #0x14]
    11fc: str   x9, [sp, #0x8]             ; +0x00/=0x800a, +0x04=2
    1200: str   w10, [sp, #0x10]           ; +0x08 = 4
    1204: bl    battery_chg_write
    1208: tbnz  w0, #0x1f, 0x1338          ; negative -> error path
    120c: mov   w0, #0xc8                  ; 200
    1210: bl    msleep                     ; settle 200 ms
```

Then the other three (`0x121c–0x12fc`):

| # | Condition | Message | Purpose |
|---|---|---|---|
| 2 | `bcdev+0x358 != 0` | `{0x800a,1,0x31,0,0x0a,value}` (24 B) | SET battery prop 10 (current limit), clears the dirty flag on success |
| 3 | `bcdev+0x35c != 0` | `{0x800a,1,0x32,0,0x07,0}` (24 B) | GET usb prop 7 (USB type) |
| 4 | `usb_prop_cache[7] ∈ {6,1}` | `{0x800a,1,0x33,0,0x05,±value}` (24 B) | SET usb prop 5 (current limit), value taken from `csneg w21,w21,wzr,ge` |

### 5.3 `battery_chg_update_usb_type_work` (0x1408)

`sub x19,x0,#0x278` recovers bcdev, sends `{0x800a,1,0x51,0,0x07,0}` (24 B, SET xiaomi prop 7), then reads `usb_prop_cache[7]` (`[bcdev+0x190]+0x1c`) and branches on the value 4/5/6/7/8/9 to update `usb_type`, finishing with `queue_work`/`complete`.

### 5.4 `battery_chg_check_status_work` (0x156c) and `chg_type/ffc/pd_verifed`

The call sequence of `0x156c` (0x1f8 B) is `battery_chg_write`×4 + `printk`×3 + `msleep`: a periodic status refresh (4 GETs). `chg_type`, `ffc` and `pd_verifed` appear only in debug format strings:

- `.rodata:0x400`: `BATTERY_CHG: %s: chg_type= %s tl:= %d  ffc:= %d, pd_verifed:= %d, FG_VENDOR_ID:= %d`
- `.rodata:0x904`: `BATTERY_CHG: %s: chg_type=%s tl:=%d  ffc:=%d, pd_verifed:=%d`
- `.rodata:0x2155`: the debugfs attribute name `pd_verifed` (`pd_verifed_show/store` 0x6144/0x61f4)

There is **no** independent `chg_type/ffc/pd_verified` state machine: these values are read straight out of `bcdev->*_prop_cache[]`/local fields by `battery_psy_get_prop` and returned as-is; state advances through the `0x40/0x42/0x43/0x44` notifications and the periodic polling of `battery_chg_check_status_work`.

## 6. ship mode / shutdown

`battery_chg_ship_mode` (0x2770, 0xc0 B) — the reboot notifier callback:

```asm
    2770: paciasp
    2794: ldurb w8, [x0, #-0x13]          ; notifier is at bcdev+0x320, so -0x13 = bcdev+0x30d
    2798: cbz   w8, 0x27b4                 ; not enabled -> return 0
    279c: mov   x8, #0x800a
    27a0: movk  x8, #0x1, lsl #32          ; {owner=0x800a, type=1}
    27a4: mov   w9, #0x36                  ; opcode 0x36
    27a8: cmp   x1, #0x3                   ; SYS_POWER_OFF?
    27ac: stp   x8, x9, [sp, #0x8]         ; 16-byte request
    27b0: b.eq  0x27e4                     ; only poweroff actually sends
    27b4: ... return 0
    27e4: sub   x19, x0, #0x320
    27e8: adrp  x0, .rodata+0x1ae          ; "BATTERY_CHG: %s: set adsp shipmode\n"
    27ec: adrp  x1, .rodata+0x24e7          ; "battery_chg_ship_mode"
    27f8: bl    printk
    27fc: add   x1, sp, #0x8
    2800: mov   w2, #0x10                  ; len 16
    2804: mov   x0, x19                    ; bcdev
    2808: bl    battery_chg_write
    280c: tbz   w0, #0x1f, 0x27b4          ; success -> return 0
    2814: adrp  x0, .rodata+0x131d          ; "Failed to write ship mode: %d\n"
    2824: bl    printk
```

Key points: a message is sent only when `x1 == 3` (poweroff); the enable bit comes from `bcdev+0x30d` (`ship_mode_en_store` 0x469c writes it); the message is fixed at `{0x800a, 1, 0x36, 0}`.

`battery_chg_shutdown` (0x2830, 0xc0 B) has the same structure (`printk` → `battery_chg_write` → `printk`); the strings involved: `.rodata:0x139` `Initiating a shutdown in 100 ms`, `.rodata:0x20c9` `Failed to write shutdown cmd to adsp: %d`, `.rodata:0xfe8` `start adsp shutdown`. Both notifiers have priority `0xff` (`bcdev+0x330`/`+0x348`), i.e. the highest priority, called first.

## 7. The debugfs / class attribute surface

probe creates the `battery_charger` directory (`.rodata:0x259a`) plus the `block_tx` bool (`.rodata:0x4d9` → `bcdev+0x30c`), and separately registers the class `qcom-battery` (`.rodata:0x130a`, 144 class_attributes).

Attribute names (the `device_attribute` names in `.rodata`, excerpt): `soh`, `resistance`, `moisture_detection_status`, `moisture_detection_en`, `wireless_boost_en`, `fake_soc`, `wireless_fw_update`, `wireless_fw_force_update`, `wireless_fw_version`, `wireless_fw_crc`, `ship_mode_en`, `restrict_chg`, `restrict_cur`, `usb_real_type`, `usb_typec_compliant`, `real_type`, `verify_digest`, `connector_temp`, `authentic`, `chip_ok`, `vbus_disable`, `request_vdm_cmd`, `current_state`, `adapter_id`, `adapter_svid`, `pd_verifed`, `pdo2`, `bq2597x_*`, `master_smb1396_*`, `slave_smb1396_*`, `smb_iin_diff`, `cc_orientation`, `input_suspend`, `fastchg_mode`, `night_charging`, `blank_status`, `screen_cctog`, `shutdown_delay`, `soc_decimal`, `quick_charge_type`, `fake_cycle`, `fake_soh`, `deltafv`, `fake_temp`, `cycle_count_diff`, `thermal_remove`, `typec_mode`, `mtbf_current`, `smart_batt`, `sport_mode`, `apdo_max`, `die_temperature`, `fg_raw_soc`, `battcont_online`, `battmoni_isc/soa`, `over_peak_flag`, `current_deviation`, `power_deviation`, `average_current`, `average_temp`, `start_learn/stop_learn/set_learn_power/get_learn_*`, `constant_power`, `remaining_time`, `referance_power`, `nvt_referance_*`, `tx_mac`, `pen_mac`, `tx_iout`, `tx_vout`, `pen_soc`, `pen_hall3/4`, `rx_cr`, `rx_cep`, `bt_state`, `wireless_chip_fw`, `wls_bin`, `rx_vout`, `rx_vrect`, `rx_iout`, `tx_adapter`, `op_mode`, `wls_die_temp`, `wlscharge_control_limit`, `wls_debug`, `wls_fw_state`, `wls_car_adapter`, `wls_tx_speed`, `wls_fc_flag`, `fg1_*` (20 entries), `power_max`, `fg_vendor`, `fg_temp_max`, `fg_time_ot`, `atest`, `last_node`.

**195 of these `_show/_store` functions** end up calling `battery_chg_write` (see 01 §0); the `wls_*`/`fg1_*`/`*_learn_*` groups mostly "read a local cache / write a local field", and only the protocol-related batch actually sends messages.

## 8. Open questions

1. ~~The 4 requests of `check_status_work` were not expanded~~ → closed one by one in `05-OPEN-QUESTIONS.md` §4: ① usb GET idx0(ONLINE) ② wls GET idx0(ONLINE) ③ either one online → battery GET idx4(CAPACITY) ④ charge ≤99% → battery GET idx7(VOLTAGE_NOW), divided by 400 and compared with the DT `qcom,shutdown-voltage`, setting `bcdev+0x6fa`.
2. For the usb_type branch mapping in `battery_chg_update_usb_type_work` (values 4/5/6/7/8/9 → `POWER_SUPPLY_USB_TYPE_*`) only the jump structure is confirmed, not each value.
3. ~~`0x40/0x42/0x43/0x44` meanings unknown~~ → closed in `05-OPEN-QUESTIONS.md` §5: `0x40` = wireless firmware handshake (`bcdev+0x30f` go-ahead flag), `0x41` = firmware chunk push (waits on `bcdev+0xf8`), `0x42` = handshake completion (`bcdev+0x118`), `0x43` = chunk completion (`bcdev+0xf8`), `0x44` = version read (`bcdev+0x314`).
4. The semantic chain of `bcdev+0x30e`: the 128 B board name from the `0x30` response is compared with `.rodata:0x1aee` `Debug_Board` → `0x30e` (1 = not Debug_Board) → used together with `0x30c` as a gate in `battery_chg_write`. Why a message must be silently dropped when "not Debug_Board and block_tx" needs confirming against xiaomi's factory-line logic.
5. The correspondence between the `x1 == 3` notifier event number in the `ship_mode` callback and `SYS_POWER_OFF` in `struct notifier_block` needs checking against the kernel version (the 5.10 enum values).

## 9. Reproduction commands

```bash
KO=/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko
llvm-objdump -dr --section=.init.text "$KO"                            # init_module
llvm-objdump -dr --section=.exit.text "$KO"                            # cleanup_module
llvm-objdump -dr --start-address=0x754  --stop-address=0x10a4 "$KO"    # probe
llvm-objdump -dr --start-address=0x688  --stop-address=0x754  "$KO"    # battery_chg_write
llvm-objdump -dr --start-address=0x211c --stop-address=0x2730 "$KO"    # the whole callback
llvm-objdump -dr --start-address=0x2730 --stop-address=0x2770 "$KO"    # state_cb
llvm-objdump -dr --start-address=0x11b0 --stop-address=0x1408 "$KO"    # subsys_up_work
llvm-objdump -dr --start-address=0x2770 --stop-address=0x2830 "$KO"    # ship_mode
llvm-objdump -dr --start-address=0x2830 --stop-address=0x28f0 "$KO"    # shutdown
llvm-objdump -s -j .rodata "$KO"                                      # strings + jump table
```
