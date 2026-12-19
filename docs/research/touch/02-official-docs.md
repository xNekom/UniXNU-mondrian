# Touch ② Official driver documentation and supporting files

> Status: ◐ partially complete. Evidence level: documentation. Source: `docs/plans/GOODIX-TOUCH-PORT.md §1` (2026-11-07 research).

## Collected

| # | Document/page | Content | Local copy | Fetch time |
|---|---|---|---|---|
| 1 | Xiaomi official kernel open-source page (marble / fuxi) | location of the Goodix touch driver source, board DTS | `docs/plans/DOCS-DRIVERS-ALL.md`, `DOCS-DEVICES-A-M.md`, `DOCS-DEVICES-N-Z.md` | 2026-11-08 01:04–01:19 |
| 2 | OFFICIAL-DRIVER-MAP item 4 (input) | where touch sits in the 16-item coverage table and what it demands | `docs/plans/OFFICIAL-DRIVER-MAP.md` | 2026-11-07 |
| 3 | K60 live FDT (**the de-facto official hardware description**) | every property of `soc/spi@990000/xiaomi_touch@0` | `E:/k60-work/reports/live-6033dbec-fdt.dtb` (sha256 `95c02052…`) | exported from the device on 2026-11-02 |

## K60 factory touch parameters (from `K60-TOUCH-PARAMS.md`, every item sourced)

| Property | Value | Note |
|---|---|---|
| `compatible` | `xiaomi,m11a-spi` | vendor touch node |
| `spi-max-frequency` | `0x00e4e1c0` = **15 MHz** | power up at 4 MHz first |
| `interrupts` | `<0x15 0x2008>` = **GPIO 21**, falling edge | INT |
| `goodix,reset-gpio` | `<&tlmm 0x14 0x0>` = **GPIO 20** | RESET |
| `goodix,avdd-gpio` | `<&tlmm 0x47 0x0>` = **GPIO 71** | analog supply (absent from pong's original schema) |
| `vdd-supply` | `<&pm8350c_l2>` | LDO2 |
| `goodix,panel-max-x/y` | **14400 / 32000** | raw coordinates, not 1440/3200 |
| `goodix,irq-flags` | `<0x2>` | falling |
| `firmware-name` | `goodix_firmware_m11a` | firmware name |
| `config-name` | `goodix_cfg_group_m11a` | config group |
| pinctrl | `pmx_ts_active` = gpio21+gpio20 | power-up/down sequencing |

## Gaps

- ❌ no public Goodix Berlin-D datasheet (vendor NDA); the protocol can only rest on Linux `drivers/input/touchscreen/goodix.c` and the pong/renoir implementations.
- ◐ the actual binaries of `goodix_firmware_m11a` / `goodix_cfg_group_m11a` were not extracted (they live in `/vendor/firmware` or `persist` on the K60 Android).
