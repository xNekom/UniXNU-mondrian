# ldoc2 / pm8350c_l2: the full contract for lighting the touch IOVDD from the AP side

This document records **how `pm8350c_l2` (touch IOVDD 1.8 V) on the K60 (mondrian / SM8475)
is lit from the XNU side through an RPMh vote**. This is the shared choke point for the touch,
audio and battery lines.

Status (2026-11-14): **proven on device**. yibiya's `fix/goodix-reset-handshake` branch
(`d82df47 fix(touch): request actual IOVDD through RPMh`) got an ACK on the real device, the
observer side confirmed `ready/enable/valid=1800mV`, then the BERLIN/9916R firmware, IC-info
check, the 1488-byte configuration download and the coordinate-mode ACK all passed, and
BackBoard opened the real `pong-touch` device
(`console-20261114-050030.log`). The Lead's own read-only probe independently reproduced the
addresses and identity bytes involved.

## 1. Why it has to go through RPMh

- `pm8350c_l2` is an RPMh-managed PMIC5 LDO. The AP side has **no** SPMI channel (`K60LDO rev=11
  ppid=0x241 apid=-1`), and a direct SPMI write is denied (`raw PMIC RW is denied`).
- The firmware tree contains **no** RPMh/RSC implementation at all: in `uefi-mondrian`,
  `grep -rli -e rpmh -e apps_rsc Platforms Common Silicon` gives 0 hits. So the vote can only
  happen on the XNU side.
- The early attempt through Qualcomm secure-I/O (`TZ_IO_ACCESS_READ/WRITE`, `smc #0`,
  function `0xc2000501`/`0xc2000502`) was rejected by the monitor with `-2`, and not one vote
  was written. **Conclusion: use a direct MMIO mapping of `0x17a20000`, not the secure-I/O
  helper.**

## 2. Hardware constants (device DTB + measurement)

| Item | Value | Source |
| --- | --- | --- |
| APSS RSC DRV2 physical base | `0x17a20000`, 64 KiB | third `reg` segment of DTB `/soc/rsc@17a00000` |
| cmd-db physical base | `0x80860000`, 128 KiB | DTB `/reserved-memory/aop_cmd_db_region@80860000` |
| cmd-db magic | `0x0c0330db` | measured `K60RAIL cmd-db magic=0xc0330db version=1` |
| TCS offset | `0xd00` | DTB `qcom,tcs-offset` |
| TCS stride | `0x2a0` (672) | measured v2 layout |
| command slot stride | `20` bytes | measured v2 layout |
| **TCS number on this board** | **3** (not 4) | yibiya measured; on Android the DT has active0..2/sleep3..4, **do not infer from the DT** |
| `ldoc2` VRM address | `0x42c00` | measured `K60RAIL ldoc2 address=0x42c00` |
| `ldoc2` aux identity bytes | `01 2a 00 00` (4 bytes) | measured `l0=10753` = `0x2a01`, i.e. those 4 bytes read as a little-endian u16 |
| voltage request | 1800 mV written to `0x42c00` | yibiya measured |
| enable request | 1 written to `0x42c04` | yibiya measured |

**`ldoc2`'s aux is an identity, not a level table.** This matters enormously: the Lead's
read-only probe parsed aux as a u16 level array and so printed `levels=1 l0=10753` — which
looks like "there is only one level, 10753 mV", when it is actually 4 identity bytes
`01 2a 00 00`. Reading it as a level table leads to the wrong conclusion that "this rail has
no 1800 step", and therefore to never being able to vote. How to check: `le16(aux) == 0x2a01`
and the last two bytes are 0.

## 3. RSC v2 register layout (this board, `drv_id=0x20700`)

`((drv_id >> 16) & 0xff) == 2` → **v2**. Measured
`K60RAIL rsc drv_id=0x20700 version=2 stride=672 cmd=20 ctrl=0x14 enable=0x1c
msgid=0x30 addr=0x34 data=0x38`, exactly matching `qcom_rsc_layout()` in the reference
implementation `UniXNU-sheng/package/QcomRpmh.c:53-57`.

| Field | Offset inside the TCS |
| --- | --- |
| `irq_status` | `0x04` |
| `irq_clear` | `0x08` |
| `wait_for_cmpl` | `0x10` |
| `control` | `0x14` |
| `status` | `0x18` |
| `cmd_enable` | `0x1c` |
| `cmd_msgid` | `0x30` |
| `cmd_addr` | `0x34` |
| `cmd_data` | `0x38` |

Constants: `MSGID_WRITE_RESPONSE = 8 | 1<<8 | 1<<16` (this board measured `0x10108`),
`CONTROL_ACTIVE_MODE = 1<<16`, `CONTROL_TRIGGER = 1<<24`.

## 4. Vote sequence (two commands, voltage + enable)

Precondition: hold the lock (the `pong-rsc` mutex, shared with the GPU's ARC vote because TCS3
has only one owner). Touch nothing until every precondition passes:

1. Read `caps = rd(rsc, 0xc)`; `count = (caps>>12)&63`, `ncpt = (caps>>27)&31`.
   Require `count >= 8`, `2 <= ncpt <= 16`, otherwise `ENXIO`/`EINVAL`.
2. Read TCS3's `idle`(`+0x18`), `control`(`+0x14`), `enabled`(`+0x1c`).
   **`!idle || enabled || (control & (1<<24))` returns `EBUSY`** — idle alone is not enough;
   an already armed lease, or an old lease of unknown cause, must not be wiped.
3. Scan the retained command slots of TCS3 and TCS4: if a request with `address == 0x42c00`
   already exists, take `voltage = max(1800, existing value)`, and the existing value must fall
   in `1800..1980`; if `address == 0x42c04` already exists with a value > 1, `EINVAL`.
   **Never lower an existing request.**
4. Check that TCS4 has no in-flight command conflicting with `0x42c00`/`0x42c04`, otherwise
   `EBUSY`.
5. **Set quarantine first** (`tcs3_quarantined = true`); from then on any failure keeps it
   isolated, and an unacknowledged transaction is never reclaimed.
6. `wr(rsc, 0xd00, rd(rsc,0xd00) & ~(1<<3))` clears this TCS's trigger;
   write back with `control &= ~(1<<24)` and poll until equal (500 µs);
   write back with `control &= ~(1<<16)` and poll until equal (500 µs);
   `wr(base+0x1c, 0)`, `wr(rsc, 0xd08, 1<<3)`, poll `rd(rsc,0xd04) & (1<<3) == 0`.
7. Write the two commands: `msgid=0x10108`, `addr=0x42c00`/`0x42c04`, `data=1800`/`1`
   (slots `base+0x30+20*i`, `+0x34+20*i`, `+0x38+20*i`).
8. `wr(base+0x10, 3)`, `wr(base+0x1c, 3)`, `wr(base+0x14, 1<<16)`,
   poll `control == 1<<16` (500 µs).
9. `wr(base+0x14, (1<<16)|(1<<24))` triggers.
10. Wait for completion: at most 10000 iterations of 10 µs (100 ms), each reading
    `first = rd(base+0x3c)`, `second = rd(base+0x50)`, `idle = rd(base+0x18)`;
    require both commands to have `(x & 0x10100) == 0x10100` (ISSUED|COMPL) and `idle`,
    and that "not complete" (`progressed`) or `rd(rsc,0xd04) & (1<<3)` occurred during the wait.
11. Wind down: `wr(base+0x1c, 0)`, `wr(rsc,0xd08,1<<3)`,
    `wr(base+0x14, rd(base+0x14) & ~(1<<24))`, then clear quarantine and record
    `retained_voltage`.

**IRQ3 stays masked throughout**; rely on polling, not interrupts.

## 5. What still has to be verified after the ACK (otherwise it is not powered)

An RPMh ACK only means "the request was accepted", not that the PMIC really outputs 1.8 V.
yibiya's approach is to read `ready/enable/valid` of `SID2 C200` (APID 181, type 4 sub 87)
through the PMIC observer, and release RESET only when all three are satisfied and `valid`
covers 1800 mV:

- Measured before the vote: `ready=0 enable=0 program=1800 valid=0 mode=7 status=3`
  (note `program=1800` is the **target-value register**, not the output).
- The same peripheral on the Android side: `ready=1 enable=1 valid=1800`.
- After the vote and ACK: `ready=1 enable=1 valid=1800` → only then is
  `gpio_output(RESET, true)` allowed.

**The IO level reading of `AVDD GPIO71` is not proof of power** (`IO=3` only says the pad is
driving high, not that 1.8 V is present). The old record treating `AVDD71 IO=3` as "powered"
was wrong.

## 6. Reset and power-up order (Berlin D)

The real sequence of `brl_power_on` (`goodix_core.ko` disassembly, `0x11104`, 3136 bytes):

- **There is no 8×0xAA handshake on first power-up** (all 8 hits of `0xaa` are in
  `brl_esd_check`, `goodix_shortcircut_test` and `goodix_ts_pm_resume`, none in
  `brl_power_on`). So `goodix_dev_confirm()` is wrong for the 9916R.
- `0xc900`/`0xd807`/`0xd806`/`0xd006`/`0xd808` are Berlin-A only (`0xc900` appears solely in
  `brl_select_spi_mode`) and must not be used for the 9916R.
- Correct order: power (RPMh ACK + observer verification) → raise `AVDD GPIO71` → wait 15 ms →
  release RESET → wait 100 ms → read chip ID.

## 7. SPI pin roles

QUP[4] L0..L3 = **GPIO16/17/18/19** (SM8475/SM8475P datasheet 80-27620-1 Rev.AJ
Table 2-4, printed p44; Xiaomi mondrian-s-oss `pinctrl-cape.h` confirms qup4 function
slot1). `board.toml`'s `bitbang-pins` is therefore
`"10000000110000001200000013000000"` (16,17,18,19).

The old 24-permutation scan only proved that "some pad floats high with pull-up"; it never
proved the lane roles. The old table `"11000000120000001000000013000000"` (17,18,16,19) is
wrong.

## 8. Known pitfalls

- **Do not treat aux as a level table** (this document §2). The Lead hit this personally.
- **Do not use `0x17a00000`** (DRV0). Map only DRV2 `0x17a20000`.
- **Do not use the secure-I/O SMC** (§1).
- **Do not guess the TCS number from the DT's `qcom,tcs-offset`/active split**: the DT says
  active0..2, but what works on this board is TCS3.
- **Do not vote without holding the lock**: the GPU's ARC vote shares TCS3 with the touch
  IOVDD.
- After a failed vote **do not retry and wipe it**: the transaction has changed, keep
  quarantine, re-power and start again.

## 9. References

- yibiya `fix/goodix-reset-handshake`: `d82df47` (implementation), `71d8941` (contract
  document), `e72c735` (in-kernel init mutex), `f8c49f8`/`ec82bc9`/`fb74efc` (observer
  evidence gathering).
- `/mnt/e/hackios/UniXNU-sheng/package/QcomRpmh.c` (`qcom_cmd_db_find` /
  `qcom_rsc_layout` / `qcom_rpmh_active_request`). Note that the reference board is SM8550,
  so it is a structural reference only; the constants must be this board's measured values.
- The Lead's read-only probe: `drivers/PongPower/K60PmicRail.c`, on-device log
  `E:\k60-work\evidence\usblog-20261114-railh\console.log:477-479`.
