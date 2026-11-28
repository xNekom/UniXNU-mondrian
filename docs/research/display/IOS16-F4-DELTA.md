# Panel and touch for F4: the ios-mondrian measurements

Source: `xNekom/ios-mondrian` commit `d64a16a` (2026-11-28). The concrete
documents are `docs/MONDIAN_REFERENCE.md` (facts from the working Android) and
`docs/MONDIAN_TOUCH.md` (register-level bring-up). This is a fact transfer for
F4; no code was copied and no build input changes.

Stage 0 here stops at `bsd_init` with `CONFIG_XNU_NATIVE_ADRENO=n` and no HID
client, so panel and touch are not implemented on this line yet. What exists
is the reverse-engineered 24A446 framebuffer ABI in
`kits/mondrian/display-abi/`, the text console in `patches/xnu-12377/0543`–
`0577`, and ADT metadata for the touch in `board.toml`
(`[adt.arm-io.pong-touch.*]`). The 34 relevant patches are judged in
`docs/research/ios27/PRECEDENT-MANIFEST.toml`; this document keeps the facts a
newcomer needs before re-deriving them.

## Panel

Measured from the live device tree and the working LineageOS system:

- Panel `qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd`, **command mode**, 1440×3200,
  DSC 8bpp, TE pin with `mdp-trigger=none` and `dma-trigger=trigger_sw`.
  Timing nodes exist at 60, 90 and 120 Hz.
- A command-mode panel needs **one `CTL_START` per frame**; autorefresh must
  be cleared. The 16 line's userland targets 60 Hz while its own tick is 120
  (`0406`, `0291`, `0407`, `0408`).
- Brightness is `bl_ctrl_dcs`: a DCS write, not PWM, scale 0..4095
  (`0305`, `0314`, `0342`). The AMOLED rails come from
  `qcom,qpnp-amoled-regulator` / `oledb@fa00` (5–8 V).
- Blocks: MDP `0xae00000`, DSI ctrl/phy `0xae94000`/`0xae94400` and
  `0xae96000`/`0xae96400`, RSCC `0xaf20000`. Display GDSCs hang off
  `pm8450_s4_level`.

What to do with it: our `display-abi/legacy-display-24A446.json` describes the
24A446 IOMobileFramebuffer ABI (vtable and slots), not the panel timings. When
F4 enables a framebuffer provider, the numbers above are the board contract;
do not re-read them from the Android tree by guesswork.

## Touch

The digitizer is a Goodix **Berlin D** (`GT9916R`, `rom_pid:BERLIN`) on SPI,
not I²C. Measured facts:

| Item | Value |
| --- | --- |
| GENI SPI | QUPv3 **SE4** at `0x990000`, 0x4000 bytes; wrapper `0xac0000` |
| Interrupt | GIC SPI 605 (INTID 637); touch IRQ also described as GPIO21 |
| Clocks | `se-clk` GCC 94, `m-ahb` 134, `s-ahb` 135; XO 19.2 MHz, divider 16 → 1.2 MHz |
| Pads | GPIO16 MISO, 17 MOSI, 18 CLK, 19 CS — **not** the order the DT implies |
| Reset / IRQ / AVDD | GPIO20 active low, GPIO21 active low, GPIO71 |
| IOVDD | `pm8350c_l2`, resource `ldoc2` at `0x42c00` via RPMh |
| Coordinates | ABS 0..14400 × 0..32000 (0.1 mm), not 1440×3200 |

Power order: AVDD on, reset asserted low, IOVDD up, then reset released high
and 150 ms before the first transfer. The bootloader leaves all three pads
in reset state and does not power the part. The first bus operation must be
the eight-byte `0xAA` boot-option echo at `0x10000`; `0x10014` then answers
`BERLIN`. A read of `0x1000` wedges the interconnect on this SE — the firmware
revision is at `0x68`.

The IOVDD vote goes to the first **ACTIVE** TCS (index 3, `0xd00 + 3*672`),
not a WAKE TCS: the RSC is the 2.7 layout with 672-byte commands. A vote in a
WAKE TCS never reaches the PMIC. This is the kind of detail that costs a
boot to rediscover.

Our `board.toml` already pins `spi-base = 0x990000`, `tlmm-base = 0xf000000`
and `gcc-base = 0x100000` for `pong-touch`. It deliberately leaves
`k60_touch_se` absent: the stage-6 driver rejects SE 19 and stops polling.
Before F4 can reach the panel, the qup4 GPIO SPI **pin roles** must exist in
the ADT; having the base addresses is not enough.

## The F4 code-sign risk from the other line

Their audit of us (`docs/REFERENCE_FINDINGS.md`, 2026-11-28) says their 4 KiB
failure was deriving code-sign hashes from the 16 KiB dyld cache, not a
hardware limit. Our tree has the uke `cshash-native4k` patches recorded as
`not-applicable` because stage 0 registers no dyld shared cache. That verdict
expires at F4, when launchd loads the real 24A446 cache. If code signing fails
on an offset that is not 16 KiB aligned, that is the cause — not a storage or
panel fault.

## Licence

That repository has no `LICENSE` file. Only register facts, measured values
and power/frame sequences were used here; no code, patch or script was copied.
