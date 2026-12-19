# Raw research records

These are the raw research outputs left by the batch of teammates from
2026-11-08 (`bt-porter`, `gpu-rebaser`, `power-porter` and others). They
originally lived in `<workspace>/scratch/`, outside version control, could be
cleaned up at any moment, and were not referenced at all in the following
rounds.

Archived here on 2026-11-12 under iron rule 8 (subagent deliverables must be
committed and applied), with the original names changed to semantic ones.

## Files

| File | Original name | Content |
|---|---|---|
| `bluetooth-kext-family-comparison.txt` | `BTCMP.txt` | 20G81 (iOS 16.6.1) vs 21H461 (iPadOS 17.7.11) bluetooth family symbol count comparison |
| `bluetooth-kext-symbol-detail.txt` | `BTCMP2.txt` | key bluetooth kexts / symbols compared one by one |
| `bluetooth-pong-branch-search.txt` | `BTRESEARCH.txt` | result of searching for bluetooth in Pong's iOS 18 branch |
| `bluetooth-kernel-strings-wide.txt` | `BTWIDE.txt` | every string containing Bluetooth in the two kernels (deduplicated) |
| `buttons-pong-note.txt` | `PONGBTN.txt` | short record about the buttons |
| `buttons-pong-keys.txt` | `PONGBTN2.txt` | Pong's button implementation |
| `touch-gpu-notes.txt` | `TOUCHGPU.txt` | cross notes on touch and GPU |
| `gpu-keys-notes.txt` | `GPUKEYS.txt` | GPU and physical keys |
| `springboard-truth.txt` | `SBTRUTH.txt` | SpringBoard's real dependencies on 20G81 |

## Not raw output

(empty) On 2026-11-14 two gate patches `gate-repo-switch.diff` /
`gate-repo-switch-lead.diff` were withdrawn and the files deleted: the Lead
decided not to adopt them (the reasoning and this line's verification result
are in `REFERENCE-INDEX.md` section 16). Only raw output goes here.

## Note

These are **raw output**, with no distilled conclusions. Before using them for
a decision, read them through and distil them into the matching
`docs/research/<domain>/RESEARCH.md`. They are here only to make sure they are
not lost.
