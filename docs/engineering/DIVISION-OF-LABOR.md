# Upstream / downstream division of labour

> Date: 2026-11-12
> Basis: domain distribution across yibiya's last 300 commits (below)

---

## 1. Why a division is needed

yibiya commits every few minutes on average. **A component he is fixing is wasted work if we
rewrite it**; what we should do is pick his results and spend our effort where he has not
touched.

## 2. His domain distribution (last 300 commits)

| Area | Commits | Notes |
|---|---|---|
| docs | 181 | most of them, but low value |
| **boot chain** | **102** | where he is most invested |
| **GPU/Metal** | **56** | second most |
| XNU patches | 51 | |
| **display** | **39** | |
| framework CLI | 34 | `scripts/unixnu/` |
| CI | 26 | |
| UEFI firmware | 25 | |
| UFS/storage | 17 | |
| touch | 16 | |
| ADT/DT | 14 | |
| WiFi | 7 | weak |
| buttons | 4 | weak |
| USB | 4 | weak |
| **battery/PMIC** | **3** | **barely touched** |
| **audio/DSP** | **2** | **barely touched** |

## 3. The division conclusion

### He drives → we only pick, we do not rewrite

```
boot chain  patches/xnu/039x-040x, 0600, configs/, board.toml
GPU/Metal   drivers/PongAdreno, PongMetal, NativeMetal
display     display-composition, MiniIOMobileFramebuffer
XNU generic framework CLI, devicetree.py
touch       pong-touch-console
ADT/DT      [adt.arm-io.*] conversion
UFS         NativeUfs property types
```

### We drive → his gaps, where we already have research

| Area | His commits | Our base | Eight-step progress |
|---|---|---|---|
| **battery / PMIC** | 3 | `docs/research/battery/RESEARCH.md` (③④⑤⑥⑦ already there) | 5/7 |
| **audio / DSP** | 2 | `docs/research/audio/RESEARCH.md` (①-⑥ already there) | 5/8 |
| **WiFi** | 7 | `docs/research/wifi/RESEARCH.md` (①-⑥ already there) | 5/8 |
| **USB** | 4 | none | 0/8 |
| **buttons** | 4 | diagnostics ready (measured `power=1 up=1 down=1`) | 4/8 |

**Research on these three (battery/audio/WiFi) has already finished ①②③④⑤⑥, which is exactly
what he leaves alone.**

## 4. Follow-up mechanism

```
scripts/watch-upstream.py              incremental report (only new commits, auto-classified)
scripts/watch-upstream.py --mark       record the baseline
scripts/watch-upstream.py --loop 300   poll every 5 minutes
```

The classification rules are the `RULES` in the script: boot / touch / gpu / battery / audio /
input / build / docs, sorted by `WEIGHT`, **docs come last and take no attention**.

Triage ledger: `docs/research/UPSTREAM-TRIAGE.toml`
Gate: `scripts/check-upstream-triage.py` (iron rule 6)

## 5. Picked so far

| Upstream commit | Content | How |
|---|---|---|
| `c80e0e1` | touch driver rewrite | by hand (cc584ca) |
| `04a819c` | handshake / config / coordinate mode | rewritten by hand |
| `04bda86` | 1488-byte config confirmation | partially adopted |
| `1e1a70e` | `[adt.arm-io.*]` takes effect | take devicetree.py as is |
| `182c0a2` | CPU/UFS property types + handoff tests | take devicetree.py + tests as is |
| `ffb9fb7` | bootimg regression test idea | rewritten as `test-bootimg-layout.py` |
| `0401` series | three init blobs | take the patches as is |

## 6. Waiting to be picked

| Upstream commit | Content | Status |
|---|---|---|
| `e7391cb` | native lockscreen stays locked | not evaluated |
| `810eecb` | ADT contract omissions doc | not evaluated |
| `9a32b61` | CPU/UFS handoff doc | not evaluated |
| `0600-k60-display-composition.patch` | display composition | files taken, waiting for a build to verify |
| `PongPower/*`, 13 files | battery stack | to evaluate (our main direction) |

---

## Repository coverage and follow-up mechanism (verified 2026-11-12)

### Three layers with different coverage

| Mechanism | Script | Coverage | Frequency |
|---|---|---|---|
| **track** | `track-upstream-branches.py` | **23 repositories, every branch** | every 4 hours at `:10` |
| **sync** | `sync-all-repos-v2.sh` | **48 repositories** (A 6 / B 11 / C 7) | every 4 hours at `:10` |
| **pick** | `pick-upstream.py` | **3** (yibiya's UniXNU-mondrian / UniXNU / uefi-mondrian) | every 30 minutes |

### Why pick covers only three

**a fork is not a reference implementation.**

| Kind | Repository | Relationship | Approach |
|---|---|---|---|
| Fork | `yibiya/UniXNU-mondrian`, `yibiya/UniXNU`, `yibiya/uefi-mondrian` | different branches of the same project | **pick** (the files are usable as-is) |
| Reference implementation | `UniXNU-pong`, `UniXNU-sheng`, `UniXNU-zizhan`, `phk110-port`, `AdrenoMetal`, `QcomGeniSpi`, `uefi-pong`, `pong-*` | **different codebases** | **① same shape** (read, understand, rewrite) |

Picking from a reference implementation is wrong: its file layout differs from ours, a straight
copy forces someone else's architecture in, and it fails during `git apply` or the build in ways
that are hard to diagnose.

### The real gap

Changes in the reference repositories **are tracked**, but no mechanism turns them into ①
same-shape research. `research-gate.py` requires each source in `SOURCES.toml` to have
`examined` + `finding` —— that is the right entry point, but it only applies when a source is
**added by hand**.

**So: new commits in 23 repositories get reported, only yibiya's three get taken
automatically, and the other 20 wait for a human to decide whether they are worth reading.**

This is a design choice, not an omission: automatically picking a reference implementation and
automatically picking a fork are completely different operations.
But the risk "a new commit was reported → nobody read it" is real, and the answer is one
sentence of judgement on the hardware-related commits in the reference repositories in every
report, instead of letting them pile up.

### Coverage list (the 23 tracked repositories)

```
fork (pick):       yibiya-upstream(8 branches) yibiya-unixnu-upstream(5) yibiya-uefi-upstream(2)
Pong series:       UniXNU-pong(8) pong-unixnu-upstream(14) pong-power(3) pong-wifi(3)
                   pong-ufs(3) pong-usb(3) pong-adreno(3) pong-metal(3) pong-ram-block(2)
Sheng:             UniXNU-sheng(5) UniXNU-sheng-upstream(5)
other references:  UniXNU-upstream(3) UniXNU-zizhan(2) phk110-port(4)
                   AdrenoMetal(3) QcomGeniSpi(2) uefi-pong(7)
our own:           UniXNU-mondrian(3) UniXNU-sm8475-common(1)
```
