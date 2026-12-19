# Documentation index (INDEX)

> The single entry point for documentation. Goal: someone taking over knows **what to read first, where the documents are, and which are out of date** within 5 minutes.
>
> Last updated: 2026-11-12. This index is checked by `scripts/check-doc-links.py`: every relative link in it
> must point at a file that actually exists.

---

## 0. Read these five first

| Order | Document | Why read it first |
|---|---|---|
| 1 | [`../README.md`](../README.md) / [`../README_EN.md`](../README_EN.md) | Device identity, eight-step progress, repository layout, build entry point |
| `engineering/REPO-MAP.md` | **Repository and directory register**: the three component repository paths, build copies, the yibiya mirror, which DTB to use when building an image |
| 2 | [`engineering/STATUS.md`](engineering/STATUS.md) | Current hardware state detail and change log |
| 3 | [`engineering/EIGHT-STEP-SPEC.md`](engineering/EIGHT-STEP-SPEC.md) | The complete definition of the eight-step process (purpose / mandatory / evidence / pass condition / anti-patterns) |
| 4 | [`engineering/HARD-RULES.md`](engineering/HARD-RULES.md) | Iron rules ★1–★35, executable rules distilled from pitfalls we hit |
| 5 | [`engineering/PITFALLS.md`](engineering/PITFALLS.md) | Pitfall log P-01–P-130, each with symptom / root cause / criterion / lesson |

**Before working on touch/GPU, read additionally:**
- [`research/EIGHT-STEPS.toml`](research/EIGHT-STEPS.toml) — the eight-step evidence for that hardware; no flashing while ⑦ is failing
- [`research/SOURCES.toml`](research/SOURCES.toml) — the list of reference sources that must be examined

---

## 1. Directory structure

```
docs/
├─ INDEX.md              this file
├─ engineering/          ★ core engineering documents (iron rules, pitfalls, hardware truth, eight-step spec, current state)
├─ research/             ★ eight-step evidence and research inventories (EIGHT-STEPS.toml / SOURCES.toml)
├─ state/                work-state snapshots (session directives, next steps, trust ledger)
├─ plans/                implementation plans
├─ audits/               comparison audits and diagnostic records
├─ reference/            long-term reference (decisions, issues, USB, history ledger)
├─ ops/                  runbooks
└─ archive/              out-of-date / superseded handoffs and old indexes
```

---

## 2. engineering/ — core engineering documents

| File | One-line summary |
|---|---|
| [`STATUS.md`](engineering/STATUS.md) | Current hardware state detail + 2026-11-11/11-12 change log (the long version of the README) |
| [`IOS27.md`](engineering/IOS27.md) | **iOS 27 branch (`feat/ios27`)**: iPhone 16 Pro Max (iPhone17,2), arm64e, xnu-12377 + Darwin 26, F0–F4 phase gates and IPSW hashes |
| [`EIGHT-STEP-SPEC.md`](engineering/EIGHT-STEP-SPEC.md) | Eight-step process spec: ① same model ② official ③ reverse engineering ④ wide search ⑤ plan ⑥ deep dive ⑦ verification ⑧ on device |
| [`FIRMWARE-REBUILD.md`](engineering/FIRMWARE-REBUILD.md) | **Firmware volume rebuild manual**: who is building, why it is not reproducible, Mu_Basecore must stay on the recorded pin (P-217), the four volumes in the field, P-154 closed and the experiment protocol for the next rebuild |
| [`BOOT-PROCEDURE.md`](engineering/BOOT-PROCEDURE.md) | **The single entry point for the boot procedure** (iron rule 8): gate → attach the serial capture first → `fastboot boot` → read "console never appeared" as a hang in early boot |
| [`HARD-RULES.md`](engineering/HARD-RULES.md) | Iron rules ★1–★35, each with source, hard rule and how to tell |
| [`PITFALLS.md`](engineering/PITFALLS.md) | Pitfall log P-01–P-130: symptom → real cause → how to tell → lesson |
| [`TAGS.md`](engineering/TAGS.md) | Tag policy: only three kinds, boot-proven, the main baseline and release milestones |
| [`PITFALL-TO-RULE-INDEX.md`](engineering/PITFALL-TO-RULE-INDEX.md) | Pitfall → iron rule reverse lookup table |
| [`TOOLBOX.md`](engineering/TOOLBOX.md) | Inventory of reusable tools and scripts |
| [`PLAYBOOKS.md`](engineering/PLAYBOOKS.md) | Runbooks PB-1–PB-10 |
| [`ANDROID-HW-TRUTH.md`](engineering/ANDROID-HW-TRUTH.md) | Hardware truth measured on the real Android device (protocols, registers, firmware paths) |
| [`K60-TOUCH-DT-EVIDENCE.md`](engineering/K60-TOUCH-DT-EVIDENCE.md) | Authoritative DT data for the K60 touch node |
| [`K60-TOUCH-CHECKLIST.md`](engineering/K60-TOUCH-CHECKLIST.md) | Touch eight-step checklist |
| [`TOUCH-STATEMACHINE.md`](engineering/TOUCH-STATEMACHINE.md) | The official Goodix driver state machine extracted section by section (481 lines) |
| [`ENVIRONMENT.md`](engineering/ENVIRONMENT.md) | Build environment, toolchain paths, SSH hosts |
| [`LOCAL-ASSETS.md`](engineering/LOCAL-ASSETS.md) | Index of local assets (reference repositories, firmware, images) |
| [`REPO-INVENTORY.md`](engineering/REPO-INVENTORY.md) | Every git repository and what it is for |
| [`DISK-HYGIENE.md`](engineering/DISK-HYGIENE.md) | Disk hygiene: free-space gate criterion, reclaim order, WSL virtual disk compaction (needs admin) |
| [`README.md`](engineering/README.md) | What this directory is and the reading order |

---

## 3. research/ — eight-step evidence and research inventories

| File | Description |
|---|---|
| [`EIGHT-STEPS.toml`](research/EIGHT-STEPS.toml) | **Gate data source**: the ①~⑧ evidence per piece of hardware, the three kinds of ⑦ verification, ⑧ success/failure prediction |
| [`SOURCES.toml`](research/SOURCES.toml) | **Gate data source**: the reference sources each subsystem must examine, filled in item by item with `examined` + `finding` |
| `01-same-hardware.md` | touch research ① same model |
| `02-official-docs.md` | touch research ② official |
| `03-reverse-and-device-data.md` | touch research ③ reverse engineering / forensics |
| `04-device-data.md` | touch research ④ device data |
| `05-plan.md` | touch research ⑤ plan |
| `06-deep-dive.md` | touch research ⑥ deep dive |
| `07-verification.md` | touch research ⑦ verification |
| `08-on-device.md` | touch research ⑧ on device |
| `09-CLOCK-FIX-PLAN.md` | GENI clock fix plan |
| `10-SE-HANG-ROUND3.md` | SE hang, round three diagnosis |
| `wifi/RESEARCH.md` | **WiFi eight-step ①②③**: PCIe0 cold boot on Pong with the same SoC and the same chip, the PWF2 firmware package, K60 local truth |
| `wifi/BOOT-DEATH-BISECT.md` | **WiFi series death-cause archaeology (static)**: the 0618 MHI injection does not exist, the 0011 stage gate and the 229 series are both ruled out by controls, the remaining differences and the missing control cells |
| `wifi/BLOB-RESIDENCY.md` | **The 11.19 MB firmware blob and the load boundary**: narrowest headroom 1.14× (117 MB image vs `ReadFile` 128 MB), the falsifiable claim, the five-cell discrimination matrix, the measured segment table across the whole family and the `z0` on-device verdict (silent) |
| `audio/RESEARCH.md` | **Audio eight-step ①②③**: Pong's ADSP PAS1 + AudioReach/PRM + WCD938x (about 107 KB), no official component, the K60 items still to be tested |
| `battery/RESEARCH.md` | **Battery ①②④**: the four flags of the ADSP GLINK handoff lease, the unlock chain, unit conversion |

| [`battery/HANDOFF-PUBLISH.md`](research/battery/HANDOFF-PUBLISH.md) | **ADSP handoff publisher**: early hook, persistent ownership, read-only live discovery / 104-byte publish, notification eligibility and offline tests; the platform adapter is wired, the board-level resources and the stopped proof are still missing |
| [`battery/INTEGRATION-ORDER.md`](research/battery/INTEGRATION-ORDER.md) | **ADSP handoff integration timeline**: the six steps and their before/after boundaries against IOKitBSDInit / battery / root mount, the default-off gate, the host assertion that nothing touches the handoff at zero and the future checklist |
| [`battery/PAS1-PROVIDER-CONTRACT.md`](research/battery/PAS1-PROVIDER-CONTRACT.md) | **PAS1 provider contract**: acquire/revalidate/abort parameters, return codes, persistent ownership and not-ready behaviour; the real provider is still the shared blocker for battery/audio/charger |
| [`battery/CARRIER-BLOB-PLAN.md`](research/battery/CARRIER-BLOB-PLAN.md) | **ADSP production blob contract**: frozen-order K60A ABI, 26 files / 23,506,184 bytes, the generator/verifier and the host assertion requirements; the Lead owns the build-strict / archive wiring, the full platform adapter is described below, the board-level ownership service is not installed |
| [`battery/PAS1-PROVIDER-INSTALL.md`](research/battery/PAS1-PROVIDER-INSTALL.md) | **PAS1 platform install**: the full callback/source/log matrix, the runtime install point, native SCM / mapping safety, 31/34 host scenarios; the board-level ownership/resources/stopped services are still missing, the hardware is unverified |
| `charger/01-SYMBOL-MAP.md` | **Charger ③ reverse engineering**: the 675 symbols and 232 functions of `qti_battery_charger_main_m81.ko`, external dependencies only pmic_glink/power_supply/typec/debugfs/panel |
| `charger/02-GLINK-CONTRACT.md` | **Charger GLINK contract**: client `battery_charger` / id `0x800a`, 16 B header, opcode table, four prop maps; the 104 B handoff only covers L0; §10 pins down the ADSP-side name-triple addressing (no port/GUID) |
| `charger/03-REVERSE.md` | **Charger key paths**: probe / write / callback jump table / subsys-up / ship mode, each with its raw objdump fragment |
| `charger/04-PROP-MAP.md` | **Charger property maps**: the .rodata offset of each of the four prop maps and their 25/13/7/187 entries, the wire prop_id is actually an **index** into that domain's map, cross-checked item by item against the 18 fields of the `K60Battmgr.c` field table |
| `charger/05-OPEN-QUESTIONS.md` | **Charger open questions closed**: the +0xc asymmetry, `0x37` shutdown, the unidentified `0x48`, type 1/2, the four requests in `check_status_work`, wireless upgrade 0x40–0x44/0x51, plus the 30 fields of the bcdev field table |
| `charger/06-SUBSCRIPTION-CONSTANT.md` | **Subscription reply constants pinned down**: `K60_BATTERY_NOTIFY_REPLY_TYPE = 1` / `_BYTES = 16`, based on reading the ADSP opcode-0x04 handler `0x60155910` instruction by instruction + a four-byte anchor + an exhaustive sweep of the 30 `0x800a` packet-building sites in the firmware; includes where the generator/tests go and the handoff section for the touch agent |
| `charger/07-DEVICE-CRITERIA.md` | **Charger ⑧ criteria**: subscription established (`subscription-ack=1/16` → `subscribed=1`), the four property ranges (3.3–5.0 V / 0.1–6 A / 1–100 % / 0–60 °C), the same window as Android (±60 mV, ±150 mA only at \|I\|≥100 mA, ±3 pp, ±3 °C, ΔT≤10 s), each with the verbatim failing line |
| `display/RESEARCH.md` | **Display conclusion layer (truth for this board)**: panel m11a 1440x3200 DSC cmd single DSI three modes 60·90·120, 5 power rails, DSI `0xae94000` / PHY `0xae94400` / MDP `0xae00000`, the XML gap and the owner it was handed to |
| `storage/RESEARCH.md` | **Storage conclusion layer (truth for this board)**: UFS PHY `0x1d80000` + `qcom,ufs-phy-qmp-v4-cape`, controller `0x1d84000` / ICE / HWKM, IRQ SPI 265, dual-source cross-check against liuqin |
| `memory/RESEARCH.md` | **Memory layout conclusion layer (truth for this board)**: DDR reserved regions and register windows, plus the cross-board boundary — DXE Heap `0xC7000000` and Kernel `0xBB000000` must never be copied across boards |
| `11-KEY-EVIDENCE-RING.md` | Key-evidence closure checklist |
| `GENI-ACCESS-PRECONDITIONS.md` | GENI engine accessibility preconditions |
| [`ios-mondrian-traps.md`](research/ios-mondrian-traps.md) | **Same phone, second port**: 16 KiB granule, the 9 GiB window and its four rules, a pinned physmap seed, the splash FB alias, the 607-byte boot-args ceiling, SPMI PPID, and the slot a failed boot deactivates |
| [`REFERENCE-INDEX.md`](research/REFERENCE-INDEX.md) | **Reference repository fact index (for humans)**: 42 reference repositories item by item with file:line + confidence, grouped by power/audio/WiFi/touch/display/GPU/storage/USB/battery; the machine-readable part comes from the same source into `SOURCES.toml` |

> 01–08 are the early research written one document per step; `EIGHT-STEPS.toml` is their structured summary and the gate data source.
> Where the two conflict, `EIGHT-STEPS.toml` wins.

---

## 4. state/ — work-state snapshots

| File | Description | State |
|---|---|---|
| `state/SESSION-DIRECTIVES-2026-11-07.md` | Ledger of user directives from the 2026-11-07 session | reference |
| `state/STATE-2026-11-07.md` | Snapshot of current truth on 2026-11-07 | **out of date**, `engineering/STATUS.md` is authoritative now |
| `engineering/BATTERY-INTEGRATION.md` | **Battery stack build integration**: 4 changes to the build script, the defconfig switch, the macro chain, when the archive is built, runtime behaviour without PAS1 |
| `BOOT-ARGS.md` | **Boot-args reference**: accepted value / default / trap for each argument, the 608-byte budget, the serial dependency between the three GPU switches |
| `state/TRUST-LEDGER.md` | Numeric trust ledger (T/E/C grading) | reference |
| `state/NEXT-STEPS.md` | The order of work at the time | **out of date** |

---

## 5. plans/ — implementation plans

| File | Description |
|---|---|
| `plans/GPU-ENABLE-PLAN.md` | Adreno 730 scanout enablement plan (47 KB, 6 sections) |
| [`plans/BACKLOG.md`](plans/BACKLOG.md) | **Daytime to-do**: catching up with upstream (fully dynamic query) + P0~P3 implementation priority |
| [`plans/GPU-TODO.md`](plans/GPU-TODO.md) | **GPU/Metal to-do**: the 8 performance commits in official AdrenoMetal, the pong-metal middle-layer diff, kernel-side alignment, the list of missing files |
| `plans/APPLY-PIPELINE.md` | The full procedure for generating and writing the iOS 16 OS window |
| `plans/K60-TOUCH-PARAMS.md` | K60 Goodix / GENI-SPI touch parameter table |
| `plans/120HZ-PORT-PLAN.md` | 120 Hz port plan |
| [`plans/WIFI-REBUILD-CHECKLIST.md`](plans/WIFI-REBUILD-CHECKLIST.md) | **WiFi control-image rebuild checklist**: rebuild from origin/main against the 4.5 GiB window and compare field by field against mhi3/mhi4; five hard differences (0010 assembly path, series 224 vs 229, the `.config` switches, the buttons node, the freeze blind spot) |
| The rest | see the directory |

---

## 6. audits/ — comparison audits and diagnostics

| File | Description |
|---|---|
| `audits/PONG16-DIFF-AUDIT.md` | Mechanical difference audit against the pong `ios16` branch |
| `audits/FORK-REVIEW.md` | Fork survey and absorption log |
| `audits/REFERENCE-WALL-AUDIT-2026-11-02.md` | Audit against the ios-sweet-k60 proven wall |
| `audits/USERLAND-ROUTES-2026-11-02.md` | Comparison of three userland routes |
| The rest | see the directory |

---

## 7. reference/ — long-term reference

| File | Description |
|---|---|
| `reference/DECISIONS.md` | Decision record SSOT (D-YYYYMMDD-NN) |
| `reference/ISSUES.md` | Issue ledger SSOT (I-YYYYMMDD-NN) |
| `reference/HISTORY-LEDGER.md` | commit-level history ledger |
| `reference/USB-LOG-CHANNEL.md` | Research on the USB kernel log channel |
| The rest | see the directory |

---

## 8. archive/ — archived

Out-of-date or superseded handoffs, old indexes and historical inventories, 16 files. **Do not use them as a current basis.**

---

## 9. Key files at the repository root

| File | Description |
|---|---|
| [`../README.md`](../README.md) / [`../README_EN.md`](../README_EN.md) | Device introduction and eight-step progress (Chinese and English cross-linked) |
| [`../CREDITS.md`](../CREDITS.md) | Contributors and every external source |
| [`../porting.toml`](../porting.toml) | The record for the 14 subsystems (data source for the website device page) |
| [`../board.toml`](../board.toml) | Device configuration and component selection |
| [`../AGENTS.md`](../AGENTS.md) | Repository-level agent conventions |
| `research/SUBAGENT-DELIVERABLES.md` | **Subagent deliverables ledger**: landed file + output assertion + commit, the gate verifies the assertion holds |
| `engineering/DIVISION-OF-LABOR.md` | **Upstream/downstream division of labour and repository coverage**: which ones we track, which we pick, why the reference implementation cannot be picked |

---

## 10. Gates and checks

```bash
python3 scripts/research-gate.py            # research completeness (SOURCES.toml)
python3 scripts/eight-step-gate.py --build  # eight-step ①~⑥
python3 scripts/eight-step-gate.py --flash  # eight-step ①~⑦ + ⑧ prediction
python3 scripts/porting-gate.py --quick     # porting.toml schema + README table consistency
python3 scripts/render-eight-step-table.py --check
```

The four gates run automatically before build / flash; any failure aborts.
