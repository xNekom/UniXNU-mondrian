# Pitfall → iron rule index (all 99 PITFALLS classified)

> **Purpose**: when a symptom turns up, find which class it belongs to here first, then read the full rule of the corresponding iron rule.
> **Maintenance**: a new P-NN must be filed under one of the classes below (or a new ★N created).
> Generated: 2026-11-11, distilled by `distill_pitfalls.py`

---

## Pitfalls covered by the twelve iron rules (★14 – ★25)

| iron rule | pitfalls covered | pitfall count |
|---|---|---|
| **★14 (HR-51) the four sources of truth in the build chain** | P-13, P-14, P-15, P-16, P-40, P-42, P-44, P-45, P-73, P-90, P-92, P-96 | 12 |
| **★15 (HR-52) three requirements for the patch format** | P-13, P-46, P-92, P-96 | 4 |
| **★16 (HR-53) gating switches** | P-36, P-43, P-47, P-53, P-55, P-58, P-69, P-97, P-98 | 9 |
| **★17 (HR-54) the three MMIO things** | P-01, P-02, P-63, P-64, P-78, P-82, P-83 | 7 |
| **★18 (HR-55) hardware protocol layer** | P-31, P-33, P-38, P-48, P-49, P-59, P-65, P-66, P-67, P-70, P-79, P-80, P-83, P-84, P-85, P-86, P-87, P-88 | 18 |
| **★19 (HR-56) evidence judgement** | P-04, P-05, P-06, P-07, P-08, P-10, P-21, P-22, P-23, P-41, P-45, P-56, P-60, P-71, P-72, P-81 | 16 |
| **★20 (HR-57) init/userland** | P-18, P-19, P-20, P-21, P-26, P-27, P-28, P-30, P-32, P-34, P-35, P-94, P-95, P-99, P-100, P-101 | 16 |
| **★21 (HR-58) subagent boundaries** | P-12, P-61, P-72, P-91 | 4 |
| **★22 (HR-59) repository and sync** | P-77, P-89, P-90 | 3 |
| **★23 (HR-60) do not reinvent the wheel** | P-75, P-76, P-80, P-81 | 4 |
| **★26 (HR-63) check the build script before placing a file** | P-115, P-116 | 2 |
| **★24 (HR-61) diff before editing a build script** | P-14, P-15, P-16, P-17 | 4 |
| **★25 (HR-62) compiles ≠ runs** | P-19, P-49, P-94, P-99 | 4 |

---

## Reverse lookup: find the iron rule by symptom

| symptom you hit | read this iron rule |
|---|---|
| the patch was changed but the build did not change | **★14** (the source of truth is SERIES-FINAL.txt; all three places must be edited)|
| `git apply` reports corrupt patch / new blank line / does not apply | **★15** (three hard format requirements)|
| the feature is implemented but never runs | **★16** (check the default value / arg spelling / #if wrapping / double gating)|
| MMIO writes have no effect / data abort / the whole machine hangs | **★17** (window big enough / virtual address / null check)|
| a hardware protocol reads no data | **★18** (decompile the controller layer / check pins and clocks against the same model)|
| a driver has no output in the log | **★19** (≠ it did not run; bring a reproducible command plus the raw output)|
| a change to init.c has no effect / a panic after rebuilding init | **★20** (first ask whether it is unavoidable; ldid-lite; -sectcreate)|
| a subagent finishes with zero output | **★21** (doable in a single window + must produce a file)|
| push hangs / old code is read | **★22** (push from the Windows side; pull after fetch)|
| implementing some feature from scratch again | **★23** (check zizhan / LOCAL-ASSETS / TOOLBOX first)|
| you want a file to appear on the device | **★26** (check build.py's data_seed / var.skel / offline dd first)|
| after editing the build script the whole layer does not link | **★24** (diff -u against the golden script first)|
| it compiles but blows up at run time | **★25** (you need an observable criterion at run time)|

---

## Unclassified high-risk pitfalls (memorise separately)

These are narrow in scope but expensive; they stay in PITFALLS and are looked up by number:

| pitfall | one line |
|---|---|
| P-09 | a hex block number used as decimal → one write lands 1.19 MiB off inside the OS window |
| P-11 | a whole-directory gitignore hits build dependencies by mistake |
| P-17 | `unixnu bootimg` layout error; the payload lands at an offset UEFI does not look at |
| P-24 | a kernel swap must rerun `patch-armcpu-validate.py --apply` |
| P-29 | the device's OS window content ≠ the local dmg; do not extrapolate from dmg block numbers |
| P-37 | `devfs_make_node(...,"%s",name)` creates the device as the literal `/dev/%s` |
| P-51 | `make -j8` buffers output; a log that does not update ≠ a stuck build |
| P-57 | `NativeMetal` has a dangling submodule declaration |
| P-62 | the brightness feature is not exposed to iOS at all |
| P-74 | `xcodebuild: command not found` (the firehose libraries were not seeded)|
| P-89 | a hanging push is WSL having no credentials (already in ★22)|
| P-93 | a union parent directory destroys the dyld cache (already in ★20)|
