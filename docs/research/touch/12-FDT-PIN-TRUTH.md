# K60 touch FDT ground truth (2026-11-09 19:50)

> Source: `/mnt/e/k60-work/reports/live-6033dbec-fdt.dtb` (919,210 B,
> sha256 `95c02052b773a1b8df8ec20f6368ba80c87717206ed40682046e2ad6f29fdac8`),
> decompiled with `dtc -I dtb -O dts` to `/tmp/live.dts` (34,801 lines).

## 1. SPI pins (`/soc/pinctrl@f000000/qupv3_se4_spi_pins/qupv3_se4_spi_active`)

```
qupv3_se4_spi_pins {
    phandle = <0x2c7>;
    qupv3_se4_spi_active {
        phandle = <0xd8>;
        mux {
            pins = "gpio16\0gpio17\0gpio18\0gpio19";
            function = "qup4";
        };
        config {
            pins = "gpio16\0gpio17\0gpio18\0gpio19";
            drive-strength = <0x06>;
            bias-disable;
        };
    };
    qupv3_se4_spi_sleep {
        mux { pins = "gpio16\0gpio17\0gpio18\0gpio19"; function = "gpio"; };
        config { pins = "gpio16\0gpio17\0gpio18\0gpio19"; drive-strength = <0x06>; bias-disable; };
    };
};
```

**Conclusion: the SPI pin set is GPIO 16,17,18,19, function `qup4` (= QUP0 SE4).**
Our `pins[0..3] = 16,17,18,19` is **correct**.
**Unconfirmed**: which of these 4 pins is MISO / MOSI / CLK / CS.

## 2. The `spi@990000` node

```
spi@990000 {
    compatible = "qcom,spi-geni";
    reg = <0x990000 0x4000>;
    interrupts = <0x00 0x25d 0x04>;          /* GIC SPI 605 */
    clock-names = "se-clk\0m-ahb\0s-ahb";
    clocks = <0x24 0x5e 0x24 0x86 0x24 0x87>;
    pinctrl-names = "default\0sleep";
    pinctrl-0 = <0x581 0x582>;
    pinctrl-1 = <0x583 0x584>;
    dmas = <0xc7 0x00 0x04 0x01 0x40 0x02 0xc7 0x01 0x04 0x01 0x40 0x02>;
    dma-names = "tx\0rx";
    spi-max-frequency = <0x2faf080>;         /* 50 MHz */
    qcom,wrapper-core = <0xc4>;
    qcom,rt;
    ...
};
```

**Note**: `dmas` / `dma-names = "tx","rx"` are present — the official design uses **SE DMA**,
which matches the `use_dma` path of `QcomGeniSpi`.

## 3. Touch child node `xiaomi_touch@0` (all ground truth)

```
xiaomi_touch@0 {
    status = "ok";
    compatible = "xiaomi,m11a-spi";
    reg = <0x00>;
    spi-max-frequency = <0xe4e1c0>;          /* 15 MHz */
    interrupt-parent = <0x3c>;
    interrupts = <0x15 0x2008>;              /* GPIO 21, falling */
    pinctrl-names = "pmx_ts_active\0pmx_ts_suspend";
    pinctrl-0 = <0x585>;
    pinctrl-1 = <0x2f1 0x2f0>;
    goodix,avdd-gpio = <0x3c 0x47 0x00>;     /* GPIO 71 */
    goodix,iovdd-name = "vdd";
    vdd-supply = <0x301>;                    /* pm8350c_l2 */
    goodix,irq-gpio = <0x3c 0x15 0x2008>;    /* GPIO 21 */
    goodix,reset-gpio = <0x3c 0x14 0x00>;    /* GPIO 20 */
    goodix,irq-flags = <0x02>;               /* falling */
    goodix,panel-max-x = <0x3840>;           /* 14400 */
    goodix,panel-max-y = <0x7d00>;           /* 32000 */
    goodix,panel-max-w = <0xff>;
    goodix,panel-max-p = <0x1000>;
    goodix,firmware-name = "goodix_firmware_m11a";
    goodix,config-name = "goodix_cfg_group_m11a";
    goodix,touch-expert-array = <...>;
    panel = <0x6a3 0x697>;
};
```

## 4. Difference table against our implementation

| Item | FDT ground truth | Our implementation | Status |
|---|---|---|---|
| SPI pin set | gpio16-19, func qup4 | pins[0..3]=16,17,18,19 | ✅ correct |
| INT | GPIO 21, falling | pins[4]=21 | ✅ correct |
| RESET | GPIO 20 | pins[5]=20 | ✅ correct |
| **AVDD** | **GPIO 71** | none | ❌ missing |
| **VDD** | **pm8350c_l2 (LDO2)** | `ldoc3` + `ldoc12` | ❌ wrong |
| panel-max-x/y | 14400 / 32000 | 1080 / 2412 | ⚠️ mismatch |
| spi-max-frequency | 15 MHz | 4 MHz (power-up) | ⚠️ acceptable |
| DMA | dmas present | none | ❌ missing (GENI needs it) |

## 5. Next steps

1. **Determine the roles of the 4 pins**: one on-device scan of the 24 permutations (already implemented as `K60_PIN_PERMUTE_BLOCK`)
2. If every permutation reads 0 → add a **RESET pulse** (pull low 10 ms → pull high 100 ms)
3. If it still does not work → need **GPIO 71 (AVDD)** powered + **pm8350c_l2**
