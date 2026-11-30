---
name: k60-device-cycle
description: Use before any K60 build, fastboot boot, WSL command or repository gate, and when a check fails or a log is empty. Carries the traps that cost days and the exact command that avoids each one.
---

# K60 device cycle

These traps sit behind the one-line rules in `AGENTS.md`. Load this skill
before a build, a flash, a WSL command or a gate run: the rule alone tells you
to stop, this file tells you what to do next.

## `AGENTS.md` is parsed

`check-rules.py` collects iron rules from headings shaped `### 铁则 N` or
`### Iron rule N` and requires each id in `docs/engineering/RULES.toml`; it
fails instead of passing vacuously when it finds none.
`check-boot-procedure.py` greps `^8\. **...` for the serial-console rule.
Renaming or renumbering a heading disables that item's coverage on its own, so
the regex and the heading change in the same commit.

## Line endings

An edit from Windows converts files to CRLF; a 37-line change then shows as 366
insertions and 366 deletions. `check-line-endings.py` fails; `--fix` rewrites.

## An empty log is not a hang

Check `debug=0x140 applog=1` in boot-args before concluding anything from a
zero-byte log (P-118).

## `wsl.exe` rebuilds its command line

`wsl.exe` rebuilds the command line from argv, so quotes around a
`bash -lc "..."` payload are lost and semicolons become outer-shell separators.
Two safe forms — a script on the Windows side fed on stdin, or a script inside
WSL with path conversion off:

```sh
wsl.exe -d Ubuntu-24.04 -- bash -s < /c/Users/<user>/AppData/Local/Temp/step.sh
MSYS_NO_PATHCONV=1 wsl.exe -d Ubuntu-24.04 -- bash /tmp/step.sh
```

Anything longer than one line belongs in a script file.

## Device-input mirror

`sync-device-input.py` refuses to run without `K60_DEVICE_INPUT`. Export your
own mirror; an unset variable once produced five false reds (P-184).

## Data identity walks every defconfig

`check-data-identity.py` walks every `configs/*defconfig`, not just
`mondrian_defconfig`. The wifi board's own defconfig carried a seed volume UUID
into a shipped build (P-210), and the UFS size ceiling is checked against the
newest manifest, not the seed (P-152, P-153).

## Fastboot

Only `fastboot boot`. Never `fastboot flash` an Android partition: `persist`
holds the KeyMint database and a rollback destroys every key.

## Reports between agents

Reports travel through one scratch file per line,
`E:\k60-work\scratch\reply-<line>-<YYYYMMDD>.md` (adsp, audio, bt, cellular,
display, refmine, springboard, thermal, usb, wifi). Bidirectional and
overwrite-based: read a newer report before overwriting the file with the
reply, announce in chat that the reply is written, and keep the payload in the
file. Substantive findings still land in `docs/research/` before a line is
done.
