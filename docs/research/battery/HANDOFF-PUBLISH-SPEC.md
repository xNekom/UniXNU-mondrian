# 104-byte `k60-adsp-glink-handoff` publication specification

> Audience: the Lead writing the kernel-side "publisher".
> Goal: write down "who, at what moment, with which parameters, into which property of `/chosen`, writes which
> 104 bytes" as a specification that can be copied byte by byte and accepted item by item.
> This document describes the **producer** only. Consumer semantics are in `GLINK-HANDOFF.md`, the L1 service layer in `PMIC-GLINK-SERVICE.md`.

---

## 0. Conclusion summary

1. **The property name is fixed as `k60-adsp-glink-handoff`**, written on `/chosen` (IODTPlane), and the value is
   an `OSData` of **exactly 104 bytes**. The sole authority for the name is
   `drivers/PongPower/K60BatteryConfig.h:17`; the consumption site is
   `drivers/PongPower/K60Battery.cpp:425-429`.
2. **Do not hand-write the byte content**: call `k60_handoff_build()` at
   `drivers/PongPower/K60HandoffBuild.c:33`; it validates the plan, allocates four items in SMEM and then writes
   them field by field per `K60HandoffBuild.c:67-91`. A hand-written field table will inevitably miss constant
   errors (the P-169 lesson; the landing test is `scripts/tests/test-k60-handoff-build.c:52-76`).
3. **`plan.required` must be filled with `K60AdspHandoffRequired` (=15) by the caller**.
   `plan_ok()` (`K60HandoffBuild.c:19-31`) only checks `required != 0` and does not check for 15;
   the consumer at `K60BatteryConfig.c:68` returns `K60ConfigNoOwnership` when
   `h.flags != K60AdspHandoffRequired`. **This is the easiest step to miss in this whole specification.**
4. **Publication must complete before `k60_physical_battery_start()`**. That function is inserted into
   `IOKitBSDInit()` by `patches/xnu/0602-k60-physical-battery.patch:23-35`, and
   `IOKitBSDInit()` is called by `bsd_autoconf()` (`bsd_init.c:1099`), **before**
   `vfs_mountroot()` (`bsd_init.c:869-870`). So "publish after the Data mount" does not work in this tree;
   an earlier hook has to be chosen (see §7).
5. **A successful publication ≠ a usable channel**. In `discover()` at `K60PmicGlink.cpp:57-87` the consumer
   compares the **real items** in SMEM against the lease item by item and uses SMP2P to decide remote readiness;
   any mismatch exits with `error=-21/-22/-23`. That means **ADSP must be running and SMP2P must be ready
   first**; the publisher cannot just write 104 bytes and be done (see §10).
6. **`k60_handoff_build()` does not hold the TCSR hardware mutex itself**: `acquire()`/`release()` in
   `K60Smem.c` (`:17-22`, `:28-33`) only have `dmb osh` barriers and do not write
   `0x1f4100c`. The caller must hold the lock around the call (following `lockSmem()/unlockSmem()` in
   `K60PmicGlink.cpp:38-56`), otherwise it races the ADSP side on the SMEM allocation table (see §9.2).
7. **A failure must print its own error line** and must not be skipped silently: the `blocked rc=%d` line at
   `K60Battery.cpp:432` is the consumer-side fallback, and the publisher side has to say which level failed (see §8).

---

## 1. Scope

| In scope | Out of scope |
|---|---|
| generating and publishing the 104-byte `k60-adsp-glink-handoff` | message semantics of the pmic_glink service layer (L1) |
| carving the four desc/tx/rx/smp2p items out of SMEM | how the ADSP firmware is loaded into the carveout (that is PAS1, see §3 step 1) |
| deciding when publication is allowed | the battery driver's property publication logic |
| the error-line requirements on failure | the choice of route A / route B (that is `02-GLINK-CONTRACT.md` §6.3) |

---

## 2. Inputs: the board configuration truth table

These six items must come from the board configuration (`K60BatteryConfig`) and cannot be filled in separately by
the publisher. The authoritative generator is `board_config()` at
`scripts/build-k60-physical-battery.py:105-110`, which reads from the ADT and hard-asserts at
`:103` that `ipcc size == 4096 && smem size == 0x200000 && adsp size == 0x3100000`.

| Field | True value | Evidence |
|---|---|---|
| `smem_base` | `0x80900000` | `dts/mondrian.dts:120-123` `smem_region@80900000` |
| `smem_bytes` | `0x200000` (2 MiB) | same as above; asserted by `build-k60-physical-battery.py:103` |
| `adsp_base` | `0x9fd00000` | `dts/mondrian.dts:152-155` `adsp_region@9fd00000` |
| `adsp_bytes` | `0x3100000` (49 MiB) | same as above |
| `ipcc_base` | `0xed18000` (4096 B) | `dts/mondrian.dts:142-150` `mailbox@ed18000` |
| `mutex_base` | `0x1f4100c` | `dts/mondrian.dts:125-140`: `syscon@1f40000` + `0x1000` + hwlock `3`×4 |
| `remote_pid` | `2` | `dts/mondrian.dts:163-176` `qcom,remote-pid = <2>` |
| `ipcc_client` / `ipcc_signal` | `3` / `0` | `dts/mondrian.dts:165` `mboxes = <&ipcc 0x03 0x00>` |
| `desc_item` / `tx_item` / `rx_item` | `478` / `479` / `480` | `build-k60-physical-battery.py:109` |
| `smp2p_item` | `443` (= `0x1bb`) | `dts/mondrian.dts:179-187` `qcom,smem = <0x1bb 0x1ad>` |
| `protocol` | `1` | `K60BatteryConfig.h` `K60_BATTERY_PROTOCOL_XIAOMI_MONDRIAN` |
| `charging_current_sign` | `0/1/-1` | `K60BatteryConfig.c:48` accepts only these three values |

These values are re-checked by the **hard-coded gate** at `K60BatteryConfig.c:45-49`
(`remote_pid==2 && ipcc_client==3 && ipcc_signal==0 && desc_item==478 && tx_item==479 && rx_item==480 && smp2p_item==443 && protocol==1`).
The publisher must not copy these constants; reuse the parsed `K60BatteryConfig` directly.

---

## 3. Call sequence

The publisher should be a **single orchestration function** (suggested name `k60_adsp_handoff_publish()`) that
returns `0` or a negative error code. Six steps, and the order cannot change:

| # | Action | Existing implementation | Meaning of failure |
|---|---|---|---|
| 1 | load and release the ADSP firmware (PAS1 auth + reset + per-segment INIT_IMAGE + MEM_SETUP) | `bsd/dev/pong_adsp_boot.c` (patches/xnu/0613) `k60_adsp_probe_from_handoff()` → `k60_adsp_bring_up()` | ADSP never came up, everything after is void |
| 2 | wait for the SMP2P entry `"slave-kernel"` to have `state & 2` set and `state & 1` clear | the decision logic already exists in `K60PmicGlink.cpp:88-109` `remoteReady()` | remote not ready |
| 3 | take the TCSR mutex (`mutex_base`, writing `1` marks the APSS owner) | already in `K60PmicGlink.cpp:38-56` | no lock = must not touch SMEM |
| 4 | locate the partition with `k60_smem_partition(&smem, 0, 2, &part)` | `K60Smem.c:49-71` | `K60SmemNoTable`/`NoPartition` |
| 5 | `k60_handoff_build(&smem, &part, &plan, blob)` | `K60HandoffBuild.c:33` | `-8` plan invalid / `-6` already exists / `-7` no space |
| 6 | attach `blob` (104 B) as `OSData` to `k60-adsp-glink-handoff` on `/chosen` | to be added by this specification | refuse a second publication when the property exists |

The lock from step 3 must cover steps 4–5, and `unlock` happens after step 5 returns (following the
`lockSmem() … unlockSmem()` wrapping of `k60_smem_partition` + `k60_smem_find` in
`K60PmicGlink.cpp:59-65`).

### 3.1 How to fill the 13 fields of `K60HandoffPlan`

`K60HandoffBuild.h:20-31`:

```c
typedef struct {
    uint32_t required;      /* set K60AdspHandoffRequired (=15) — see §9.1 */
    uint32_t epoch;         /* nonzero, unique to this session — see §9.4 */
    uint64_t smem_base;     /* board config smem_base */
    uint32_t smem_bytes;    /* board config smem_bytes */
    uint64_t adsp_base;     /* board config adsp_base */
    uint32_t adsp_bytes;    /* board config adsp_bytes */
    uint16_t desc_item, tx_item, rx_item, smp2p_item;  /* 478/479/480/443 */
    uint16_t remote_pid;    /* 2 */
    uint32_t desc_bytes, tx_bytes, rx_bytes, smp2p_bytes;
    uint32_t host_tx_head, host_rx_tail, remote_restart_flag;
} K60HandoffPlan;
```

| Field | Value | Source of the constraint |
|---|---|---|
| `required` | `15` | `K60HandoffBuild.c:29` only checks `!=0`; `K60BatteryConfig.c:68` requires `==15` |
| `epoch` | the unique nonzero value of this boot, **must not be reused across boots** | `K60HandoffBuild.c:22`; `K60BatteryConfig.c:68` |
| `smem_base` / `smem_bytes` | `0x80900000` / `0x200000` | `K60HandoffBuild.c:22` (≥8192); `K60BatteryConfig.c:69` (must equal the board configuration) |
| `adsp_base` / `adsp_bytes` | `0x9fd00000` / `0x3100000` | `K60HandoffBuild.c:23`; `K60BatteryConfig.c:69` |
| the four `*_item` | `478/479/480/443`, all pairwise distinct and nonzero | `K60HandoffBuild.c:50-55` |
| `desc_bytes` | **must be 32** | `K60HandoffBuild.c:24`; `K60BatteryConfig.c:77` |
| `tx_bytes` / `rx_bytes` | suggested `4096`; legal range 256–65536 and 8-aligned | `K60HandoffBuild.c:15` `ring_ok()`; `K60BatteryConfig.c:78-79` |
| `smp2p_bytes` | 20–340; suggested: take the actual size of the 443 item in SMEM | `K60HandoffBuild.c:26`; `K60PmicGlink.cpp:70` |
| `host_tx_head` / `host_rx_tail` | **must be 0** | `K60HandoffBuild.c:28`; `K60BatteryConfig.c:75` |
| `remote_restart_flag` | `≤1`, and must equal the restart bit in SMP2P | `K60HandoffBuild.c:29`; `K60PmicGlink.cpp:95` |

Why `tx_bytes=rx_bytes=4096`: the `.ko`'s largest single frame is 220 B (`wls_debug_store`), a 0x41 fragment frame
is 144 B, and a 0x30 receives 144 B; 4096 leaves an 18× margin and matches the verified value in
`scripts/tests/test-k60-handoff-build.c:37`. Note that the AP-side GLINK intent is `256 B × 4`
(`K60PmicGlink.cpp:84`); ring size and intent size are unrelated.

---

## 4. The 104-byte truth table

The byte-by-byte source is `K60HandoffBuild.c:67-91`; **this table is the code, not a derivation**:

| offset | Width | Value | Writing line |
|---|---|---|---|
| `+0` | u32 | `0x4842364b` (`K60_HANDOFF_MAGIC`, ASCII "K6BH") | `K60HandoffBuild.c:67` |
| `+4` | u32 | `1` (`K60_HANDOFF_VERSION`) | `:68` |
| `+8` | u32 | `104` (`K60_HANDOFF_BYTES`, must equal the actual length) | `:69` |
| `+12` | u32 | `plan->required` = **15** | `:70` |
| `+16` | u32 | low 32 bits of `plan->epoch` | `:71` |
| `+20` | u32 | `0` (high half of epoch) | `:72` |
| `+24` | u64 | `plan->smem_base` | `:73` |
| `+32` | u32 | `plan->smem_bytes` | `:74` |
| `+36` | u32 | `0` | `:75` |
| `+40` | u64 | `plan->adsp_base` | `:76` |
| `+48` | u32 | `plan->adsp_bytes` | `:77` |
| `+52` | u32 | `0` | `:78` |
| `+56` | u32 | `offsets[0]` (offset of the desc item inside SMEM) | `:79` |
| `+60` | u32 | `plan->desc_bytes` = 32 | `:80` |
| `+64` | u32 | `offsets[1]` (tx ring offset) | `:81` |
| `+68` | u32 | `plan->tx_bytes` | `:82` |
| `+72` | u32 | `offsets[2]` (rx ring offset) | `:83` |
| `+76` | u32 | `plan->rx_bytes` | `:84` |
| `+80` | u32 | `plan->host_tx_head` = 0 | `:85` |
| `+84` | u32 | `plan->host_rx_tail` = 0 | `:86` |
| `+88` | u32 | `plan->remote_pid` = 2 | `:87` |
| `+92` | u32 | `plan->smp2p_item` = 443 | `:88` |
| `+96` | u32 | `plan->remote_restart_flag` | `:89` |
| `+100` | u32 | `0` (reserved; the consumer requires it to be 0) | `:90` |

On `offsets[0..2]`: `k60_smem_alloc()` returns the absolute offset **already offset by the partition offset and
the entry header** (`K60Smem.c:148` `*offset = p->offset + at + ENTRY;`), so writing it straight into
`+56/+64/+72` gives the value the consumer wants; **do not add `smem_base` again and do not subtract
`PART_HEADER`**.

---

## 5. Field by field against the consumer's read order

The consumer is `k60_adsp_handoff_parse()` at `drivers/PongPower/K60BatteryConfig.c:54-87`. The left column below
is where it actually reads, the right column is the write position from §4 — **they must line up one to one**
(P-169 came from a self-made field table that was misaligned with this).

| Consumer read (line) | Field | §4 offset | Gate |
|---|---|---|---|
| `K60BatteryConfig.c:56` `le32(p)` | magic | `+0` | `!= 0x4842364b` → `BadEncoding` |
| `:56` `le32(p+4)` | version | `+4` | `!= 1` → `BadEncoding` |
| `:56` `le32(p+8)` | bytes | `+8` | `!= actual length` → `BadEncoding` |
| `:57` `le32(p+100)` | reserved | `+100` | nonzero → `BadEncoding` |
| `:60` `le32(p+12)` | flags | `+12` | `:68` `!= 15` → `NoOwnership` |
| `:60` `le64(p+16)` | epoch | `+16..+23` | `:68` `== 0` → `NoOwnership` |
| `:61` `le64(p+24)` | smem_base | `+24` | `:69` must == board configuration |
| `:61` `le64(p+32)` | smem_bytes | `+32` | same as above |
| `:62` `le64(p+40)` | adsp_base | `+40` | same as above |
| `:62` `le64(p+48)` | adsp_bytes | `+48` | same as above |
| `:63` `le32(p+56)` | desc_offset | `+56` | `:77` 8-aligned + `fits` |
| `:63` `le32(p+60)` | desc_bytes | `+60` | `:77` must == 32 |
| `:64` `le32(p+64)` | tx_offset | `+64` | `:78` 8-aligned + `fits` |
| `:64` `le32(p+68)` | tx_bytes | `+68` | `:78` 256–65536 and 8-aligned |
| `:65` `le32(p+72)` | rx_offset | `+72` | `:79` 8-aligned + `fits` |
| `:65` `le32(p+76)` | rx_bytes | `+76` | `:79` 256–65536 and 8-aligned |
| `:66` `le32(p+80)` | host_tx_head | `+80` | `:75` must be 0 |
| `:66` `le32(p+84)` | host_rx_tail | `+84` | `:75` must be 0 |
| `:67` `le32(p+96)` | remote_restart_flag | `+96` | `:75` `>1` → `WrongEpoch` |
| **`:71` `le32(p+88)`** | remote_pid | `+88` | must == `c->remote_pid` (2) |
| **`:71` `le32(p+92)`** | smp2p_item | `+92` | must == `c->smp2p_item` (443) |

Note the last two rows: `remote_pid` and `smp2p_item` are **not** in the `K60AdspGlinkHandoff` struct
(`K60BatteryConfig.h:48-54` has no such fields); the consumer reads the raw bytes at `:71` and compares them.
So "not in the struct" does not mean "does not have to be written" — they are mandatory.

---

## 6. The publication action

| Item | Value |
|---|---|
| Node | `/chosen`, `gIODTPlane` |
| Property name | `k60-adsp-glink-handoff` (`K60BatteryConfig.h:17` `K60_ADSP_HANDOFF_PROPERTY`) |
| Value type | `OSData`, length **exactly 104** |
| Reader | `K60Battery.cpp:425-426` `IORegistryEntry::fromPath("/chosen", gIODTPlane)` + `getProperty(...)` |
| Second publication | **refused**. When a property of that name exists, print an error and return nonzero; do not overwrite |

An existing precedent to copy: `patches/wifi/0001-drivers-PongWifi-vendor-zizhan-087416a.patch:1907`
`auto chosen=IORegistryEntry::fromPath("/chosen",gIODTPlane); if(chosen){chosen->setProperty("mac-address-wifi0",st.mac,6); chosen->release();}`.

Acceptance assertions (self-check right after publishing; do not wait for the consumer to complain):

```
length == 104
le32(blob+0)  == 0x4842364b
le32(blob+4)  == 1
le32(blob+8)  == 104
le32(blob+12) == 15
le32(blob+100)== 0
```

These five are exactly the first gate at `K60BatteryConfig.c:56-58`. The cheapest approach is to call
`k60_adsp_handoff_parse(blob, 104, &config, &handoff)` once before publishing and require `K60ConfigOk` —
self-produce, self-check, the same as `scripts/tests/test-k60-handoff-build.c:118-134`.

---

## 7. Timing: must precede the battery start inside `IOKitBSDInit()`

### 7.1 Existing insertion points

| Hook | Location | What it calls |
|---|---|---|
| `bsd_autoconf()` | `bsd_init.c:1082-1100`: `kminit()` → pseudo_inits → `return IOKitBSDInit();` (`:1099`) | — |
| `IOKitBSDInit()` | `patches/xnu/0602-k60-physical-battery.patch:23-35`, immediately after `IOService::publishResource("IOBSD")` | `k60_physical_battery_start()` (consumer) |
| `bsd_init()` | `bsd_init.c:869-870` `vfs_mountroot()`, `:1028-1033` `mountroot_post_hook()` | — |
| `kern_exec.c` | `patches/xnu/0614-k60-adsp-call-site.patch:6-13`, after `k60_data_mounted = 1` | `k60_adsp_probe_from_handoff()` (ADSP load) |

The call order is `bsd_autoconf()` → `IOKitBSDInit()` → … → `vfs_mountroot()` → … → Data mount → `kern_exec`.
Therefore:

- **the consumer (`k60_physical_battery_start`) runs far earlier than the ADSP load in `kern_exec`**;
- that is, the current 0614 insertion point is **too late** for the battery line and only serves the audio line;
- boot as things stand and battery runs before ADSP is loaded; even with a blob in `/chosen`,
  `discover()`'s `remoteReady()` necessarily fails (`K60PmicGlink.cpp:73` `error=-22`).

### 7.2 The required order

```
bsd_autoconf()
  └─ kminit()
  └─ pseudo_inits
  └─ k60_adsp_handoff_publish()          ← new: load ADSP + wait for SMP2P + allocate + publish
  └─ IOKitBSDInit()
        └─ publishResource("IOBSD")
        └─ k60_physical_battery_start()  ← existing consumer; the blob is in place and ADSP is ready by now
```

That is: **add a new patch (suggested number 0617) that inserts `k60_adsp_handoff_publish()` before
`return IOKitBSDInit();` in `bsd_autoconf()`** (one line above `bsd_init.c:1099`). Do not insert it in
`kern_exec`; that timing is useless for the battery line.

### 7.3 Why "publish early, load later" does not work

`k60_adsp_handoff_parse()` only validates bytes and does not look at SMP2P, so "publishing early" passes parsing
by itself. But `k60_physical_battery_start()` immediately follows with `new K60Battery` → `begin()` →
`transport.open()` → `discover()`, which requires `remoteReady()`. So publication and ADSP readiness **must be
completed in order inside one function** and cannot be split across two points in time.

---

## 8. Failure handling: one separate error line per level

Silent returns are not allowed. The consumer's `K60Battery.cpp:432` only says `blocked rc=%d` for "blob
missing/invalid" and cannot tell whether PAS1 did not come up, SMEM has no table, or the allocation had no space.

| Failure level | Return | Must print (suggested wording) |
|---|---|---|
| Step 1 PAS1 load | `-1` | `K60Handoff: PAS1 bring-up failed; no lease published` |
| Step 2 SMP2P not ready (timeout) | `-2` | `K60Handoff: SMP2P slave-kernel not ready after %u ms; no lease published` |
| Step 3 TCSR mutex not acquired | `-3` | `K60Handoff: TCSR mutex timeout; refusing to touch the SMEM allocator` |
| Step 4 no SMEM table/no partition | `K60SmemNoTable`/`NoPartition` | `K60Handoff: SMEM table/partition unavailable rc=%d` |
| Step 5 `k60_handoff_build` failure | its return value | `K60Handoff: build failed rc=%d (plan rejected / no space / duplicate item)` |
| Step 6 property already exists | `-4` | `K60Handoff: /chosen already carries k60-adsp-glink-handoff; refusing to overwrite` |
| Step 6 self-check failure | `-5` | `K60Handoff: self-check rejected the blob rc=%d; not published` |

These seven lines are **greppable acceptance points**: whichever one appears in the boot log points straight at
its level.

---

## 9. The six pitfalls that must be avoided

### 9.1 Fill `required` with 15, not "anything nonzero"

The condition at `K60HandoffBuild.c:29` rejects only when `p->required == 0u`. Filling `1`, `3` or `7` all pass
`plan_ok()`, but the consumer at `K60BatteryConfig.c:68` requires `h.flags != K60AdspHandoffRequired`,
and `K60AdspHandoffRequired` is `15u` (`K60BatteryConfig.h:31-37`, all four bits set).
The symptom: publication succeeds, the boot log shows nothing unusual, and battery stays `blocked rc=-4` forever.
**Landing test**: `scripts/tests/test-k60-handoff-build.c:56` already asserts `{12, 0xfu, ...}`.

### 9.2 `k60_handoff_build()` does not hold the lock

`acquire()` at `K60Smem.c:17-22` and `release()` at `:28-33` only have `dmb osh` and do **not** write
`0x1f4100c`. The real TCSR mutex is `lockSmem()` at `K60PmicGlink.cpp:38-49`
(`*mutex = 1` + `dsb sy` + `dmb osh`, 1000 µs timeout).
The SMEM allocation table is shared between APSS and ADSP, so the publisher must hold the lock around the whole
`k60_handoff_build()`.

### 9.3 The `K60SmemExists` fallback must check the content; do not assume "already ready"

At `K60HandoffBuild.c:59-63`, when `k60_smem_alloc` returns `K60SmemExists` it falls back to
`k60_smem_find` and reuses the existing item. That is **correct** for `smp2p_item=443` (443 is an item
Android/ADSP creates anyway), but risky for `desc/tx/rx = 478/479/480`: if the rings left by the previous
Android boot are still there, the old rings get reused while `host_tx_head`/`host_rx_tail` have already been
written as 0. The consumer then checks `desc[1] != lease.host_tx_head` (i.e. `desc[1] != 0`) at
`K60PmicGlink.cpp:78` and exits with `error=-23` when it does not match.

**Requirement**: after `k60_handoff_build()` returns, the publisher must check the 32 bytes at `desc_offset`
for all-zero; if they are not, print the step-5 error from §8 and **do not publish** (better to have no battery
this boot than to fake a takeover).

### 9.4 `epoch` must differ on every boot

`K60HandoffBuild.c:22` only wants nonzero, and the consumer `K60BatteryConfig.c:68` only wants nonzero.
Semantically, though, it identifies "this session": `K60PmicGlink.cpp:128` logs it,
`K60BatterySmoke.c:94` requires `epoch > 0`, and `K60Battery.cpp:318` says
"platform owner must supply a new authenticated session" on a channel timeout.
Suggested value: the boot time in seconds, something like `(uint32_t)clock_get_system_microtime()`,
or a boot counter passed in from UEFI. **Do not use a constant**, otherwise old and new sessions cannot be told
apart across boots.

### 9.5 `remote_restart_flag` must match the bit in SMP2P

The consumer at `K60PmicGlink.cpp:95` gives `error=-22` when
`(remoteState[4] & 1) != lease.remote_restart_flag`. So before publishing the publisher **must** read the SMP2P
entry once (`remoteState[4] & 1` at `smem + smp2p_offset`) and put that same value into
`plan.remote_restart_flag`. Filling 0 or 1 at random has a fifty-fifty chance of failing the boot — this is the
most hidden one.

### 9.6 `+88/+92` are not struct fields but must still be right

See the last two rows of §5. `K60AdspGlinkHandoff` (`K60BatteryConfig.h:48-54`) has no
`remote_pid`/`smp2p_item`, so it is easy to assume they need not be written. In fact `K60BatteryConfig.c:71`
reads the raw bytes and compares them against the board configuration. The good news is that
`k60_handoff_build()` already writes them for you (`:87-88`), so as long as `plan.remote_pid`
and `plan.smp2p_item` carry the board's real values it cannot go wrong.

---

## 10. A successful publication ≠ a usable channel: the second check in `discover()`

`K60PmicGlink.cpp:57-87` in `open()` does "validate the lease against the real SMEM items", item by item:

| Line | Check | Failure code |
|---|---|---|
| `:59` | `lockSmem()` acquires the TCSR mutex | `-20` |
| `:60` | `k60_smem_partition(&smem, 0, remote_pid, &part)` | SMEM error code |
| `:61-64` | `k60_smem_find` for each of the four items | SMEM error code |
| `:67-70` | `offsets[0..2]/sizes[0..2]` must **equal item by item** the lease's `desc/tx/rx`; the smp2p offset is 4-aligned with size 20–340 | `-21` |
| `:71-73` | `remoteReady()`: magic `0x504d5324`, `(state[1]&255)==1`, `state[2]==remote_pid`, item name `"slave-kernel"`, `state&2 && !(state&1)` | `-22` |
| `:78` | `desc[1] == lease.host_tx_head` and `desc[2] == lease.host_rx_tail` (both should be 0) | `-23` |
| `:84` | `qcom_glink_channel(&native, "PMIC_RTR_ADSP_APPS", 256, 4, …)` creates the channel | `-24` |

The item-by-item equality at `:67-70` is the crux: **the three offsets in the lease must be the offsets of real
items in SMEM**, not self-computed addresses. The offsets `k60_smem_alloc` returns satisfy this by construction;
hand-written offsets will never match.

---

## 11. Open questions

1. **Where the SMEM partition table itself comes from.** `k60_smem_partition()` (`K60Smem.c:49-71`) requires
   `TOC_MAGIC 0x434f5424`, version 1 and an item array at `smem_base + smem_bytes - 4096`.
   That table is written by the bootloader (or by the Android kernel's first boot); no code in this repository
   creates it. If SMEM is empty on a cold K60 boot, step 4 fails straight away with `K60SmemNoTable`.
   **On-device evidence is needed**: dump the 32 bytes at `0x80900000 + 0x1ff000` from UEFI or early kernel.
2. **The ADSP firmware carrier.** `k60_adsp_probe_from_handoff()` needs
   `adsp.b00..b25 + adsp.mdt` on a FAT ramdisk (`k60_fat_open` in `bsd/dev/pong_adsp_boot.c`, patches/xnu/0613),
   but `docs/engineering/BOOT-ARGS.md:278-280` records that `memdev`'s `vmd0` is a firmware virtual address XNU
   cannot read. Until that is solved, step 1 of §3 does not get through.
3. **How long SMP2P readiness takes.** When `bsd/dev/pong_adsp_boot.c` (patches/xnu/0613) returns, it only means
   the firmware is loaded and PAS is released; it does not mean ADSP has finished initialising pmic_glink. An
   upper bound has to be measured on device (suggest polling for 2 s at 20 ms intervals to start with).
4. **What `remote_restart_flag` really means.** All that is known is that it must equal
   `remoteState[4] & 1`; when ADSP flips that bit (and who clears it after a restart) is unknown. For the first
   implementation, read it just before publishing.
5. **The real value of `tx_bytes`/`rx_bytes`.** 4096 is the smallest sensible value that satisfies the
   constraints, but it has never been aligned with the stock Android ring size; if a GLINK ring fills up or
   back-pressures on device, suspect this being too small first.

---

## 12. Reproduction commands

```bash
cd /mnt/e/hackios/k60-charger

# 1) the 104-byte write order (source of the truth table)
sed -n '67,91p' drivers/PongPower/K60HandoffBuild.c

# 2) plan validation (note required only checks nonzero)
sed -n '19,31p' drivers/PongPower/K60HandoffBuild.c

# 3) the consumer's read order
sed -n '54,87p' drivers/PongPower/K60BatteryConfig.c

# 4) publication timing: bsd_autoconf → IOKitBSDInit → vfs_mountroot
grep -n "bsd_autoconf\|IOKitBSDInit\|vfs_mountroot" bsd_init.c

# 5) the two existing insertion points
sed -n '20,40p' patches/xnu/0602-k60-physical-battery.patch
sed -n '1,20p' patches/xnu/0614-k60-adsp-call-site.patch

# 6) still no producer in the tree (should be empty apart from tests and patches)
grep -rn "k60_handoff_build(" --include=*.c --include=*.cpp drivers/ bsd/ iokit/

# 7) the second check (where it can still fail after a successful publication)
sed -n '57,87p' drivers/PongPower/K60PmicGlink.cpp

# 8) host-side landing test (field-by-field assertions + fed to the real parse), expected output "TESTS OK 10"
cc -I drivers/PongPower -DK60_HOST_TEST -o /tmp/t scripts/tests/test-k60-handoff-build.c \
   drivers/PongPower/K60BatteryConfig.c && /tmp/t
```

---

## 13. Relation to the other documents

| Document | Relation |
|---|---|
| `GLINK-HANDOFF.md` | the 104-byte **consumer** contract (field-by-field validation). This document is its **producer** dual. Note that its §80-101 claim "no SMEM allocator / no PAS1 loader" is out of date: `K60Smem.c:113`, `K60AdspPas.c` and `bsd/dev/pong_adsp_boot.c` (patches/xnu/0613) are all in the tree. |
| `PMIC-GLINK-SERVICE.md` | the L1 service-layer contract (pmic_glink message semantics). This document stops at L0. |
| `docs/research/charger/02-GLINK-CONTRACT.md` | the channel name/opcode/prop map the `.ko` expects; its §6.2 already tabulates what the 104 B covers and does not cover. |
| `docs/engineering/BATTERY-INTEGRATION.md` | the integration steps for the build and macro chain (`-DXNU_K60_PHYSICAL_BATTERY`, `-force_load libK60PhysicalBattery.a`). |
| `docs/engineering/BOOT-ARGS.md` | the semantics of the two switches `k60_battery` (default 1) and `pong_adsp` (default 0). |
