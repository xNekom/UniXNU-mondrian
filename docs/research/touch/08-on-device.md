# Touch ⑧ On-device verification record

| Round | Image sha256 | Kernel sha256 | Result | Evidence |
|---|---|---|---|---|
| 1 | — | — | no ADT node → `missing/incompatible Pong DT` | `usblog-20261108-180257` |
| 2 | — | — | ADT has the node → `Pong touch: ...` gone (blocked by the gate) | `usblog-20261108-182056` |
| 3 | — | — | touch enabled + ADT → `kmem_alloc(458752) failed` (GCC 448 KB) | `usblog-20261108-192302` |
| 4 | — | `a2ea0f2e` | touch disabled → no kmem failure, reaches SpringBoard | `usblog-20261108-193525` |
| 5 | — | `49245760` | **new libpong-ui took effect**: `Pong UI: ... entered SpringBoard`; userland `real touch device unavailable (Operation timed out)` | `usblog-20261108-210018` |
| 6 | to fill | to fill | after the gate fix: expect `Pong touch: ...` + `/dev/pong-touch` appearing + `Pong touch HID: display-integrated digitizer opened` | not recorded separately |
| 7 | `0b2003f4…` | `c78a5cc9…` | **single-finger touch passes**: COORD-ON ack=80, eight real touch points, four HID dispatches | `usblog-20261114-150931` |

## Round 7 (2026-11-14 15:09) — single-finger touch passes

- **Image**: `touch-20261114a`, `boot.img` sha256
  `0b2003f45603449b28194e29def3302d84f1de508895581c0cd0417dcf9d88e9` (201,887,744 B);
  `kernel.macho` sha256
  `c78a5cc93c3ec6e24de34a4a31e1b7639607fb45c2b024cb78b32753b8451b09` (105,476,096 B).
- **Log**: `E:\k60-work\evidence\usblog-20261114-150931\console.log`, 268,137 B / 3,870 lines;
  `capture.json` `complete=true`, `panicMarker=null`, `resetMarker=null`, `portSeen=true`.
- **Command**: `bash scripts/flash.sh /mnt/e/k60-work/artifacts/touch-20261114a/boot.img 240`
  (supervised by `boot-and-capture.ps1`, single serial writer).
- **Criteria**: SpringBoard 254 lines; `K60PANIC: ring kept` / `initproc exited` / `panic(` /
  `Debugger called` 0 occurrences each. The user was present, and the screen showed a real touch response.

### The decisive log lines

```
681  goodix: CFG-EXIT completed state=80 ack=80
682  goodix: RAW-OFF ack=80
683  goodix: COORD-ON ack=80
684  goodix: chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255
685  goodix: active config=0x640fdf7d version=70 fw-state=0x10218/92 fw-buffer=0x1205c/4200
686  goodix: IC-info length=193 misc=49 touch=0x10308 command=0x10174 head=8 point=8 raw axes=14400x32000
687  Pong touch: Berlin-D ready, SPI 0x990000 reset=20 irq=21 raw axes=14400x32000 transport=GPIO SPI
1425 Pong touch HID: display-integrated digitizer opened
2490 goodix: type=1 finger=0 raw=6185,17320 normalized=28148,35470
2491 Pong touch HID: type=1 finger=0 xy=28148,35470
2492 Pong touch HID: type=3 finger=0 xy=28148,35470
```

The eight touch points (line number → raw → normalized):
2490 `6185,17320 → 28148,35470`; 2493 `5105,18406 → 23233,37694`;
2503 `5881,18943 → 26764,38794`; 2506 `5837,18798 → 26564,38497`;
2507 `6129,18425 → 27893,37733`; 2518 `10740,12021 → 48878,24618`;
2574 `11085,17879 → 50448,36615`; 2601 `12541,4303 → 57074,8812`.

### The real cause (only found this round)

The old code only sent `0x90/0x00` (raw frames off), and **never sent the second command `0x91/0x01` (coordinate reporting enable) that this device's Android sends in `goodix_htc_enable(false)`**; and config completion only checked `ack[1]`, without waiting for
`reply[0] == 0x80` (`cmd_ack.state`), so a config that was not fully written looked complete. Both are fixed in
`patches/xnu/zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch`.

### Not yet accepted this round

- touch-point ID stability and independent release with two fingers held at once.
- screen-edge gestures (system-level back / multitasking).
- sustained frame rate while the finger moves.
- `tap-to-wake`: the log has `Pong touch HID: touch detection mode 0xff/0xfe/0x1/0`,
  but wake was not verified from a blanked screen.
- the `0x10308` header length is taken from `misc+48`; the retained module only proved `misc+44` (touch data address) and
  `misc+50` (point struct length), so `misc+48` is still an inference.
