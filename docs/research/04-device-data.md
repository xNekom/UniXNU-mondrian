# Touch ④ Wide-area verification matrix

> Status: ◐ in progress. Evidence level: documentation / measured.

| Conclusion | Source A | Source B | Source C | Agree? | Note |
|---|---|---|---|---|---|
| SPI base `0x00990000` | live FDT `spi@990000` | `GOODIX-TOUCH-PORT.md §3.4` | the ADT of this machine's build (`pong-touch` node) | ✅ all three agree | — |
| INT = GPIO21 / RESET = GPIO20 | live FDT `interrupts`/`reset-gpio` | `K60-TOUCH-PARAMS.md §1.3` | pong driver `PIN_INT`/`PIN_RESET` | ✅ | — |
| AVDD = GPIO71 | live FDT `goodix,avdd-gpio` | `GOODIX-TOUCH-PORT.md §3.3` | pong driver **has no such property** (uses LDO3/LDO12) | ❌ **conflict** | the K60 must add it |
| max-x/max-y | live FDT **14400/32000** (raw) | `GOODIX-TOUCH-PORT.md §3.1` says the driver asserts 14400/32000 | the actual patch asserts **1080/2412** at line 65 | ❌ **conflict** | see ⑦ verification |
| RSC / cmd-db | does the K60 go through RPMh? | `GOODIX-TOUCH-PORT.md §2.4`: the K60 does not use RPMh, needs `k60rpmhoff=1` | pong driver unconditionally does `ml_io_map(RSC)` + `cmd_db` | ❌ **conflict** | needs a K60 board layer |
| 15 MHz SPI | live FDT `spi-max-frequency` | `GOODIX-TOUCH-PORT.md §3.4` | pong driver `bring_up()` starts at 4 MHz | ✅ | switch to 15 MHz after power-up |
