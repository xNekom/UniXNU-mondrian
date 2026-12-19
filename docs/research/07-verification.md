# Touch ⑦ Verification conclusions

> Status: ◐ partial verification. Evidence level marked per row.

| # | Conclusion | Level | How verified | Result |
|---|---|---|---|---|
| 1 | `GOODIX-TOUCH-PORT.md §3.1` claims the patch asserts 14400/32000 | **documentation** | `grep 'max_x==' patches/xnu/zzzz…pong-touch-console.patch` → line 65 `max_x==1080 && max_y==2412` | ❌ **documentation error**, recorded for correction |
| 2 | the K60 touch node exists in the live FDT with the properties above | **measured** | `K60-TOUCH-PARAMS.md` parse + sha256 `95c02052…` | ✅ |
| 3 | the pong driver's `configuration()` passes when the ADT has the node | **measured** | ADT 15,304 B contains `pong-touch@13296`; the boot log no longer reports `missing/incompatible` | ✅ (but the driver is still stopped by the gate) |
| 4 | `PE_parse_boot_argn` returning FALSE on a missing argument causes the return | **measured** | code `if (!PE_parse_boot_argn(...)) return;` + no `Pong touch:` output at all in the log | ✅ root cause confirmed |
| 5 | after fixing the gate `/dev/pong-touch` will appear | **inferred** | waiting for on-device verification (see 09) | ⏳ |

## Documents to correct

- `docs/plans/GOODIX-TOUCH-PORT.md §3.1` item 1: the asserted value should be **1080/2412** (not 14400/32000). Recorded here in 07.
