# 06 — Pinning the subscription reply constants (`K60_BATTERY_NOTIFY_REPLY_TYPE` / `K60_BATTERY_NOTIFY_REPLY_BYTES`)

> Goal: pin down the two generated constants that have always been 0 in this repository, for the handoff publisher (touch agent) to use.
> Conclusion: **`TYPE = 1`, `BYTES = 16`**, with evidence from the K60 ADSP firmware's own opcode-0x04 handler, not inferred backwards from Linux's permissive ACK.
> Evidence artefacts: `/mnt/e/k60-work/firmware/adsp/adsp.b14` (3,167,652 B, sha256 `2284e98961fc542ca215a4e94c7ad00269f03d0a2651a5d7c2cf5329c8ade00d`),
> and `/mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko` (247,776 B, BuildID `e852b83c589f773d7cb09e6793ac59fd33086c58`).
> Segment 14 of the ADSP has `p_vaddr = 0x60000000`, so **file offset = link address − 0x60000000**; every ADSP address below is a link address.

## 0. Closing summary

| Constant | Pinned value | Sole basis | Consumer's acceptance condition |
| --- | --- | --- | --- |
| `K60_BATTERY_NOTIFY_REPLY_TYPE` | `1` (REQ_RESP) | ADSP `0x601559cc: memw(r2+#0x4) = #0x1` | allow-list `{1,2}` at `K60Battmgr.c:51` |
| `K60_BATTERY_NOTIFY_REPLY_BYTES` | `16` | ADSP `0x601559f0: r3 = #0x10` (total frame length) | allow-list `{12,16,24,28}` at `K60Battmgr.c:52` |

The subscription **request** stays exactly as it is: 28 B `{owner=0x800a, type=2, opcode=4, four zero words}` (`K60Battmgr.c:80-85`, `.ko 0x11d8-0x1204`).
Only the shape of the **reply** changes: 16 B, type 1, with `+0xc` being the result word (0 on success, `0x206` when an argument is missing).

## 1. Why this value has to be "pinned" and not "guessed"

Three consumers, each with a different level of strictness:

1. **The repository codec** (strictest), `drivers/PongPower/K60Battmgr.c:47-56`:
   `k60_battmgr_init()` stores the pair only when `(reply_type == 1 || reply_type == 2) && reply_bytes ∈ {12,16,24,28}`, otherwise it stays 0.
   And `k60_battmgr_channel_up()` at `:63-68` uses `b->subscribe_due = b->notify_reply_bytes != 0` to decide whether to subscribe — **a constant of 0 means never subscribing, leaving only property polling**.
   Even when subscribed, the ACK check at `:162-171` still requires `bytes == notify_reply_bytes && type == notify_reply_type`, and the four words from `+0xc` must all be 0.
2. **The generator** (old version), `qualification()` in `scripts/build-k60-physical-battery.py`: without `--notification-wire` it returns `(0, 0)`, so the header gets `0u / 0u` plus a "zero until capture" line. The result is that the whole subscription path is silently switched off in the artefact.
3. **Upstream Linux** (loosest), `drivers_power_supply_qcom_battmgr.c:1000-1011`: `payload_len = len - sizeof(struct pmic_glink_hdr)`, and anything with `payload_len >= 4` (total length ≥ 16) is accepted, `case BATTMGR_REQUEST_NOTIFICATION: battmgr->error = 0` — **it does not read type, length or payload**.
   So "it runs upstream" proves nothing about any type/length value, and the old comment in the repository's `K60Battmgr.h` — "must be measured, not inferred from Linux's loose ACK" — is right.

Since guessing is not allowed and a value is required anyway, the only legitimate direction for evidence is **asking the server**: who inside the ADSP firmware answers opcode 4, and what frame does it build.

## 2. Evidence on the ADSP firmware side (instruction by instruction)

### 2.1 The opcode dispatcher `0x60155570`

```
60155598:  r0 = add(r30,#-0x4)                 ; out param: message pointer
6015559c:  r1 = add(r30,#-0x10)                ; out param: length
601555a0:  call 0x601584f0                     ; receive one glink message
601555d8:  r2 = memw(r2+#0x0)                  ; owner
601555e0:  p0 = cmp.eq(r2,##0x800a)            ; only handle battery_charger
601555f4:  r2 = memw(r2+#0x8)                  ; opcode
601555f8:  p0 = cmp.gtu(r2,#0x51)              ; out of range -> default branch 0x60157e4c
6015560c:  r3 = memw(r2<<#0x2+##0x602bfc28)    ; 4-byte absolute-address jump table
60155610:  jumpr r3
```

Jump table @ `0x602bfc28`, first 6 entries as measured (python reading b14 directly):

| index (opcode) | Raw 4 bytes | Target |
| --- | --- | --- |
| 0 | `14561560` | `0x60155614` |
| 1 | `d0561560` | `0x601556d0` |
| 2 | `4c7e1560` | `0x60157e4c` (default) |
| 3 | `2c581560` | `0x6015582c` |
| **4** | `10591560` | **`0x60155910`** |
| 5 | `185a1560` | `0x60155a18` |

### 2.2 The opcode 4 handler `0x60155910` (the key stretch, in full)

```
60155910:  r2 = memw(r30+#-0x4)                ; in param: message
6015591c:  p0 = cmp.eq(r2,#0x0)
60155920:  if (p0) jump:nt 0x60155a14           ; empty message -> return without replying
60155928:  r2 = memw(##0x603caff8)             ; reply buffer (global)
60155940:  r0 = #0x10                          ; allocate 16 bytes only
60155944:  call 0x6014e8d0                     ; allocate
6015594c:  memw(##0x603caff8) = r0
60155980:  r2 = memw(r2+#0x10)                 ; request +0x10 -> stack r30-0x54
6015598c:  r2 = memw(r2+#0x14)                 ; request +0x14 -> stack r30-0x50
60155998:  r2 = memw(r2+#0x18)                 ; request +0x18 -> stack r30-0x4c
601559a0:  r0 = add(r30,#-0x58)                ; three-word input structure
601559a4:  call 0x6024ede0                     ; enable notification (returns result)
601559b0:  memw(r2+#0xc) = r0                  ; ★ reply +0xc = result
601559c0:  memw(r2+#0x0) = ##0x800a            ; ★ reply +0x0 = owner
601559cc:  memw(r2+#0x4) = #0x1                ; ★ reply +0x4 = type 1
601559d8:  memw(r2+#0x8) = #0x4                ; ★ reply +0x8 = opcode 4 (echo)
601559e0:  r0 = memw(##0x603cafe0)             ; glink context
601559e8:  r2 = memw(##0x603caff8)             ; buffer
601559ec:  r1 = #0x0
601559f0:  r3 = #0x10                          ; ★ total frame length 16
601559f4:  call 0x60154f80                     ; send
60155a04:  if (p0) jump:nt 0x60155a10           ; success and failure share one exit
60155a10:  jump 0x60155a14 → 0x60157e50 → 0x601584d4
```

**Four-byte raw anchors** (python reading b14 directly, offset = address − 0x60000000):

| Address | File offset | Bytes | Instruction |
| --- | --- | --- | --- |
| `0x601559a4` | `0x1559a4` | `1eca1f5a` | `call 0x6024ede0` |
| `0x601559b0` | `0x1559b0` | `03c082a1` | `memw(r2+#0xc) = r0` |
| `0x601559c0` | `0x1559c0` | `0ac0423c` | `memw(r2+#0x0) = ##0x800a` |
| `0x601559cc` | `0x1559cc` | `81c0423c` | `memw(r2+#0x4) = #0x1` |
| `0x601559d8` | `0x1559d8` | `04c1423c` | `memw(r2+#0x8) = #0x4` |
| `0x601559f0` | `0x1559f0` | `03c20078` | `r3 = #0x10` |
| `0x601559f4` | `0x1559f4` | `c6faff5b` | `call 0x60154f80` |

### 2.3 The result word: only 0 or `0x206`

`0x6024ede0` (the sub-handler specific to opcode 4):

- argument pointer is 0 → `memh(r2+#0x0) = ##0x206`, returns `0x206`;
- normal path → `memw(##0x60329ee0)` fetches the state block, `memb(r2+#0x3a8) = 1`, and the arguments `+0xc/+0x8/+0x4` are stored into the state block at `+0x2a8/+0x2a4/+0x2a0`;
- tail `6024ef08: r2 = memuh(r30-0xa)`, `6024ef14: r0 = memh(r30-0x2)` → returns 0 on success.

What this means for the repository: the ACK's `+0xc` is **not** payload, it is an error code. The check at `K60Battmgr.c:167-168` that tests the four words from `+0xc` for zero happens to separate "success" from "remote rejection": success sets `subscribed = 1`, a non-zero value records one `errors` and releases the flight.

### 2.4 The send wrapper `0x60154f80` confirms r3 is the length

```
60154f80:  allocframe(#0x20)
60154f84:  memw(r30+#-0x8) = r0                ; ctx
60154f88:  memw(r30+#-0xc) = r1                ; buf
60154f8c:  memw(r30+#-0x10) = r2
60154f90:  memw(r30+#-0x14) = r3               ; len
60154fa8:  r2 = memb(##0x603cafe4)             ; channel gate
60154fb4:  if (p0) jump:nt 0x60155058           ; gate open -> actually send
60155058:  r0 = memw(r30+#-0x8)
6015505c:  r1 = memw(r30+#-0xc)
60155060:  r2 = memw(r30+#-0x10)
60155064:  r3 = memw(r30+#-0x14)               ; pass len through unchanged
60155068:  r4 = #0x1
6015506c:  call 0x601ee0c8                     ; glink send
6015507c:  dealloc_return
```

The inner `0x601ee0c8`: `r6 = r1; r5 = r2` (buf/len), `r7 = memw(r0+#0x4c)` (the channel inside the client handle), `call 0x60007128` (mutex), then `r3:2 = combine(r7,##0x104)` and enqueue — semantically equivalent to `send(handle, buf, len)`, consistent with `r3` being the length.

The whole firmware has 52 `call 0x60154f80` sites and 49 `r3 = #0x10` literals; each handler's reply length maps one-to-one onto "12 B header + a number of payload words" (property GET 24 B, subscription reply 16 B, wireless 16 B, `0x50` 24 B and so on).

## 3. Exhaustive counter-proof: a type 2 frame with `0x800a` is never a subscription reply

A python scan of every `memw(r2+#0x0) = ##0x800a` frame-building site (each looking 16 instructions ahead):

```
total 0x800a builders: 30
type histogram: Counter({1: 27, None: 2, 2: 1})
type2 rows: [('60158884', 2, 7, None)]
```

- The **only** type=2 `0x800a` frame-building site is `0x60158884`: `+0x4 = #0x2`, `+0x8 = #0x7`, `+0xc = memub(r30-0x3)`, `r3 = #0x10` → `call 0x60154f80`.
  This is an **unsolicited notification** (opcode 7), unrelated to the subscription reply; `K60Battmgr.c:151-160` in the repository receives notifications exactly by `type==2 && bytes==16 && opcode==7`, so the two sides line up.
- The other two, which carry no type word (`0x60158ca4` opcode `0x43`, `0x60158e24` opcode `0x42`), write owner/opcode to the stack frame at `r30-0x20/-0x1c/-0x18` and are sent by another path; they are not replies.
- The notification-family frames have owner `0x800b` / `0x800c` (`0x60158660`: owner `0x800b`, type 2, opcode `0x13`, len `0x18`; `0x60158788`: owner `0x800c`, type 2, opcode `(0x16 | v<<16)`, copies 16 B, len `0x20`).
- The 22 handlers build replies in exactly the same pattern (first `+0x4 = #0x1`, then echo the opcode): `0x60155668 / 55740 / 558b8 / 559c0 / 55a7c / 55bb0 / 55c5c / 55e20 / 55f68 / 56060 / 5612c / 5620c / 56318 / 5641c / 56528 / 566d4 / 56f04 / 57434 / 57558 / 57748 / 57840 / 579bc / 57df8`.

→ **Among the outgoing frames with `owner=0x800a`, only type 1 is a reply; type 2 is used only for the opcode 7 notification.**

## 4. Four-way comparison

| Source | How it treats the opcode 4 reply | Conflicts with this pinned value? |
| --- | --- | --- |
| **K60 ADSP firmware** | builds `{0x800a, 1, 4, result}`, `r3 = 0x10` | — the source of the pinned value |
| **`qti_battery_charger_main_m81.ko`** | `battery_chg_callback` (`0x211c`) jump table index 0 → `0x2464`, only `add x0,x19,#0xd8; bl complete`, reads no type/length/payload | no conflict (zero validation, any shape wakes the waiter) |
| **Upstream Linux `qcom_battmgr`** | accepts anything with `payload_len >= 4`, `battmgr->error = 0` | no conflict (16 ≥ the 16 lower bound) |
| **ShengBattmgr reference implementation** | accepts both `type == TYPE_REQUEST || type == TYPE_NOTIFY`, checks no length | no conflict (type 1 is in the set) |
| **Repository `K60Battmgr.c`** | requires `bytes == 16 && type == 1` and everything from `+0xc` zero | matches exactly |

The .ko's zero validation is **something that has to be explained**: it shows that "the vendor driver runs" does not prove anything about type/length, because the .ko simply does not look. What really defines the wire shape is the firmware (sending) and our codec (receiving).

## 5. Why (1, 16) is the only self-consistent value

The repository codec's ACK criterion is **exact equality**, not "at least": `bytes != notify_reply_bytes` or `type != notify_reply_type` makes it `ignored++` and return immediately (`K60Battmgr.c:165-166`). And `k60_battmgr_timeout()` (`:194-200`) **immediately poisons** any unfinished flight:

```c
if (b->flight == FLIGHT_NONE) return;
b->timeouts++; b->poisoned = 1;
b->valid = b->fresh = b->completed = b->last_fresh = 0;
b->cycle_active = 0;
```

In other words: if the constant is wrong, the first subscription ACK is ignored → the subscription flight times out → the whole channel is poisoned (the protocol has no transaction id, so the only recovery is reopening the channel) → even property polling dies with it. So "try a roughly right value" is not the cautious move here, it **directly manufactures a hang**.

Candidate matrix (the firmware sends exactly one shape; everything else waits for a packet that never arrives):

| Candidate | Does the firmware send it? | Consequence |
| --- | --- | --- |
| **`(1, 16)`** | yes (`0x60155910`) | subscription succeeds, property polling begins |
| `(2, 16)` | no (a type 2 frame with `0x800a` only ever carries the opcode 7 notification) | ACK ignored → timeout → poisoned |
| `(1, 24)` / `(1, 28)` / `(1, 12)` | no | same as above |
| `(0, 0)` (old state) | —— | never subscribes, only polling remains (no hang, but notifications are lost) |

## 6. Reproduction

All three evidence runs can be repeated offline (WSL, `wsl -u root -e bash -lc '...'`):

```bash
# 1) disassemble ADSP segment 14 (a bare segment must be wrapped as ELF32 Hexagon first; see _scratch/charger-ko/wrap_hexagon.py)
python3 wrap_hexagon.py /mnt/e/k60-work/firmware/adsp/adsp.b14 /tmp/adsp_b14.elf 0x60000000
llvm-objdump -D --triple=hexagon /tmp/adsp_b14.elf > /tmp/adsp_b14.dis
sed -n '/^ *60155910:/,/^ *60155a14:/p' /tmp/adsp_b14.dis

# 2) verify the four-byte anchor + jump table
python3 -c "
import struct, hashlib
b = open('/mnt/e/k60-work/firmware/adsp/adsp.b14','rb').read()
print(len(b), hashlib.sha256(b).hexdigest())
for va in (0x601559c0,0x601559cc,0x601559d8,0x601559f0,0x601559f4):
    print(hex(va), b[va-0x60000000:va-0x60000000+4].hex())
print([hex(x) for x in struct.unpack_from('<6I', b, 0x2bfc28)])
"
# expect: 0ac0423c 81c0423c 04c1423c 03c20078 c6faff5b; first table entry 0x60155614, index 4 = 0x60155910

# 3) run the repo codec's pinned test (no device needed)
cd /mnt/e/hackios/k60-charger
cc -Wall -Wextra -std=c11 -o /tmp/tk60sub scripts/tests/test-k60-charger-subscription.c
/tmp/tk60sub        # expect the output TESTS OK 30

# 4) run the generator's constant path
python3 -c "import importlib.util as u; s=u.spec_from_file_location('g','scripts/build-k60-physical-battery.py'); m=u.module_from_spec(s); s.loader.exec_module(m); print(m.MEASURED_NOTIFY_REPLY, m.qualification(None,None,None))"
# expect: (1, 16) and (0, 1, 16, None, {'source': 'adsp-opcode4-handler', ...})
```

## 7. Repository changes

| File | Change |
| --- | --- |
| `scripts/build-k60-physical-battery.py:27-31` | added `MEASURED_NOTIFY_REPLY = (1, 16)` and a comment on its basis |
| `scripts/build-k60-physical-battery.py:222-224` | `qualification()` returns the measured pair by default, `notify_evidence` records `source='adsp-opcode4-handler'` |
| `scripts/build-k60-physical-battery.py:241-246` | a capture only **confirms**: `replies[0] != MEASURED_NOTIFY_REPLY` triggers `raise ValueError('Wire capture contradicts ...')` outright |
| `scripts/build-k60-physical-battery.py:288-291` | the generated header comment changes from "Zero until ..." to a note on the measurement |
| `scripts/build-k60-physical-battery.py:9-11` | module docstring updated in step (the subscription ACK is not an inferred value) |
| `drivers/PongPower/K60Battmgr.h:52-55` | comment changed to "from the ADSP opcode-0x04 handler, 16 B, type 1" |
| `scripts/tests/test-k60-charger-subscription.c` (new, 114 lines) | pins the pair and the rejection matrix, 30 assertions |

The generator now **prints `1u` / `16u` even without a capture**, so `subscription_qualified` (`:299`) is always true; if a real device ever produces an ACK of a different shape, the generator **raises** instead of quietly changing the constant — that is the only form of evidence allowed to overturn this pinned value.

## 8. Handover to the touch agent

The handoff publisher (the GPT touch agent) needs only these three items:

1. **Constants**: `K60_BATTERY_NOTIFY_REPLY_TYPE = 1`, `K60_BATTERY_NOTIFY_REPLY_BYTES = 16`. They are generated by `scripts/build-k60-physical-battery.py` into `K60BatteryProtocol.generated.h`, and the only consumer is `k60_battmgr_init()` at `drivers/PongPower/K60Battery.cpp:350-351`. **The publisher does not need to change these two values, and must not write another copy of them anywhere else.**
2. **Wire shape** (which the publisher must match if it builds frames itself):
   - subscription request 28 B: `owner=0x800a, type=2, opcode=4, payload=4 zero words`;
   - subscription reply 16 B: `owner=0x800a, type=1, opcode=4, result (0 on success, 0x206 when an argument is missing)`;
   - notification 16 B: `owner=0x800a, type=2, opcode=7, +0xc=property group (0x30/0x32/0x34/0x50/0x80)`;
   - property request 24 B: `owner=0x800a, type=1, opcode, +0xc=0, +0x10=property index, +0x14=value`.
3. **Failure semantics**: a non-zero `+0xc` in the ACK means the remote side rejected it (the ADSP only ever returns `0x206`); any unfinished flight timing out puts the codec into the `poisoned` state, and only `channel_down` + `channel_up` recovers it — the publisher must not keep pushing requests into the same channel after a timeout.

## 9. Residual risk

- This pinned value has **no** on-device wire capture behind it. Its strength comes from the first-hand evidence of "how the server code builds the frame", not from "what we observed". If a capture later contradicts it, per the mechanism in §7: the generator refuses, and this document is void and gets rewritten.
- Dependence on the ADSP firmware version: the evidence is bound to the sha256 `2284e989...` of `adsp.b14`. Changing the firmware means re-running the anchor checks in §6.
- A successful subscription does not mean the property path works: `K60Battmgr.c:172-192` also requires property replies of 24 B / type 1 / an opcode that echoes the property index, and the model field separately needs 144 B. That part is unrelated to these constants; see `04-PROP-MAP.md`.
