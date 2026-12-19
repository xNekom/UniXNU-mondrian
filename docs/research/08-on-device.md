# Touch ⑧ on-device verification record

| Round | image sha256 | kernel sha256 | result | evidence |
|---|---|---|---|---|
| 1 | — | — | no ADT node -> `missing/incompatible Pong DT` | `usblog-20261108-180257` |
| 2 | — | — | ADT node present -> `Pong touch: ...` disappears (stopped by the gate) | `usblog-20261108-182056` |
| 3 | — | — | touch enabled + ADT -> `kmem_alloc(458752) failed` (GCC 448 KB) | `usblog-20261108-192302` |
| 4 | — | `a2ea0f2e` | touch disabled -> no kmem failure, reaches SpringBoard | `usblog-20261108-193525` |
| 5 | — | `49245760` | **new libpong-ui takes effect**: `Pong UI: ... entered SpringBoard`; userland reports `real touch device unavailable (Operation timed out)` | `usblog-20261108-210018` |
| 6 | to fill | to fill | after the gate fix: expect `Pong touch: ...` + `/dev/pong-touch` present + `Pong touch HID: display-integrated digitizer opened` | to test |
