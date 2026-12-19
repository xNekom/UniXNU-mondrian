# ADSP handoff integration order

> 2026-11-15; 0619 stays only on feat/adsp-handoff-owner and does not merge into main. The five-stage software orchestration is implemented and passes the injected tests; the real carrier/platform backend is still wired in by the Lead/ADSP, and this does not prove PAS1, GLINK, audio, battery or charging working.

Call preconditions are in [HANDOFF-PUBLISH.md](HANDOFF-PUBLISH.md#call-site-contract); the full signatures, return codes and callback obligations are in [PAS1-PROVIDER-CONTRACT.md](PAS1-PROVIDER-CONTRACT.md). The numbering stays thermal0617, springboard0618, handoff0619; no default argument, whitelist or other line's patch was changed, and no kernel/image build or device operation was performed.

## Boot timeline

The candidate path on this branch is below. The synchronous call must complete or fail before the one-shot consumer; a failure at any step stops the handoff and continues the original IOBSD/battery order without inventing a property.

~~~mermaid
flowchart TD
    A["bsd_init()"] --> B["bsd_autoconf(): kminit / pseudo devices"]
    B --> C["IOKitBSDInit()"]
    C --> G{"pong_handoff_publish parsed and ==1?"}
    G -- No --> I["publishResource(IOBSD)"]
    G -- Yes --> P["runtime: claim / config overlap / chosen / OSData preflight"]
    P --> O["stages1–3: claim → stopped FIFO prepare → PAS auth/start"]
    O --> S["stage4: SMP2P ready/non-reset + short discovery lock"]
    S --> H["stage4 final TCSR: build_existing + self-parse"]
    H --> U["unlock; stage5 ready/epoch + atomic chosen commit"]
    U --> I
    I --> K["k60_physical_battery_start(): one-shot"]
    K --> R["return; setconf / IOFindBSDRoot"]
    R --> V["vfs_mountroot()"]
~~~

The conceptual six steps remain PAS1 → SMP2P ready/non-reset → final TCSR → SMEM partition/build → unlock → /chosen. The actual implementation has a stopped preparation and a short discovery lock on top, so the arrows must not be read as an unlocked first SMEM access, or as mapping before the production backend is ready.

## Function boundaries of the five stages and the six steps

| Order/concept | Current function and boundary | Must be satisfied first | Must be earlier than |
|---|---|---|---|
| runtime preflight | k60_adsp_handoff_publish: permanent startup owner1 claim; generated-config, XNU RAM overlap and /chosen duplicate checks; pre-allocated OSData. | the default-off gate succeeds; the battery macro is enabled. | provider side effects, SMEM/TCSR map. |
| stage1 claim | k60_owner_claim: complete available/backend/reader, MDT validation, exclusive cookie/epoch, resource and stopped/live proofs, then map and a short TCSR probe. | the Lead's early carrier/SCM/resource path is already usable; must not wait for rootfs. | FIFO preparation and any PAS write; a missing dependency gives -1000 before mapping. |
| stage2 stopped prepare | k60_owner_prepare_pas1: partition lookup under a short TCSR section, fresh 478/479/480 allocated at 32/4096/4096; old host items are rejected, 443 is not created. | the logical exclusive lease holds throughout; PAS stopped. | AUTH/start. A partial failure cannot be retried as fresh. |
| stage3 / six-step 1 PAS1 | k60_owner_auth_and_start: INIT metadata once → reloc MEM_SETUP → COPY/BSS/CACHE → AUTH_AND_RESET. | stopped/resources/exclusion are valid; reader bytes are pinned through the load; the actual physical load and cache synchronisation are done by the backend. | the public Authenticated bit0 and ready; there is still no native lease at this point. |
| stage4 / six-step 2 SMP2P | k60_owner_build_handoff calls ready; the backend discovers 443 under its own short lock, then the core re-checks partition/ready/restart/all-zero descriptor/items under a short lock. | PAS succeeded with public facts 15; plan.required 15 and epoch matching. | the final serialisation lock; when it does not pass there is no build and no write to chosen. |
| stage4 / six-step 3–5 | unlock to revalidate live, then lock; only k60_handoff_build_existing + consumer self-parse; after unlock, check offsets/epoch/restart. The builder does not lock itself. | discovery has unlocked and the logical lease is still pinned; the final TCSR succeeds. | the internal build/self-parse bit1 and the native lease; the public bit1 is always ResourcesHeld. |
| stage5 / six-step 6 | k60_owner_publish: registry root/exists, owner live, ready/restart and blob/epoch checks; inside the runtime commit it appends/self-parses and runPropertyAction atomically writes the 104 bytes without overwriting. | the final TCSR has been released; no callback runs in that critical section. | the synchronous return, IOBSD and physical battery, and therefore also setconf/root mount. |

The production wrapper's k60_adsp_owner_acquire runs stages 1–4 in order and calls ready once beforehand for the stage4 plan; k60_adsp_owner_publish runs stage5. The runtime no longer maps/readies by itself and does not go through the old aggregate k60_handoff_publish; the stage API must not be called while the same non-reentrant TCSR is held outside.

## Logical ownership and short locks

The software exclusive session runs from claim and covers stages 2–4 and the stage5 commit; config/ops are copied and context/reader are persistent, so the runtime stack lifetime cannot be used as the resource lifetime. Short TCSR sections are used for probe, stopped allocation, ready discovery, core discovery and final build/parse respectively; each successful acquisition unlocks exactly once. The ready callback must be bounded and may sleep only after unlocking; a future hardware backend has to implement the time limit, and there is no runnable real polling implementation this round.

The final TCSR window contains only build_existing+self-parse, with no PAS/owner callback, logging, sleep, OSData or registry operation. The core stage diagnostic is K60ADSP owner stage=%d rc=%d and is emitted only after unlocking. TCSR does not freeze the DSP; the logical platform exclusion contract must cover every unlock window, and the restart check cannot prevent a future crash.

A failure after an AUTH attempt requires shutdown and independent proof of stopped before release; when that cannot be confirmed, Poisoned retains votes/exclusion/map/reader and no retry happens. A successful commit and the transition to Published are protected by the same non-blocking API gate; a reentrant abort must not drop votes or reset an already published DSP, and there is no release path after success.

## Battery entry and root mount

- The XNU order checked is bsd_init → bsd_autoconf → IOKitBSDInit, and only after it returns does setconf/IOFindBSDRoot → vfs_mountroot run. registry root means /chosen is available; it never means the rootfs is mounted.
- The consumer sets attempted before reading the property; after returning with no property or an invalid property it does not retry for a late one. Data-mount, post-root file reads and asynchronous re-publication are all too late.
- With no backend installed acquire=-1000, and once the runtime preflight passes it returns -42 without mapping; a consumer with no property is blocked=-4 before the transport. This is a source and host boundary, not a device observation.
- An enabled early attempt permanently occupies startup owner1 and excludes late owner2 even when it fails; with the gate closed that claim is not taken and the late diagnostic keeps its own policy. A pre-existing property causes an early duplicate exit that keeps the property, and that does not prove it valid.

## Default-off gate and host assertions

PE_parse_boot_argn must return success and write unsigned==1 before the call happens; the local initial value is 0. The XNU parser checked treats a bare pong_handoff_publish as 1, and its four-byte truncation also turns 4294967297 into 1, so this is not a strict raw token string check. A missing argument or a parse failure (even one that writes 1) or a result of 0/2/UINT32_MAX is refused; with the battery macro 0 even the parser is compiled out. No board default argument or image whitelist was changed.

[test-k60-handoff-integration.py](../../../scripts/tests/test-k60-handoff-integration.py) applies 0619 with fuzz0 to a temporary predecessor fixture, extracts the real post-application IOKitBSDInit function body, 7 scenarios × battery macro 0/1 = 14. On the closed path the publisher/SMEM/TCSR/PAS/claim spies are 0; the enabled path is non-vacuous and keeps publisher→IOBSD→battery even when the provider errors. The parser is a stub: it does not cover raw boot strings or hardware, and it does not prove that other boot modules never touch SMEM. 5 patch sections/3 canonical mirrors pass; the late fixture is rebuilt against the current 0614 and is not a full series replay.

The new five-stage host 77 scenarios (17/11/12/15/22) use a fake carrier/PAS/resources/registry with the real MDT/SMEM/build/parser. Details are at the [test entry point](../../../scripts/tests/run-k60-handoff-host.sh) and in the provider contract. Current log E:/k60-work/artifacts/adsp-owner-stages-20261115/final-host/host-tests.log; no kernel/image is produced, and this does not prove an actual PAS bring-up or GLINK traffic.

## Checklist for the future integrator

- [ ] 0619 stays on the branch only; review it together with the Lead-owned carrier and the real platform backend, keeping thermal0617/springboard0618.
- [ ] Install the complete ops and reader item by item, with available/stopped/exclusion proofs before mapping; the real SCM serialisation/resume/busy/coherence and the COPY/BSS/cache into the physical ADSP region are implemented.
- [ ] All five stages complete synchronously before IOBSD/the one-shot battery/root mount, every entry goes through the default-off gate first, and there is no early claim/map bypass.
- [ ] The current-boot cookie/epoch, the resources and the logical lease span stages 2–4 and stage5; the internal build bit1 is not treated as public ResourcesHeld.
- [ ] Short locks are paired; the final section has only build+selfparse; ready/logging/sleep/registry are all outside it.
- [ ] While stopped only fresh host 478/479/480 are used; 443 is not created and live rings are not zeroed; required is exactly 15 and epoch/geometry/ready/restart are consistent.
- [ ] An AUTH failure can be shut down and proven stopped safely; when uncertain, Poisoned retains resources; after a successful atomic publication there is no abort/release/reset path.
- [ ] Re-run 77 stages/14dispatch/5 sections fuzz0/3mirrors, then separately authorise the full series/kernel link and artefact verification.
- [ ] Boot only with explicit authorisation from the user and the Lead; judge by real PAS1, retained resources, SMP2P, consumer discovery and GLINK messages, not by logs or a valid blob.

## Source locations checked

This branch's [0619](../../../patches/xnu/0619-k60-adsp-glink-handoff.patch), [runtime](../../../drivers/PongPower/K60HandoffRuntime.cpp), [stages](../../../drivers/PongPower/K60AdspOwnerStages.c), [builder](../../../drivers/PongPower/K60HandoffBuild.c) and [consumer](../../../drivers/PongPower/K60Battery.cpp). The read-only cache /opt/k60/trees/k60build/out-baseline/mondrian/ipados-16.6.1-20G81/mondrian/tree/.cache/xnu-work was used for locating/fixtures and is not claimed to be the branch as a whole.

The cached bsd/kern/bsd_init.c around lines 908–909/1305–1321/983–994/1370–1375 corresponds to the autoconf/IOKitBSDInit/root order, SHA e75e23c6be6a60121e11bf9e5501c39ef0bd40e19898c223a5b48b02d2f50bdb; IOKitBSDInit.cpp SHA 9bb81ab81d076304e338e23ef294046276792ab8c6e3e56ea6441f5a5bc5df09. pexpert/gen/bootargs.c around lines 140–144/378–379/485–486 corresponds to the numeric copy/four-byte truncation/bare argument 1, SHA1431f1f8aacae240b87bd29cd91905784c968f8014784201b3ed862bdb1b4ed9.
