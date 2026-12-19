# Touch ⑥ Deep dive record (3 rounds)

## Round 1: what else is there to dig out?

| Question | Answer | Evidence |
|---|---|---|
| Why must the pong driver `ml_io_map(RSC)`? | it uses RSC to read TCS for power-domain voting; the K60 goes through RPMh and should not read it | `GOODIX-TOUCH-PORT.md §2.4` |
| How does the K60's AVDD actually power up? | `goodix,avdd-gpio = <&tlmm 0x47>` = GPIO71, active high | live FDT |
| Does the firmware need downloading? | pong only goes through FIFO, no firmware blob; the K60 factory uses `goodix_firmware_m11a` | `K60-TOUCH-PARAMS.md §1.3` |

## Round 2: what else is there to dig out?

| Question | Answer | Evidence |
|---|---|---|
| What should max-x/max-y actually be? | live FDT says **14400/32000** (raw); but the pong patch asserts **1080/2412** → the two are different layers: raw vs logical | `K60-TOUCH-PARAMS.md §2.3`: "14400×32000 and 1440×3200 are not the same layer" |
| What happens if 1080/2412 is filled in? | `configuration()` passes, but `goodix_poll()` uses `max_x` as the scaling cap → touch coordinates are compressed into a 1080×2412 space | the report-parsing section of `pong_goodix.c` |
| Correct approach? | change the driver assertion to 14400/32000 and scale from raw, instead of changing the DT to 1080 | same as above |

## Round 3: what else is there to dig out?

| Question | Answer | Evidence |
|---|---|---|
| Root cause of the GCC 448 KB allocation? | `GCC_SIZE 0x70000` maps the whole range, while only `0x27004..0x2758c` and `0x62008` are actually used | code + the `kmem_alloc(…,458752,…)` log |
| Any large allocation left after the fix? | none for now (no `kmem_alloc failed` in this boot) | `usblog-20261108-210018` |
| Why can userland still not open the device? | `pong_goodix_init()` returns early on `!PE_parse_boot_argn(...)`, so `/dev/pong-touch` was never created | code + no `Pong touch:` output in the log |

**Round 3 new: 0 uncovered items** (beyond the K60 board layer / firmware extraction already listed).

## Round 4 (2026-11-08 21:45, added after measuring the driver): touch is on QUP0 **SE1**, not pong's SE4

**Symptom (device log `usblog-20261108-213652`)**:
```
goodix: clocks stay off: 0 0x80000002 0x4220
goodix: no valid firmware version: 00 00 00 00 00 00 00 00 ... 00 00
Pong touch: Goodix initialization failed; normal UI boot continues
```
- `GCC_QUP0_M_AHB_CBCR` = 0 (on)
- `GCC_QUP0_S_AHB_CBCR` = 0x80000002 (bit31=halt, off)
- `GCC_QUP0_SE4_CBCR` = 0x4220 (not SE4's register)

**Root cause**: the pong driver targets **QUP0 SE4** (`GCC_VOTE BIT(14)`, CBCR `0x274dc`), but K60 touch is on `spi@990000` = **QUP0 SE1**.

**Evidence (Linux mainline `drivers/clk/qcom/gcc-sm8450.c`, authoritative and recomputable)**:

| SE | halt_reg (CBCR) | vote bit | cmd_rcgr |
|---|---|---|---|
| SE0 | 0x2700c | BIT(10) | — |
| **SE1** | **0x27140** | **BIT(11)** | **0x27148** |
| SE2 | 0x27274 | BIT(12) | — |
| SE3 | 0x273a8 | BIT(13) | — |
| SE4 (pong) | 0x274dc | BIT(14) | 0x274e4 |

**Fix** (already written into `zzzz…-pong-touch-console.patch`):
```
VOTE_QUP0_SE4   (1u<<14) → (1u<<11)
GCC_QUP0_SE4_CBCR  gcc+0x04dc → gcc+0x0140   (absolute 0x27140)
GCC_QUP0_SE4_CMD   gcc+0x04e4 → gcc+0x0148   (absolute 0x27148)
GCC_QUP0_SE4_CFG   gcc+0x04e8 → gcc+0x014c
GCC_QUP0_SE4_DFSR  gcc+0x04f8 → gcc+0x015c
PERF_CFG 0x0500→0x0164, PERF_M 0x0540→0x01a4, PERF_N 0x0580→0x01e4
```
(the gcc mapping base is still `GCC_PHYS+0x27000`)

**To verify**: kernel `6b37488c` is built and packaged, waiting for on-device to see whether
`goodix: chip "..."` / `Pong touch: Berlin-D ready` appears.

## Round 5 (2026-11-08 23:40, GSI-first measurement): all clocks on, but the GENI SE FIFO is still disabled

**Image**: kernel `90c61025` (SE1 offsets + HWCG clear + GSI-first ordering)

**Log `usblog-20261108-233955`**:
```
Pong touch: GENI unavailable: the serial engine's FIFO interface is disabled; use GPIO SPI
Pong keys: arbiter v7 channels=768 PON=407 GPIO6=434; power=1 up=1 down=1   ← keys still fine
Pong keys HID: physical side/volume consumer opened
goodix: no valid firmware version: 00 00 00 00 00 00 00 00 ...
```

**Conclusion**:
- the clock problem is **solved** (no more `clocks stay off`; `K60_DIAG` once showed vote=0x40028bc0, m_ahb=0, se1=0x4220)
- but **`GENI_IF_DISABLE_RO` bit0 is still 1**: moving `SE_GSI_EVENT_EN=0` + `GENI_DMA_MODE_EN &= ~1` ahead of the check did **not** clear that bit
- so this SE's FIFO/SPI protocol is not decided by the SE's own DMA_MODE bit, but by the **QUP wrapper's protocol selection** (wrapper-level configuration ahead of `QUPV3_GENI_CFG` / the SE's `GENI_FORCE_DEFAULT`), or XBL never put this SE into SPI mode

**Next candidates (by strength of evidence)**:
1. read the `QUPV3_GENI_CFG`/`QUPV3_HW_PARAM` registers of the QUPV3_2 wrapper to confirm SE20's protocol field (needs the wrapper offset table from Linux `qcom-geni-se.c` as its basis)
2. check whether XBL resets the SE during `fastboot boot`; if so, the driver needs the full SE initialisation (the wrapper side of `geni_se_init`)
3. fallback: fix the bitbang SPI path (GPIO levels/timing) and bypass GENI

## Round 6 (2026-11-08 23:45, reading Linux v6.6 sources): `IF_DISABLE_RO` is a fake gate pong invented

**Evidence** (`/mnt/e/k60-work/scratch/bt-work/evidence/linux-qcom-geni-se-v6.6.c`, sha256 `e039433d…`):

The real sequence in `geni_se_init()` has only two steps:
```c
geni_se_irq_clear(se);
geni_se_io_init(se->base);
geni_se_io_set_mode(se->base);
```
- `geni_se_io_init()`: `GENI_CGC_CTRL |= DEFAULT_CGC_EN`; `SE_DMA_GENERAL_CFG |= AHB_SEC_SLV_CLK_CGC_ON|DMA_AHB_SLV_CFG_ON|DMA_TX_CLK_CGC_ON|DMA_RX_CLK_CGC_ON`; `GENI_OUTPUT_CTRL = DEFAULT_IO_OUTPUT_CTRL_MSK`; `GENI_FORCE_DEFAULT_REG = FORCE_DEFAULT`
- `geni_se_io_set_mode()`: `SE_IRQ_EN |= GENI_M_IRQ_EN|GENI_S_IRQ_EN|DMA_TX_IRQ_EN|DMA_RX_IRQ_EN`; `SE_GENI_DMA_MODE_EN &= ~GENI_DMA_MODE_EN`; `SE_GSI_EVENT_EN = 0`

**`IF_DISABLE` gets zero hits in the whole of Linux v6.6 `qcom-geni-se.c`** — the line in the pong driver
```c
if (rd(GENI_IF_DISABLE_RO) & 1) return "the serial engine's FIFO interface is disabled";
```
is a gate pong added itself, and on this SoC it is always 1 (reads back `0x…01`), so the driver can never get in.

**Fix**: delete that gate, keep `SE_GSI_EVENT_EN=0` + `GENI_DMA_MODE_EN &= ~1`, then continue with pong's existing
`GENI_CGC_CTRL/OUTPUT_CTRL/FORCE_DEFAULT/watermarks/IRQ_EN/SPI_LOOPBACK/...` sequence.

**Criterion**: the next boot should show `goodix: chip ...` or `Pong touch: Berlin-D ready`.

## Round 6 measurement result (2026-11-09 00:00): without the fake gate the whole machine resets back to Android

**Image**: kernel `f5cc8c5d` (the `IF_DISABLE_RO` gate deleted)
**Result**: `usblog-20261109-000019` has **no console log** (it died before USB enumeration), and the device **resets itself back to Android**.

**Reading**:
- so although Linux does not check `IF_DISABLE_RO`, on this SoC it **does reflect the SE's physical state** (not configured as FIFO/SPI);
- with the gate removed the driver runs on into the SPI transfer, touches an uninitialised SE → the machine dies.
- **Conclusion: the gate cannot simply be deleted; the SE must first be put into FIFO/SPI mode**, and that mode is decided by the **QUP wrapper's protocol selection** (not by the DMA_MODE bit inside the SE).

**Next step (mandatory, do not go on device again before it)**:
1. look up the QUPv3 wrapper's protocol configuration register offline: the `PROTOCOL` field of each SE inside `QUPV3_GENI_CFG` (the wrapper + 0x1000 region); cross-check against `geni_se_io_set_mode` in Linux `qcom-geni-se.c` and XBL's SE initialisation.
2. or take the **bitbang GPIO SPI** route (bypassing GENI), but first confirm the GPIO levels/timing (bitbang currently reads back all 0, which means the chip was not correctly powered/reset).
3. **Rollback**: this build already reverted to the driver behaviour of `90c61025` (fake gate kept), which boots normally (physical keys work).

**Iron rule reminder**: a change of the "delete the check and go on device" kind must have offline register-level evidence first; this round violated that and has been rolled back.
