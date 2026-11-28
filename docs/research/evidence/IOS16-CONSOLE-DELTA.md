# Previous-boot console: ios-mondrian against our usblog

Source: `xNekom/ios-mondrian` commit `d64a16a` (2026-11-28), the same export
used for the precedent ledger. This is evidence planning for F2/F3; it changes
no build input.

## What each line keeps

The 16 line writes its console ring into the last 4 MiB of `userdata` with a
`MONDLOG` header. Patch `0329` reads that area as soon as UFS is up and before
this boot's first flush, then prints the newest 120 lines once the USB control
channel exists (`tools/usb-ring.py prev`). `mondrianprevlog=0` disables the
copy and `mondrianprevlines=N` changes how many lines are shown. A panic that
resets the phone therefore still leaves its console readable on the next boot.

Our line mirrors every console byte into physical `0xA7000000` (2 MiB, `DBGC`
header) in `0546`. `0547` drains that mirror to a CDC-ACM endpoint when
`k60_usblog=2`; `0548` exposes it through a sysctl so a root drainer can write
it to the Data volume; `0549` resets from kernel context. There is no reader
for the previous boot.

## Consequence

At F2 there is no UFS and no userland, so the panel is still the only evidence
when a kernel dies. The two CDC capture attempts on this line ended in
`port-not-observed`, which is consistent with a kernel that never reached the
gadget. A panic that resets removes the panel evidence too.

At F3 the Data window exists, but the drainer in `0548` is a userspace program
and nothing runs it until launchd starts. The 16 line's early read could only
be reproduced in our tree if the `DBGC` region survives a warm reset: unlike
its `MONDLOG` area, ours lives in RAM.

## The experiment that decides it

One boot with `k60_usblog=2 k60_console_export=1`, followed by a reset, is
enough. On the next boot, read the first 32 bytes of `0xA7000000` before
`PE_init_printf()` runs and check that the `DBGC` magic is still there and the
byte count advanced past the previous boot's value.

- If the header survived, add a kernel-side previous-console path at the same
  point the 16 line uses: copy the 2 MiB into the tail of the Data window
  before any new console write, then print the newest lines once usblog is up.
  The read must go through our `hostRead4k()` in `drivers/NativeUfs`, not the
  16 line's `ufs_read_blocks()`, because ours publishes `IOBlockStorageDevice`
  windows.
- If it did not survive, persistence has to move earlier — to the loader — or
  F2 stays panel-only. Do not build a kernel-side copy on a region the
  firmware wipes.

## Why this is a fact transfer, not a patch import

That repository has no `LICENSE` file. Only the mechanism and the observed
layout were used here; no code, patch or script was copied.
