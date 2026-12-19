# K60 touch SE hang — round 3 localisation (2026-11-09 15:40)

> Conclusion first: **the agent's clock-fix direction is right, but with `k60_touch_se=1` enabled it still hangs with a 0 log.
> The hang is inside `clocks_on()` or earlier, not after the SE access.**

## Measured record

| Kernel | Code state | `k60_touch_se` | Log | Result |
|---|---|---|---|---|
| `a020db8e` | my partial fix (HWCG predicate + GPIO order) | 0 (off) | **216,056 B** | ✅ boots normally to SpringBoard |
| `50f71363` | the agent's complete fix (+CORE/CORE_2X +GPLL0 +bit20) | **1 (on)** | **0 B** | ❌ hangs |

**There is only one key difference**: with `touch_se=0`, `bring_up()` does not run; with `touch_se=1` it runs → hang.

## What this round of investigation concluded

### Ruled out
1. **GCC window size**: `GCC_SIZE=0x70000`, `CORE_CBCR` at `gcc+0x33000`, `CORE_2X` at `gcc+0x3300c`, `VOTE` at `gcc+0x62008` — all inside `0x100000~0x170000`, **the addresses are legal**
2. **`cmd_db` reads**: `rpmh_address()` reads `cmd_db` (memory, `0x80860000`), **not RSC registers**, safe

### Strongly suspected (ordered by risk)
| # | Suspect | Basis |
|---|---|---|
| **S1** | the **first reads of `CORE_CBCR` (`0x33000`) / `CORE_2X_CBCR` (`0x3300c`)** inside `clocks_on()` | these two GCC registers are in the QUP0 core domain, and **a read can hang too when the domain is unpowered** (not just a write) |
| **S2** | `io_supply_on()` → `rpmh_write()` **writing RSC** | our iron rule is explicit: the first read of `0x17a00000/0x17a20000` kills the machine. But a 0 log means execution never reached here (did `goodix_probe` fail earlier?) |
| S3 | `geni_spi_init()` accessing the SE | if S1's predicate passes but the clocks are not actually on |

**The decisive criterion is missing**: a 0 log means **not even the `printf` line inside `clocks_on()` was emitted**. The printf must happen **before the first CBCR read** to tell S1/S2/S3 apart.

## Next step (do this before touching the code)

**Add one unconditional printf at the entry of `touch_thread` (before `ml_io_map`)**:

```c
touch_thread(...) {
    printf("Pong touch: thread entered\n");   /* ← new, first line */
    tlmm=ml_io_map(...);
    ...
}
```

Criteria:
- **`thread entered` appears but 0 log after it** → the hang is inside `ml_io_map` or `clocks_on()` → S1
- **not even `thread entered`** → the hang is before `kernel_thread_start`, or the thread never started

This is a **zero-risk diagnostic change** (one printf added) and it must be done.

## Important note for the user

**The current image (`50f71363` without `k60_touch_se`) is safe**: the system boots normally, physical keys work, auto-reset works.
`k60_touch_se=1` hangs, **do not enable it**, until S1/S2/S3 are pinpointed.
