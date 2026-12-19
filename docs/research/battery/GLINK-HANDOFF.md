# K60 ADSP GLINK handoff contract (`k60-adsp-glink-handoff`)

This file records **what the producer must supply**, all read out of the consumer source rather than inferred.

## Consumer

| Location | Role |
| --- | --- |
| `drivers/PongPower/K60BatteryConfig.h:17` | `#define K60_ADSP_HANDOFF_PROPERTY "k60-adsp-glink-handoff"` |
| `drivers/PongPower/K60Battery.cpp:427` | read property → `K60AdspGlinkHandoff handoff;` |
| `drivers/PongPower/K60Battery.cpp:49,347` | `begin(provider, config, handoff)` |
| `drivers/PongPower/K60BatteryConfig.c:54` | `k60_adsp_handoff_parse()` validation |

This repository **has no producer**: `grep -rn 'k60-adsp-glink-handoff' drivers/ patches/` returns only the consumption
sites above. Audio goes through the same missing producer, so this contract decides both battery and audio.

## Structure (`K60BatteryConfig.h:50-62`)

```c
typedef struct {
    uint32_t flags;
    uint64_t epoch;
    uint64_t smem_base, smem_bytes, adsp_base, adsp_bytes;
    uint32_t desc_offset, desc_bytes, tx_offset, tx_bytes, rx_offset, rx_bytes;
    uint32_t host_tx_head, host_rx_tail, remote_restart_flag;
} K60AdspGlinkHandoff;
```

## Byte layout (`K60BatteryConfig.c:54-75`, little-endian)

| Offset | Field | Check |
| --- | --- | --- |
| +0 | magic | must equal `K60_ADSP_HANDOFF_MAGIC` |
| +4 | version | must equal `K60_ADSP_HANDOFF_VERSION` |
| +8 | bytes | must equal the property length itself (`K60_ADSP_HANDOFF_BYTES`, i.e. 104) |
| +12 | flags | must == `K60AdspHandoffRequired` |
| +16 | epoch | must be nonzero |
| +24/+32 | smem_base/smem_bytes | must equal the value in config |
| +40/+48 | adsp_base/adsp_bytes | must equal the value in config |
| +56/+60 | desc_offset/desc_bytes | `desc_bytes == 32`, offset 8-byte aligned |
| +64/+68 | tx_offset/tx_bytes | 256 ≤ bytes ≤ 65536, 8-byte aligned |
| +72/+76 | rx_offset/rx_bytes | same as above |
| +80 | host_tx_head | **must be 0** |
| +84 | host_rx_tail | **must be 0** |
| +88 | remote_pid | must equal config's `remote_pid` (ADSP = 2) |
| +92 | smp2p_item | must equal config's `smp2p_item` |
| +96 | remote_restart_flag | must be ≤ 1 |
| +100 | reserved | must be 0 |

In `fits(offset, bytes, usable)`, `usable = smem_bytes - 4096`.

## Three hard semantic requirements

1. **It must be a fresh session**: `host_tx_head == 0 && host_rx_tail == 0`, otherwise it returns
   `K60ConfigWrongEpoch`. The source comment is blunt — carrying on with Android's channel IDs, or guessing what
   is left in an old FIFO, is not a takeover.
2. **epoch is nonzero**, and must correspond to this lease; the producer must not reuse the value from the
   previous session.
3. **The resources must match the ADT**: `smem_base/smem_bytes`, `adsp_base/adsp_bytes`, `remote_pid` and
   `smp2p_item` all come from `K60BatteryConfig`, generated from the ADT by
   `scripts/build-k60-physical-battery.py` (`K60BatteryConfig.generated.c` in `/tmp/mbat2`). The ADT side is
   already ready (commit `bc7c1c8`, compiles with zero warnings).

## The four things the producer has to do

1. Take `smem_region@80900000`, `adsp_region@9fd00000`, the `glink-edge` IPCC mailbox (host0/ADSP2/IPCC3/0) and
   `smp2p` (remote-pid 2 / local-pid 0) from the ADT.
2. Carve desc (32 B), tx and rx out of SMEM, with 8-byte aligned offsets and sizes inside the ranges in the table above.
3. Assemble the 104-byte blob with this lease's epoch, set `host_tx_head` and `host_rx_tail` to 0, and keep
   `remote_restart_flag` ≤ 1.
4. Publish the blob as the property `k60-adsp-glink-handoff` where the battery driver can read it
   (`/chosen` or on the provider), and refuse a second publication when a lease already exists.

## Why it cannot be bypassed

Every rejection in `k60_adsp_handoff_parse` has an explicit return code
(`K60ConfigBadEncoding` / `K60ConfigNoOwnership` / `K60ConfigBadResource` /
`K60ConfigWrongEpoch`), and there is no "use a default when the property is missing" branch. So with no producer
the battery driver necessarily stops here instead of coming up with a half-true state — that is the design
intent, not a defect.

## The two pieces the producer lacks, measured (2026-11-13, round 219)

Right after writing the contract I went to check whether it could be implemented as written. The answer was that
two pieces are still missing, and both can be stated as paths:

**One, there is no SMEM allocator.** Under `drivers/`, `k60_smem_*` is only two families of functions:

- `k60_smem_partition(...)` — locate the partition
- `k60_smem_find(..., item_id, &offset, &size)` — look up an existing item

`K60PmicGlink.cpp:60-69` uses exactly those to compare the `desc/tx/rx` offsets in the lease item by item against
the items that **really exist** in SMEM, and bails out with `error = -23` when they do not match. In other words:
the lease cannot invent three offsets, SMEM must already hold three real items. The repository has no allocation
(alloc/lookup-write) interface at all, so the missing allocator is a hard gap.

**Two, there is no ADSP PAS1 loader.** `grep -rln 'PAS1|pas1|auth_and_reset|adsp_pas' drivers/` only hits
`drivers/PongAdreno/*` (the GPU's ZAP/CP path) and a comment in `drivers/PongPower/K60Battery.cpp`. So the only
reference implementation of the PAS1 auth+reset flow is on the GPU side; the ADSP side has never been written —
and that is the root cause of `K60AdspGlinkHandoff` having "a consumer and no producer" all along.

Conclusion: this contract is still necessary (it pins down what is wanted), but it cannot replace those two
implementations. The legitimate order from here is to replicate the `PongAdrenoZap` PAS flow on the ADSP side
first, then add the SMEM allocation, and only then publish the property — invert that order and it degrades into
"the property is right but the channel is fake".

## Migration assessment: what can be borrowed from the GPU PAS path (round 220)

`PongAdrenoZap.c` (133 lines) is **not** a PAS loader itself; it does two things:
1. `PongAdrenoPlanZap()` — parses the vendor ZAP's ELF32 metadata and works out illegal overlaps;
2. `PongAdrenoStartZap()` — hands the validated addresses to the caller through the `PongZapOps` callbacks.

The actual SCM calls are not in it but in the caller:

- `drivers/PongAdreno/PongAdrenoCp.cpp:178-187` — the comment states
  `Same SMCCC64 SIP convention and QCOM A6 resume as Nothing's qcom_scm-smc.c`,
  and the implementation is an inline `asm volatile("smc #0" : "+r"(x0) … "+r"(x7) …)`.
- `drivers/PongAdreno/PongAdrenoPlatform.cpp:62` uses the same form.
- The `PongZapOps` contract (`PongAdrenoZap.h:43`) carries `ops->scm` and
  `ops->smccc_width` (32 or 64), and `PongAdrenoStartZap` rejects
  `!ops->publish || !ops->scm` outright at `PongAdrenoZap.c:76`.

Conclusion: **there is no standalone SCM driver in the kernel** (`grep -rl 'scm_call|qcom_scm|SCM_SIP' iokit/ bsd/ osfmk/`
returns nothing); SCM is a copyable inline `smc #0` pattern. The ADSP side can copy that convention and needs no
new framework.

### The four items that must be recomputed when migrating to ADSP

| Item | GPU value | ADSP value |
| --- | --- | --- |
| PAS id | 13 (`PAS13 ZAP auth`) | 1 (`PAS1`) |
| Firmware target | GPU FW area + ZAP metadata | `adsp_region@9fd00000`, 0x3100000 |
| Reset/GDSC | GX OOB/START sequence | ADSP needs its own GDSC + reset release order |
| Channel | CP mailbox fence | GLINK: IPCChost0/ADSP2, smp2p(2/0), the three SMEM rings |

The first three can all be found in the `remoteproc-adsp@3000000` ADT node and in the vendor DTS we already have
(see `docs/research/audio/VENDOR-ADSP-NODE.md`).

### The order is still hard

1. Inline SMC (copied from `PongAdrenoCp.cpp:187`) → PAS1 auth + reset;
2. load the ADSP firmware into `adsp_region` and release;
3. SMEM allocator (currently missing) → carve the desc/tx/rx rings;
4. assemble the 104-byte blob and publish `k60-adsp-glink-handoff`;
5. only then can the battery/audio protocol layers really start.

Skipping step 3 and publishing the property straight away would pass `k60_adsp_handoff_parse`, but the SMEM item
comparison in `K60PmicGlink.cpp:60-69` rejects it with `error = -23` — so a "fake channel" is blocked in this
design, and the only cost is one extra boot.

## Reference implementations for both gaps have been found (round 221)

The earlier note "missing SMEM allocator, missing ADSP PAS1 loader" did not mean there was no reference; it meant
there was none **in this repository**. The reference implementations live in the reference repo, and both are
complete code for the same platform (SM8475):

### SMEM allocation: `E:\k60-work\references\pong-power\QcomSmem.c:94`

```c
int qcom_smem_alloc(const QcomSmem *smem, const QcomSmemPartition *p, uint16_t item, uint32_t size)
{
    uint32_t at; int found, rc = walk_uncached(smem, p, item, &at, &found);
    if (rc) return rc;
    if (found) return QcomSmemExists;
    if (qcom_smem_find(smem, p, item, &offset, &bytes) == QcomSmemOk) return QcomSmemExists;
    const uint32_t aligned = align_up(size, 8), need = ENTRY + aligned;
    if (!size || aligned < size || (uint64_t)at + need > rd(smem, p->offset + 16)) return QcomSmemNoSpace;
    qcom_smem_write32(smem, p->offset + at, CANARY | (uint32_t)item << 16);
    qcom_smem_write32(smem, p->offset + at + 4, aligned);
    qcom_smem_write32(smem, p->offset + at + 8, aligned - size);
    qcom_smem_write32(smem, p->offset + at + 12, 0);
    for (uint32_t i = 0; i < aligned; i += 4) qcom_smem_write32(smem, p->offset + at + ENTRY + i, 0);
    qcom_smem_write32(smem, p->offset + 12, at + need);   /* entry complete, then bump `up` */
    return QcomSmemOk;
}
```

The key points all line up with the structure of `K60Smem.c` in this repository (`PART_HEADER 32`, `ENTRY 16`,
`CANARY 0xa5a5`, `up = rd(offset+12)`, `down = rd(offset+16)`):

1. `walk_uncached` first walks the directory linearly, then `find` runs once — both are needed, against races and duplicates;
2. the four header words of an entry: `CANARY | item<<16`, `aligned`, `aligned-size` (padding), `0`;
3. the data area is zeroed in 4-byte steps, length `aligned`;
4. **only at the end** is `up = at + need` written, and the comment says "The entry is complete before the free mark moves over it";
5. the space criterion is `at + ENTRY + aligned <= down`.

In other words: `up` grows upward and `down` is a hard upper bound, exactly as in `partition_bounds()`'s
`PART_HEADER <= up <= down <= size`. This is not a guessed algorithm; it can be replicated directly.

### ADSP PAS1 + GLINK: `E:\k60-work\references\pong-power\PongAdsp.cpp` (714 lines)

The file header describes itself as `Pong SM8475 ADSP PAS1 boot and Qualcomm SMEM/SMP2P/GLINK transport` and
states plainly `No SM8550 PAS36 image is loaded` — exactly the piece we need. Key anchors:

| Line | Content |
| --- | --- |
| `:244` | `asm volatile("smc #0" : "+r"(x0) … "+r"(x7) …)`, the same convention as the GPU side |
| `:301` | `authenticateHeader(Image &image, uint32_t pas, uint64_t base)` — PAS metadata authentication |
| `:312-315` | the metadata must sit in a physically contiguous region: `phys & 4095 == 0`, `span >= bytes`, `phys+bytes <= 1<<36` |
| `:142-143` | `kickGlink()` → `ring(QCOM_IPCC_CLIENT_LPASS, QCOM_IPCC_SIGNAL_GLINK_QMP)`; `kickSmp2p()` → `…_SMP2P` |
| `:37` | the protocol identifier is kept per the Pong live DT and NothingOSS `cape-adsp-pas` |

This shows the earlier judgement that a new driver had to be written was too heavy: the ADSP route is a **port of
an existing implementation**, not a design from scratch. The real work is wiring it onto this repo's
`K60Smem.c` / `K60PmicGlink.cpp` contract and landing it as a patch under P-165's rule.
