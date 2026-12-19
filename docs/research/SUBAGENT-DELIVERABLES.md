# Subagent deliverables ledger

> Why this table exists (P-150): when the research report a dispatched subagent produces is not
> landed in the repository immediately, it disappears with context compaction and the next round
> starts from zero — the same thing investigated three times.
>
> But landing it is not enough. A landed report can still be forgotten: the file is written, the
> change is not made, which is the same as not having investigated.
> So every record also carries an **output assertion** column — one sentence a gate can verify by
> machine, to prove that "the change this research led to is really in the tree".
>
> ## Rules (AGENTS.md iron rule 8)
>
> 1. Log a row the moment you dispatch a subagent, state `running`
> 2. When the subagent returns, write the conclusions into the `landed file` **in the same round**
> 3. Fill in the `output assertion` at the same time, and it must be a sentence that can fail:
>    - `file:drivers/PongPower/K60Battery.cpp` the file exists and is not empty
>    - `grep:configs/mondrian_defconfig:CONFIG_XNU_K60_PHYSICAL_BATTERY=y` the file contains this line
>    - `series:0602-k60-physical-battery.patch` this entry is in series
>    - `git:drivers/NativeUfs/CompletionWait.h` is tracked by git
> 4. When you change the state to `landed`, fill in the `landing commit`
> 5. **An assertion that does not hold is a gate failure.** The research was written but the change
>    was not made, so the build does not pass.

---

## Current

| ID | Task | Dispatched | Landed file | Output assertion | State | Landing commit |
|---|---|---|---|---|---|---|
| SA-01 | battery stack build integration research | 2026-11-12 11:35 | `docs/engineering/BATTERY-INTEGRATION.md` | `grep:configs/mondrian_defconfig:CONFIG_XNU_K60_PHYSICAL_BATTERY` | landed | PENDING |
| SA-02 | audio/DSP stack gap research | 2026-11-12 11:36 | `docs/research/audio/GAP-ANALYSIS.md` | `grep:docs/research/audio/GAP-ANALYSIS.md:PAS1` | landed | PENDING |
| SA-03 | WiFi implementation gap research | 2026-11-12 11:37 | `docs/research/wifi/GAP-ANALYSIS.md` | `file:docs/research/wifi/FIRMWARE.md` | landed | PENDING |
| SA-04 | charger .ko reverse engineering (symbol map, glink contract, key paths) | 2026-11-14 11:44 | `docs/research/charger/02-GLINK-CONTRACT.md` | `grep:docs/research/charger/02-GLINK-CONTRACT.md:battery_charger` | landed | a53cb04 |
| SA-05 | charger prop map and open-question closure (04/05) | 2026-11-14 13:02 | `docs/research/charger/04-PROP-MAP.md` | `grep:docs/research/charger/04-PROP-MAP.md:battery_prop_map` | landed | 3d05e43 |
| SA-CONFIG-CONSISTENCY | defconfig vs generated .config checker | 2026-11-12 19:35 | `docs/research/evidence/SA-CONFIG-CONSISTENCY.md` | `grep:docs/research/evidence/SA-CONFIG-CONSISTENCY.md:.config` | landed | `faacc2d` |
| SA-BOOT-EVIDENCE | boot evidence audit: battery image reached SpringBoard, k60_touch_se=19 killed touch | 2026-11-12 19:35 | `docs/research/evidence/SA-BOOT-EVIDENCE-20261112.md` | `grep:docs/research/evidence/SA-BOOT-EVIDENCE-20261112.md:k60_touch_se` | landed | `faacc2d` |

## Landed and applied

| ID | Task | Landed file | Output assertion | Landing commit |
|---|---|---|---|---|
| — | (none yet) | — | — | — |

---

## Counter-examples (research done but not landed, or landed but not applied)

| Research | What was done | Result | How it could have been avoided |
|---|---|---|---|
| `0403` firmware patch | read it, verified the sha256, worked out where 1627/1609/1488/1486 came from | written into PITFALLS only, never wired into the build, later rolled back | the assertion `series:0403-k60-goodix-fw.patch` would have exposed "not wired into the build" immediately |
| `Ath12kWifi` suitability | read `nw_abi.h` + `nw_wifi.c`, concluded it cannot drive the QCA6490 | written into RESEARCH.md but never turned into any change | the assertion `file:drivers/PongWifi/nw_abi.h` would have demanded actually landing the ABI as code |
| `1e1a70e` ADT fix | spotted it hours earlier | picked at the very end, after several detours around the DTS | the assertion `grep:<devicetree.py>:configured_hardware` would have demanded picking it up early |
| 13 upstream branches | listed every branch and commit | only "reported", not one picked, until someone pressed | the assertion `series:0401-k60-embedded-init.patch` would have demanded actually bringing it in |

**The common pattern**: research → write a document → keep trying things elsewhere. The document was written but never became a change.
The output assertion exists to plug exactly this: **no change, no passing build.**

---

## Historical leftovers (the 2026-11-08 batch of teammates, landed 2026-11-12)

That batch of teammates produced ~560 KB of research at the time, but all of it stayed in `scratch/`, outside
version control, and later rounds never referenced it. Landed retroactively under iron rule 8.

| ID | Task | Landed file | Output assertion | State | Landing commit |
|---|---|---|---|---|---|
| SA-BT | Bluetooth research (bt-porter) | `docs/research/evidence/bluetooth-kext-symbol-detail.txt` | `file:docs/research/evidence/bluetooth-kext-symbol-detail.txt` | running | — |
| SA-GPU | GPU/touch/buttons (gpu-rebaser and others) | `docs/research/evidence/touch-gpu-notes.txt` | `file:docs/research/evidence/touch-gpu-notes.txt` | running | — |
| SA-SB | SpringBoard truth | `docs/research/evidence/springboard-truth.txt` | `file:docs/research/evidence/springboard-truth.txt` | running | — |

**Note**: these three have `State` set to running and not landed — the raw output was landed, but the step of
distilling it into a conclusion and using it for a decision has not been done. The gate reminds after 6 hours.
The condition for really landing them is: read it once, write the conclusion into the matching `RESEARCH.md`, fill in the sha.
