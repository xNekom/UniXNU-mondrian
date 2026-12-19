# Hard iron rules

> ## Read before starting work (every environment fact is in the documents below, do not ask the user)
> **`docs/ENVIRONMENT.md`** — phone serial number / switching ADB to fastboot / Mac SSH credentials / WSL gateway / build commands
> **`docs/REPO-INVENTORY.md`** — inventory of the 48 local git repositories
> **`docs/LOCAL-ASSETS.md`** — index of official driver sources / firmware / disassembly artefacts
> **`docs/YIBIYA-PICK.md`** — analysis of what to adopt from the yibiya fork
> **`docs/PITFALLS.md`** — pitfalls already hit (88 entries)
>
> **`docs/PITFALL-TO-RULE-INDEX.md`** — **the reverse lookup from 99 pitfalls → 12 iron rules
>   (hit a symptom, look here first, and you know which iron rule to keep)**
> **`docs/TOOLBOX.md`** — **where every reusable tool lives and how to use it (search here before doing anything)**
> **`docs/PLAYBOOKS.md`** — **reusable procedures PB-1..PB-9 (copy-paste reproducible)**
> **`docs/DATA-VOLUME-DEPLOY.md`** — **three ways to put files on the Data volume**
> **`docs/PHK110-REFERENCE.md`** — 684-line study of the same-SoC neighbour project
> **`docs/K60-TOUCH-DT-EVIDENCE.md`** — the authoritative hardware data taken from Android for touch
>
> **Any environment question gets looked up in the documents above first; only probe when it is not there.**
> **Before doing a thing, search TOOLBOX for the tool and PLAYBOOKS for the procedure.**

---

# Chapter 1 Top-priority iron rules (violate one and you rework, no exceptions)

These 25 rules are the root causes distilled from the 99 PITFALLS entries; violating any one of them repeats the mistake.

> **Reverse lookup**: `docs/PITFALL-TO-RULE-INDEX.md` (look up which rule to keep by symptom)

## ★1 (formerly HR-33) Read the whole thing first; grepping first is forbidden

**Trigger**: you need the basis for a behaviour inside some driver or document.

**Rule**:
- Document **<500 lines** → **read it all, then act**; grepping fragments first is forbidden
- The same file gets **at most two greps** in one session; beyond that the method is wrong, switch to reading the whole thing
- A source function → **read the whole block** (including the surrounding comments and the call sites), do not grep a single line

**Why**: grep only gives you a fragment, you see neither the context nor the order. This session, more than once, it grepped the `msleep(100)` in the middle of `brl_send_config`, thought that was the end of it, and missed the caller's `reset()` and the re-read in `get_ic_info()`, so the config download succeeded but the chip never took it.

**Correct approach**:
```bash
# read the whole function (including 20 lines either side)
sed -n "$((N-20)),$((N+80))p" file.c
# or read the entire file
cat file.c
```

---

## ★2 (formerly HR-34) Every change must be able to point at a "file:line" basis

**Rule**:
- Before changing anything you must be able to state the basis, precise to the line: `goodix_brl_hw.c:493`
- "let's try it", "it might be", "roughly" are forbidden
- If you deviate from the document, you must write out the **measured counter-evidence** and log it in PITFALLS.md

**Why**: this session spent 200+ rounds on touch debugging, most of the time in the "guess an address → flash → failure" loop. A change that had a basis (such as the config three-phase protocol) worked first try.

---

## ★3 (formerly HR-27) Copy the checklist and execute it item by item; skipping steps is forbidden

**Rule**:
- Every piece of hardware has its own `docs/K60-<HW>-CHECKLIST.md`
- **No checklist, no touching that hardware's code**
- **No finished checklist, no code changes**; to change anything you must first point at "item N FAIL"

**Why**: skipping steps sends you back to hypotheses already ruled out, over and over.

---

## ★4 (formerly HR-28) A part choice needs success evidence from a same-model device

**Rule**:
- Before copying any implementation, confirm it was proven in a repository for the **same SoC / same chip**
- Touch: K60=GT9916R, the same part as ruby → copy the protocol layer from ruby
- **zizhan touch is ST FTS, not Goodix** → only its bus/power architecture can be referenced

---

## ★5 (formerly HR-40) Changes must be committed promptly

**Rule**:
- Commit as soon as one verifiable small step is done (compiles / verified on device / one logical change complete)
- **Saving it all up to commit "when everything is done" is forbidden**
- Dirty files in the main repo should be **≤5** at any time; >20 counts as a process violation
- The commit message must carry evidence (log file:line / sha256 / measured output)

**Why**: the dirty workspace is the **only** carrier of results after context compaction; one wrong operation and it is gone for good. This session measured `UniXNU-pong` with 387 dirty files and `pong-adreno` with 116, and the sync script could no longer rebase, so upstream updates could never come in.

---

## ★6 (formerly HR-44) The user saying the same thing twice = a documentation defect, write it in at once

**Rule**:
- The **second** time the user raises the same thing, write it into `ENVIRONMENT.md` or this file at once
- **Replying "noted" without putting it in a document is forbidden** — that is the same as not remembering it
- The reply must say which file and which section it went into

**Already burned by this one**: switching ADB to fastboot, the Mac being SSH-able, "we need to make an index", "commit changes promptly", "the 300-second reset is automated debugging".

---

## ★7 (formerly HR-17) Probe external resources for liveness before touching them

**Rule**:
```bash
# probe first, before anything that depends on an external machine (Mac / device / network)
fastboot devices || adb devices
ssh -o ConnectTimeout=8 <user>@<mac-host> 'echo OK'   # address and password live locally, never in the repository (iron rule 10)
```
Probe fails → change route or wait, **do not plan on an offline machine**.

---

## ★8 (HR-45) boot-args have a hard ceiling of 608 characters; measure the length before adding a parameter

**Where the limit comes from (XNU source, precise to the line)**

```
pexpert/pexpert/arm64/boot.h:26
#define BOOT_LINE_LENGTH        608

pexpert/pexpert/arm64/boot.h:69
char CommandLine[BOOT_LINE_LENGTH];
```

- The arm64 ceiling is **608 bytes** (including the trailing NUL) → **607 usable characters**
- arm32 is smaller: `boot.h:14` is 256

**Consequence of exceeding it**: boot-args get silently truncated, the tail parameters are lost or cut in the middle of a word, and the kernel dies before USB gadget init — **it shows up as "flashed it and nothing happened / no serial output"**, extremely easy to misdiagnose as a kernel panic or a driver problem.

**Iron rule (mandatory)**

1. **Measure the length immediately after every change to `G = (...)` in `packv15.sh`**:
   ```bash
   python3 - <<'PY'
   import io,re
   s=io.open('<workspace>/scratch/packv15.sh',encoding='utf-8').read()
   a=re.search(r'G = \("(.*?)"\)',s,re.S).group(1)
   print('chars=%d  limit=607  %s' % (len(a), 'OK' if len(a)<=600 else 'OVER'))
   PY
   ```

2. **Keep 8 characters of headroom**: the target is **≤600**, not ≤607.

3. **Delete an old parameter of equal length before adding a new one**, or use a shorter name.

4. **The packaging script must carry its own guard rails** (an assertion is already added in `packv15.sh`).

5. **The long parameters most easily overlooked**:
   ```
   37  pong_init_path=/private/var/pong/init
   33  pong_allow_unauthenticated_root=1
   27  k60_tolerate_cache_loader=1
   25  k60_skip_firmware_mount=1
   ```

**Addendum: the args in board.toml do not take effect**

The `G = (...)` in `packv15.sh` is what actually gets written into the boot-args at packaging time.
Changing `board.toml` has **no effect** on an already packaged image; change both, or change only packv15.sh.

---

## ★9 (HR-46) Branch hygiene, merge to main in time, keep README/porting.toml current

**The user stated this explicitly on 2026-11-10; do not remind me about these again.**

### 1. Clean up redundant branches

- **Finished old branches** (already merged into main, or explicitly abandoned) get deleted periodically
- **Branches untouched for a long time** (>30 days without a commit and nothing depends on them) get evaluated and deleted
- Before deleting, confirm the content survives in main or another branch:
  ```bash
  git branch --merged main          # merged, safe to delete
  git branch -v --sort=-committerdate  # sort by most recent commit
  git log main..<branch> --oneline  # empty = no unique commit, safe to delete
  ```
- **Deleting a branch with unmerged commits is forbidden** (unless you cherry-pick first, or confirm it is abandoned and record why)

### 2. A working branch with major progress merges into main in time

- **One hardware item / one milestone finished → merge to main at once**, do not leave it hanging for long
- Before merging: build passes + verified on device
- How to merge: `git checkout main && git merge --no-ff <work-branch>`
- After merging, run a build once to confirm main builds
- **Do not treat main as a rubbish bin**: main must be buildable at all times

### 3. The README must reflect the current real state

The README must contain (and keep updated as work progresses):
- The current per-hardware status table (CPU/UFS/display/touch/GPU/WiFi/Bluetooth/audio/baseband/USB/power)
- Each item using a real status word: `device-verified` / `implemented` / `partial` / `not started`
- **Calling implemented "done" is forbidden** (HR-37)
- Known limitations listed honestly
- Build and flash steps

### 4. porting.toml must follow the official spec and stay current

- `porting.toml` has an **official schema requirement**; fields and values must be compliant
- The `status` of every hardware area must match reality:
  - `device-verified` — has real-device log evidence
  - `implemented` — code done but not verified on a real device
  - `planned` — planned
  - An area not done **must still exist and be marked planned**, it cannot be omitted
- The `components` / `paths` / `inputs` / `evidence` fields get synced with code changes
- **Update porting.toml as soon as a hardware status changes**, do not save it up

### 5. Self-check list after every large commit

```bash
# branches
git branch --merged main | grep -v main          # should be emptied regularly
git log main..HEAD --oneline | wc -l             # commits unique to the working branch

# state documents
grep -c 'device-verified' porting.toml README.md
grep -c 'planned' porting.toml
```

**None of these are "do it when there is time", they are part of the commit process.**

---

## ★10 (HR-47) You must push after committing: a local commit does not mean the result exists

**The user stated this explicitly on 2026-11-10: "push every day after committing; the repositories on GitHub have had no push for days".**

### Rules

1. **Push immediately after committing**, do not save it up.
   ```bash
   git add -A && git commit -m "..." && git push origin HEAD
   ```

2. **Major progress must be pushed the same day**: after finishing one hardware item, fixing one blocker, or merging main, **push to the remote at once**. A local repository is invisible to everyone, including your future self.

3. **The daily scheduled job must include push** (already added to the 09:00 / 21:00 repository sync job).

4. **Self-check before pushing**:
   ```bash
   git status --porcelain | wc -l      # should be 0
   git log origin/main..HEAD --oneline # anything here must be pushed
   ```

5. **A failed push gets fixed on the spot**, it cannot be skipped:
   - Proxy problem → `scripts/fix-git-proxy.sh` (HR-41)
   - Diverged → `git pull --rebase` first, resolve conflicts by hand
   - Permissions → check the remote url and the credentials

### Why

In this session the main repo went several days committing locally only (`fix/k60-measured-high-window`
was 21 commits ahead of main and had never been pushed), which caused:
- The remote `main` stuck at `6c1e1f1`, badly out of sync with the real state
- Others (yibiya / Seanding1998 and other collaborators) could not see the progress
- One local disk failure and every result is lost

### Relation to HR-40

- **HR-40**: commit changes promptly (kept locally)
- **HR-47**: push promptly after committing (kept remotely)
- Both are required; neither alone is enough.

### What push covers in the daily job

The class B working repositories in `scripts/sync-all-repos.sh` should push after the rebase
(right now the script only does fetch+rebase, **the push needs to be added**).

---

## ★11 (HR-48) push must run on the Windows side; git inside WSL has no credentials and hangs silently

**Measured 2026-11-11, cost more than an hour.**

### Symptom

`git push` inside WSL **produces no output and never returns**; after `timeout` kills it, it is still "not pushed".
It looks like a slow network, a misconfigured proxy, an oversized pack — **none of which it is**.

### Real cause

```
$ GIT_TERMINAL_PROMPT=0 git push --force origin main
remote: No anonymous write access.
fatal: Authentication failed for 'https://github.com/...'
```

**The git inside WSL has no GitHub credential configuration at all:**
```bash
git config --global --get credential.helper    # empty
ls ~/.git-credentials                          # absent
```
git then tries to **ask for the username/password interactively**, but a background run has no TTY →
**it blocks forever on HTTP 401, printing nothing.**

### The Windows side has full credentials

```
git 2.54.0.windows.1
credential.https://github.com.helper = !'C:/Program Files/GitHub CLI/gh.exe' auth git-credential
Credential manager: git:https://github.com (User: Emilelu)
            gh:github.com:Emilelu
```

### Iron rule

1. **Every push runs on the Windows side**:
   ```powershell
   Set-Location 'E:\hackios\UniXNU-mondrian'
   $env:GIT_TERMINAL_PROMPT='0'
   git push --force --progress origin main
   ```

2. **Inside WSL only fetch / build / flash**, never push.

3. **Every non-interactive git command gets `GIT_TERMINAL_PROMPT=0`**, so a missing credential **errors immediately** instead of hanging.

4. **The standard order for diagnosing "push hangs" (do not suspect the network first)**:
   ```bash
   # ① does authentication pass? (fastest, exposes the real cause directly)
   GIT_TERMINAL_PROMPT=0 git push origin main 2>&1 | head -5
   # ② "No anonymous write access" = a credential problem -> push from Windows
   # ③ only if authentication passes and it still hangs, look at the network / pack size
   ```

5. **Tell GET from POST**: `ls-remote` / `fetch` are GET (anonymous read, they succeed),
   **`push` is POST and needs authentication**.
   **"ls-remote answers instantly but push hangs" is almost certainly authentication, not the network.**

### The lesson that came with it

Because of that illusion I changed `http.postBuffer=500MB`, `http.version=HTTP/1.1`,
and even rewrote the whole history with filter-repo — **none of it fixed the hang** (though the history rewrite
itself was indeed due). **Authenticate first, then talk about bandwidth and pack size.**

Measured: after switching to the Windows side, 21.77 MB / 8497 objects **pushed in one go**, under a minute.

---

## ★12 (HR-49) Reusable tools, procedures and commands get documented at once — do not wait for the user to remind you

**The user stated this explicitly on 2026-11-11, after reworking several times for "amnesia".**

### Rules

**During any operation, if any of the following happens, write it into the docs in the same turn:**

1. **You wrote a script / command sequence that works** → save it in `scripts/` or `scratch/`,
   and register it in the matching manual
2. **You found where a tool lives** (apfsck, linux-apfs-rw, mcopy, otool…) →
   write it into `docs/TOOLBOX.md`
3. **You got through a procedure never walked before or painful to walk** (such as dd'ing a whole partition,
   injecting a payload, mounting APFS, building userland) → write it up as step documentation
4. **You found an existing document that covers something incompletely** (for example the TWRP dd procedure
   only living in archive) → complete it, or reference it from the new manual
5. **You did the same step a second time** → that means the first time should have been documented, add it at once

### The criterion (one sentence)

> **"If the context got wiped, could the next person / my future self reproduce this step from the docs alone?"**
> No → write the doc.

### Where documents go (do not create scattered files)

| Content type | Destination |
|---|---|
| Environment facts (IP/credentials/serial port/device state) | `docs/ENVIRONMENT.md` |
| Procedures / iron rules / prohibitions | `docs/HARD-RULES.md` |
| **Reusable tool inventory** | **`docs/TOOLBOX.md`** |
| **Reusable procedures** | **`docs/PLAYBOOKS.md`** |
| A direction-specific manual for one subsystem | `docs/<TOPIC>.md` (such as `DATA-VOLUME-DEPLOY.md`) |
| Pitfalls hit | `docs/PITFALLS.md` |
| Where a file/repository lives | `docs/LOCAL-ASSETS.md` / `docs/REPO-INVENTORY.md` |

### Documents that exist because of this (examples)

- `docs/DATA-VOLUME-DEPLOY.md` — the three routes onto the Data volume (payload.img /
  dd unixnu / blob embedded in the kernel), including the local APFS tool inventory
- `docs/TOOLBOX.md` — where every reusable tool lives and how to use it
- `docs/PLAYBOOKS.md` — reusable procedures

### Counter-examples (really happened)

- **The TWRP dd of the whole 32 GiB unixnu partition** only existed in `docs/archive/`,
  so it had to be found again every time → now organised into `DATA-VOLUME-DEPLOY.md`
- **apfsck / linux-apfs-rw / Python APFS tools exist locally** but were never registered,
  so the user had to point out "there seem to be some python apfs tools locally too"
- **payload.img is FAT and can be injected with mcopy**; that was only discovered this time,
  while `packv15.sh` had been using mcopy all along and nobody wrote it down

### Execution requirement

**At the end of every turn ask yourself: did this turn produce anything reusable? If yes, write it.**

---

## ★13 (HR-50) A pitfall must be written into the docs **in the same turn**, and promoted to a searchable entry

**The user raised the same problem three times, which shows "documenting" itself has no enforceable form.**

### What counts as a "pitfall" (must be recorded)

If any of the following happens, **write it in the same turn, saving it up is not allowed**:

1. An operation **failed once and then got fixed** (build failure, patch would not apply, script error, boot panic)
2. **The same thing was done a second time** (which means the first time should have been documented)
3. A **tool/resource could not be found** (SDK, script, driver source, credentials) — run `find` over the whole disk first to confirm
4. **A hypothesis was overturned by measurement** (AVDD, report address, init being able to start…)
5. A **parameter/switch** exists but never took effect (0391 never entered series, `k60_panic_reset` never passed)
6. **It looks like it compiles but blows up at run time** (init with ncmds=10, union mount of Extensions)

### Where to record it (by type, no scattered files)

| Type | Destination | Requirement |
|---|---|---|
| Pitfall hit | `docs/PITFALLS.md` | number `P-NN`, with: symptom / real cause / correct approach / discriminating command / lesson |
| Process rule | `docs/HARD-RULES.md` | number `HR-NN`; the most important go into "Chapter 1 ★N" |
| Reusable tool | `docs/TOOLBOX.md` | path + usage + **default scan scope** |
| Reusable procedure | `docs/PLAYBOOKS.md` | number `PB-N`, copy-paste reproducible |
| Environment fact | `docs/ENVIRONMENT.md` | path/credentials/version, one sentence to look up |
| Authoritative hardware data | `docs/K60-<HW>-DT-EVIDENCE.md` etc. | the raw values read from the real device + where they came from |

### Hard formal requirements (otherwise it is not recorded at all)

1. **A PITFALLS entry must be findable by grepping a symptom keyword**
   — for example searching "new blank line at EOF" must hit P-96.
2. **Every entry must carry a "discriminating command"**: next time the same symptom appears, one command confirms whether it is this pitfall.
3. **When you find that an existing document said it but nobody executed it, write the way to execute it into the iron rules** (this rule exists because of exactly that).
4. **Tool entries must state their "scope of action"**:
   `fix_hunk_counts.py` used to hardcode two paths → new patches were not processed → the same as having no tool.
   It has been changed to scan `patches/xnu/*.patch` by default.

### End-of-turn self-check (three items)

```
□ Did anything fail this round and then get fixed? -> write P-NN
□ Did I do the same thing twice this round?      -> write PB-N or TOOLBOX
□ Was there a resource I assumed absent but which exists? -> write ENVIRONMENT + P-NN
```

**If any one is "yes" and no document was written, this turn does not count as done.**

### Violation record (really happened)

| Date | Violation | Cost |
|---|---|---|
| 2026-11-11 | The iPhoneOS SDK being at a custom path on the Mac was not recorded | wasted 1 round studying how to install Xcode, while the SDK was there all along |
| 2026-11-11 | The three patch hunk requirements were not recorded | 0404 reworked 4 times |
| 2026-11-11 | `fix_hunk_counts.py` only scanning hardcoded paths was not recorded | new patches unprocessed, line counts redone by hand |
| 2026-11-11 | **This iron rule itself was never established** | the user raised the same problem three times |

---

## ★14 (HR-51) The build chain has four sources of truth; changing the wrong place is no change

**Source**: P-13/P-14/P-15/P-16/P-40/P-42/P-44/P-45/P-73/P-90/P-92/P-96 (12 pitfalls)

**Four iron laws**:

1. **`patches/xnu/series` is an artefact; the source of truth is `scratch/SERIES-FINAL.txt`**
   (P-90). `buildv15.sh:12` overwrites it with `cp -f` every time. Changing series means changing the latter first.

2. **A patch change touches three places; miss one and it gets overwritten** (P-44):
   ```
   ① E:\hackios\UniXNU-mondrian\patches\xnu\<name>.patch   (repository)
   ② /tmp/usb-cdc-mainline/device/patches/xnu\<name>.patch (build input)
   ③ build tree .cache/xnu-work/<target>                   (applied state)
   ```

3. **The build reads `$B/tree/.cache/xnu-work`, not the device repo's `iokit/`** (P-40).
   `out`/`out2`/`out3` are historical trees, usable for comparison (P-42).

4. **A new patch is inserted at the end of series** (P-53); **the anchor depends on the real state
   after all preceding patches** (P-52) — it cannot be generated from memory, you must read the real file with `sed -n`.

**Self-check before every build**:
```bash
grep -n '<new patch name>' <workspace>/scratch/SERIES-FINAL.txt   # is it in the source of truth
cd <xnu-work> && git apply --check <patch>                       # does the context match
```

---

## ★15 (HR-52) The patch format has three hard git apply requirements; get one wrong and you rework

**Source**: P-13/P-46/P-92/P-96 (4)

1. **A new-file section must carry `@@ -0,0 +1,N @@`**, and N = the actual number of `+` lines.
   A missing hunk header → `git apply` **silently creates a 0-byte file** (P-13).
   Deleting lines without updating N → `corrupt patch` (P-96).

2. **The last line of a new-file section must not be a bare `+`**
   → `git apply` reports `new blank line at EOF` and refuses (P-96).

3. **The context must match verbatim**, including skipped middle lines;
   two patches inserting at the same anchor → the second one always fails, changing line numbers does not help (P-92).
   Merge the patches or change the anchor.

**Fixed procedure** (PB-10):
```bash
python3 <workspace>/scratch/fix_hunk_counts.py   # scans all of patches/xnu by default
python3 <workspace>/scratch/fix_bare_lines.py
cd <xnu-work> && git apply --check <patch>           # must print nothing
```
**`patch --dry-run` passing does not count** — the build uses `git apply`, which judges more strictly.

**Hand-writing `@@` line numbers goes wrong repeatedly (P-109) — generate the patch with `difflib.unified_diff`**:
```python
orig = open(source_file).read().split('\n'); new = list(orig)
i = next(i for i,l in enumerate(orig) if l.strip() == 'target line')   # locate by content
new = new[:i] + NEW + new[i:]
d = list(difflib.unified_diff(orig, new, fromfile='a/x', tofile='b/x',
                              lineterm='', n=3))
open(patch,'w').write('\n'.join(['diff --git a/x b/x'] + d) + '\n')
```
**The source file must be a copy of the real build tree as of "before this patch"** (P-110: this machine has three different
`kern_exec.c` files; use the wrong tree and every anchor is wrong).

**The default behaviour of any bulk-modification tool must be "do nothing"** (P-102):
`fix_hunk_counts.py` was once changed to "scan all of `patches/xnu/*.patch` by default",
and one run wrongly modified 10 patches that were fine (one of them with 17 hunks).
Now it processes no file by default; paths must be passed explicitly.
**After running it, compare against the baseline with `git status` and keep only the expected files.**

---

## ★16 (HR-53) Gate switches: first check which function reads which arg, then discuss why it did not take effect

**Source**: P-36/P-43/P-47/P-53/P-55/P-58/P-69/P-97/P-98 (9)

**The common shape of this class of pitfall**: the feature is implemented, it just never runs.

**Three things to check, always**:
1. **The default value**: `static int x;` = 0 = off; with `enabled=0` it returns on the first line (P-36)
2. **The read site**: the **exact spelling** in `PE_parse_boot_argn("name", ...)`
   (P-97: `k60_panic_reset` ≠ `k60_autoreset`, they are two switches)
3. **The `#if` wrapper**: `#if defined(PONG)` is constantly false in some files and the code is deleted by the preprocessor (P-43)

**Double gating** (P-58): audio/touch and others have **two** gates; setting only one does not execute;
getting both through can hang, so verify one at a time.

**A stage gate must be inserted "before the dangerous call"** (P-69), not after.

**boot-args are a shared budget** (HR-45, hard limit 608):
the **safe order** for freeing characters (P-98):
```
Low risk: epoch / k60_touch_delay / k60_touch_diag / k60_touch_bb_us (the source has defaults)
High risk, do not touch: k60_skip_iosurface / pong_software_keybag / amfi_get_out_of_my_way
              / cs_enforcement_disable / k60_usblog
```

---

## ★17 (HR-54) Three MMIO things: the window must be big enough, the offset must be real, the address must be virtual

**Source**: P-01/P-02/P-63/P-64/P-78/P-82/P-83 (7)

1. **`io_submap` is only 8 MiB**; a full `ml_io_map` panics (P-63)
2. **The MMIO window must cover the highest pin offset**:
   a 64 KiB TLMM puts gpio71 (`0x147000`) out of bounds → every write lands nowhere (P-82/P-64)
3. **`rd()/wr()` must be called with a virtual address**; a physical address → data abort (P-78, twice)
4. **A big-window read does not mean it really read**: one interface tops out at 8 bytes per transfer,
   the "data" in 48/64-byte reads is a wrap-around illusion (P-83)

**Before every MMIO access**:
```c
if (!map) { printf("map failed %#lx\n", phys); return; }   // must check for null
```

---

## ★18 (HR-55) Hardware protocol layer: decompile the controller first, then write the protocol; a same-model chip can be copied but must be checked

**Source**: P-31/P-33/P-38/P-48/P-49/P-59/P-65/P-66/P-67/P-70/P-79/P-80/P-83~P-88 (18)

1. **Decompiling only the protocol layer is not enough, the controller layer must be decompiled too** (P-80)
2. **Do not blindly try "vendor private registers"** — twice it reset the whole device (P-79)
3. **A same-model chip's protocol can be copied directly, but pins/clock/power must be checked independently**:
   K60 GT9916R is the same part as ruby → the protocol can be copied;
   but **MISO is GPIO 17, not 16** (P-70), and **GENI SE is SE4, not SE1** (P-38)
4. **ruby's MT6360 register offsets cannot be applied to pm8350c** (P-85)
5. **SPMI PPID is only 12 bits**, so scanning `0x4000+` never matches (P-84)
6. **RPMh uses ACTIVE TCS4, not slot0** (P-86);
   **the completion criterion is `CMD_STATUS`, not `IRQ_STATUS`** (P-87)
7. **`CMD_ROOT_OFF` (bit31) is a hardware authorisation control, software cannot write it** (P-66);
   **`cbcr bit31=0` means "not turned off", not "not turned on"** (P-67)
8. **Accessing an SE with its clock off hangs the whole device** (P-49) — "it gets through configuration()" is the disaster

---

## ★19 (HR-56) Judging evidence: not in the log ≠ not running; a single field does not decide completeness

**Source**: P-04/P-05/P-06/P-07/P-08/P-10/P-21/P-22/P-23/P-41/P-45/P-56/P-60/P-71/P-72/P-81 (16)

1. **"The log has no output from that driver" does not mean "the driver did not run"** (P-56)
2. **Do not judge completeness from the `status` field alone**, read the measured record (P-71)
3. **A deliverable directory existing ≠ the deliverable is done** (P-72)
4. **Identify a version by "the combination of log strings"**, not by file name or a single marker (P-21)
5. **An image booting with a 0-byte log ≠ the device is broken**, compare against a historical image first (P-41)
6. **Same name, different object**: `scratch/payload-0461.img` ≠ the payload inside `boot-0461` (P-23)
7. **Do not infer a repository's coverage from one `summary` line** (P-81)
8. **"120Hz is in effect" is wrong wording**: software frame pacing ≠ the panel switching mode (P-60)
9. **Count-type assertions expire**: `count==N` goes stale as the code changes (P-05)

**Hardened criterion**: any "done/in effect" claim must give a
**reproducible command + the raw output**; indirect inference is not accepted.

---

## ★20 (HR-57) init / userland: do not rebuild a binary that works, do it on the kernel side

**Source**: P-18/P-19/P-20/P-21/P-26/P-27/P-28/P-30/P-32/P-34/P-35/P-94/P-95/P-99/P-100/P-101 (16)

1. **Before rebuilding a "binary that works", verify the new feature really cannot be done without it** (P-101)
   — the kernel side can often do the same thing (0340 deploying libpong-ui is the precedent)
2. **Do not hand-compile init**: `-static` is not implemented in `ld64.lld 18`,
   the artefact comes out dynamically linked → `EXEC_EXIT_REASON_BAD_MACHO` (P-19)
3. **The correct tool for signing is `ldid-lite.py`** (P-99):
   macOS 26 codesign produces an 18 KB signature, only 408 B boots
4. **`__entitlements` must go into the `__TEXT` segment via `-sectcreate`**, not a codesign blob (P-99)
5. **`-headerpad` has no effect on static linking**; ldid-lite needs the space to already exist (P-100)
6. **`bindfs` on the sealed root is always EPERM** (P-27);
   **a union parent directory over `/System/Library/*` breaks the dyld cache → pid 1 panic** (P-93)
7. **`mount("apfs", ...)` returns `ENEEDAUTH(79)` for some volumes** (P-28)
8. **A kernel file write must use `vnode_close(vp, 0, ctx)`**; passing `FWRITE` panics (P-18)
9. **"A binary that boots" must go into the repository at once** (P-104):
   an init that ran on the device once existed only in `/tmp/initbuild/`, and as soon as `0391` took effect it was permanently overwritten and lost.
   `/tmp` is not storage; identify a version by its **log signature string**, not by file name or size.
10. **Read the consumer code before mounting anything** (P-105): `PongMetalPlugin.mm:174` already searched
    both `/System/Library/Extensions` and `/private/var/pong`,
    and the latter is writable, so bindfs/mkdir on the sealed root was never needed at all.
    On the sealed root `mkdir`=EROFS and `bindfs`=EPERM (P-27), stop trying.

---

## ★21 (HR-58) A subagent may only take tasks that "fit in one window + must produce a file"

**Source**: P-12/P-61/P-72/P-91 (4)

1. **An open-ended task ("debug until it works") spins and exits with zero output** (P-91)
2. **One subagent does one thing that fits one window**, and **must produce one file**
3. **A subagent's conclusion must be cross-verified** (P-61)
4. **The main agent must read the core research documents itself**; do not send Explore to bring back fragments (P-12)
5. **Do not hand a task needing several rounds of hardware verification to a subagent**; the main agent does it

---

## ★22 (HR-59) Repositories and syncing: push on Windows, pull must really pull, align versions first

**Source**: P-77/P-89/P-90 (3)

1. **push must be on the Windows side** (P-89): WSL has no GitHub credentials and hangs silently waiting for a password
2. **`git fetch` without `git pull` = reading old code** (P-77)
3. **`patches/xnu/series` is an artefact** (P-90)

---

## ★23 (HR-60) Do not reinvent wheels: check zizhan / the official repositories / local tools first

**Source**: P-75/P-76/P-80/P-81 (4)

1. **Acting without checking `UniXNU-zizhan` (a superset on the same SoC) = guaranteed reinvention** (P-76)
2. **Skipping eight-step ③ (Android decompilation) → wrong protocol, the whole stretch wasted** (P-75)
3. **Search for tools/sources/firmware that already exist locally first**: `docs/LOCAL-ASSETS.md` + `docs/TOOLBOX.md`
4. **A "this resource does not exist" conclusion must be confirmed with `find` over the whole disk first** (P-95:
   the iPhoneOS SDK was on the Mac all along, `xcrun` just could not see it)

---

## ★24 (HR-61) `diff -u` against the golden script before changing a build script

**Source**: P-14/P-15/P-16/P-17 (4)

1. **Deleting two `LD_KERNEL_ARCHIVES` lines leaves the whole platform driver layer unlinked** (P-14)
2. **A `cp -a` over an existing `tree/` makes unixnu skip the entire patch application** (P-15)
3. **Cleaning `tree/` also deletes `.cache/fakeroot` and `.cache/sources`** (P-16)
4. **The layout produced by `unixnu bootimg` is wrong** (P-17)

---

## ★25 (HR-62) "It compiles" does not mean "it runs": runtime criteria come first

**Source**: P-19/P-49/P-94/P-99 (4)

1. **Two files are both legal arm64 Mach-O, one boots and one panics** (P-94):
   the criterion is `ncmds=9` + a 408 B signature, not "compiles without error + codesign passes"
2. **ncmds / signature size / the load command list all get checked**
3. **"It gets through configuration()" can be the disaster** (P-49)

**General form**: any judgement of "success" **must have a runtime-observable criterion**;
it cannot stop at "compiles / the tool returned 0 / the file exists".

4. **The boot critical path (kernel init → `exec launchd`) forbids large IO** (P-112/P-114):
   seven controlled comparisons nailed it — any file write on the kernel side dies; **writing 124 B in init is safe (pid 276)**,
   but **copying 51 MB at the same place dies (0-byte log)**.
   ⇒ the criterion is "doing synchronous large IO on this path", not "kernel vs userland".
   A small file (<1 KB) can serve as a probe; a large file (MB scale) must move after launchd,
   or fork a background process, or be async.

5. **No synchronous large IO on the boot path** (P-108): synchronously copying 51 MB inside an
   early boot function like `native_owner_data_prepare` leaves USB gadget no time to enumerate, and the result is
   **0-byte log + reset**, which looks like a kernel panic but is really a boot that is too slow.
   A large file gets done after init, or async, or exactly once when genuinely missing.
5. **Idempotent logic judges what is missing item by item**: it is not "check one representative file and skip everything",
   and not "copy everything every time" either. P-107 missed the seed, P-108 turned into copying everything each time; both extremes are wrong.

---


---

## ★26 (HR-63) Before putting something on the file system, check how the build script puts it there

**Source**: P-115 / P-116 (7 crash experiments) + the entire history of DATA-VOLUME-DEPLOY.md

**The problem this iron rule solves**: to get a file onto the device, the first reflex is "write it at run time",
and that is wrong. The official porting projects almost all solve it **at build time**.

### Fixed order (no skipping)

1. **Look up the build script's Data/seed entry points**
   ```bash
   grep -n 'data_seed\|var\.seed\|var\.skel\|userdata\|data_image' userland/build.py
   grep -rn 'var-seed\|data-2g\|install.*ufs.*data' scripts/
   ```
2. **Look at the consumer side in init**: how `prepare_var()` parses `var.skel`
   — **list every branch of `field[0][0]`** (`d`/`l`/`f`),
   do not conclude as soon as you see the first branch.
3. **Check whether an offline loading tool already exists**
   ```
   scripts/data2g-install.sh        # dd straight to unixnu from the Android side
   scripts/install-pong-ufs-data.py # the same shape as the official one
   scripts/build-pong-userdata-image.py
   ```
4. **Only when none of the above holds**, consider writing at run time. And it must respect ★20 item 4
   (large IO is forbidden on the boot critical path).

### Hard constraints

- **Total `var.skel` size < 64 KiB** (`static char buf[65536]` in init).
  Directory entries are cheap, file entries must be counted out.
- **The source path of the `f` lines in `var.skel` is `/pong/var-seed/` on the sealed root**,
  that is, **baked into the OS image at build time**. It cannot be changed at run time.
- **Do not count on `mount("msdos", "/dev/md0")` working on the boot path**:
  measured from both kernel and init, the device resets before USB enumeration (0-byte log).

### Counter-examples (really wasted this session)

| Approach | Cost |
|---|---|
| mount + copy inside `native_owner_data_prepare` | 4 crashes |
| mount + copy 51 MB inside init | 1 crash |
| hand-writing a `copy_one_file()` loop | 2 compile failures (`snprintf`/`strcat` not in mini.h) |
| **reading `build.py data_seed()`** | **2 minutes, straight to the correct answer** |

---


---

## ★27 (HR-64) After changing an embedded binary, check the segment table; file size alone is not enough

**Source**: P-117 (the real cause of 7 crashes)

**Criterion**: the `__TEXT` segment `filesize` must be ≤ 16,384 (1 page).
Over that and exec fails, the symptom being **0-byte log + automatic reset**, with nothing to do with file I/O.

### Run this after every change to init

```bash
python3 - init <<'PY'
import struct, sys
d = open(sys.argv[1],'rb').read()
n = struct.unpack_from('<I', d, 16)[0]; off = 32
for _ in range(n):
    c, s = struct.unpack_from('<II', d, off)
    if c == 0x19:
        seg = d[off+8:off+24].split(b'\x00')[0].decode()
        fo, fs = struct.unpack_from('<QQ', d, off+40)
        if seg == '__TEXT':
            print('__TEXT filesize=%d %s' % (fs, 'OK' if fs <= 16384 else 'OVER 1 PAGE!'))
    off += s
PY
```

### Three hard rules

1. **About 600 B of `__TEXT` is left** (measured on the 35.5 KB version: `__text` 9,692 + `__cstring` 4,141
   + `__const` 337 + `__entitlements` 237 + header 1,344 = 15,751 / 16,384).
   **Delete an equal amount of dead code before adding a feature.**
2. **An uncalled `static` function still gets compiled and still takes `__TEXT`**.
   Removing a feature means deleting the function body too; commenting out the call does nothing.
3. **For a "0-byte log", check the segment table first, then everything else**. This symptom has been blamed
   wrongly 3 times in this project (P-108 synchronous large IO / P-112 kernel creating a file / P-114 large IO on the boot path), all wrong.

### Ways out when it does not fit

- Split into stages: `init` + `/private/var/pong/init2` (init exec's it)
- Move it back to the kernel side (the kernel has no single-page `__TEXT` limit)
- Let the compiler put large constant arrays in `__DATA` (drop `const`, or use `__DATA,__const`)

---


---

## ★28 (HR-65) For a "0-byte log", check whether logging is on first, then check the code

**Source**: P-118 (8 crashes in one day on 2026-11-11, all from a missing `debug=0x140`)

### Hard rules

1. **The logging items in boot-args are a red line; no trimming may touch them**:
   ```
   debug=0x140  applog=1  k60_console_export=1  k60_usblog=2  epoch=<fixed value>
   ```
   Miss any one → the host sees 0 bytes, while the kernel may be perfectly healthy.
2. **The check order when you see a 0-byte log** (no skipping):
   ```
   ① do the args carry debug=0x140 / applog / k60_console_export / k60_usblog
   ② diff the args against the last image that booted (one command)
   ③ only then look at the kernel / init / patches
   ```
3. **Compare against the "golden args" before every flash** (the [A] item in gate.py enforces this).
4. **A manual pass such as `--force-new-series` cannot be used for the args red line**.

### Diagnostic command

```bash
# extract args from the image and compare them against the golden set
mcopy -n -i <img> ::/EFI/UniXNU/unixnu.toml /tmp/x.toml
GOLD="debug=0x140 applog=1 k60_console_export=1 k60_usblog=2 epoch="
for t in $GOLD; do
  grep -q "$t" /tmp/x.toml || echo "❌ MISSING: $t"
done
```

### Why this deserves its own iron rule

In one day, because of this one missing item:
- I rebuilt the init binary 6 times (`__TEXT` spanning pages, `BUNDLE_FIXUP`, bundle copy, mount probe)
- I changed the kernel patch 3 times (0404 writes the file, audit only, removal)
- I ran 8 flash experiments
- I wrote P-117 (single-page `__TEXT`) — **that entry is a real constraint, but it was not the cause of death that time**

**If I had diffed the args the first time I saw 0 bytes, none of this would have happened.**

---


---

## ★32 (HR-67) Following upstream must cover "all branches", and must be able to report "what is new"

**Source**: two corrections from the user on 2026-11-11
1. "He keeps creating new branches too — doesn't that mean there is more to copy? The upstream tracking script has to cover all branches"
2. "He may create new branches from time to time. What I want is to sync every new commit on all his branches in time"

### The facts at the time

- The `yibiya-upstream` mirror used a **single-branch refspec**:
  `+refs/heads/upstream-fix:refs/remotes/origin/upstream-fix`
  → `git fetch --all` only ever pulled one branch; the other 5 branches (including
  `fix/ui-startup-blob`, created that same day, carrying 319 commits our main does
  not have) were **never downloaded**.
- `yibiya` appeared 0 times in `sync-all-repos-v2.sh`; the script only fetched and
  never recorded SHAs, so even when something was pulled it could not answer
  "what is new this time".

### Hard rules

1. **Every `*-upstream` mirror must use an all-branches refspec**:
   ```bash
   git config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'
   ```
   Any `+refs/heads/<single-branch>:` form is a defect.
2. **`fetch --all --prune` is mandatory**, so branches deleted upstream are cleaned up locally too.
3. **An incremental state file is mandatory**: `<workspace>/.upstream-branches.json`
   records the last SHA seen for each branch of each repository. Verdicts:
   - a branch absent from the state → `[new branch]` + list the last 5 commits
   - SHA changed → `[updated]` + list every commit in `old..new`
4. **Single entry point**: `python3 <workspace>/scripts/track-upstream-branches.py`,
   already wired into `sync-all-repos-v2.sh` and run automatically on every sync.
5. **Do not look only at the main branch**. The lesson of 2026-11-11: the answer was in
   `f291b52` on `fix/ui-startup-blob` (moving CFPreferences from a constructor to the
   main queue), and that branch had never been downloaded because of the refspec limit.

### The 30-second check

```bash
# every mirror's refspec must be all-branches
for d in <workspace>/references/*-upstream; do
  printf '%-40s %s\n' "$(basename $d)" "$(git -C "$d" config --get remote.origin.fetch)"
done
# a +refs/heads/<specific-name>: appearing is a defect
```

### Why this deserves its own iron rule

By following "only one branch" I missed:
- `fix/ui-startup-blob`: 319 commits, including the direct fix for the backboardd crash
- `feat/first-frame-20261107`: GPU first frame, the 0365 that stops the screen repaint, the 0358/0364 that fix the ~70s reset
- `UniXNU-pong-upstream`: 8 branches (including ios16, native-ios18e, write-tracking)
- `pong-unixnu-upstream`: 14 branches

**Upstream is not a line, it is a tree. Following one line is working with your eyes shut.**

---


---

## ★33 (HR-68) porting.toml is maintained to the official spec, and the schema gate must run after any change

**Source**: P-128 (2026-11-11, the official site's device page showed `'str' object has no attribute 'get'`)

### Hard rules

1. **Read the spec before writing `porting.toml`**: `https://unixnu.com/zh/porting/records`.
   Do not write from intuition; the schema cannot be guessed.
2. **Every element of `evidence` must be a table** with `kind`/`reference`/`result`:
   ```toml
   evidence = [{ kind = "device", reference = "evidence/<log>/console.log",
                 result = "the log line actually observed" }]
   ```
   A bare string is legal TOML, but it violates the record schema and makes the official site's renderer crash.
3. **None of the 14 required sections may be missing**:
   configuration / firmware / cpu / memory / storage / display / input / gpu /
   network / cellular / audio / power / packaging / diagnostics.
   For a capability we do not have, fill in `not-applicable` and explain why in `limits`.
4. **`status` may only be**: `planned` / `implemented` / `host-verified` /
   `device-verified` / `not-applicable`.
5. **The gate must run after a change** (the `[R]` items of `gate.py`):
   ```
   python3 <workspace>/scripts/gate.py --quick
   ```
6. **The official site is the only acceptance criterion**: after the change, confirm that
   `https://unixnu.com/devices/mondrian` renders normally; a local file that merely parses is not enough.

### The 10-second check

```python
import tomllib
d = tomllib.load(open('porting.toml','rb'))
for a in d.get('area', []):
    for e in a.get('evidence', []):
        assert isinstance(e, dict), '%s: evidence has a bare string' % a.get('id')
```

### Why this deserves its own iron rule

This pitfall has been **stepped in repeatedly**:
- Earlier, `[payload] trust_cache_sha256` in `board.toml` was written as a bare string,
  so every `--trust-cache` failed the board allow-list (mzyxsl's records hit the same thing)
- Now `porting.toml` has 12 bare strings in `evidence`
- Both times it was "valid TOML syntax but non-compliant schema", and both times someone else found it first

**Shared root cause: reading a format spec as a suggestion instead of as a protocol.**

---


---

## ★34 (HR-69) Protocol/model can only be confirmed by measurement; a same-SoC sibling port outranks a generic driver

**Source**: P-129 (2026-11-11, two flips BRL→GTP→BRL in one day, 40+ wasted flash cycles)

### Hard rules

1. **Never infer the bus protocol from a driver filename, module name or DT compatible.**
   `goodix_ts` may be either GTP or BRL; `xiaomi,m11a-spi` only says how the board
   wraps it. The only trustworthy method is **reading both register sets and seeing
   which one answers**:
   - BRL: `0x10000` → chip model string
   - GTP: `0x8140` → product ID + firmware version
2. **"the chip responds" ≠ "valid data was read".** An INT level change, or reading back
   non-zero bytes, does not prove the read timing is right. You must check **whether the
   data changes with external events**.
3. **A same-SoC sibling port takes priority over an official generic driver.**
   The order for finding a reference is fixed:
   1. same model (mondrian)
   2. **same SoC** (SM8475: PHK110 / d22ap / taro family)
   3. same peripheral chip (GT9916)
   4. official generic driver (Linux mainline)
4. **Bus cadence must come from measured values, not intuition.** The touch controller
   on SM8475 re-arms its response block on a ~20 ms beat (measured on PHK110);
   polling at 2 ms always reads inside an un-armed window, which shows up as
   "the data never changes".
5. **A flipped conclusion must be reflected in the documents in the same change**, and the
   flip itself recorded in PITFALLS, so a wrong conclusion stops steering later work.

### Registered sibling-port reference sources

| Repository | Model | SoC | Key documents |
|---|---|---|---|
| `Seanding1998/hakios-xnu-kernel` (`phk110-port`) | OnePlus Ace 2 / PHK110 | **SM8475** | `docs/phk110/waves/wave12c-electrical.md` (full record of the touch PASS), `wave20-launchd.md` (root cause of hw.target) |

### The 10-second check

```bash
# read each of the two register sets once; whichever returns structure is the right one
# note: at least 20ms must separate the two reads
```

**Core: do not guess, measure. And first look at what people on the same SoC already stepped in.**

---


---

## ★36 (HR-71) README / INDEX must stay in sync with the repository, with a gate as backstop

**Source**: two requests from the user on 2026-11-12
1. "keep UniXNU-mondrian/docs/INDEX.md updated"
2. "this one too — README updates need a gate as well, to make sure they stay current"

### Hard rules

1. **All three entry documents must be maintained together**:
   - `README.md` / `README_EN.md` — device overview, eight-step progress, structure, build
   - `docs/INDEX.md` — the master document index
   - `docs/engineering/README.md` — the sub-index of engineering documents
2. **Every `.md` under `docs/engineering/` and `docs/research/` must be registered in `docs/INDEX.md`**,
   and the ones under `docs/engineering/` must also be registered in that directory's `README.md`.
3. **Every relative link must point at a real file**. Dead links are not allowed.
4. **README and README_EN must link to each other and both carry the eight-step table marker block**
   (`<!-- EIGHT-STEP-TABLE:BEGIN/END -->`).
5. **README / INDEX must link `docs/engineering/STATUS.md`**,
   so detailed status has an outlet and does not get stuffed into the README.
6. **Gate**: `scripts/check-docs.py`, already wired into the `[T]` items of `gate.py`,
   and forced to run at the start of `clean_build.sh` / `flash.sh`. Any failure = build/flash refused.
7. **Dates, numbers and gate tables must reconcile** (added 2026-11-15, P-205):
   - README "last updated" must not be earlier than `STATUS.md` "this round updated";
   - the "iron rules ★1–★N" and "pitfalls P-01–P-M" figures written in README and README_EN must
     equal the real highest heading number in HARD-RULES.md / PITFALLS.md;
   - the gate table in README and README_EN must match the gates embedded in `build-strict.sh`
     (the `# --- gate-table:BEGIN/END ---` marked block) by both name and set.
   Gate: `scripts/check-readme.py`.

### The 10-second check

```bash
python3 scripts/check-docs.py
```

Only when it prints `✅ 文档一致性通过` is the work done. It checks:
- the total number of relative links and how many are dead
- INDEX coverage of `docs/engineering` + `docs/research`
- subdirectory coverage in `docs/engineering/README.md`
- Chinese/English cross-links and the eight-step table markers
- the `STATUS.md` reference

### Why this deserves its own iron rule

Stale documentation is not "forgot to update", it is **the absence of a mechanism that forces an update**:
- `docs/INDEX.md` sat untouched for five days, 2026-11-07 to 2026-11-12, and most of the
  40-odd file paths it listed were dead
- `docs/engineering/README.md` said "iron rules ★1–★32 / pitfalls P-01–P-127",
  when the real state was ★35 / P-130
- the README once grew to 174 lines, with the changelog, protocol corrections and status detail all stuffed in

**Documents are not written for people to read, they are written for a gate to check.** Documentation no gate checks will rot.

---


---

## ★37 (HR-72) Hardcoding upstream SHAs in to-dos and documents is forbidden

**Source**: the user pointed this out on 2026-11-12
> "yibiya 1b09728 — this documentation item needs to change. He may well have many new commits and new branches by daytime"

### The problem

The to-do I wrote contained concrete SHAs like `yibiya 1b09728` and `pong-ufs 138a9fb`.
Upstream can move every hour; a hardcoded SHA is waste paper the next day, and it misleads:
- the reader thinks "this is the only commit to take"
- there may already be 5 new commits, 3 of them more important
- once a SHA is force-pushed or rebased away, the object does not even exist

### Hard rules

1. **To-dos, plans and READMEs must not hardcode upstream SHAs.**
   Write "what to look up" and "how to look it up", not "take this SHA".
2. **The correct form**: give the query command + the criterion
   ```bash
   python3 scripts/track-upstream-branches.py 2>&1 | grep -A6 'yibiya-upstream'
   git log --oneline main..yibiya/fix/touch-gpu-bringup | head -20
   ```
   The criterion reads "touches K60/SM8475 hardware, the boot chain, or an item that failed ⑦ → take it".
3. **The exceptions where a SHA may be written**:
   - the evidence `revision` in `porting.toml` (the spec requires a 40-character SHA)
   - `cherry picked from commit <sha>` in a commit message (a trailer requirement)
   - a record of work already done ("taken in <sha>"), but the date must be given with it
4. **Upstream names may be written, version numbers may not**.
   "Pong's `port/ios18e-native-302` branch" is fine;
   "Pong's `138a9fb`" is not — a branch name is stable, a SHA is not.

### The 10-second check

```bash
# search to-do style documents for 7-40 character hex strings
grep -nE '\b[0-9a-f]{7,40}\b' docs/plans/*.md | grep -v 'revision\|cherry picked'
```

A hit is a violation.

### Why this deserves its own iron rule

A hardcoded SHA is the archetype of "looks precise, is in fact the most fragile":
- it really is precise at the moment you write it
- but the precision lasts only until upstream's next push
- and it removes the reader's habit of looking things up

**The stable approach is to write down the query method and the criterion, so every run gets today's truth.**

---

# Chapter 2 Rule text (by number)
## Iron rule 1 (HR-01): **Confirm `ml_io_map` succeeded before touching RSC/RPMh — the original "RSC must not be accessed" was a misdiagnosis**

> **Major correction, 2026-11-09 22:40**: measurement proves RSC (`0x17a00000`) **can be read and written safely**.

### The original wrong conclusion (withdrawn)
> "the first read of RSC (`0x17a00000`/`0x17a20000`) kills the whole machine; access forbidden"

### The truth
In the driver code:
```c
static vm_offset_t tlmm, gcc, se, rsc, cmd_db;
...
tlmm   = ml_io_map(TLMM_PHYS + gpio_offset, TLMM_SIZE) - gpio_offset;
gcc    = ml_io_map(GCC_PHYS, GCC_SIZE);
se     = ml_io_map(SE_PHYS, SE_SIZE);
cmd_db = ml_io_map_wcomb(CMD_DB_PHYS, CMD_DB_SIZE);
// ❌ missing: rsc = ml_io_map(RSC_PHYS, RSC_SIZE);
```

**The `rsc` global is always 0**, therefore:
```c
#define TCS(reg)  (rsc + 0xd00 + (reg))
wr(TCS(TCS_CONTROL), ...);   // writes physical address 0xd00 -> data abort
```

**This is not "RSC is dangerous", this is "a null pointer dereference".**

### Measured evidence (2026-11-09 22:40, kernel `d2eda50a`, image `9d03cc26`)
```
Pong touch: stage10 rsc=0xfffffff188f59000 cmd_db=0xfffffff188f69000   ← mapping succeeded
goodix: rails on (ldoc2=0x42c00, AVDD gpio71=1)                        ← RPMh write succeeded
system reached userland normally, 131,988 B of log, no hang
```

### The new iron rule
1. **Before any MMIO access, check that `ml_io_map()` returned non-zero**;
   a 0 return → print immediately and `return`, **never keep using that pointer**.
2. **RSC/RPMh is legitimate and usable**. RSC base addresses:
   - `rsc@17a00000`, `reg = <0x17a00000 0x10000 0x17a10000 0x10000 0x17a20000 0x10000 0x17a30000 0x10000>`
   - `reg-names = "drv-0","drv-1","drv-2","drv-3"`
   - **`qcom,drv-id = <0x02>` → APPS uses DRV 2 = `0x17a20000`**
   - `qcom,tcs-offset = <0xd00>`
3. Before writing RPMh, confirm `TCS_STATUS` is idle and follow the full `rpmh_write()`
   sequence (clear trigger/enable → write MSGID/ADDR/DATA → WAIT_FOR_COMPLETION → CMD_ENABLE → trigger → poll IRQ_STATUS → clean up).

### Lesson
**A conclusion of "this address must not be accessed" has to rule out the "the mapping failed and returned 0" layer first.**
An uninitialised pointer makes any address look "fatal". This has the same root as HR-14 (exists ≠ complete):
**taking the apparent symptom for the root cause.**

## Iron rule 2 (HR-02): **The full precondition sequence is mandatory before touching a GENI controller (SPI/I2C)**

### Consequence of violating it
**The whole machine dies with zero console output** (it dies before USB gadget init, so there is not even a log).

### The mandatory precondition order (from sheng `TouchProbe.cpp:399-424`)
1. **GPLL0 vote + wait for lock** (`GCC+0x62018` bit0, poll `PLL_MODE bit31`)
2. **QUP branch vote** (`GCC_VOTE`; note **on K60 it is QUP0 using bits 6-14, not sheng's QUP1 bits 18-26**)
3. **Wait for the branch clock to leave off**; the test must include HWCG (`!(cbcr & CLK_OFF) || (cbcr & 2)`)
4. **Configure the TLMM pin function** (**before** touching the engine)
5. **Map both windows: SE + wrapper**
6. If `IF_DISABLE_RO` bit0=1: `use_dma` or `allow_fifo_disabled` is required

### SoC addresses must not be copied from sheng
| Item | sheng (SM8550) | **K60 (SM8475)** |
|---|---|---|
| QUP wrapper | QUP1 `0xac0000` | **QUP0 `0x990000`** |
| Vote bits | 18-26 | **6-14** |
| GPLL0 enable | `0x52018` | **`0x62018`** |
| GCC base | — | `0x100000` |

**Key point**: "reading CORE is safe", which sheng verified on QUP1, **does not carry over to QUP0**.

### Where the evidence comes from
- `QcomGeniSpi/GeniSpi.h:211-212` ("the caller must know that" the SE clock is already running)
- `sheng/package/TouchProbe.cpp:399-424`
- `docs/research/GENI-ACCESS-PRECONDITIONS.md` (the detailed expansion of this document)

### How to check
```bash
grep -n 'geni_spi_init\|geni_transfer\|aw882xx_bus_init\|aw882xx_probe_one' <file>
```
**A hit = there must be a matching precondition sequence, and it must finish before the access.**

### Violations that have already happened (2026-11-09, twice)
| Driver | GENI | Result |
|---|---|---|
| Touch | SPI SE4 `0x990000` | hang with 0 log |
| Audio | I2C `0x880000` | hang with 0 log |

---

## Iron rule 3 (HR-03): **Before changing any MMIO access, check whether the address is in the "proven safe" set**

### Consequence of violating it
As above: the whole machine dies.

### Measured state as of 2026-11-09
**Proven safe** (executed on the real device and survived):
```
GCC window 0x1270004, 0x1270008, 0x1274dc, 0x1274e4, 0x1274e8, 0x1274f8, 0x162008
```

**Never executed** (**a new access = unknown risk**):
```
0x162018 (GPLL0 enable)
0x100000  (GPLL0 mode)
0x133000  (QUP0 CORE_CBCR)
0x13300c  (QUP0 CORE_2X_CBCR)
```

**Forbidden**:
```
0x17a00000, 0x17a20000 (RSC)
```

### How to check
```bash
# list every MMIO offset you added and check each against the list above
grep -oE 'gcc \+ 0x[0-9a-f]+' <file> | sort -u
```

### The correct approach for a new unknown address
Do not add several unknown accesses at once. **Add one at a time**, confirm survival on device, then add the next.

---

## Iron rule 4 (HR-04): **"0 log" does not mean "the code never ran" — verify the ring survived first**

### Why
- the touch/button driver initialises at **line 1160** of `bsd_init.c`, 180 lines before
  `k60_usblog_start()` (**line 1340**)
- early printf writes go into the ramoops ring and are replayed once USB is up
- **but**: `K60PREV none` means the ring did **not** survive the reboot (DRAM lost power)
  → the printf from the hang is lost permanently

### Therefore
| Observed symptom | What it actually means |
|---|---|
| log present, clean exit | the code ran and returned normally |
| **0 log** | hung anywhere **before USB enumeration**, **cannot be located from logs** |
| `K60PREV none` present | the previous boot's ring was not preserved (clean shutdown) |
| `K60PREV begin` present | the last boot was a warm reset, the ring has content (rare) |

### The correct diagnostic method
**Staged survival probe**: use a boot-arg to split the code into N stages, each one returning once it completes.
- criterion = `bytes` in `capture.json`: **>100KB alive / =0 dead**
- bisect to locate it, no log needed

### How to check
If you are about to "add a printf to see the last line" — **first confirm the ring survived** (`grep K60PREV` the historical logs).
If it did not survive, switch to the staged probe.

---

## Iron rule 5 (HR-05): **boot-args must be verified by extracting them from the payload, not by reading the packing script**

### Why
The `G = ("...")` in `packv15.sh` is only the **intent**; what actually goes into the image is the content of `/tmp/v15.toml`.
Any failure in between (mcopy fails, the template gets overwritten) produces "the script looks right, the image is stale".

### The correct method
```bash
ksize=$(python3 -c "import struct,io;print(struct.unpack_from('<I', io.open('$IMG','rb').read(), 8)[0])")
rat=$((4096 + ((ksize + 4095) / 4096 * 4096)))
dd if=$IMG of=/tmp/pay.img bs=1 skip=$rat count=201326592 2>/dev/null
mcopy -n -i /tmp/pay.img ::/EFI/UniXNU/unixnu.toml /tmp/toml.txt
python3 -c "
import io,re
s=io.open('/tmp/toml.txt',encoding='latin1').read()
m=re.search(r'args\s*=\s*\"([^\"]*)\"', s, re.S)
print(len(m.group(1).split()), 'tokens')
"
```

### Violations that have already happened
Once it turned out that the `boot-v15` image actually carried **25 tokens including `k60_touch_se=1`** (the dangerous version),
while `packv15.sh` showed 24 tokens without `touch_se` — a hanging image was nearly uploaded.

---

## Iron rule 6 (HR-06): **A patch must be generated from a "real tree", never hand-written as a hunk**

### Consequence of violating it
- `corrupt patch at line N`
- `unterminated conditional directive`
- lines lost after the patch applies (`#endif` swallowed)

### The correct procedure
```bash
# 1. clone a clean feed
git clone --shared --no-checkout <feed> /tmp/regen
git -C /tmp/regen checkout --detach <base-commit>
# 2. apply in series order up to "the patch before the target one"
# 3. edit the real files
# 4. generate the patch with diff -u
# 5. verify with git apply --check
```

### Where to insert a patch
**A new patch must go at the end of the series**, because its context was generated against "all previous patches applied".
Inserting it in the middle makes the following patches fail to apply.

### Violations that have already happened (≥4 times)
Hand-written `@@` counts swallowed `#endif`, a patch shrank from 931 lines to 364, and so on.

---

## Iron rule 7 (HR-07): **Every file the series references must exist and be committed**

### Consequence of violating it
**No clean clone can build.**

### Violations that have already happened (found 2026-11-09)
`patches/xnu/series:195` references `0403-k60-goodix-fw.patch`, and that file was **never committed**
(commit `6c1e1f1` only added the series line).

### How to check (mandatory after every series change)
```bash
cd <repo>
while read -r f; do
  [ -z "$f" ] && continue
  git ls-tree HEAD "patches/xnu/$f" | grep -q . || echo "❌ not committed or missing: $f"
done < patches/xnu/series
```

---

## Iron rule 8 (HR-08): **A build log that stops moving ≠ a stuck build**

### Why
`make -j8` buffers its output, and XNU's make only flushes at the end.

### How to check
```bash
pgrep -af 'make.*build_all' | head -1   # a process present = still compiling
```
**Do not** look at the mtime of `/tmp/build-v15.log`.

---

## Iron rule 9 (HR-09): **Do not rewrite what already works in the UI/display layer just to "use the official component"**

### Background
The official dependency order table says to use `GopFramebuffer` / `DisplayTimingProbe` / `AppleARMBacklight` / `GeniI2c`,
but our own display layer is **already verified on device**: first frame 1440×3200 + backlight + 120Hz + SpringBoard.

### Rules
- a **device-verified** capability stays **untouched** unless an official component solves a **specific defect**
- before swapping a component you must answer: "what concrete problem does the current implementation have? How does the official component solve it?"
- cannot answer = do not swap

---

## Iron rule 10 (HR-10): **Any "solved" conclusion must carry on-device evidence, otherwise mark it "inferred"**

### Forbidden phrasing
- "it should work"
- "it is officially verified, so it works for us too" (the SoC is different, see HR-02)
- "the code looks right"

### Required phrasing
| Level | Requirement |
|---|---|
| `device-verified` | on-device log/screenshot, with log path + line number + image sha256 |
| `host-verified` | a real compile run (`rc=0`), not `-fsyntax-only` |
| `implemented` | the code/patch exists and applies cleanly |
| `planned` | design only |
| **Inferred** | a logic chain only, **must not be the basis for action** |

### The five values the official validator accepts
`planned` / `implemented` / `host-verified` / `device-verified` / `not-applicable`
(hardcoded in `UniXNU/scripts/porting-record.py`)

---

---

## Iron rule 11 (HR-11): **Separate "build artefacts" from "state on the device disk"**

### Why this rule exists
On 2026-11-09 an audit agent searched 60 `boot-*.img` files, found 0 TWRP hits, and concluded
"TWRP is unavailable, reproducibility is grade C". **That conclusion is wrong.**

The reality: **TWRP lives in the `boot` partition on the device disk**, and `fastboot reboot recovery` gets you into it.
It is not our build artefact; a third party flashed it independently.

### Rules
When searching for whether a capability exists, the scope must be stated:

| Scope | What it decides |
|---|---|
| **Build artefacts** (`boot-*.img`, `out/`) | "what someone building from this repo gets" |
| **State on the device disk** (`/dev/block/by-name/*`) | "what the maintainer's machine can do" |

**Using build artefacts to deny a device capability = the wrong scope.**

### How to check
Before asserting "X does not exist", answer explicitly:
1. Am I searching build artefacts or the device disk?
2. If build artefacts, should this capability **by definition** be on the disk (like TWRP, or an already-formatted partition)?
3. Could it be a "precondition" rather than a "build artefact"?

### Violations that have already happened
`repro-audit/RISKS.md` §R7 concluded TWRP was unavailable (grade C) → in fact grade B (a standard flash operation).
See `docs/TWRP-FACT-CLARIFICATION.md`.

---

## Iron rule 12 (HR-12): **Verify every "known premise" before assigning a task or writing code, with its evidence and date**

### Why this rule exists
On 2026-11-09 I dispatched 5 subagents and **3 of them overturned the premise of their brief**. The agents were not at fault:
the briefs rested on **stale or wrong** assumptions, so the agents spent their time correcting instead of advancing.

| Subagent | Premise written in the brief | Reality (with evidence) |
|---|---|---|
| `5898cb8e` OS/power | "DarwinBoot is 129 lines behind upstream" | 2539/2829 are **bytes**, not lines; our `DarwinBoot.c` is **28 lines longer** (739 vs 711) |
| `7fe96011` SMMU | "we have three SMMUs of our own" | `pong_goodix.c` has **zero lines of SMMU** (all 5 copies measure `smmu=0`); the official `ArmSmmu4K` **is already compiled and in use under `drivers/PongAdreno/`** |
| `7fe96011` display | "K60 has no GOP" | it **does** (`SimpleFbDxe` at `APRIORI.inc:29`, `DXE.inc:45`); the reason it does not apply is a different one |
| `77f4d518` baseband | "K60 has no GLINK/QRTR/SMEM" | **it is all there at the DT level** (`qcom,smem` FDT:11809, `smp2p-modem` 11924, `glink-edge` 11309-11351, `mpss_region` 173-176); what is missing is **code** |

### Rules

**Before dispatching an agent**, ask three questions about every "we know X":
1. **Where is the evidence?** (file:line / log line / commit / sha256)
2. **From when?** (could it be stale)
3. **Is the scope right?** (build artefacts vs on the device disk, see HR-11)

**A premise without complete evidence must be written "to be verified" in the brief, not "known".**

### How to check
Every assertion marked "known / confirmed / proven" in a brief must be followed by a bracketed note:
```
(evidence: <file>:<line> or <log path>:<line>, <date>)
```
**Anything without that note gets rewritten as "to be verified".**

### The same applies to writing code
If a code change rests on something "known", `grep` to verify it first. In this round's `touch_thread`,
`ml_io_map(RSC_PHYS,...)` went in without checking "RSC access is forbidden" (HR-01, already recorded in 5 research documents),
and 4 rounds of investigation were wasted.

### Violations that have already happened
- 2026-11-09: 3 of 5 briefs carried a wrong premise
- 2026-11-09: `touch_thread` violated HR-01, 4 rounds of investigation thrown away

---

## Iron rule 13 (HR-13): **A conclusion must separate "what the software layer claims" from "what the hardware layer measures"**

### Why this rule exists
This round I wrote "120Hz is active" into `HANDOFF.md` as a conclusion, when in fact only **`refreshHz()` returned 120**.
No DSI mode-switch command was ever sent (`PongDsiPanel.cpp` only sends `0x11/0x29/0x51`).

### Rules
| Statement | Evidence required |
|---|---|
| "hardware X is active" | a hardware-side measurement: scope / panel self-report / register readback confirming the switch |
| "the software layer is configured for X" | the code path + a log print |
| "the log shows X" | the log text itself |

**Forbidden**: going straight from "the software layer printed X" to "hardware X is active".

### How to check
For every sentence of the form "XX is active / works / succeeded", ask:
- is this **what the software did**, or **what the hardware did**?
- if it is the hardware, **what is the measurement**?

### Violations that have already happened
2026-11-09: "120Hz is active" → in fact software frame scheduling; the panel scan rate was never verified.
Recorded in `PITFALLS.md` as **P-60**.

---

## Appendix: how this file relates to the other documents

| Document | Purpose | Authority |
|---|---|---|
| **This file (HARD-RULES.md)** | absolute prohibition list | **highest** |
| `PITFALLS.md` | pitfalls already stepped in (symptom → root cause → fix) | high |
| `docs/research/<hw>/01-08` | the eight-step research for each piece of hardware | medium (may be stale) |
| `HANDOFF.md` | handoff state | medium |
| `porting.toml` | capability record in the official format | high (constrained by the official validator) |

**Where they conflict, this file wins.**

---

## Maintenance rules

1. **Every iron rule must have**: consequence of violating it + forbidden scope + how to check + violations that have already happened
2. **Each time you step in a new pitfall**, first decide whether it is a "new pitfall" or "a violation of an existing iron rule"
   - a violation → append it to that rule's "violations that have already happened"
   - a new pitfall → add it to `PITFALLS.md` first, and if it belongs to the "absolute prohibition" class, **add it to this file as well**
3. **Renumbering is forbidden** (external documents reference the numbers)

## Iron rule 14 (HR-14): **A subagent's deliverable directory existing ≠ the work is delivered; wait for its finish message**

- **Symptom (2026-11-09 21:33, my own mistake)**:
  I saw 5 files under `impl/touch-power/` (including `PMIC-RESEARCH.md`, `SPMI-WRITE-PLAN.md`),
  took that as "the subagent is done", and reported conclusions to the user on that basis. In fact
  **`EVIDENCE.md` had been written 6 seconds earlier and was still being written**; the subagent was
  still working and the deliverable was a **half-finished product**.

- **The iron rule**:
  **A delivery counts only when the subagent's finish message arrives (`background subagent ... finished` or
  `Agent <id> sent a message: ...完成...`).**
  Until then:
  1. you may read its files as **reference material**, but **must not report them as conclusions**
  2. **you must not change code because of them**
  3. any report must state "that agent is still running, the conclusion is open"

- **How to decide (30 seconds)**:
  ```bash
  ls -l --time-style=+%H:%M:%S <delivery directory>   # look at the mtime
  date +%H:%M:%S                                     # compare with the current time
  ```
  **If the newest file's mtime is within the last 2 minutes → still being written → not the final delivery.**
  More reliable: wait for the `finished` message.

- **Why I made the mistake**: files existing gave the illusion of "done". But an agent writes and saves as it goes,
  and the directory structure appears minutes after the task starts.

- **Related**: HR-11 (build artifact ≠ on-device state) is the same class of error —
  **taking "something exists" for "something is finished"**. HR-14 is that error in the subagent setting.

## Iron rule 15 (HR-15): **The first step of any hardware port is reading the matching official page on unixnu.com**

- **Symptom (2026-11-09 22:52, pointed out by the user)**:
  I did a great deal of "research" on all five of touch / WiFi / Bluetooth / audio / power / GPU,
  **but not one document cited the official pages under `unixnu.com/zh/porting/*`**.
  Only when the user pasted `https://unixnu.com/zh/porting/power#audio` did I go and read it.

- **The official page list (there is one for every piece of hardware)**:
  | Hardware | Page |
  |---|---|
  | Porting order | `/zh/porting/drivers` |
  | Platform and memory | `/zh/porting/platform` |
  | UFS | `/zh/porting/ufs` |
  | Display and brightness | `/zh/porting/display` |
  | Touch, buttons and keyboard | `/zh/porting/input` |
  | GPU and Metal | `/zh/porting/gpu` |
  | Wi-Fi | `/zh/porting/network` |
  | Bluetooth | `/zh/porting/bluetooth` |
  | USB | `/zh/porting/usb` |
  | Baseband | `/zh/porting/baseband` |
  | DSP, audio and power | `/zh/porting/power` |
  | Component selection | `/zh/reference/components` |
  | Device tree | `/zh/porting/device-tree` |
  | Firmware integration | `/zh/porting/uefi-firmware` |

- **The iron rule**:
  1. **Before porting any hardware, `web_fetch` the matching official page and copy "source and interfaces", "porting steps" and "expected result" into the research document item by item**
  2. the reference sources named on the official page (`TouchProbe.cpp`, `QcomRpmh.c`, `CpuFreqProbe.cpp`, `AudioProbe.cpp`, `ShengBattmgr.c` and so on) **must be located locally and compared section by section**
  3. **the step numbering on the official page is the acceptance order** (e.g. the 6 steps of the input page = window / power reset / DMA / chip ID + firmware / coordinates / multi-touch)
  4. a research document that cites no official page **counts as unfinished**

- **Why it matters**: the official page hands you the path to a reference implementation that already exists locally.
  For example step 2 of the input page, "implement power/reset control", and "`QcomRpmh.h` resource voting" on the power page,
  were both things we only found after repeated trial and error.

## Iron rule 16 (HR-16): **Every cell of the eight-step process must have its "basis" written out at the same time — a verdict without a basis is void**

- **The user's request (verbatim, 2026-11-09 22:55)**:
  > "We have researched the official documentation plenty of times before, so how is it that the
  >  eight-step process gets verified every single time without being read?
  >  The basis for each eight-step entry has to be written out at the same time. This is an iron rule."

- **The iron rule**:
  1. **Every eight-step status table must have a "basis" column for each cell (①–⑧)**, in the form:
     `✅/◐/❌ | basis = <official URL | file:line | log file:line | measured command output>`
  2. **the basis for cell ② "official documentation" must be the URL `https://unixnu.com/zh/porting/<page>` plus the title of the section cited**;
     empty phrases like "already researched" or "consulted the official docs" are not allowed.
  3. **a cell marked ✅ must have at least 1 "measured" basis**;
     documentation alone caps the cell at ◐.
  4. **a cell marked ❌ must state "what is missing" and "where to look for it"**.
  5. an eight-step table without a basis column **counts as unfinished and must not be used for decisions**.

- **Counter-examples (this session)**:
  | Item | Wrong | Right |
  |---|---|---|
  | touch ② | listed only `02-official-docs.md`, **never cited unixnu.com/zh/porting/input** | must write `https://unixnu.com/zh/porting/input` + "section 2, board porting path, 6 steps" |
  | WiFi ② | only checked `components.toml` | must write `https://unixnu.com/zh/porting/network` |
  | power ② | only checked the local copy `docs/porting/power.md` | must write `https://unixnu.com/zh/porting/power` |
  | GPU ② | only checked `GPU-ENABLE-PLAN.md` | must write `https://unixnu.com/zh/porting/gpu` |

- **Output template (mandatory)**:
  ```
  | Step | Verdict | Basis |
  |---|---|---|
  | ① same model | ✅ | `impl/xxx/01-same-hardware.md:9` (7-model table) |
  | ② official | ✅ | https://unixnu.com/zh/porting/input §2 "board porting path" 6 steps + official source TouchProbe.cpp |
  | ③ reverse engineering | ◐ | live FDT `95c02052…` + `goodix_ts.ko` not obtained |
  | ④ wide search | ✅ | `WIDE-VALIDATION.md` 12 multi-source entries |
  | ⑤ plan | ✅ | `PLAN.md` three-candidate comparison |
  | ⑥ deep dive | ✅ | `DEEP-DIVE.md` 5 rounds |
  | ⑦ verification | ✅ | `VERIFICATION.md` 34 M/D/I entries |
  | ⑧ on device | ✅ | `usblog-20261109-225138:335` measured |
  ```

### HR-16 addendum: **the two "eight steps" are different concepts**

- **Official eight steps = hardware dependency order 1→8** (`https://unixnu.com/zh/porting/drivers` §2)
  1 platform/memory/DMA → 2 UFS → 3 display → 4 touch/buttons → 5 GPU → 6 WiFi/Bluetooth/USB → 6a baseband → 7 DSP/audio/battery/power → 8 OS services/packaging
- **Our own eight steps = the single-hardware research flow ①→⑧**
  ① same-model projects ② official documentation ③ reverse engineering + real-device data ④ wide validation ⑤ plan ⑥ deep dive ⑦ verification ⑧ on device

**The two must be tabulated separately, each with its own basis**:
- `docs/OFFICIAL-8STEPS.md` — the official eight steps
- `docs/EIGHT-STEP-EVIDENCE.md` — our own eight steps (one table per piece of hardware)

**Mixing the two in one table is forbidden.**

### HR-15 addendum: **check the local copy of the official documentation first, but verify its currency at the same time**

- **The user's request (verbatim, 2026-11-09 23:15)**:
  > "Note that checking local documents also has to guarantee currency — the local documents may not have been synced with the latest official upstream"

- **Three mandatory steps (none may be skipped)**:
  ```bash
  # step 1: see whether the local copy exists
  ls E:/hackios/UniXNU/docs/zh/porting/

  # step 2: must verify whether local is behind upstream (critical!)
  git -C E:/hackios/UniXNU fetch
  git -C E:/hackios/UniXNU rev-list --count HEAD..@{u}      # >0 = N commits behind
  git -C E:/hackios/UniXNU log --oneline HEAD..origin/main  # which ones you are behind by

  # step 3: when behind, read the latest version from origin/main (without disturbing the worktree)
  git -C E:/hackios/UniXNU show origin/main:docs/zh/porting/ufs.md
  ```

- **Decision rules**:
  | Case | Action |
  |---|---|
  | exists locally and `HEAD..@{u} == 0` | ✅ read the local copy directly |
  | exists locally but is behind | ⚠️ **must read the latest `origin/main:path`**, the local copy alone is not enough |
  | does not exist locally | only then `web_fetch` |

- **This instance (2026-11-09 23:12)**: local `UniXNU` HEAD `75ae626` (11-07),
  upstream `95ad781` — **10 commits behind**. Among them:
  - `f7f9f7a` = the official concurrent UFS design (`RootTransportLayout.h` / `hostIssue` / `hostAwait` / zero-copy PRDT / cache-line trap / 200µs polling)
  - `6ae5f83` + `a443832` = **AdrenoMetal updates** (the "the GPU driver has updates, performance is optimised" the user explicitly mentioned)
  - `56afc53` = RamBlock concurrent Direct Data requests

  **Reading only the local copy would have missed these updates entirely.**

- **One more thing**: the `UniXNU` repository currently has unmerged conflicts
  (`UU drivers/AppleKeyStoreState`, `UU drivers/ArmCpu`),
  so **`git pull` is not an option**; read with `git show origin/main:<path>`.

- **Symptom (2026-11-09 23:10, pointed out by the user)**:
  while checking the official documentation I kept doing `web_fetch https://unixnu.com/...`,
  **when all 26 pages were sitting in `E:\hackios\UniXNU\docs\zh\porting\` locally**.
- **Local paths**:
  | Content | Path |
  |---|---|
  | Chinese porting pages | `E:\hackios\UniXNU\docs\zh\porting\` (26 files) |
  | English porting pages | `E:\hackios\UniXNU\docs\porting\` |
  | Driver pages | `E:\hackios\UniXNU\docs\drivers\` |
  | Component definitions | `E:\hackios\UniXNU\components.toml` |
  | Device records | `E:\hackios\UniXNU\docs\.vitepress\device-records\` |
- **The iron rule**:
  1. **first `ls E:\hackios\UniXNU\docs\zh\porting\` and read the local file**
  2. **then `git -C E:\hackios\UniXNU fetch && git rev-list --count HEAD..@{u}` to check whether you are behind upstream**
  3. `web_fetch` only for pages that do not exist locally
  4. **check whether upstream has updated before every read of a document** (this session was 10 commits behind,
     of which `f7f9f7a` was exactly the concurrent UFS design and `6ae5f83`/`a443832` were the AdrenoMetal updates)
- **Lesson**: fetching from the web when a local copy exists is slower and can hand you a version that differs from the local one.

## Iron rule 17 (HR-17): **Check availability before touching external resources**

- **User's exact words (2026-11-10 00:31)**: "the mac is being driven by another agent right now, temporarily offline" / "mac is back"
- **Iron rule**: before any operation that depends on an external machine (Mac / device / network), **probe liveness first**:
  ```bash
  timeout 15 sshpass -p '<pw>' ssh -o ConnectTimeout=8 <user>@<host> 'echo OK' || echo OFFLINE
  ```
  probe fails → change route or wait, **do not plan work on an offline machine**.
- **This instance**: the Mac had been taken offline by another agent, and was immediately usable once it came back (`hdiutil` works).

## Iron rule 18 (HR-18): **"Check first" — do the smallest verification before any action**

- **User's exact words (2026-11-10)**: "check first"
- **Iron rule**: before writing code / flashing / drawing a conclusion, **do one smallest verification**:
  | Scenario | Smallest verification |
  |---|---|
  | About to edit a driver | `grep` to confirm the function already exists (this session, two builds failed because `k60_spmi_init` did not exist) |
  | About to use a tool | `ls` to confirm the tool is local (this session kept web_fetch-ing the official docs while `E:\hackios\UniXNU\docs\zh\porting\` already held 26 of them) |
  | About to use an external machine | SSH liveness probe |
  | About to write a partition | read the header first to confirm the APFS structure, do not read/write the whole disk |
  | About to draw a conclusion | verify the premise first (this session's "INT=0 means the chip is alive" was voided by the default pull-down) |
- **30-second check**: before any "I am about to do X", ask "have I verified X's premise?"

## Iron rule 19 (HR-19): **Step ③ of the eight steps (Android-side decompilation evidence) must be complete before writing a driver**

- **Lesson (the user pointed it out, 2026-11-10)**: "so the eight-step process iron rules were never followed at all" — the whole of touch stages 8-15 was wrong,
  because ③ was skipped and pong's Berlin-D protocol was applied straight onto the K60's M11A(GTP) chip.
- **Iron rule**: before the ⑤ plan for any hardware, ③ must be complete and on record:
  ```bash
  adb shell cat /proc/device-tree/<node>/compatible              # chip model
  adb shell ls /sys/class/input/event*/device/name               # driver name
  adb pull /vendor/lib/modules/<driver>.ko                       # pull the .ko
  llvm-objdump -d <driver>.ko | grep -A20 '<read/write function>' # get the protocol frame format
  ```
- **Criterion**: only after ③'s output (chip model + protocol frame format + register addresses) is written into `EIGHT-STEP-EVIDENCE.md`
  is driver code allowed.

---

## HR-20 `hw-preflight.sh` must run before any hardware action

**Background**: HR-15/HR-16 are only "requirements", and this session already proved it — **requirements alone guarantee amnesia**.
Touch alone burned 20+ rounds because `UniXNU-zizhan` was never checked (P-76).

**Rule**: before **changing code / building / flashing** for any hardware, run:

```bash
wsl -u root -e bash <workspace>/scratch/hw-preflight.sh <hardware name>
# example: hw-preflight.sh touch
#          hw-preflight.sh bluetooth
#          hw-preflight.sh wifi
```

**The script forces four things; it prints `PREFLIGHT OK` only when all of them pass:**

1. **Pull** every reference repository to latest (`git pull --ff-only`, including the `UniXNU-zizhan` superset)
2. **Inventory** every local artefact for that hardware (zizhan / pong / sheng / official docs / impl directory)
3. **Verify** whether they were read (check whether `impl/<hw>-8step/` holds ③④ documents)
4. Print the **list of files that must be read first**

**Acting without `PREFLIGHT OK` = violating HR-20.**

---

## HR-21 Hardware implementation priority: copy zizhan → copy pong → copy sheng → in-house

**Background**: `UniXNU-zizhan` is a **superset of pong** (the user said so explicitly on 2026-11-10),
615 files / 21 xnu patches, covering CPU/platform/UFS/RAM/display/GPU-Metal/touch/power/WiFi/audio.

**The priority is fixed:**

| Priority | Source | Notes |
|---|---|---|
| 1 | `UniXNU-zizhan` | same SM8475, closest, 21 patches published and verified |
| 2 | `UniXNU-pong` | zizhan's upstream, SM8475 |
| 3 | `UniXNU-sheng` | Novatek touch reference, **but it declares itself unverified on device** (`TouchProbe.cpp:7-8`) |
| 4 | official components `UniXNU/drivers/*` | `QcomGeniSpi` / `ShengNovatekTouch` and so on |
| 5 | in-house | **only allowed once 1-4 are all confirmed to have no coverage** |

**The user said explicitly (2026-11-10)**:
> "turn everything toward copying zizhan's repository and fix all the hardware. For hardware zizhan has no driver for, do not reinvent the wheel for now, otherwise it is a waste of time"

**That is: for hardware zizhan does not have, skip it first, do not reinvent the wheel.**

---

## HR-22 ③ decompilation must cover every layer (chip/controller/power/board)

See P-80. All four layers are required:

| Layer | K60 counterpart |
|---|---|
| chip protocol | `goodix_core.ko`, `xiaomi_touch.ko` |
| **controller** | **`spi-msm-geni.ko`, `i2c-msm-geni.ko`** (completely missed in this session) |
| power/clock | dts regulator / clock nodes |
| board level | live FDT |

---

## HR-23 Physical and virtual addresses are kept strictly separate

See P-78.

- physical address constants **must** end in `_PHYS`
- `_PHYS` may appear only in the argument position of `ml_io_map()`
- every `rd()/wr()` accepts only the mapped virtual variable
- violation = guaranteed data abort (already committed twice in this session)

---

## HR-24 A partition image must be built in one step; patching it up is forbidden

**User instruction (2026-11-10)**:
> "unixnu partitions are always patched up piecemeal. The correct way is to build the partition image complete in one step and then write it to the device"

### Forbidden practices

| Anti-pattern | Consequence | Instance in this session |
|---|---|---|
| dd one file first, then dd another | state drift, partial update | `pong/init` dd'd on its own, GPU bundle stuffed in separately |
| change it on the device, then sync back | device and source disagree | D/E two-tree drift P-73 |
| append one item per round and rely on "fix it next time" | never gets finished | touch, 20+ rounds of trying registers one at a time |

### Correct approach: a single build script produces the complete image

**One build must produce:**

| Artefact | Content |
|---|---|
| `kernel.macho` | kernel (with every patch) |
| `kernelcache` | generated/verified cache |
| boot image | kernel + ADT + boot-args |
| **unixnu APFS seed (complete)** | **everything** under `/private/var/pong/`: `init`, `PongAdrenoMetal.bundle/`, `libvulkan_freedreno.dylib`, `Info.plist`, config |
| Data window image | expanded from the seed, **written with a single dd** |

**Criterion:** a single command `./build-all.sh` finishes → straight to `fastboot boot` + a single `dd` writing Data → no manual patching anywhere in between.

### Implementation requirements

1. **Seed contents are manifest-driven**, not hand-written paths:
   ```
   seed-manifest.txt   # one source path -> target path per line
   ```
2. **Verify after the build**: `apfs.py ls` must list every entry in the manifest; one missing entry fails the build
3. **Write only once**: the `dd` command lives in the script and produces the final image with a sha256
4. **Self-check before boot**: boot-args and the image contents are generated from the same config; hand-editing boot-args is not allowed

### Current state

- `scratch/packv15.sh` only builds the boot image
- the Data seed depends on `k60-make-data-seed.py` + `hdiutil` on the Mac (run step by step)
- **needs to be unified into `build-all.sh`** (to be built, see BACKLOG)

---

## HR-25 `yibiya/UniXNU-mondrian` is a mandatory reference source (specified by the user 2026-11-10)

**User instruction**:
> "https://github.com/yibiya/UniXNU-mondrian/commits/upstream-fix/ this is a fork of our repository
>  look at his new commits today and see whether they work as a reference"
> "from now on this repository is one of the reference sources too, remember that"

### Repository

| Item | Value |
|---|---|
| URL | `https://github.com/yibiya/UniXNU-mondrian` |
| branch of interest | **`upstream-fix`** (new commits may appear at any time) |
| nature | **a fork of our own `UniXNU-mondrian`**, same K60 device |
| value | a second implementation route on the same device, which may already have solved what we are stuck on |

### Mandatory requirements

1. **HR-20's `hw-preflight.sh` already includes this repository**: before every hardware task it automatically `fetch`es and lists
   new commits relative to our HEAD
2. **at the start of every session, and every time we are "stuck for more than 2 rounds", check `upstream-fix` for new commits**
3. new commits → read the diff first, then decide whether to continue on our own route

### Merged with the HR-21 priority

The updated reference priority:

| Priority | Source | Notes |
|---|---|---|
| **0** | **`yibiya/UniXNU-mondrian` `upstream-fix`** | **fork of the same device, most likely to already hold the answer** |
| 1 | `UniXNU-zizhan` | same SM8475 superset, 21 patches published and verified |
| 2 | `UniXNU-pong` | zizhan upstream, SM8475 |
| 3 | `UniXNU-sheng` | Novatek touch reference (not device-verified) |
| 4 | official components `UniXNU/drivers/*` | QcomGeniSpi etc. |
| 5 | in-house | only when 0-4 are all confirmed to have no coverage |

---

## HR-26 Research and debugging must read whole documents; repeated fragment greps are forbidden

**Trigger (the user corrected me on the spot, 2026-11-10)**

While debugging the touch frame problem, against `references/ruby-bringup/docs/touch-goodix-9916r.md`
(291 lines) I repeatedly ran:

```
grep -n -A12 'CONF' ...
grep -n '0x10308' ...
sed -n '/## 5.3/,/## 6/p' ...     ← one section only
grep -nE 'bitbang|spi_xfer' ...
```

Result: **I read it 6 times and still missed the key information in sections 7 and 8** —
and §7's bring-up record table and §8's debug checklist hit exactly the problem I had at that moment.
The user asked: "why can't you read a document in one pass?"

**Fact: for a 291-line document, one `cat` costs far less than 6 greps.**

**Iron rule (mandatory)**

1. **Decide "read it whole or not"**:
   - document **< 500 lines** → **read it whole**, no grep first
   - document **500–2000 lines** → `wc -l` first, then read it whole (batches are fine, but all of it must be read)
   - document **> 2000 lines** → read the table of contents / section headings first (`grep -n '^#'`), then **read whole chapters**;
     grepping across chapters is not allowed

2. **The same applies to code files**:
   - target function/structure **< 300 lines** → read the whole function with one `sed -n 'a,bp'`
   - "read two lines of the implementation + guess the rest" is not allowed

3. **At most two greps per file per session**; before the third, the whole file must be read.

4. **When researching a reference implementation, list the files and their sizes first**, then choose the reading method by size:
   ```
   find . -name '*.md' -o -name '*.patch' | xargs ls -l   # look at the scale first
   ```

5. **Forbidden behaviour**:
   - piecing an understanding of the document together from grep output
   - concluding after reading a single section
   - repeatedly grepping different contexts of the same keyword in the same file

**Why this one matters**

grep can only verify "the hypothesis I already thought of"; **it cannot find what I did not think of**.
The real answer is usually in the section I did not grep. Only a full read reveals
"the same pitfall someone else already hit in the bring-up record table".

**Cost comparison (measured)**

| Approach | Tool calls | Information obtained |
|---|---|---|
| 6 greps | 6 round trips | §7/§8 missed |
| one `sed 150,400p` | 1 round trip | all 291 lines |

**Execution check**: before reading a reference document, run `wc -l` first; under 500 lines, just `sed -n '1,$p'` the whole thing.

---

## HR-27 Debugging starts by copying the reference document's debug checklist in full, executing it item by item, with no skipped steps

**Trigger (the user corrected me face to face twice, 2026-11-10)**

The ruby document `touch-goodix-9916r.md` §8 "debug checklist" has 8 items. I read it,
but **never executed them in order**; I jumped straight to items 6/7 to guess the frame address.

**The first three items of that checklist are exactly where the root cause was:**

```
1. I2C5 idle: SCL/SDA are both 1; otherwise check pinmux/input enable first.
2. Read LDO3/LDO2 EN/VOUT; the old values are usually 0x80/0xB0, 0x80/0x40.
3. After writing VOUT the read-back must be 0x3A/0xD0; after enabling EN it should be 0xC4.
```

And §3.2 says plainly:

> **"Writing only the enable bit leaves AVDD undervolted and the chip never starts at all; that is also why P1f/P1g
> kept reading all zeros."**

**I never actually read VOUT back.** Every time it was "it is written → assume it took effect".

**Iron rule (mandatory)**

1. **The first thing after getting a reference document**: copy its "debug checklist / check items / bring-up records"
   **into a local checklist file verbatim** (`docs/<TARGET>-CHECKLIST.md`),
   keeping the original text + number + criterion for each entry.
2. **Execute strictly in numeric order**, filling in for each entry:
   - `what was done` (the specific command/code)
   - `measured value` (raw data, not "should be")
   - `criterion` (the expected value from the document text)
   - `conclusion` (PASS / FAIL / not executed)
3. **No code changes until the checklist has been walked through.** To change code you must first point at "checklist item N FAIL".
4. **Update the checklist file at the end of every round**, so that after context compression the real progress can be recovered from the file.

---

## HR-28 Do not "change it to X and see" — every change must point at documentary evidence

**Trigger (2026-11-10)**

The ruby document §5.3 says in black and white:

> **"Touch data address `0x10308`."**

I changed `touch_address` from `0x10308` (misc+44) to `0x10400` (misc+24),
with the sole justification "0x10400 is changing". **That was a change with no documentary basis, and it has been reverted.**

**Iron rule (mandatory)**

**Before committing any "let us try it" change, you must be able to answer:**

| Question | Requirement |
|---|---|
| Where is the reference basis for this change? | `file:line` or `document §section` |
| What is that value in the document? What is mine? | both values must be written out |
| Why may I deviate from the document? | there must be a measured counter-proof (not a "feeling") |

**If you cannot answer, you may not change it.** If you really must deviate from the document, you must:
1. state in a code comment "the document says X, measurement says Y, the evidence is <log file:line>"
2. record a `DEVIATION` entry in the checklist
3. if the result is wrong after deviating, the first thing is to **restore the documented value**

---

## HR-29 After context compression, restore state from disk; do not rely on memory

**Trigger (happened repeatedly in this session)**

After several rounds of context compression I forgot:
- which addresses had already been tried
- the exact numbers in the reference document
- which hypotheses had already been ruled out

**Iron rule (mandatory)**

**At the start of every round, if the current state is uncertain, read these three files in order, do not consult memory:**

```
1. docs/<TARGET>-CHECKLIST.md    ← which checklist item we are on, which are PASS/FAIL
2. docs/RUBY-TOUCH-REFERENCE.md  ← the key numbers and conclusions of the reference document
3. the last 3 entries of docs/PITFALLS.md  ← what pitfall we just hit
```

**These three files are the only source of truth for progress.** Memory, log summaries and the previous round's narrative are all unreliable.

**Maintenance requirements**:
- the checklist state must be updated **immediately after each round's actual work**
- "update it all later" is not allowed
- what is written must be verifiable fact (measured values, log filenames), not narrative

---

## HR-30 Excluded hypotheses must be recorded; retrying them is forbidden

**Iron rule (mandatory)**

Each time a hypothesis is excluded, write it into `docs/PITFALLS.md` at once, in this format:

```
### P-NN <hypothesis> excluded (<date> <log filename>)
**Hypothesis**: ...
**Measured**: ... (raw log line)
**Conclusion**: excluded
**Do not try again**: ...
```

**Before starting a new round of work, read this list and confirm that what you are about to try is not in it.**

Excluded in this session but almost repeated anyway:
- a write to `0x10308` is silently dropped → do not try "writing sync" again
- `0x10400` is a raw/counter buffer ([3..7] fixed e8 08 e8 08 01) → not a frame
- GENI SE4 FIFO is disabled by the hardware → bit-bang only
- `pm8350c ppid 0x2c2` is not found on SPMI → change the addressing method, do not give up on the voltage check

---

# Part two: general hardware driver iron rules (they apply to every piece of hardware, not just touch)

> The user required this explicitly on 2026-11-10:
> **"Iron rules are not only for touch; every hardware driver from here on needs sufficient evidence the same way"**
>
> Every iron rule below is equally mandatory for touch, WiFi, GPU, audio, baseband, USB, Bluetooth, battery, sensors
> and **every other hardware driver**.

## HR-31 Every piece of hardware must have its own CHECKLIST file

**File naming**: `docs/<HW>-CHECKLIST.md`
(such as `K60-WIFI-CHECKLIST.md`, `K60-GPU-CHECKLIST.md`, `K60-AUDIO-CHECKLIST.md`)

**The file structure is identical to `K60-TOUCH-CHECKLIST.md`**:

1. state the reference sources at the top (repository / document path / commit)
2. copy the reference document's "debug checklist / bring-up records / check items" **verbatim**
3. per-item status table: `item | entry | state (PASS/FAIL/not executed) | measured value | criterion (document text)`
4. "excluded hypotheses" table (with log filenames as evidence)
5. "next step (strictly in checklist order)"

**For hardware without a CHECKLIST file, writing driver code is not allowed.**

## HR-32 Hardware selection must have evidence that "a device of the same model already works"

**Before starting work on any hardware driver you must answer:**

| Question | Requirement |
|---|---|
| Is there a device with the same SoC / same chip that already works? | give the repository URL + commit + that repo's porting.toml status |
| What is that device's `status`? | `device-verified` / `implemented` / `planned` / `not-applicable` |
| Which driver path does it use? | the specific file + line numbers of the key functions |
| How does our hardware differ from it? | list item by item (pins, power, bus, clock) |

**`status = planned` or `components = []` means they did not do it either — do not pretend there is a reference.**
**You must explicitly write "this hardware has no device-verified reference, it is in-house", and only then may you design it yourself.**

## HR-33 Reference documents must be read whole; grepping an understanding together is forbidden (reinforces HR-26)

**The scope expands to the documents and source of every piece of hardware, not just touch.**

- document < 500 lines → **read it whole**
- document 500–2000 lines → `wc -l`, then **read all of it in batches**
- document > 2000 lines → list the section headings first, then **read whole chapters**
- **at most two greps per file per session**; before the third, the whole file must be read

**Why this matters on every piece of hardware**:
in this session, on touch, grepping an understanding together made me miss ruby §7's bring-up record table
(which states plainly that "the default voltages VMC 3.0V / VTP 1.8V are the root cause"),
costing a dozen-plus blind rounds on the frame address.

**The same mistake will happen the same way on WiFi/GPU.**

## HR-34 Every hardware change must point at its reference basis (reinforces HR-28)

Before committing you must be able to answer three questions:

1. **Where is the reference basis?** `file:line` or `document §section` or `other device repo:file:line`
2. **What does the document/reference say? What is my implementation?** both must be written out
3. **Why may I deviate?** there must be a measured counter-proof (log filename + line number), not a "feeling"

**If you cannot answer, you may not change it.**

**Expressions that are specifically forbidden**:
- "let us try", "guess", "probably", "it stands to reason"
- "change it to X and see if it gets better"
- changing a constant/address/timing that the document states explicitly, without a basis

## HR-35 Hardware state must be recoverable from disk (reinforces HR-29)

**Each piece of hardware maintains its state independently, never relying on context memory.**

At the start of each round, if the state is uncertain, read in order:

```
1. docs/<HW>-CHECKLIST.md          ← which item this hardware has reached
2. docs/<HW>-REFERENCE.md          ← the key numbers of the reference document
3. the last 5 entries of docs/PITFALLS.md       ← what pitfall we just hit
4. the section for this hardware in docs/HANDOFF.md       ← historical conclusions
```

**These three files are the only source of truth for progress. Memory, log summaries and the previous round's narrative are all unreliable.**

## HR-36 Excluded hypotheses are recorded per hardware partition (reinforces HR-30)

Every entry in `docs/PITFALLS.md` must carry a hardware tag:

```
### P-NN [TOUCH] <hypothesis> excluded (<date> <log filename>)
### P-NN [WIFI]  <hypothesis> excluded (...)
### P-NN [GPU]   <hypothesis> excluded (...)
```

**Before starting a new round, read the exclusion list for the corresponding hardware and confirm that what you are about to try is not in it.**

## HR-37 The criterion for finishing a hardware driver is device evidence, not finished code

**Definition of done for each piece of hardware** (copied from the UniXNU ecosystem's status semantics):

| status | Meaning | Evidence required |
|---|---|---|
| `planned` | plan only | — |
| `implemented` | code landed, compiles, host-side verification | build log + host test |
| **`device-verified`** | **runs on the real device and was observed** | **raw serial log lines + reproducible steps** |
| `host-verified` | verified in a host environment only | host log |

**Calling `implemented` "done" is forbidden.**
**Only `device-verified` (raw log text + reproducible steps) counts as that hardware being fixed.**

## HR-38 Write a handoff paragraph before every hardware switch

**When moving from one piece of hardware to another**, you must first write a section in `docs/HANDOFF.md`:

```
## [HW] current state (YYYY-MM-DD HH:MM)
- kernel SHA: <sha256>
- image SHA: <sha256>
- last valid log: <directory name>
- checklist state: item N PASS / item M FAIL
- excluded: <PITFALLS ids>
- next step: <strictly the next item in the checklist>
```

**Reason**: after context compression, this text is the only thing that tells a person (and the future me)
"how far this hardware actually got".

## Current state overview of each piece of hardware (updated every round)

| Hardware | CHECKLIST | Reference source | status | Blocker |
|---|---|---|---|---|
| touch | `K60-TOUCH-CHECKLIST.md` | ruby-ios-bringup (GT9916R, device-verified) + zizhan | checklist item 2 FAIL | power VOUT not verified by read-back |
| WiFi | **to be created** | zizhan `network` (device-verified) | not started | — |
| GPU | **to be created** | zizhan `gpu` (implemented, 95.3fps) | not started | — |
| audio | **to be created** | zizhan `audio` (planned, no reference) | in-house | — |
| baseband | **to be created** | zizhan `cellular` (planned, components=[]) | in-house | — |
| USB | **to be created** | to be checked | — | — |
| Bluetooth | **to be created** | to be checked | — | — |
| battery | **to be created** | to be checked | — | — |

**Rule: for any hardware marked "to be created" in the table, no code may be touched before its CHECKLIST exists.**

## HR-39 Build a "local asset index" and search it before debugging; rediscovering existing files repeatedly is forbidden

**Trigger (severe rework, 2026-11-10)**

The touch driver was debugged for 200+ rounds, blind-trying frame addresses, power and timing over and over.
In the end it turned out `<workspace>/impl/touch-protocol/refs/` **already held the complete official Goodix
BerlinD driver source** (`goodix_brl_hw.c`, `goodix_brl_spi.c`, `goodix_cfg_bin.c`,
`goodix_ts_core.c` and so on), plus the `goodix_cfg_group_m11a.bin` config firmware.

**Had that directory been found in round 1, the config download protocol could have been implemented the same day, instead of dragging on for 200 rounds.**

**Root cause**: the files are scattered across dozens of directories — `impl/`, `scratch/`, `references/` — with
no index, searched by memory and luck.

**Iron rule (mandatory)**

1. **Before starting on any hardware, build that hardware's "local asset list"** and append it to the top of the corresponding CHECKLIST:
   ```
   ## Local asset index (look here first!)
   | Asset | Path | Purpose |
   |------|------|------|
   | official driver goodix_brl_hw.c | <workspace>/impl/touch-protocol/refs/ | config download + reset timing |
   | config firmware bin | scratch/goodix-fw/goodix_cfg_group_m11a.bin | 1627B config |
   | firmware bin | scratch/goodix-fw/goodix_firmware_m11a.bin | 223744B |
   ```

2. **Before starting to debug, do a whole-disk search for the target hardware**:
   ```bash
   find <workspace> /mnt/e/hackios -ipath '*<hw>*' -o -iname '*goodix*' ...
   ```
   Register the results in the index. **No code changes before the whole disk has been searched.**

3. **Build a global index file `docs/LOCAL-ASSETS.md`**, listing every reference source by area:
   - official driver source (impl/touch-protocol/refs/)
   - per-hardware reference repositories (references/)
   - firmware/bin/config (scratch/goodix-fw/ etc.)
   - disassembly artefacts (scratch/*.ko)
   Update it weekly or at the start of every large task.

4. **Finding a key file took >10 minutes** → add it to the index at once,
   and reflect on why it was not found before, recording the lesson in that hardware's checklist.

5. **Searching the index comes before "rebuilding it from memory"**: before any "let me see whether I can implement X",
   first confirm whether a reference implementation of X already exists locally.

---

## HR-40 Commit changes promptly; do not leave work hanging in a dirty worktree for long

**Trigger (the user called it out on 2026-11-10; it had been stressed several times before but never became an iron rule)**

The number of dirty files measured in this session is alarming:

```
UniXNU-pong      dirty=387
pong-adreno      dirty=116
UniXNU-pong(ref) dirty=144
pong-adreno-metal dirty=106
UniXNU-docs      dirty=576
UniXNU-liuqin    dirty=105
UniXNU-mondrian  dirty=14   ← current main repo
```

**Consequences (actually hit in this session)**:
1. the auto-sync script cannot rebase safely and can only skip → **upstream updates never come in**
2. `git checkout -- <file>` once reverted a whole file's patch change (`pong_owner_shared_cache_mount`
   disappeared entirely, forcing a delete of `.cache/xnu-work` and a re-extract)
3. after context compression the dirty worktree is the **only** carrier of the work; one wrong operation loses it permanently
4. `git log` / `git diff` cannot trace "what changed when"

**Iron rule (mandatory)**

1. **Commit every finished, verifiable small step at once**. The test:
   - it compiles → commit
   - unit test / device verification passes → commit
   - one logical change is complete (however small) → commit
   - **forbidden** to save it all up for "one commit when everything is done"

2. **The commit message must contain the evidence**:
   ```
   <type>(<scope>): <one-line change>

   evidence: <log filename:line / sha256 / measured output>
   ```
   type: `fix` / `feat` / `docs` / `chore` / `refactor`

3. **Long-lived dirty worktrees are forbidden**: any repository with > 20 dirty files counts as a **process violation**;
   commit or stash before continuing. **The main repo (UniXNU-mondrian) should have ≤ 5 dirty files at any time**.

4. **Check before committing**:
   ```bash
   git status --porcelain | wc -l     # should be ≤ 5
   git diff --stat                    # confirm the scope of the change
   ```

5. **Each piece of hardware gets its own work branch**:
   - touch: `fix/k60-touch`
   - WiFi: `feat/k60-wifi`
   - GPU: `feat/k60-gpu`
   **Mixing changes for all hardware on main is forbidden.**

6. **Check at the end of every day (or in a scheduled job)**:
   ```bash
   for r in <repo list>; do
     n=$(git -C $r status --porcelain | wc -l)
     [ $n -gt 5 ] && echo "⚠️ $r dirty=$n needs a commit"
   done
   ```

**Relation to HR-07**: HR-07 only requires that "files referenced by series are already committed";
this iron rule requires **all work output** to be committed promptly, which is a wider scope.

---

## HR-41 A changed WSL gateway IP silently breaks the git proxy; self-check before every sync

**Trigger (measured 2026-11-10, causing every git fetch to fail)**

```bash
# symptom
git fetch → fatal: unable to access '...': Proxy CONNECT aborted

# root cause
git config --global http.proxy = http://172.27.64.1:17890   ← old gateway, no longer valid
actual current gateway        = 198.18.0.2                  ← changed after the WSL restart
DNS: github.com → 198.18.0.150                              ← hijacked into a fake-ip by the proxy software
```

**The virtual gateway IP can change after every WSL restart / host network change**,
while `git config --global http.proxy` holds a hard-coded old IP → **every fetch/push fails silently**.

**Iron rule (mandatory)**

1. **The sync script must do a proxy self-check at the top**, probing in this order:
   ```bash
   GW=$(ip route | grep default | awk '{print $3}' | head -1)
   for host in "$GW" 172.17.0.1 127.0.0.1; do
     for port in 7890 7897 10809 17890 1080; do
       # only usable if the port is open + github is really reachable
       timeout 15 env https_proxy="http://$host:$port" \
         git ls-remote https://github.com/UniXNU/UniXNU.git HEAD >/dev/null 2>&1 && \
         WORKING="http://$host:$port" && break 2
     done
   done
   ```

2. **When no proxy is found, do not wait it out; clear the config and go direct**:
   ```bash
   git config --global --unset http.proxy
   git config --global --unset https.proxy
   ```
   **Direct access measured working** (`git ls-remote` returns the HEAD sha); far faster than a wrong proxy.

3. **Script**: `<workspace>\scripts\fix-git-proxy.sh` (implemented: auto-detect + fix + verify)

4. **Every sync report must print the proxy actually used**, so it can be traced afterwards.

5. **If DNS resolves to `198.18.x.x`**, traffic is being taken over by the proxy software (fake-ip mode);
   in that case **the proxy must be used**, direct access will fail; conversely, if DNS is normal but the proxy is down, go direct.

---

## HR-42 Before importing a patch from an external repository, check the local number first; renumber on collision

**Trigger (import from the yibiya fork, 2026-11-10)**

yibiya's `0400-k60-pid26-slide.patch` and our own
`0400-k60-shared-cache-root-union.patch` **share a number but the contents are completely different**.
A plain `cp` overwrites, a plain cherry-pick conflicts.

Collisions that have already happened:

| Number | Ours | yibiya |
|---|---|---|
| 0400 | `k60-shared-cache-root-union` | `k60-pid26-slide` |
| 0401 | `k60-touch-off` | `k60-embedded-init` |
| 0399 | `k60-shared-cache-root-layout` | (none) |

**Iron rule (mandatory)**

1. **Check before importing**:
   ```bash
   ls patches/xnu/ | grep -E '^0<num>-'
   grep -nE '^0<num>-' patches/xnu/series
   ```

2. **On a collision take the local maximum number +1**, and state it in the commit message and
   in `docs/YIBIYA-PICK.md` (or the corresponding import record):
   ```
   The original number 0400 collided with our local 0400-k60-shared-cache-root-union,
   so it was renumbered to 0403.
   ```

3. **Patch contents must not be mixed**: patches of the same name from different sources mean completely different things;
   after renumbering the contents must stay identical, only the filename changes.

4. **The series order matters too**: patch application order affects context matching,
   so new patches are appended at the end (unless they explicitly need to be in the middle).

5. **Verify after importing**:
   ```bash
   cd /tmp/usb-cdc-mainline/device && \
     git -C patches/xnu apply --check <new patch>   # or verify at build time
   ```

**Related**: `docs/YIBIYA-PICK.md` records the full adoption analysis for the yibiya fork.

---

## HR-43 If the device can reach ADB, use `adb reboot bootloader`; do not ask for a manual power cycle

**Trigger (the user stated it explicitly, 2026-11-10)**

During porting debugging the device often sits in Android (or falls back to Android after a failed boot);
as long as `adb devices` shows the device, **switch it to fastboot over ADB**:

```bash
adb devices                      # confirm the device is there
adb reboot bootloader            # straight into fastboot, no need to hold the power key by hand
sleep 8
fastboot devices                 # confirm it reached fastboot
```

**Do not ask the user to hold the power key by hand while the device has ADB**; that breaks the automation loop.

### The complete state-transition matrix

| Current state | How to switch to fastboot |
|---|---|
| **Android / ADB** | `adb reboot bootloader` ← preferred |
| fastboot | already there, flash directly |
| black screen / no response | hold power for 10 seconds to force off, then power on |
| 9008 (EDL) | needs the firehose tool |

### Relation to the 300s automatic reset

`k60_selftest_reboot=300` is a deliberate automated reset: at 300 seconds the kernel returns to fastboot by itself.
So the normal loop is:

```
fastboot boot <img>  →  capture 300s of serial  →  kernel returns to fastboot by itself  →  flash the next one
```

**But if the kernel dies before 300 seconds** (for example a failed boot falling back to Android),
you have to switch back over ADB rather than wait.

### Liveness probe order (before every operation)

```bash
# 1. fastboot?
fastboot devices
# 2. not there? try adb
adb devices
# 3. in adb → switch to fastboot
adb reboot bootloader && sleep 8 && fastboot devices
# 4. neither → only then ask the user to power it on by hand
```

---

## HR-44 The user repeating the same point = a documentation defect; it must be written in immediately

**Trigger (happened several times on 2026-11-10)**

Things the user said repeatedly:
- "an ADB state can reboot to fastboot" (said at least 2 times)
- "the Mac can be reached over SSH" (said at least 2 times)
- "there are a lot of folders locally, you should build an index" (LOCAL-ASSETS only got built after he said it)
- "commit changes promptly" (asked for before, but never became an iron rule)
- "the 300-second reset is for automated debugging" (I understood it wrong at first)

**Every time I answered "got it" but did not write it into the document, and forgot again the next round.**

**Iron rule (mandatory)**

1. **The second time the user raises the same point, do two things at once**:
   - write it into `docs/ENVIRONMENT.md` (environment facts) or `docs/HARD-RULES.md` (process rules)
   - state in the reply which file and which section it went into

2. **Answering only "got it" or "understood" without landing it in a document is forbidden** — that is the same as not remembering.

3. **Read `docs/ENVIRONMENT.md` before starting work each time**, do not rely on context memory.

4. **Test which document it belongs in**:
   - environment/credentials/paths/device state → `ENVIRONMENT.md`
   - workflow/must-do/forbidden → `HARD-RULES.md`
   - pitfalls already hit → `PITFALLS.md`
   - where files/repositories are → `LOCAL-ASSETS.md` / `REPO-INVENTORY.md`

5. **The documents must be findable at a glance**: `HARD-RULES.md` starts with an index block,
   `ENVIRONMENT.md` is the single authoritative environment table.

---
