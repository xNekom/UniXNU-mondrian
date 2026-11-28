# iOS 16 UFS sequence against the 27 transport

Source: `xNekom/ios-mondrian` commit `d64a16a` (2026-11-28), exported to
`/home/pedrojuuu/ios27-references/mondrian16`. The 27 side is
`drivers/NativeUfs/` in this tree. This compares the 20 storage patches of that
line with the transport we already carry; it is research for F3, not a change
to the build.

Both lines drive the same SM8475 UFS 3.1 host. They do it through different
kernels: the 16 line patches `bsd/dev/mondrian_ufs.c` inside xnu-8796, while
ours is an `IOBlockStorageDevice` compiled into xnu-12377. Register facts
transfer; patch hunks do not.

| Patch | What the 16 line measured | 27 counterpart | Verdict |
| --- | --- | --- | --- |
| `0059` | UFS host, bounce DMA, GPT root device | `PongUfsTransport.cpp:184` (`hostBringUp`), `:289` (`PongUfsBlock`) | carried |
| `0070` | GIC/host dump on timeout | `UfsRootDiagnostics`, `PongProbeRecord` at `PongUfsTransport.cpp:167` | carried in another form |
| `0071` | Memory probe before DMA | `NativeUfs.cpp:183` GCC/controller read before allocation | carried |
| `0072` | Smaller bounce buffer | `kDataMax`, 4 KiB-aligned physically contiguous `IOBufferMemoryDescriptor` at `:197` | carried |
| `0073` | Host register dump | `recordTransport()` at `:94` | carried |
| `0074` | Enable the UFS host | `NativeUfs.cpp:180` clock validation, `:255` request-queue start | carried |
| `0075` | Panic reason survives reset | ramoops/usblog `0546`-`0549` | carried in another form |
| `0076` | Enable the GCC UFS branch | `kGccUfsPage = 0x00187000`, GDSC/AXI/AHB/TX/RX/UNIPRO/ICE at `NativeUfs.cpp:26` | carried |
| `0077` | Sense dump | `RootCommands.h:56` records sense/opcode/response | carried |
| `0078` | Start initialising unit | `hostBringUp()` TEST UNIT READY loop, `:269` | carried |
| `0079` | `QUERY FLAG fDeviceInit` before SCSI I/O | **absent**; ours queries power mode and wakes with START STOP UNIT | gap, see below |
| `0080` | QUERY DEVICE descriptor and WLUN | `hostQueryRead()` at `PongUfsTransport.cpp:261` | carried |
| `0081` | `DME_LINK_STARTUP` on the UIC command register | **absent**; ours assumes the firmware left the link up | gap, see below |
| `0082` | Power mode query and START STOP UNIT wake | `hostQueryRead(3,2)` plus `hostScsi(0xd0, 0x1b ...)` at `:260`-`:268` | carried |
| `0086` | Spin-counted waits and a second wake attempt | `CompletionWait.h` spin/sleep with a working clock; 20 TUR attempts, one wake | adapted, see below |
| `0090` | WRITE(10) with FUA | `RootCommands.h:311` `cdb[0] = 0x2a`, FUA `0x08`, gated by `pong_ufs_readwrite` | carried |
| `0398` | Grow the HFS+ root volume to `userdata` | not applicable: 27 mounts APFS volumes from the board GPT | not applicable |

The remaining three of the 20 are diagnostics or geometry probes whose 27
counterpart has a different name; none of them changes the bring-up sequence.

## Gap 1: the UIC link is never started

`0081` sends `DME_LINK_STARTUP` (opcode `0x16`) through the UIC command
registers before any NOP or QUERY traffic: wait for HCS bit 3, clear stale IS
bit 10, zero `UICARG1`-`UICARG3`, write `0x16` to `REG_UICCMD` (`0x90`), wait
for IS bit 10, then require `REG_UICARG2 & 0xff == 0`.

`hostBringUp()` goes straight from quiescing the firmware request queue to NOP
OUT (`PongUfsTransport.cpp:256`). That works when ABL has already brought the
UniPro/M-PHY link up. If F3 reaches a `NOP OUT` timeout with HCS bit 3 set and
no UIC completion, re-cut this sequence into `RootCommands.h` before trying
any other storage change.

## Gap 2: fDeviceInit is replaced by START STOP UNIT

The 16 line answers sense `2/04/02` (NOT READY / LUN not ready) with a QUERY
FLAG `fDeviceInit`. Ours answers the same condition with an attribute query
(`bCurrentPowerMode`), a START STOP UNIT on the device WLUN `0xD0`, and up to
20 TEST UNIT READY attempts. If TUR keeps returning `2/04/02` after the wake,
add the QUERY FLAG path; the power query already proves the transport works,
so this would be the device state, not the link.

## Adapted, not copied: spin waits

`0086` replaced every timed wait with CPU spins because, on that line, the
first `mach_absolute_time()` call froze the boot: the timebase had never been
seen to tick. Our transport uses `IOSleep()` and `mach_absolute_time()` through
`CompletionWait.h`, which is safe now that `0541` removes the faulting
physical-timer write and XNU drives the decrementers through `CNTV_*`. Do not
"fix" our waits by importing the spin calibration.

## What closes this item

When `CONFIG_XNU_NATIVE_UFS` returns in F3, two observations are enough:
NOP OUT completes and LUN 0 reports READ CAPACITY. If either fails, the two
gaps above are the first things to try, in that order, before touching the
publication policy or the verified-root path.
