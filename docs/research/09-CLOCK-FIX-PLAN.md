# K60 touch clock fix — full feasibility confirmation plan

> 2026-11-09 15:00. Three-way cross-check (Linux source + the official sheng implementation + our device logs).
> **This document changes code only once the plan is confirmed fully feasible** (following the user's instruction).

## 0. Conclusion first

**The root cause is a faulty predicate, not clocks that are really off. Changing 20 lines is enough to get touch past the SE gate.**

## 1. Evidence chain (three independent sources)

### Evidence 1: our own device log (strongest)
`docs/research/touch/06-deep-dive.md:31`, log `usblog-20261108-213652`:
```
goodix: clocks stay off: 0 0x80000002 0x4220
```
| CBCR | Value | bit31 (CLK_OFF) | bit1 (HWCG) | Real state |
|---|---|---|---|---|
| `M_AHB` | `0x00000000` | 0 | 0 | **on** |
| `S_AHB` | **`0x80000002`** | **1** | **1** | **HWCG idle, wakes on access (normal)** |
| `SE4` | `0x00004220` | 0 | 0 | **on** |

Our predicate: `(M | S | SE4) & CLOCK_OFF` → because S has bit31=1 → **always true** → always `return false`.

### Evidence 2: Linux clk-branch.c (local copy `impl/bt/research/02-official-docs/assets/clk-branch.c`)
```
:16-26  clk_branch_in_hwcg_mode()  reads the hwcg_bit of hwcg_reg
:61-72  clk_branch_wait()
        /*
         * Skip checking halt bit if we're explicitly ignoring the bit or the
         * clock is in hardware gated mode
         */
```
**In HWCG mode Linux skips the halt check entirely** — the official position: CLK_OFF on a HWCG branch does not count as "off".

### Evidence 3: official sheng `TouchProbe.cpp:404-406` (SM8550, same SoC family, verified working)
```cpp
// Branches with hardware clock gating (bit 1) show CLK_OFF while idle and wake on access,
// so only a branch without that bit must have CLK_OFF clear.
auto running = [](uint32_t cbcr) { return !(cbcr & TB_CBCR_CLK_OFF) || (cbcr & 2u); };
:409-412
ok = running(M_AHB) && running(S_AHB) &&
     !(CORE & CLK_OFF) && !(CORE_2X & CLK_OFF) && !(S4 & CLK_OFF);
:421
if (!ok) { fail(2, -110); return false; }   // never touch the engine without running clocks
```
**Key**: sheng uses the lenient predicate for M_AHB/S_AHB (HWCG allowed) and the strict one for CORE/CORE_2X/S4.

## 2. The fix (20 lines, 3 places)

### Change 1: correct the predicate (core)
```c
/* current (wrong) */
if (!((rd(M_AHB_CBCR) | rd(S_AHB_CBCR) | rd(SE4_CBCR)) & CLOCK_OFF)) return true;

/* change to (right) */
static inline bool cbcr_running(uint32_t cbcr) {
    /* HWCG (bit1) branches show CLK_OFF while idle and wake on access
     * (Linux clk-branch.c:61-72, sheng TouchProbe.cpp:404-406). */
    return !(cbcr & CLOCK_OFF) || (cbcr & 2u);
}
for (int i = 0; i < 1000; i++) {
    uint32_t m = rd(GCC_QUP0_M_AHB_CBCR);
    uint32_t s = rd(GCC_QUP0_S_AHB_CBCR);
    uint32_t se4 = rd(GCC_QUP0_SE4_CBCR);
    if (cbcr_running(m) && cbcr_running(s) && !(se4 & CLOCK_OFF)) return true;
    sleep_us(10);
}
printf("goodix: clocks stay off: m=%#x s=%#x se4=%#x\n", m, s, se4);
```

### Change 2: **delete the HWCG clear** (it is harmful)
```c
/* what I added earlier (wrong!) — destroys S_AHB's normal HWCG state */
wr(GCC_QUP0_M_AHB_CBCR, rd(GCC_QUP0_M_AHB_CBCR) & ~2u);
wr(GCC_QUP0_S_AHB_CBCR, rd(GCC_QUP0_S_AHB_CBCR) & ~2u);
wr(GCC_QUP0_SE4_CBCR,  rd(GCC_QUP0_SE4_CBCR) & ~2u);
```
**Must be deleted**: the HWCG bit is the hardware's normal state; clearing it can make the clock branch behave abnormally.

### Change 3: staged printing (for diagnosis)
Print the raw value of every CBCR before touching the SE, so that even a hang leaves the state visible in the last output.

## 3. Why it certainly will not hang this time

| Risk | Safeguard |
|---|---|
| Wrong predicate → enter the SE with clocks off | `cbcr_running()` is word-for-word sheng's + verified against device data |
| Clearing HWCG breaks the clocks | change 2 deletes it explicitly |
| Hang after entering the SE | the `k60_touch_se=1` gate stays (off by default); only an explicit enable enters |
| Breaking the build | `fix-patch-hunks.py` corrects hunks automatically |

## 4. Execution order (safe)

1. **change the code + build** (boot-arg untouched, `k60_touch_se` stays off)
2. **flash and verify the system still boots normally** ← this step confirms the change is harmless
3. **add `k60_touch_se=1` and flash again** ← only this step really tests the SE
4. read the log:
   - `Pong touch: clocks ok m=0 s=0x80000002 se4=0x4220` appears → **the predicate is fixed**
   - GENI identification lines appear next → **the SE works**
   - 0 log, hang → go back and check change 2 (is something else still clearing HWCG)

## 5. Remaining unknowns (listed honestly)

| Unknown | Impact | Response |
|---|---|---|
| GENI `IF_DISABLE_RO` bit0=1 (FIFO disabled) | even with correct clocks the FIFO may still be refused (hard refusal −95 in `GeniSpi.c:80`) | there are two hooks: `use_dma` or `allow_fifo_disabled`. Does our code already handle it? Needs a look |
| Goodix firmware load protocol | only surfaces once the SE works | advance in stages |
| AVDD GPIO71 power-up timing | probe may fail | in stages |

**But these are all problems that come after the SE works. The first step right now is only to make the clock predicate correct.**
