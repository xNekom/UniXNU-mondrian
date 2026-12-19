# display/RESEARCH.md — display / backlight (K60 mondrian / SM8475)

> **Conclusion layer.** The evidence rows (repository + `file:line` + confidence) are in [REFERENCE-INDEX.md section 7](../REFERENCE-INDEX.md);
> this document states two things only: **values you can build with directly**, and **things you must never copy**.
> Every `fdt_dump.txt:NNNN` refers to `E:/k60-work/scratch/refmine/fdt_dump.txt`, i.e. the parse result of `E:/k60-work/reports/live-6033dbec-fdt.dtb` (device 6033dbec, dumped 2026-11-02, 919,210 B).
> Eight-step progress and gates are authoritative in `docs/research/EIGHT-STEPS.toml`; **this document claims no progress**.

## 1. Panel identity (settled, stop guessing)

| Item | Value | Source |
|---|---|---|
| Panel actually enabled | `qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd` (phandle `0x6a3`) | bootargs `fdt_dump.txt:13` |
| Panel name | `xiaomi 42 02 0a cmd mode dsc dsi panel` | `:27811` |
| MI panel-id | `<0x4d313141 0x420200>` = ASCII `M11AB` + `0x02` | `:27771` |
| Display mode | `dsi_cmd_mode` (command mode, **not video mode**) | `:27810` |
| Resolution | 1440 x 3200 (uncompressed; DSC slice 720 x 32, bpc 10) | the timing node starting at `:27813` |
| DSI | single DSI: `dsi-ctrl-num=0` / `dsi-phy-num=0` | `:27802-27803` |

**The trap that picks the wrong panel**: `qcom,dsi-default-panel=<0x697>` (`:28881`) on `dsi-display-primary` points at
`qcom,mdss_dsi_visionox_r66451_fhd_plus_video` (`:22521`, **1080x2340**: its `timing@0` (`:22562`) has `panel-width=0x438=1080`, `panel-height=0x924=2340`), **that is not the panel in use on this machine**.
The criterion recognises only `msm_drm.dsi_display0` in bootargs.

### 1.1 Vendor panel XML: found, but a different revision of the same family (2026-11-14)

`/mnt/e/hackios/Device-Binaries/marble/RawFiles/Panel_M11a_42_02_0a_amoled_dsc_cmd.xml`
(4,799 B / 203 lines / sha256 `65cd6826a2abcce28db60b7d82ab34aa9fa8ecd2aa82f5fc4f21f9853b4be482`,
introducing commit `a1501e0c`, 2026-10-04). **Note that it has no `references/` symlink** (`/mnt/e/k60-work/references/` has
no `Device-Binaries`), so it can only be read through the absolute path above. **It is also not at the repository root but under the `marble/` subdirectory** — the earlier "none of the 2,117
`Panel_*.xml` files matches" was a method error (guessing from the root directory and the names, without running `git ls-files | grep -i m11a`).
Of the 2,117 in the whole repository, **exactly 1** has `m11a` in its file name.

**The static fields agree with the live FDT item by item** (so it is safe to read panel specs from it): resolution 1440x3200, porch
hfp/hbp/hsync = 8/8/12, vfp/vbp/vsync = 16/6/14, DSC Major1/Minor2, slice 720x32, slice-per-pkt 2,
`DSIBitClockFrequency=1200000000` (= `panel-clockrate=0x47868c00`), `DSILanes=4`
(consistent with the four `lane-0..3-state` lines; a single DSI controller can still use 4 lanes, which does not contradict `dsi-ctrl-num=0`),
`mi,panel-id` consistent with the file name `M11a_42_02_0a`. The XML has four groups: `Active Timing`, `Display Interface`,
`DSI Interface`, `Backlight Configuration`; `DisplayResetInfo = 5 1000 1000 10000 0`
(the DTB's `reset-sequence=<1 11 0 1 1 11>` is a different encoding and cannot be converted literally).

**But the init sequence cannot be flashed directly.** Two of the 131 lines of `DSIInitSequence` in the XML are `FF <ms>` delays — the DTB puts the delay
in the **wait byte of the preceding packet** (7-byte header `<dtype> <last> <vc> <ack> <wait> <dlen_hi> <dlen_lo>`, wait at 0-based index 4),
so after merging the XML is **129 packets**; live FDT `timing@0` is **135 packets**. LCS: **125 packets identical, 3 edit blocks** —
3 packets deleted (`39 f055aa520801`, `15 6f02`, `15 d22a`), 9 inserted (`39 f055aa520801`, `39 d20000000015`,
`15 6f05`, `39 d2010000`, `15 6f0e`, `39 d20000101332`, `39 e480030000000000000033`, `15 6f0a`,
`39 e4800300100053`), 1 packet type changed (`39 6f46` → `15 6f46`), plus 2 places that are only the encoding difference of "the XML's `FF <ms>` delay folded into
the wait byte of the preceding packet" (not a substantive difference). Independent corroboration of the delay semantics: DTB `off-command`
`39 00 00 00 14 00 02 28 00` decodes to wait=20 ms sending `0x28`, `... 64 00 02 10 00` to wait=100 ms sending `0x10`,
which matches `05 28 / FF 14 / 05 10 / FF 64` in the XML's `DSITermSequence` exactly.

All 2,117 XMLs in the repository scored with the same wait-aware LCS (re-checked 2026-11-14): second place
`nuwa/RawFiles/Panel_M11_42_02_0a_dsc_cmd.xml` (136 lines → 134 packets after merging delays) likewise has **the same 125 packets, but 6 edit blocks**, and everything else is
≤4 packets identical → **marble's copy ties nuwa at 125 packets, and marble has fewer edit blocks**. Both match only the 60 Hz step's
`2f02`/`8b00`/`df21`, i.e. both are **60 Hz revisions**.
Conclusion: using them as a "panel spec source" is fine, using them as an "init string" is not — **but the differences no longer need backfilling, and `dispdcbx` is not needed either**:
the real string is in the live FDT dumped from this machine on 2026-11-02 (see 4.1), with 1,534 bytes per on-command for all three steps and
every sha256 measured. The marble/nuwa XMLs serve only to cross-check specs, not to flash.

## 2. The canvas contract (WindowServer asserts, it is not optional)

`references/yibiya-upstream/patches/xnu/0210-k60-display-native-canvas.patch:12-16` comment verbatim: the panel is 1440 x 3200, DSC video mode, 60 Hz; CoreAnimation's canvas comes from the mode the display publishes,
and if the canvas is not the panel's own pixel grid (iPhone shapes such as 1125x2436, 1170x2532), WindowServer's BoundingPathBitmap asserts.
The patch has `K60_PANEL_WIDTH 1440` / `K60_PANEL_HEIGHT 3200` (`:22-23`), tunable `k60_panel` defaults to 1, and on a hit it prints
`K60 DISPLAY: fbwidth/fbheight/fbscale refused, the canvas is the panel`.

**Cannot be applied here**: SimpleFbDxe in `references/UniXNU-upstream/docs/devices/zizhan.md:104` is framebuffer `0xb8000000` + **2160x1916** (same SoC, different board), a different resolution.

## 3. Key panel properties (live FDT)

| Property | Value | Line |
|---|---|---|
| `qcom,platform-reset-gpio` | `<&tlmm 0 0>` = **GPIO 0** | `:27738` |
| `mi,esd-err-irq-gpio` | `<&tlmm 0x74 0x2008>` = **GPIO 116**, falling edge | `:27772` |
| TE | `te-using-te-pin` + `te-pin-select=1` + `wr-mem-start=0x2c` / `continue=0x3c`; TE pin `qcom,platform-te-gpio=<&tlmm 0x56 0>` = **GPIO 86** | `:27783-27788`, `:28884` |
| Reset sequence | `qcom,mdss-dsi-reset-sequence = <1 11 0 1 1 11>` | `:27791` |
| Backlight control type | `bl_ctrl_dcs` (**goes through DCS commands, there is no separate backlight IC**) | `:27742` |
| Brightness limits | `bl-max 0xfff` / `bl-min 0x1` / `mi,hbm-bl-max-level 0x7ff` / `normal-max-brightness-clone 0x1fff` / `max-brightness-clone 0x3fff` | `:27739-27770` |
| DBV | `bl-inverted-dbv` (inverted); `qcom,bl-update-flag=delay_until_first_frame` | `:27780`, `:27779` |
| Physical size | `pan-physical-height-dimension=0x609`, `width=0x2b7` (0.1 mm → about 154.5 x 69.5 mm) | `:27789-27790` |
| bpp | `0x18` = 24 | `:27807` |

## 4. The three timings (60 / 90 / 120)

| timing | Line | `panel-framerate` | Canvas | `display-topology` | `phy-timings`(14 B) | `mdp-transfer-time-us` |
|---|---|---|---|---|---|---|
| `timing@0` | `:27813` | 0x3c = **60** | 1440 x 3200 | <2 2 1> | `00270a0a1b250a0b0b0a0204200f` | 7300 |
| `timing@1` | `:27910` | 0x5a = **90** | 1440 x 3200 | <2 2 1> | same as above | 7300 |
| `timing@2` | `:28007` | 0x78 = **120** | 1440 x 3200 | <2 2 1> | same as above | 7300 |

Shared by all three (`timing@0`'s `:27890-27907`): `v-pulse-width=0xe`, `v-front-porch=0x10`, `v-back-porch=0x6`,
`h-pulse-width=0xc`, `h-back-porch=0x8`, `h-front-porch=0x8`, `h-sync-skew=0`, `panel-clockrate=0x47868c00` (**1.2 GHz**), `panel-jitter=<5 1>`.

DSC (`:27871-27879`): `bit-per-pixel=0x8`, `bit-per-component=0xa`, `slice-per-pkt=0x2`, `slice-width=0x2d0`, `slice-height=0x20`, `dsc-version=0x12`, `compression-mode=dsc`.

Command packets: on-command **1534 B** (`:27889`); off-command 18 B (`:27888`); **timing-switch-command 98 B and different on each of the three** (`:27885` / `:27982` / `:28079`).
→ Frame-rate switching must use m11a's own 98 B command, **not the sharp node's 68 B** (see section 7, item 1).

**The three differ by only 6 bytes** (packet-by-packet comparison; all three are 135 packets / 1534 B): `#56 15 2f` = `02`/`01`/`00` (60/90/120),
`#59 15 8b` = `00`/`10`/`00`, `#64 15 df` = `21`/`20`/`20`, plus 3 **packet header** bytes (`#19`, `#27`, `#51`).
timing-switch-command (10 packets) and flat-mode on/off (116 B each) likewise differ only in the three values `2f`/`8b`/`df`.
→ **90 Hz costs no extra driver work**: the same init, just select `timing@1`. For the byte differences measured on the live FDT see 4.1.

### 4.1 The real byte differences between the three on-commands (measured 2026-11-14, live FDT)

Source: `/mnt/e/k60-work/reports/live-6033dbec-fdt.dtb` (919,210 B, dumped 2026-11-02 from `6033dbec`);
after `dtc -I dtb -O dts`, take `qcom,mdss-dsi-on-command` of each `timing@N` under the `qcom,mdss_dsi_m11a_42_02_0a_dsc_cmd` node.
The raw bytes have been written to `E:/k60-work/artifacts/panel-init-live/`.

| timing | Hz | on-command | off-command | timing-switch | on-command sha256 |
|---|---|---|---|---|---|
| `timing@0` | 60 | 1534 B | 18 B | 98 B | `cadf02b1552bf39df4604f2b066ba965a855d001a8aefcb2210c8822ef1268ec` |
| `timing@1` | 90 | 1534 B | 18 B | 98 B | `480b8cfbb0260a8baf6ec1ee257adccc67dc5034332de8c9f187698d42bbb215` |
| `timing@2` | 120 | 1534 B | 18 B | 98 B | `24652fb5ba863540cd35eaebe471967ff9b4a1c21c59b9a75847366d7cb4c972` |

All three have exactly the same length; the byte-by-byte differences:

- `timing@0` vs `timing@1`: **6 bytes** — offset 201 `00→40`, 293 `40→00`, 566 `40→00`,
  624 `02→01`, 651 `00→10`, 700 `21→20`
- `timing@0` vs `timing@2`: **4 bytes** — offset 293 `40→00`, 566 `40→00`, 624 `02→00`, 700 `21→20`
- `timing@1` vs `timing@2`: **3 bytes** — offset 201 `40→00`, 624 `01→00`, 651 `10→00`

This **matches exactly** the "the three differ by 6 bytes" derived independently from the XML side, except that these are the real bytes flashed into the panel, not an XML inference.
`off-command` is byte-identical across the three (`39 00 00 00 14 00 02 28 00 39 00 00 00 64 00 02 10 00`,
sha256 `fe90b4790e137ad4…`), i.e. the screen-off sequence is independent of the step.

## 5. Panel power: 5 rails, 3 of them RPMh LDOs

`qcom,panel-supply-entries = <0x6a2>` (`:27743`) → `/soc/dsi_panel_pwr_supply_M11a` (`:28938`); on top of that, the 4 regulators of `dsi-display-primary` (`:28874-28877`) and one GPIO switch.

| Rail | Voltage | Provider | Line |
|---|---|---|---|
| `vddio` | 1.8 V | `pm8350c_l12` = rpmh-regulator-**ldoc12** (phandle 0x30a, `init-mode=4`) | supply-entry@0 `:28942-28951` |
| `vddd` | 1.07 V | `display_panel_vddd`, **GPIO 66** active high, `regulator-boot-on` | supply-entry@1 `:28952-28961` |
| `vci` | 3.0 V (supply-entry's min=max=`0x2dc6c0`); **but the ldoc13 node itself has `init-voltage=0x2932e0`=2.7 V and a range of 2.7–3.4 V** (`:5243-5245`), so the real power-up value follows the LDO node | `pm8350c_l13` = rpmh-regulator-**ldoc13** (phandle 0x30b, `init-mode=4`) | supply-entry@2 `:28962-28972`; regulator `:5240-5247` |
| `extvdd` | 1.2 V | `pm8350b_l1` = rpmh-regulator-**ldod1** (phandle 0x30e) | `:28875` |
| `avdd` | 5.5 V | `display_gpio_regulator@1`, **GPIO 186**, `ramp-delay=233 µs`, `proxy-consumer-enable` | `:28912-28925` |

Timing: `vddio` post-on 20 ms / post-off 10 ms, enable-load 0x493e0; `vci` pre-on 10 ms / post-on 15 ms (`:28942-28972`).
**Blocker (corrected 2026-11-14)**: what blocks the 3 RPMh LDOs (ldoc12 / ldoc13 / ldod1) is **not** "RSC is unreachable" — drv-2 (`0x17a20000`) has been measured read-write (49 boots, `caps=0x800c8104`, ACTIVE TCS4 vote succeeded 48/49 times, see REFERENCE-INDEX 3.1 / 14.1). What is actually missing is the **cmd-db resource address and vote parameters** for these 3 rails (not taken on this board); until then panel power can only ride on the state the bootloader already enabled.

## 6. DSI / PHY / MDP base addresses

| Block | Base and length | Key properties | Line |
|---|---|---|---|
| DSI ctrl0 | **`0xae94000+0x400`**, `0xaf0f000+0x4`, `0xae36000+0x300` | `qcom,dsi-ctrl-hw-v2.6`, `vdda-1p2-supply=0x233`, `interrupts=<4 0>` | `:28107-28120` |
| DSI phy0 | **`0xae94400+0xa00`**, `0xae94900+0x400`, `0xae94200+0xa0` | `qcom,dsi-phy-v4.3.2`, `pll-label=dsi_pll_5nm`, `vdda-0p9-supply=0x232`, `platform-lane-config=<0xa0a 0xa0a 0xa0a 0xa0a 0x8a8a>` | `:28161-28176` |
| MDP | `0xae00000+0x84000`, `0xaeb0000+0x2008`, `0xaeac000+0x800` | `/soc/qcom,mdss_mdp@ae00000` | `:21793`, `:21958` |

For comparison: Pong's backlight driver identifies the controller with `board.base == 0xae94000 && span == 0x400` (`references/pong-power/PongBacklight.cpp:336`), **the same base as K60's DSI ctrl0**;
but Pong is NT37705 and K60 is m11a, so the DCS packet constants (`0x80370002` / `0xa0060052` / `0xc0390003`, `:135/:141/:321`) **cannot be carried over** — only the structure can be borrowed (fade `(latest & 0xffff)*1e6 ns`, `:238`).

## 7. Never copy (already stepped on)

1. **The 120Hz numbers in yibiya's document cannot be carried over**: the timing table in `references/yibiya-upstream/docs/plans/K60-120HZ-PLAN.md` was read from `qcom,mdss_dsi_sharp_qhd_cmd` (corresponding to `qcom,mdss_dsi_sharp_qhd_plus_dsc_cmd` at live FDT `:22033`, phandle `0x6a4`) — 720x3120 DSC-compressed, dual DSI, 2 steps, 68 B timing-switch; this machine is 1440x3200 uncompressed, single DSI, 3 steps, 98 B. For the value-by-value comparison see REFERENCE-INDEX 14.7.
2. **None of Pong's panel library matches K60**: `uefi-mondrian/Platforms/Xiaomi/mondrianPkg/Include/RAW.inc:1-5` (**not** under `uefi-mondrian/Include/`) says verbatim that about 72 `Panel_*.xml` are all pong's — that holds for pong's library. But "none of the 2,117 in `Device-Binaries` matches m11a either" **was overturned on 2026-11-14**: m11a's XML is under `marble/RawFiles/`, see 1.1. Its init sequence is still a different revision of the same family, **so it cannot be flashed directly** (marble has 3 edit blocks, see 1.1).
3. **zizhan's framebuffer resolution cannot be applied** (see section 2).

## 8. Gaps and next steps

| Gap | Status |
|---|---|
| ~~K60 vendor panel XML not found~~ **found (1.1)** | `/mnt/e/hackios/Device-Binaries/marble/RawFiles/Panel_M11a_42_02_0a_amoled_dsc_cmd.xml` (no `references/` symlink). Static specs trustworthy; the init sequence differs by 3 edit blocks (129 packets vs 135 packets) |
| ~~**whether the init string differences need backfilling**~~ **resolved (4.1)** | Neither option is needed: the real string is already in the live FDT (1,534 B per step, sha256 measured) and has been written to `E:/k60-work/artifacts/panel-init-live/`. The marble/nuwa XMLs are used only to cross-check specs, not for flashing |
| ~~converting the XML's `DisplayResetInfo` against the DTB's `reset-sequence`~~ **no conversion needed** | Power-up timing follows the DTB (`<1 11 0 1 1 11>`, see section 3); that XML line only describes the same thing in a different encoding and takes no part in the build |
| ~~whether MIUI uses `timing@1` (90 Hz)~~ **narrowed** | The three steps share one init differing by 6 bytes (section 4), so 90 Hz costs no extra driver work. On the real device (re-run 2026-11-14 with `scratch/refmine/fps_boots.py`; the evidence directory only grows, so the numbers grow with the captures): of 494 `console.log` files, 453 print a panel line, and only **60 Hz (180 times) / 120 Hz (273 times)** appear; the string ` 90 Hz` has 0 hits → this line's bring-up has never selected `timing@1`. What remains is the product decision of "whether to expose it" |
| real power-up verification of panel power | the cmd-db resource address and vote parameters of the 3 RPMh LDOs are not taken (RSC drv-2 is measured read-write, so this is not an RSC blocker); until then it cannot be self-proven |

## 9. Cross references

- Evidence rows: [`../REFERENCE-INDEX.md`](../REFERENCE-INDEX.md) section 7 (7.2 nodes / 7.3 timing / 7.4 power / 7.5 base addresses / 7.6 backlight / **7.7 vendor panel XML packet-by-packet comparison**), 14.6, 14.7
- This board's `Display Reserved 0xB8000000+0x2B00000` and `video_region 0x85700000+0x700000`: [`memory/RESEARCH.md`](../memory/RESEARCH.md)
- Gate data source: `[subsystem.display]` and `[subsystem.gpu]` in `docs/research/SOURCES.toml`
