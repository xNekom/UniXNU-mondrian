# Engineering documentation index

This directory holds the core engineering documentation of the K60 port, grouped by topic.

> Last updated: 2026-11-12. This file is checked by `scripts/check-docs.py`:
> every `.md` in the directory must be registered here.

---

## 1. Status and process

| File | Content |
|---|---|
| [STATUS.md](STATUS.md) | **Current hardware status detail** + 2026-11-11/11-12 change log (the detailed version of the README) |
| [IOS27.md](IOS27.md) | **iOS 27 branch (`feat/ios27`)**: iPhone 16 Pro Max (iPhone17,2), arm64e, xnu-12377 + Darwin 26, F0–F4 phase gates, IPSW and kernelcache hashes |
- [`BOOT-ARGS.md`](BOOT-ARGS.md) — accepted values, defaults and traps of every boot argument; the 608-byte budget; the serial dependency of the three GPU switches.
| [EIGHT-STEP-SPEC.md](EIGHT-STEP-SPEC.md) | **Eight-step process spec**: ① same model ② official ③ reverse engineering ④ wide search ⑤ plan ⑥ deep dive ⑦ local verification ⑧ on device. Each step carries purpose / must-do / evidence format / pass condition / anti-patterns |
| [FIRMWARE-REBUILD.md](FIRMWARE-REBUILD.md) | **Firmware volume rebuild manual**: build entry points, why rebuilding the same pin three times yields three hashes (P-216), why `Mu_Basecore` must stay on the recorded pin (P-217), the four volumes on device, P-154 closed, the five-step experiment protocol for the next rebuild, and the hard constraint that DarwinBoot only recognises fixed property names |
| [BOOT-PROCEDURE.md](BOOT-PROCEDURE.md) | **The single entry point for the boot procedure** (iron rule 8): gate → attach the CDC-ACM serial capture first → `fastboot boot`; "the console never appeared" = hard evidence of an early-boot hang; includes the bisect recipe |

## 2. Rules and pitfalls

| File | Content |
|---|---|
| [HARD-RULES.md](HARD-RULES.md) | Iron rules ★1–★35, each with source, hard rule and how to tell |
| [PITFALLS.md](PITFALLS.md) | Pitfall log P-01–P-130: symptom → real cause → how to tell → lesson |
| [PITFALL-TO-RULE-INDEX.md](PITFALL-TO-RULE-INDEX.md) | Reverse lookup table pitfall → iron rule |
| [TOOLBOX.md](TOOLBOX.md) | Inventory of reusable tools and scripts |
| [PLAYBOOKS.md](PLAYBOOKS.md) | Operating handbooks PB-1–PB-10 |

## 3. Hardware truth

| File | Content |
|---|---|
| [ANDROID-HW-TRUTH.md](ANDROID-HW-TRUTH.md) | Hardware truth measured on the live Android (protocols, registers, firmware paths). **Note: the GTP conclusion has been refuted by P-129** |
| [K60-TOUCH-DT-EVIDENCE.md](K60-TOUCH-DT-EVIDENCE.md) | Authoritative DT data for the K60 touch node |
| [K60-TOUCH-CHECKLIST.md](K60-TOUCH-CHECKLIST.md) | Eight-step touch checklist |
| [TOUCH-STATEMACHINE.md](TOUCH-STATEMACHINE.md) | Section-by-section extraction of the official Goodix driver state machine (481 lines) |

## 4. Environment and assets

| File | Content |
|---|---|
| [ENVIRONMENT.md](ENVIRONMENT.md) | Build environment, toolchain paths, SSH hosts |
| [DISK-HYGIENE.md](DISK-HYGIENE.md) | Disk hygiene: space gate criteria (hard-41), reclamation order, WSL virtual disk compaction (needs administrator) |
| [LOCAL-ASSETS.md](LOCAL-ASSETS.md) | Local asset index (reference repositories, firmware, images) |
| [REPO-INVENTORY.md](REPO-INVENTORY.md) | Inventory of every git repository and its purpose |

## 5. This directory

| File | Content |
|---|---|
| `README.md` | this index |
| [`REPO-MAP.md`](REPO-MAP.md) | Repository and directory register: the paths of the three component repositories, the build copy, the yibiya images, which DTB to use when building an image |
| [`../research/SUBAGENT-DELIVERABLES.md`](../research/SUBAGENT-DELIVERABLES.md) | Subagent deliverable log: every investigation must have a committed file + output assertions + a commit (iron rule 8) |
| [`BATTERY-INTEGRATION.md`](BATTERY-INTEGRATION.md) | Battery stack build integration: the 4 build script changes, the defconfig switch, the macro chain, when to run the archive build, runtime behaviour without PAS1 |
| [`TAGS.md`](TAGS.md) | Tag policy: only boot-proven / main baseline / version milestone tags are allowed, every round of timestamp tags is rejected by the gate |
| [`DIVISION-OF-LABOR.md`](DIVISION-OF-LABOR.md) | Upstream/downstream split + repository coverage: 23 tracked / 48 synced / 3 picked, and why forks and reference implementations are handled differently |
| `../scripts/check-build-freshness.py` | Build freshness gate: framework copy consistent / firmware not stale / artefacts complete; `--manifest` records the sha256 of each component |
| `../scripts/check-snapshot-tag.py` | Snapshot gate: a pushed snap-* tag must exist before boot-related changes (iron rule 7) |

---

## Reading order

**New to the project**: STATUS.md → EIGHT-STEP-SPEC.md → HARD-RULES.md → PITFALLS.md

**Doing touch/GPU**: read the matching section of `../research/EIGHT-STEPS.toml` first (⑦ not passed means no flashing),
then this directory's K60-TOUCH-*.md / TOUCH-STATEMACHINE.md.

## The few that save the most time

If you are doing a port of the same kind (Qualcomm SoC + iOS/iPadOS), these few save you days outright:

- **P-117**: an embedded init binary whose `__TEXT` exceeds 1 page (16,384 B) will not boot; the symptom is a 0-byte log plus an automatic reset
- **P-118**: with `debug=0x140` / `applog=1` missing from boot-args the log is 0 bytes and looks like a hang
- **P-126**: `\n` in a script that generates a patch is interpreted as a real newline, the patch is silently corrupted, and `git apply` only reports `git failed (128)`
- **P-129**: the protocol cannot be inferred from a driver filename or module name, only measured at the registers
- **P-130**: moving code out of a fork by hand loses the GitHub contributors attribution
- **★32**: following upstream must cover every branch; a single-branch refspec hides key fixes
- **★34**: a same-SoC sibling port's record outranks the official generic driver
