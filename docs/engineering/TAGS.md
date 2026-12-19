# Tag policy: keep only the anchors that are useful

Source: a user request on 2026-11-13 — "you people tagged a pile of stuff, which tags are actually useful? Delete the useless ones, and don't add random ones later; only add useful ones".
The outcome is the retention list at the end of this document.

## The three allowed kinds of tag

| shape | meaning | condition for creating it |
| --- | --- | --- |
| `boot-proven-YYYYMMDD` | an image built from this commit **reached SpringBoard on the real device** | the tag message must carry the image path, size, sha256 and the matching `console.log` evidence directory |
| `snap-rN` | the commit registered as the `main` baseline (iron rule 9) | appears in the `tag` field of `docs/engineering/MAIN-BASELINE.toml` |
| `vX.Y.Z-...` | a version milestone (referenced in the READMEs) | designated by a human at release/milestone time |

**Forbidden**: timestamp tags like `snap-YYYYMMDD-HHMMSS` on every round, every commit, every experiment.
The rollback anchor for daily work is the pushed commit (iron rule 2), not a tag.

## Why

An inventory on 2026-11-13 found **134 tags** in this repository, 126 of them automatic timestamp/round snapshots:
you could not find "which commit was the last one that booted", and could not tell which tag was safe to reference.
After the cleanup 9 remain: 6 version milestones, the `main` baseline `snap-r180`, `snap-r177` still referenced by the docs,
and the only one actually verified on device, `boot-proven-20261111`.

## Gate

`scripts/check-snapshot-tag.py` (iron rule 7):

1. a tag outside the three allowed shapes → fail, with the delete command;
2. no `boot-proven-*`, or the most recent one is not pushed to the remote → fail;
3. a tag registered in `MAIN-BASELINE.toml` does not exist locally → fail.

`--tag` no longer tags unconditionally: it only creates `boot-proven-YYYYMMDD` when the working tree is clean and
`MAIN-BASELINE.toml` registers HEAD with `state = "booted"`; the tag message is taken straight from the evidence fields of that
entry (`image`, `image_sha256`, `console`, `note`).

## Retention list, 2026-11-13

| tag | points at | note |
| --- | --- | --- |
| `boot-proven-20261111` | `29827f5` | `keep-a6165f2404568c1d.img`, built 2026-11-11, reached SpringBoard on both device runs of 2026-11-12/13 (SB=129 / SB=133) |
| `snap-r180` | `main` baseline | registered in `MAIN-BASELINE.toml` |
| `snap-r177` | referenced by docs | still referenced under `docs/` |
| `v0.0.9-premain-8598c97` | milestone | referenced in the README |
| `v0.1.0-progressbar` | milestone | referenced in the README |
| `v0.1.0-progressbar-device` | milestone | referenced in the README |
| `v0.1.1-ios16-main-merged` | milestone | referenced in the README |
| `v0.1.2-first-frame` | milestone | referenced in the README |
| `v0.2.0-darwin24-archive` | milestone | referenced in the README |

The 126 deleted tags were removed from `origin` at the same time; the commits they pointed at are all still in history,
so recover them with `git log`/`git reflog` when needed — no need to keep them as tags.
