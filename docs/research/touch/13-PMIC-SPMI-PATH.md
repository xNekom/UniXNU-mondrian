# Touch power: direct SPMI write plan (bypassing RSC)

> 2026-11-09 20:17. This is currently the **only viable technical path** for the touch fix.

## 1. Problem

The FDT is explicit: touch VDD = `pm8350c_l2` (LDO2 of the PM8350C, 1.8 V),
managed by `rpmh-regulator-ldoc2` (`qcom,rpmh-vrm-regulator`).

**An RPMh regulator can only be written through RPMh (RSC)**, and the first read of `0x17a00000/0x17a20000`
kills the machine (PITFALLS P-49 / HARD-RULES HR-01).

**Consequence**: the XNU side cannot power the touch VDD → the chip answers no SPI command at all.

## 2. Legitimate alternative: the PMIC arbiter (SPMI)

The FDT provides an independent SPMI controller:

```
qcom,spmi@c42d000 {
    compatible = "qcom,spmi-pmic-arb";
    reg = <0xc42d000 0x4000      /* cnfg   */
           0xc400000 0x3000      /* core   */
           0xc500000 0x400000    /* chnls  */
           0xc440000 0x80000     /* obsrvr */
           0xc4c0000 0x10000>;   /* intr   */
    reg-names = "cnfg\0core\0chnls\0obsrvr\0intr";
    qcom,ee = <0x00>;
    qcom,channel = <0x00>;
    cell-index = <0x00>;
};
```

**It is completely independent of RSC (0x17a00000)**, so accessing it does not violate HR-01.

## 3. Implementation steps

### 3.1 Map the windows (4 of them, 4 KiB each is suggested)
```c
#define SPMI_CNFG_PHYS   0x0c42d000UL   /* 0x4000 */
#define SPMI_CHNLS_PHYS  0x0c500000UL   /* 0x400000, only the first 64 KiB is needed */
#define SPMI_OBSRVR_PHYS 0x0c440000UL   /* 0x80000, only the first 4 KiB is needed */
#define SPMI_CORE_PHYS   0x0c400000UL   /* 0x3000 */
```
Mind the io_submap budget (P-63): map only the 4 KiB actually used per window.

### 3.2 SPMI write command (PMIC arbiter channel)
The typical PMIC arbiter write sequence (cf. Linux `spmi-pmic-arb.c`):
1. select the channel: the `CHAN_CMD` register at `chnls + 0x0 + 0x1000*ch`
2. write `CHAN_CMD = (opcode << 27) | (priority << 8) | ...`
3. write `CHAN_DATA` byte by byte
4. poll the DONE bit of `CHAN_STATUS`
5. read the low 8 bits of `CHAN_STATUS` for the error code

### 3.3 The SPMI address of PM8350C LDO2
**To look up** (it is not in the public FDT because the FDT models it as an RPMh VRM):
- SPMI slave ID (the PM8350C is usually SID 4 or 5 on the K60)
- LDO2's base address (the `pm8350c` table in Linux `qcom_spmi-regulator.c`)
- enable register offset (usually base + 0x46)

**Suggested sources**:
1. Xiaomi kernel `arch/arm64/boot/dts/vendor/qcom/pm8350c-regulator.dtsi`
2. `pm8350c_regulators[]` in Linux `drivers/regulator/qcom_spmi-regulator.c`
3. or read `/sys/kernel/debug/regulator/` on the Android side to see LDO2's SPMI address

## 4. Alternative (simpler, but may not be feasible)

**Read SPMI directly**: the PMIC arbiter's `obsrvr` window can listen read-only, so it might
show the LDO2 configuration RPMh wrote earlier. If it reads back as "enabled", ABL has already powered it,
and the problem goes back to SPI itself rather than the supply.

## 5. Criteria

| Step | Success indicator |
|---|---|
| SPMI channel enabled | `CHAN_STATUS` bit0 (DONE) = 1 |
| LDO2 written | read-back voltage ≈ 1.8 V, or a change on the `INT` line |
| touch responds | `goodix: chip "..." firmware "..."` |

## 6. Risk

- **Writing the wrong SPMI channel/address can affect other PMIC supply domains** (CPU/memory/UFS), with a risk of killing the machine
- read-only first is recommended (obsrvr / read-back); write only once it is confirmed safe
- strictly follow HR-03: one unknown MMIO access at a time
