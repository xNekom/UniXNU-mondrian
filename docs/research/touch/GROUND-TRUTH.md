# K60 touch ground truth (measured, not inferred)

Every fact below was read from the device itself or from a console capture.
Anything derived by reasoning is marked **inferred**. Do not re-measure these; if a
value changes, update this file instead of re-deriving it in a later session.

## 1. IOVDD / AVDD rails (`/sys/class/regulator/*`, Android 17, root adb)

`pm8350c_l2  1800000  enabled`  ← touch IOVDD, 1.8 V, enabled under Android
`pm8350c_l1  1800000  disabled`
`pm8350c_l9  3200000  enabled`
`pm8350c_l10 1200000  enabled`
`pm8350c_bob 3296000  enabled`
`pm8350c_s1  1800000  enabled`
`pm8350c_l3..l8, l11..l13` — disabled

`/sys/kernel/debug/regulator` does not exist (no `CONFIG_REGULATOR_DEBUG`);
`/sys/class/regulator` does. Reproduce with `scripts/reg8350c.sh` in
`E:\k60-work\scratch`.

**Inferred**: `pm8350c_l2` is enabled only because Android's touch driver votes it.
Nothing in the XNU chain votes it, so the rail's state at our `bring_up()` is
unknown — this is the open question, not an established fact.

## 2. SPMI arbiter (read live from XNU, `usblog-20261113-001906`)

`K60SPMI ver=0x70000000 channels=768`  — v7 arbiter, same as `pong_buttons.c`
`K60SPMI obs_status0=0x1`               — observer window idle (DONE set)

Bases are hard-checked by `bsd/dev/pong_buttons.c`:
core `0xc400000`, cnfg `0xc42d000`, observer `0xc440000`.

## 3. GPIO pins (`board.toml`, confirmed by the driver's own prints)

`pins = <16 17 18 19 21 20>` — pins[5] = GPIO20 = RESET, avdd = GPIO71
`bitbang-pins = <17 18 16 19>` — MISO 17, MOSI 18, CLK 16, CS 19

## 4. Bus behaviour (measured, four permutations so far)

Every frame reads back **all ones**:

```
K60BB frame len=13 rx0=0 rx1=0 miso=104      (104 = 13*8, every sampled bit high)
K60BB frame len=16 rx0=0xff rx1=0xff miso=128
```

With the internal pull-up armed the idle level is `0` and every sampled bit is
high. A powered SPI slave with CS asserted does not leave MISO permanently at
VCC, so **inferred**: the controller is unpowered or held in reset — not a pin
permutation problem. Confirmed for `17-18-16-19` and `17-16-18-19`; the
remaining permutations cannot change a permanently-high line.

## 5. What this rules out

- Pin role mismatch as the cause of all-ones (two permutations agree).
- Clock speed: bitbang runs ~333 kHz, inside the declared 500 kHz cap.
- SPI mode: Mode 0, MSB first, rising-edge sampling — correct for Berlin.
- Code path: `transport=bitbang` and `probe start` both print, frames do
  transmit.

## 6. Next action implied by the above

Vote `pm8350c_l2` from the kernel before the first frame. Requires an SPMI
write path, which the tree does not have yet; the arbiter read path is proven
and the write is the same command word with bit 27 cleared.

## SPMI write-path findings (2026-11-13, measured on device)

Every line below came off the serial console; nothing here is inferred.

| Target | Read | Write | Evidence |
|---|---|---|---|
| TLMM GPIO page (via `ml_io_map`) | ok | ok | `K60CFG gpio same b=0x84 a=0x84`, no abort |
| SPMI core `0xc400000+0x1008` | `0x3` | data abort | `K60KEXC pc=…b9a8 lr=…b99c` |
| SPMI core `0xc400000+0x1400` | `0x19b00` | data abort | `K60KEXC pc=…b9f0 lr=…b9a0` |
| SPMI observer `0xc440000` | ok | ok | command issued, status polled |
| channel `sid1/apid0x9b` (0x19b) | `v=0` | n/a | `K60CFG ap st=0x1 v=0` (DONE) |
| channel `sid2/apid0xc2` (0x1c2) | `v=0` | n/a | `K60REG type st=0x8 val=0` (DROPPED) |

Conclusions that stand:

- `wr()` is sound and `ml_io_map()` mappings are writable — proven by the GPIO write-back.
- The SPMI command path (observer window, command word `(1u<<27)|reg<<4|(count-1)`, status poll on `+0x08`, data at `+0x18`) is correct — proven by `DONE` on the AP's own channel.
- The PMIC channel returns `DROPPED`, i.e. it is not owned by the AP execution environment.
- Changing ownership needs a write to the core window, and every such write faults. This is a bus-level refusal, not a code defect.

Not yet determined: whether the configuration window `0xc42d000` accepts writes; if it does, ownership can be set there. If it does not, the rail must be enabled from the firmware side before hand-off.

## The MISO-floating verdict (2026-11-13, three measured configurations)

| Configuration | CS | MISO sampling | Conclusion |
|---|---|---|---|
| pull-up bias | 1 | every bit of every frame is 1 (`miso=104` = 13x8, `miso=128` = 16x8) | the line is held high |
| pull-down bias, pad not configured | not configured | every bit is 0 | the line follows the bias |
| pull-down bias, pad configured | 1 | every bit is 0 | the line follows the bias |

In the same batch of experiments `K60PAD cs=1 miso=0 clk=0 mosi=0 rst=1` and `K60RST pin=20 after=1`
prove that the GPIO controller, the pad configuration, the pin mapping (MISO 17 / MOSI 18 / CLK 16 / CS 19 /
RESET 20) and the reset timing are all correct. MISO follows the bias under both biases, which means no side
is driving it — the touch chip (Goodix GT9916R) is not working.

Explanations already ruled out: clock too fast (333 kHz, 500 kHz cap), SPI mode (Mode 0 MSB-first,
rising-edge sampling), chip-select timing, reset not released, wrong pin mapping, wrong mapping table/register address.

Only one explanation is left: the chip has no IOVDD. `pm8350c_l2` 1.8 V is
`enabled` under Android (`/sys/class/regulator/pm8350c_l2/state`), but on this port's boot chain
nothing has voted it, and all four AP-side routes are unavailable:

1. the SPMI mapping table (both layouts, `core+0x2000` and `core+0x900`, were walked) has no PPID `0x241`;
2. there is no RPMh/RSC driver in the firmware tree (`find -iname '*rpmh*' -o -iname '*rsc*'` zero hits);
3. in the vendor DTB `pm8350c_l2` is an RPMh consumer in `regulator-name` form, carrying no SPMI base;
4. RSC `0x17a00000` is XPU-locked against XNU (a read aborts).

Conclusion: this item must be solved at the ABL/firmware layer; the kernel-side probe stops here.
