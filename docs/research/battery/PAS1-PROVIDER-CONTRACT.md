# PAS1 provider five-stage call contract

> 2026-11-15; this branch implements the injectable five-stage orchestration and the persistent owner wrapper, with host coverage of 77 scenarios. The real carrier, SCM/PAS, resource and hardware-exclusion backends are not installed; PAS1, GLINK, battery, charging and audio are not proven working. 0619 stays on a branch only and does not merge into main.

The source of truth is [K60AdspOwnerStages.h](../../../drivers/PongPower/K60AdspOwnerStages.h), the [five-stage implementation](../../../drivers/PongPower/K60AdspOwnerStages.c), the [persistent wrapper](../../../drivers/PongPower/K60AdspOwner.c) and the [runtime](../../../drivers/PongPower/K60HandoffRuntime.cpp). Call sites are in [INTEGRATION-ORDER.md](INTEGRATION-ORDER.md); the record is in [HANDOFF-PUBLISH.md](HANDOFF-PUBLISH.md).

## Entry points, arguments and returns

~~~c
int k60_owner_claim(K60OwnerSession *session,
    const K60BatteryConfig *config, const K60OwnerOps *ops, void *context);
int k60_owner_prepare_pas1(K60OwnerSession *session);
int k60_owner_auth_and_start(K60OwnerSession *session);
int k60_owner_build_handoff(K60OwnerSession *session,
    const K60HandoffPlan *plan);
int k60_owner_publish(K60OwnerSession *session,
    const K60OwnerPublishOps *ops, void *context);
void k60_owner_abort(K60OwnerSession *session);

typedef int (*k60_owner_image_reader)(void *context, K60OwnerImage *image);
int k60_adsp_owner_install(const K60OwnerOps *ops, void *context);
int k60_adsp_owner_acquire(const K60BatteryConfig *config,
    K60AdspOwnerLease *lease);
int k60_adsp_owner_revalidate(const K60AdspOwnerLease *lease);
void k60_adsp_owner_abort(const K60AdspOwnerLease *lease);
int k60_adsp_owner_publish(const K60AdspOwnerLease *lease,
    const K60OwnerPublishOps *ops, void *context);
~~~

A Session is zeroed once and is not copied afterwards, and its live state is not reset; only the API may modify it. config/ops are copied in claim; context, reader buffers, metadata and the exclusive cookie must have persistent lifetime and satisfy the non-overlap constraints. The production wrapper uses a static session and does not depend on the runtime's stack lease. The API serialises with a non-blocking CAS; reentrant/concurrent calls are refused, and abort does not step in while busy. A software gate is not TCSR and does not replace real platform exclusive ownership.

| Stage | Preconditions and behaviour | Return and postconditions | Host test |
|---|---|---|---|
| 1 k60_owner_claim | Empty; checks this board's configuration and the complete ops/version/sizeof, with available required to be 1; the reader pins the firmware and completes the real MDT parse, then a nonzero current-boot epoch/cookie, the resources and the stopped/live proofs are obtained, and only then is SMEM mapped and TCSR probed briefly. | Success 0, Claimed; no FIFO is allocated and no lease is returned. Missing dependency / wrong geometry / busy mutex give -1000. A failed call does not unlock more than it took; the mapping base must be 8-byte aligned with an exact size. | [claim](../../../scripts/tests/test-k60-owner-claim.c): 17 scenarios |
| 2 k60_owner_prepare_pas1 | Claimed and live/stopped; under a short TCSR section it discovers the host0/ADSP2 partition, rejects the existing 478/479/480 and allocates exactly 32/4096/4096 bytes of fresh host items; it never creates remote 443. | Success 0, Prepared; it only adds real FreshHostFifos grounds. Failure -1000. Partial allocator changes are not rolled back and are not treated as retryable fresh state. | [prepare](../../../scripts/tests/test-k60-owner-prepare.c): 11 scenarios |
| 3 k60_owner_auth_and_start | Prepared, exclusive and PAS stopped; one INIT_IMAGE(header+hash metadata) → MEM_SETUP(physical region/span) when relocatable → COPY/BSS/CACHE per segment → AUTH_AND_RESET. reader bytes must stay pinned throughout. | Success 0, Started, and only then is the public Authenticated bit0 set; there is still no lease. Failure -1000, no valid lease; if AUTH was attempted, shutdown is followed by independent confirmation of stopped, and when that cannot be confirmed the state goes Poisoned and resources are retained. | [auth](../../../scripts/tests/test-k60-owner-auth.c): 12 scenarios |
| 4 k60_owner_build_handoff | Started with public facts exactly 15; plan.required exactly 15 and epoch matching. After the ready callback a short lock discovers partition/real 443/all-zero descriptor/exact items, then unlocks to revalidate live; the final short lock only build_existing+self-parse, then unlocks again to check offsets/epoch/restart. | Success 0, Built, and only then does the native lease exist and the internal build/self-parse bit1 get set. required=14 returns -47; missing partition -45, without writing /chosen; the rest is in the table below. | [build](../../../scripts/tests/test-k60-owner-build.c): 15 scenarios |
| 5 k60_owner_publish | Built; the /chosen registry root is ready, no property exists yet, the owner is live; ready/restart are checked again, the same blob/epoch is self-parsed, and then the atomic no-clobber commit is called. The root is not a mounted rootfs. | Success 0, Published; the 104-byte record of the current boot epoch is committed; there is no release path after success. Existing property -41, root not ready -43; commit failure -48. | [publish](../../../scripts/tests/test-k60-owner-publish.c): 22 scenarios |

The stage diagnostic format is K60ADSP owner stage=%d rc=%d. Logging and the report observer run after TCSR release; a report must not re-enter a hardware transaction. A refusal by the API gate while busy does not enter the stage body. Invalid or stale stage entries are refused without dismantling an existing Built/Published state.

## Injected backends and the Lead-owned carrier

K60OwnerOps is version=1 with bytes=sizeof(K60OwnerOps). Except for available/stopped/live, which must return exactly 1 to denote a proven fact, int-returning callbacks succeed with 0 and fail with anything nonzero; a busy lock cannot masquerade as success. A failed acquisition callback must clean up transactionally by itself and must not hide partial resources inside a failure return.

| Injection group | Interface and obligation |
|---|---|
| readiness state | available(context, config) has no side effects and covers SCM, votes, reset/exclusion and carrier availability; it is not an alias for "the DSP is running". Not-ready must return before any SMEM/TCSR map or access. |
| firmware | image_reader(context, image) is supplied by the Lead; success must give a non-null handle, the MDT, writable and non-aliasing metadata/capacity, and the required piece callback/context. The MDT and all .bNN are stable, immutable and pinned until image_close; the pin must cover the actual load, not just the parser call. Failure is transactional. |
| continuous exclusion | exclusive(context, config, &epoch, &cookie) returns a real nonzero cookie/current-boot epoch; resources(context,cookie) retains power/XO/interconnect. live(context,cookie,epoch) is read-only and non-blocking, bound to the same configuration/geometry/boot. Reset/restart, a parallel GLINK worker, dropped votes and token expiry must not span an unlock window. |
| stopped and mapping | stopped(context,cookie) independently proves PAS stopped; unknown/running refuses takeover. map_smem(context,config,&smem) runs only after the dependencies above and the stopped proof; it returns an exactly 0x200000-byte, 8-byte aligned mapping. lock/unlock are real short TCSR locks, not a long-lived software lease. |
| PAS/load | init_image(context,metadata,bytes), mem_setup(context,base,span), load(context,destination,bytes,copy_bytes,zero_bytes), auth_and_reset(context), shutdown(context). load must write the planned physical ADSP region and complete the BSS zeroing and cache synchronisation before AUTH; handling only a host buffer does not count as a load. The secure backend owns SCM serialisation, interrupted resume/busy handling, coherent metadata and bounded transactions. |
| ready | ready(context,config,smem,&bytes,&restart) waits for the real slave-kernel with a bound; each discovery takes and releases its own short TCSR, and sleep happens only after unlocking. It requires state&2 and !(state&1) and keeps restart consistent; it must not create 443 or fake ready. The concrete time limit is left to the future platform backend; no hardware polling implementation was installed this round. |
| registry | K60OwnerPublishOps' root_ready(context), exists(context), commit(context,blob,bytes); commit is atomic and no-clobber, and a failure must not have written the property first. The runtime allocates the OSData first, and inside commit it appends/self-parses and then runPropertyAction checks/sets. |

The old raw SMC path of K60AdspPas/K60AdspBoot is not installed automatically: one call of it cannot provide a complete SCM transaction, coherence, resource or stopped proof, and its old AUTH-before-INIT order is not reused either. The real backend is still wired in by the Lead/ADSP, and test fakes are not installed at the production entry.

## Bounded image-reader implementation

[K60AdspImageReader.c/.h](../../../drivers/PongPower/K60AdspImageReader.h) now provides a K60AdspRead-compatible k60_adsp_read(part,dst,bytes), explicit contextual blob/FAT source initialization and k60_adsp_owner_image_open/close callbacks for this existing image_reader ABI. Names adsp/mdt alias adsp.mdt; canonical pieces use adsp.bNN. Exact read/size failure -5, missing source/part -6, corrupt/bounds -7 and unsupported mode/packed-size policy -8 remain reader-specific; the owner does not leak them as valid ownership. Missing linked symbols fail -6; no backend or carrier is installed automatically.

The frozen production K60A encoding uses a 12-byte LE header {K60A,u32 count,u32 reserved=0} and sequential 24-byte records {u32 name_len=9,u32 mode=0644,u64 size,u64 packed_size=size}. Canonical names include NUL; names and bodies start on 8-byte boundaries with zero padding. A single cursor gives total 23,506,184 bytes for 26 captured inputs; k60_adsp_blob_len includes all padding. No flat format, compression or second dispatch is accepted. The [generator](../../../scripts/gen-k60-adsp-blob.py) and [checker](../../../scripts/check-adsp-blob.py) exist; root verified the final production host suite with exit 0, including five reader variants with 31 scenarios each and all five independent blob assertions with negative mutations; see [production host evidence](CARRIER-BLOB-PLAN.md#4-independent-host-fixture).

Configure a persistent K60AdspOwnerReader with a validated source and disjoint writable metadata. A composite platform context must use wrappers forwarding image_open/close to its reader member; bare k60_adsp_owner_image_open/close require the K60AdspOwnerReader pointer directly. Source storage must be immutable and pin for all parser+stage3 loads, forever if owner succeeds or becomes Poisoned. Caller supplies the pin lifetime: this adapter never allocates, maps or frees image storage. Atomic open rejects a second session without erasing live pins; close checks exact image identity. Parser errors still zero the plan and leave metadata untouched under its disjointness preconditions.

Stage3 calls k60_adsp_image_segment to reborrow the exact indexed piece or bounded contained source; BSS-only segment24 returns NULL/0 and still runs the zero/load callback. Stage4 build_handoff never reads firmware under final TCSR. Legacy fixed-address k60_adsp_copy is not used for relocated owner loads. FAT mode is explicit and requires bounded pre-mapped contiguous file storage, not late Data I/O. The owner-reader linked binding may use the legacy pre-mapped FAT hook only for an absent carrier; a present malformed blob fails -7/-8 without fallback. No owner_install call exists before first acquire. The hook only reuses an already-ready reader; the later old probe is excluded by the startup claim and cannot prepare FAT for the early owner. Lead's build-strict/archive/manifest/link integration and platform backend installation remain separate; see [carrier ABI](PAS1-PROVIDER-CARRIER.md#implemented-reader-boundary).

## Public flags and internal completion bits

K60AdspOwnerLease keeps uint32_t version, bytes, flags, epoch plus void *token; version=1, and bytes uses the native sizeof. The epoch of the 104-byte little-endian wire record is 64-bit, so the native struct cannot be serialised directly.

| mask | Fixed meaning |
|---|---|
| public flags bit0/bit1/bit2/bit3 | Authenticated / ResourcesHeld / GlinkExclusive / FreshHostFifos; exactly 15 in total, each from its own success event. bit1 is always ResourcesHeld. |
| session.completed | Claim=1, Build/self-parse=2, Prepare=4, Auth=8, Publish=16; software-internal progress only, never converted into a public hardware fact. |
| epoch / token | The nonzero current-boot epoch, bound to the cookie, the board configuration and the items; the native token points at the persistent session. revalidate also verifies the real backend live; a non-null address or the number 15 alone does not authorise. |

The fixed board inputs are SMEM 0x80900000/0x200000, ADSP 0x9fd00000/0x3100000, mutex 0x1f4100c, IPCC 0xed18000, remote PID2, client3/signal0, 478/479/480/443, protocol1; the runtime refuses XNU RAM overlap before the provider has any side effect. No old carveout was taken again and no epoch was synthesised.

## Locks, failures and terminal states

The logical software lease covers stages 2–4 and the stage 5 commit; votes/exclusion cannot be released between stages. Short TCSR sections separately protect stopped allocation, SMEM discovery and the final serialisation. The final window executes only k60_handoff_build_existing()+k60_adsp_handoff_parse(), with no PAS/owner callback, OSData/registry operation, sleep or logging. The builder does not lock itself, so the stage API must not be called while the same non-reentrant lock is held outside, and it must not wrap the old aggregate k60_handoff_publish() either; the old helper keeps its own host test and the runtime no longer publishes through it.

A transactional failure handled through fail()/abort before the commit clears the usable lease; entry refusals such as invalid arguments/missing callback, busy gate or stale stage do not enter cleanup and preserve an existing Built lease/resources. If AUTH was attempted, shutdown is performed and stopped is proven independently; only once that is confirmed is it unmap → image_close → resources_release → exclusive_release, with each acquired resource released exactly once. When shutdown/stopped is uncertain the state goes Poisoned, retaining exclusion, votes, the mapping and the reader state, and retries are refused; the hardware must not be claimed stopped. Even when AUTH was never attempted, a stopped proof is required before release.

The commit and the Published state transition are protected by the same non-blocking API gate; a reentrant abort/publish must not withdraw resources after the property succeeded. After Published, abort is a no-op and the resources/token are retained. The recovery protocol for a new boot or after a DSP crash/reset is not implemented.

## Returns and observable results

| Layer/case | Result |
|---|---|
| no ops/image_reader installed, or platform unavailable | wrapper acquire clears the lease and returns -1000; no SMEM/TCSR mapping has happened yet. The runtime maps it to -42 when the preflight passes, and adds no property. |
| stage 1–3 failure | -1000; stage 4's lock/partition/dirty/build/ready are -44/-45/-46/-47/-43 respectively, owner invalid -42. Stage 4 has no property callback and cannot write /chosen. |
| stage 4 failure inside acquire | acquire keeps its own error code; the runtime currently maps acquire/revalidate failures uniformly to -42. The logged rc is the acquire result, so acquire=0 with a failed revalidate can print rc=0 and is still not success. |
| stage 5 | invalid arguments -40; existing property/atomic duplicate race -41; initial lease/live check failed -42; root/ready/restart not ready -43; final blob self-parse/epoch/live recheck failed -47 (a failed final live also returns -47); other commit failure -48; success 0. The runtime preserves these publish return codes. |
| one-shot consumer with the property missing | the consumer returns K60ConfigNoOwnership(-4) before mapping and does not wait for a late property; the default gate currently stays closed. An existing property that is duplicated early exits keeping its original value, which does not prove it valid. |

The default-off gate is still PE_parse_boot_argn succeeding with an unsigned result of 1; it is not a strict raw-string match. The bare-argument / four-byte truncation caveat and the 14 parser-stub dispatch tests are in the integration order. No board argument or whitelist was changed.

## Historical owner-stage checks and remaining blockers

The five host tests total 77 scenarios (17/11/12/15/22) and use the [shared fixture](../../../scripts/tests/test-k60-owner-fixture.h) to inject a fake carrier/PAS/resources/registry while running the real MDT, SMEM allocator, build-existing, consumer parser and persistent wrapper. They cover required14, missing partition, AUTH failure/Poisoned, wrong epoch/token, reentrant/stale stages, configuration stack lifetime, 8-byte alignment, duplicate property, root not ready and no release after success. They verify orchestration and failure boundaries, not hardware.

The historical [run-k60-handoff-host.sh](../../../scripts/tests/run-k60-handoff-host.sh) evidence from before the production carrier ABI was frozen is in E:/k60-work/artifacts/adsp-owner-stages-20261115/final-host/host-tests.log. It also carries 49 publisher, 10 builder, 16 MDT, 21 notification-qualification, 27 unit-conversion, 14 dispatch and 5 local patch sections fuzz0/3 canonical mirrors, plus the SDK syntax checks. That historical result does not replace the full host evidence for the frozen production ABI; root verified the current production host suite at exit0: owner77 (17/11/12/15/22), five reader variants at 31 scenarios each, blob five ASSERTs with their own negative cases, and 49publisher/10builder/16MDT/21notify/27battery/14dispatch/5sections/3mirrors all passing. The current log is [host-tests.log](E:/k60-work/artifacts/adsp-carrier-20261115/final/host-tests.log), SHA256 `51bf1696ec950e112b29f92972e7e9f596c2a91180080e1c9ba79417921e22c1`; reader/stages/Boot arm64 SDK syntax SHA256 `6d3b5f1cc1bfbfdca7ba3cb9172317bed19469f26b12defbfeba2afb4817055e`, and the runtime C++ syntax passes as well. Ten scoped checks pass (docs193/table/owner/secrets/battery/patch parse/diff/staged-diff/build fragment/checker negative cases); candidate and unmodified-HEAD porting both report the same 54 existing errors, 0 introduced, and the nonzero gate is not waived. This is not a full series replay, a whole-kernel link, PAS1 authentication or a GLINK message proof.

The five-stage implementation replaces the software gap that was "nothing but a default stub"; the production backend and the Lead-owned carrier are still uninstalled, so the real PAS1/GLINK blocker shared by battery/audio/charger is not lifted. verify/local_verified/device stay false; no kernel/image build, device, boot or serial-port operation was performed. The numbering is still thermal0617, springboard0618, this line's handoff0619; this round's builder change to exactly required=15 carries a new patch hash, so the old hash from the renumbering cannot be reused.
