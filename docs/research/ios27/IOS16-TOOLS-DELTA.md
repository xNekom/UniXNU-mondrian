# Host tools from ios-mondrian: what we take and what we do not

Source: `xNekom/ios-mondrian` commit `d64a16a` (2026-11-28), read-only export.
This repository has no `LICENSE`, so the rule is the same as for the driver
facts: read the idea, write our own tool. No file was copied.

| Tool | What it does there | Decision here |
| --- | --- | --- |
| `tools/pcsym.py` | Names the kernel symbol at a PC from a symbol table | **skip** — `scripts/xnu-symbolize.py` already resolves a PC or an instruction word inside the fileset collection, which `llvm-objdump -d` cannot read |
| `tools/dsc-sym.py`, `dsc-va.py`, `dsc-image.py` | Resolve dyld shared cache addresses, with slide, to symbols and images | **candidate at F4** — we have no userland symbolizer; their approach (unslid = pc − slide, scan back for a page-aligned Mach-O header) fits the 24A446 cache. Write it when SpringBoard crashes exist |
| `tools/ios-crash.py` | Symbolicates the `CRASH ...` report their kernel types into the console | **candidate at F4**, together with the above; our kernel does not emit that report format |
| `tools/qemu-ios.py`, `boards.py`, `mkadt.py` | Boots a shim payload in QEMU `virt` and captures the framebuffer offline | **skip for now** — `virt` has no UFS or panel, so it can only cover F2, which we already reach on the device. Our ADT and payload builders are different by design (`scripts/adt-generate.py`, `build-bootimg.py`) |
| `tools/boot-timeline.py` | Attributes log lines to the last sampler tick | **skip** — it parses the `MONDLOG` ring and their sampler lines; our ramoops ring has neither |
| `tools/usb-ring.py`, `decode-mondrian-log.py` | USB control channel on udp/5141 and the `MONDLOG` ring decoder | **skip** — protocol and ring format belong to their kernel; see `docs/research/evidence/IOS16-CONSOLE-DELTA.md` |
| `tools/hfs-audit.py` and the HFS repair scripts | Audit and repair the HFS+ root | **not applicable** — F3 mounts APFS volumes |
| `tools/apply-series.py`, `port-series.py`, `check-patches.sh`, `validate-repo.py` | Patch-series bookkeeping | **skip** — we already have `check-series-numbering.py` and the precedent gates |

## Why the two symbolizers are the only real gap

Kernel panics are already covered by `scripts/xnu-symbolize.py`. Userland
crashes are not: once F4 reaches launchd and SpringBoard, a backboardd panic
gives addresses in the dyld shared cache, and none of our scripts can name
them. That is the point to revisit this line, not now, when stage 0 has no
userland to crash.
