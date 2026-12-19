# Missing GENI access preconditions — the single root cause across drivers (2026-11-09 17:10)

> This document is the **unified analysis of the two hang cases, touch and audio**. The detailed expansion of P-59.

## Two independent reproductions

### Case 1: touch SPI
| Item | Value |
|---|---|
| Driver | `pong_goodix.c` (983 lines, patch `zzzz...pong-touch-console.patch`)|
| boot-arg | `k60_touch_se=1` |
| Target accessed | QUP0 **SPI SE4** `0x990000` |
| Result | **0-byte log hang**, automatic reset back to fastboot |
| Trigger point | `bring_up()` → `clocks_on()` passes → `geni_spi_init()` → access to the SE |
| Evidence | kernels `8a5595f1` / `fb147b79` / `50f71363`, all logs 0 bytes |

### Case 2: audio I2C
| Item | Value |
|---|---|
| Driver | `aw882xx.c` (823 lines, patch `0503-k60-audio-aw882xx.patch`)|
| boot-arg | `pong_audio=1 pong_aw882xx=1` (**both gates required**)|
| Target accessed | **I2C `0x880000`** |
| Result | **0-byte log hang**, `Console never enumerated (kernel died before USB gadget init)` |
| Trigger point | `bsd_init` → `pong_audio_bootstrap()` → `aw882xx_bootstrap()` → `aw882xx_probe()` → `aw882xx_bus_init()` → access to GENI I2C |
| Evidence | kernel `6419fe95`, log `usblog-20261109-170350` **0 bytes** |

## What they have in common

| Feature | Explanation |
|---|---|
| **Both kill the whole machine the first time a GENI controller register is accessed** | Not a driver logic error: a precondition for the hardware access is not met |
| **Both give 0 bytes of console output** | dead before USB gadget init, not even reaching `K60 USBLOG: running` |
| **Neither affects a boot that does not touch GENI** | without the corresponding boot-arg the system boots normally to SpringBoard |
| **Neither is a single-point bug** | two different drivers, different GENI instances (SPI vs I2C), possibly different wrappers |

## The highly suspect missing preconditions

### Suspect 1: **the GDSC power domain is not enabled** (strongest suspect)
- In Linux `gcc-sm8450.c` the QUPv3 wrappers have their own GDSC (`gcc_qupv3_wrap0_gdscr` / `wrap1_gdscr`)
- **our code has no GDSC enable at all**
- does sheng's `TouchProbe.cpp` `run()` enable the GDSC? **to be confirmed by subagent `82ac7617`**
- if the GDSC is off, **merely reading the CBCR or an SE register hangs the machine** (not only writing)

### Suspect 2: NoC path / SMMU not configured
- official `GeniSpi.h:211-212`: "the SE clocks are already running (the caller must know that)"
- but "the clocks are running" does not mean "the NoC path is open" — `sm8450.dtsi:1301` declares `MASTER/SLAVE_QUP_CORE_0`

### Suspect 3: TLMM pin function not switched to QUP
- both touch and audio need the GPIO switched to the QUP function first
- in our code the `1` in `gpio_configure(PIN_MISO, 1, ...)` is function 1 (QUP)
- but **is that finished before the SE is accessed?** touch later changed the order (`K60_PINORDER`), audio is uncertain

### Suspect 4: the SE clock really is not enabled
- our `clocks_on()` checks the CBCR but the test itself may be wrong (one round of fixes already)
- the analysis by agent `7df8bc42` said the `CORE`/`CORE_2X` check was missing, it was added but the real device still hangs

## The official solution (to be verified)

The `QcomGeniSpi` component plus the complete precondition sequence in sheng `TouchProbe.cpp:399-424`:
1. **GPLL0 vote + wait for lock** (`TouchProbe.cpp:399-401`)
2. **vote on the 5 QUP branches** (`:403`)
3. **wait for the branch clocks to leave off, with HWCG in the test** (the `running()` lambda at `:406`)
4. **configure the TLMM function / drive / pull of the four SPI pins** (`:422-424`)
5. **map the two windows, SE + wrapper** (`:426`)
6. if `info.fifo_disabled`: have DMA + SMMU bypass ready (`:438-474`)

**Note that the SoC addresses cannot be copied from sheng**: sheng is SM8550 wrap1 (`0x52008`/`0x184e4`),
Pong is SM8475 wrap0 (`0x62008`/`0x274dc`/`0x33000`).

## The minimal safe verification plan (suggested for the next on-device run)

**Goal**: read one SE register, verify the SE is accessible.

```
1. first do only the GDSC enable (do not touch the SE)
2. then read one read-only register: GENI_FW_REVISION_RO (se+0x068)
3. print the result
4. exit (no init, no transfer)
```

**Criteria**:
- `rev=0x...` printed → **the SE is accessible**, the problem is in the init that follows
- 0-byte log hang → **even a read-only access hangs**, the problem is in the GDSC/NoC/clocks

**Risk**: if the GDSC is off, even a read-only access hangs. So **first confirm whether the GDSC needs an explicit enable**.

## To do

| Item | Owner |
|---|---|
| confirm whether sheng enables the GDSC | subagent `82ac7617` |
| confirm the GDSC offsets for K60 QUP0/QUP1 | same as above |
| minimal read-only verification patch | same as above |
| whether the same applies to audio | reuse once touch is solved |

## Related documents

- PITFALLS **P-59** (the summary version of this document)
- PITFALLS **P-58** (the two audio gates)
- `docs/research/touch/09-CLOCK-FIX-PLAN.md` (the first version of the plan, partly overturned by this round)
- `docs/research/touch/10-SE-HANG-ROUND3.md` (round 3, which found that reading CORE can hang)
- `docs/research/touch/11-KEY-EVIDENCE-RING.md` (historical logs proving clocks_on once ran successfully)
