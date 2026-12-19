# The ADSP/PAS nodes in the vendor FDT (official source, safe to copy)

Source: `E:\hackios\uefi-mondrian\Platforms\Xiaomi\mondrianPkg\FdtBlob\sm8475-xiaomi-mondrian.dtb`
(480,692 B, the complete board FDT as officially packaged), decoded with `dtc -I dtb -O dts`.

This table answers the question that has been hanging in `docs/research/audio/GAP-ANALYSIS.md` for a while:
**who is supposed to be the producer of `K60AdspGlinkHandoff`**. The answer is not "we invent one ourselves",
it is that this board already has the `qcom,cape-adsp-pas` remote-processor node and the
`PMIC_RTR_ADSP_APPS` channel of `qcom,pmic-glink`, and our ADT never picked them up.

The battery archive builder's error is exactly the same thing:
`Expected one enabled qcom,cape-adsp-pas, found 0`
(`scripts/build-k60-physical-battery.py` requires the node to exist in the ADT with a usable status).

## The key node verbatim

```dts
		remoteproc-adsp@03000000 {
			compatible = "qcom,cape-adsp-pas";
			reg = <0x3000000 0x10000>;
			status = "ok";
			cx-supply = <0x93>;
			cx-uV-uA = <0x180 0x00>;
			mx-supply = <0x94>;
			mx-uV-uA = <0x180 0x00>;
			reg-names = "cx\0mx";
			clocks = <0x20 0x00>;
			clock-names = "xo";
			qcom,qmp = <0x8c>;
			interconnects = <0x5a 0x2b 0x46 0x200>;
			interconnect-names = "crypto_ddr";
			memory-region = <0x95>;
			interrupts-extended = <0x42 0x06 0x01 0x96 0x00 0x00 0x96 0x02 0x00 0x96 0x01 0x00 0x96 0x03 0x00 0x96 0x07 0x00>;
			interrupt-names = "wdog\0fatal\0handover\0ready\0stop-ack\0shutdown-ack";
			qcom,smem-states = <0x97 0x00>;
			qcom,smem-state-names = "stop";
			phandle = <0x33c>;

			glink-edge {
				qcom,remote-pid = <0x02>;
				transport = "smem";
				mboxes = <0x8f 0x03 0x00>;
				mbox-names = "adsp_smem";
				interrupt-parent = <0x8f>;
				interrupts = <0x03 0x00 0x01>;
				label = "adsp";
				qcom,glink-label = "lpass";
				phandle = <0x33d>;

				qcom,adsp_qrtr {
					qcom,glink-channels = "IPCRTR";
					qcom,intents = <0x800 0x05 0x2000 0x03 0x4400 0x02>;
				};

				qcom,msm_fastrpc_rpmsg {
					compatible = "qcom,msm-fastrpc-rpmsg";
					qcom,glink-channels = "fastrpcglink-apps-dsp";
					qcom,intents = <0x64 0x40>;
				};

				qcom,pmic_glink_rpmsg {
					qcom,glink-channels = "PMIC_RTR_ADSP_APPS";
				};

				qcom,pmic_glink_log_rpmsg {
					qcom,glink-channels = "PMIC_LOGS_ADSP_APPS";
					qcom,intents = <0x800 0x05 0xc00 0x03 0x2000 0x01>;
				};

				qcom,gpr {
					phandle = <0x4c8>;
					reg = <0x02>;
					qcom,intents = <0x200 0x14>;
					qcom,glink-channels = "adsp_apps";
					compatible = "qcom,gpr";

					spf_core {
						reg = <0x03>;
						compatible = "qcom,spf_core";
					};

					audio-pkt {
						reg = <0x17>;
						qcom,audiopkt-ch-name = "apr_audio_svc";
						compatible = "qcom,audio-pkt";
					};

					q6prm {
						phandle = <0x4c9>;
						reg = <0x07>;
						compatible = "qcom,audio_prm";
					};
				};
			};
		};

```

## Adjacent pieces (same FDT)

- `qcom,pmic_glink` (line 8555): `qcom,pmic-glink-channel = "PMIC_RTR_ADSP_APPS"`,
  `qcom,protection-domain = "tms/servreg\0msm/adsp/charger_pd"` — that is the charging domain.
- `qcom,pmic_glink_log` (8579): `PMIC_LOGS_ADSP_APPS`, the log channel.
- `adsp_region@9fd00000` (177) and `adsp_heap_region` (346): consistent with the already-fixed
  `adsp-base = 0x9fd00000` / `adsp-size = 0x03100000` in `dts/mondrian.dts`, each confirming the other.

## Next step (following the eight-step process)

This is not inferred hardware: the nodes come from the official FDT, which makes them a direct product of
steps ② official + ③ reverse engineering. To land `remoteproc-adsp` + `pmic_glink` in our ADT/DTS, confirm three
things first: the register base does not collide with `adsp_region`, the `glink-edge` mbox can be resolved in our
`smem`/`ipcc` mapping, and the value of the `status` field. Touch anything only after all three have a source.

## The full set of dependencies the builder actually requires (`build-k60-physical-battery.py:56-80`)

The four nodes `one('qcom,cape-adsp-pas')`, `one('qcom,smem')`, `one('qcom,ipcc')`,
`one('qcom,battery-charger')` must each exist exactly once, and:

- exactly one `glink-edge`, with `qcom,remote-pid = 2` and `mboxes = <ipcc 3 0>`
- the edge must have a child node carrying `qcom,glink-channels = "PMIC_RTR_ADSP_APPS"`
- the **parent node** of `qcom,battery-charger` must carry `qcom,pmic-glink-channel = "PMIC_RTR_ADSP_APPS"`
- `qcom,smp2p` must also exist, with `remote-pid = 2` and `local-pid = 0`

## The actual values in the vendor FDT (copy them as they are)

| Node | Key properties |
|---|---|
| `ipcc` | `reg = <0xed18000 0x1000>`, `#mbox-cells = <2>`, `interrupt-controller`, `interrupts = <0 0xe5 4>` |
| `smem` | `memory-region = <…>`, `hwlocks = <… 3>` |
| `smp2p` (adsp) | `qcom,smem = <0x1bb 0x1ad>`, `mboxes = <ipcc 3 2>`, `interrupts = <3 2 1>`, `local-pid = 0`, `remote-pid = 2` |
| `battery-charger` | parent node `qcom,pmic_glink` carries `PMIC_RTR_ADSP_APPS` + `protection-domain = "tms/servreg\0msm/adsp/charger_pd"` |

Two dependencies remain open (the next round must find their source in the repository first, not guess): which
reserved memory `smem`'s `memory-region` corresponds to, and which TCSR/hwspinlock node `hwlocks` points at. Both
are phandles in the vendor FDT, so the node definitions they point at must be decoded before they can move into our ADT.

## ADT landed (2026-11-13)

`dts/mondrian.dts` now carries the whole GLINK infrastructure, all taken from the official FDT, with no invented values:
`smem-region@80900000` (0x200000), `syscon@1f40000`, `hwlock` (tcsr-mutex),
`smem`, `mailbox@ed18000` (ipcc), `remoteproc-adsp@3000000` (with `memory-region = <&adsp_region>`
pointing at `adsp-region@9fd00000`), `smp2p-adsp`, `pmic-glink` + `battery-charger`.

Verification is not "it looks right" but an actual run of the builder:

```
$ dtc -I dts -O dtb -i <sm8475-common>/dts -o /tmp/m.dtb dts/mondrian.dts
(only one warning left: /mailbox@ed18000 Missing interrupt-parent)

$ python3 scripts/build-k60-physical-battery.py --output-dir /tmp/pbat \
    --framework /mnt/e/hackios/UniXNU --hardware-dtb /tmp/m.dtb \
    --battery-module /mnt/e/k60-work/firmware/qti_battery_charger_main_m81.ko
K60BatteryConfig.generated.c
K60BatteryProtocol.generated.h
captured-board-config.bin
Build the real Darwin22 Kernel SDK before this archive
```

All four node checks (adsp / smem / ipcc / battery-charger), the `host0/ADSP2/IPCC3/0` structural check of
glink-edge and smp2p's `remote-pid=2 local-pid=0` pass; the builder has already generated the configuration source
files and only the Kernel SDK is needed to compile them into an archive (the next step of `P-157`).

## Measured: the ADSP firmware segments' physical addresses are not in adsp_region (2026-11-13)

28 files pulled from the device's `/vendor/firmware_mnt/image/`, 23,505,092 B in total:

```
adsp.mdt   5,404 B (ELF32, e_phnum = 26)
adsp.b00  884   b01   6,952   b02 3,216,484   b03   25,720   b04   34,632
adsp.b05  710,336   b06   220   b07   4,892   b08 2,306,824   b09  237,576
adsp.b10  720   b11   9,960   b12 131,232   b13   83,220   b14 3,167,652
adsp.b15  108,732   b16   280   b17 185,008   b18 11,511,192   b19  503,816
adsp.b20  1,936   b21 201,084   b22 103,736   b23  942,080   b25    4,520
adspr.jsn 513, adspua.jsn 703
```

Decoding the program headers of `adsp.mdt` (`e_phoff=52`, `e_phentsize=32`, `e_phnum=26`):
the segments' `p_paddr` start at **`0x86300000`** (b01), then `0x86302000`, `0x86614000`,
`0x8661b000`, `0x86624000` …… up to somewhere near `0x89400000`.

**Conclusion: `0x9FD00000` (the vendor DTB's `adsp_region`) is not the firmware load target.**
The number of the 26 segments that fall inside `0x9FD00000..0xA2E00000` is **0**. The earlier sentence in
`GLINK-HANDOFF.md` that "firmware goes to `adsp_region@9fd00000`" is wrong and must be replaced by loading according
to the `p_paddr` values in `adsp.mdt` (base `0x86300000`; the span fits within roughly `0x3100000` but the base differs).

That also explains why the GPU's PAS target address cannot be copied: the PAS `mem_setup` arguments use the addresses
from the firmware segment table, not the DTB's `adsp_region` — the latter is Linux remoteproc's carveout accounting,
and the two must not be mixed.
