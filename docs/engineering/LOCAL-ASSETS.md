# Local asset index (maintained under HR-39, mandatory)

> Purpose: check here before debugging any piece of hardware, so an existing file is not rediscovered and a pitfall is not stepped in again.
> Rule: a key file that is not located within 10 minutes → 200+ rounds of incidents have already happened → append at any time.

## 1. Official driver source (touch-protocol reference, the most important)

| asset | path | purpose |
|------|------|------|
| goodix_brl_hw.c | `impl/touch-protocol/refs/goodix_brl_hw.c` (1474 lines) | **three-stage config download protocol** + reset + SPI mode |
| goodix_brl_spi.c | `impl/touch-protocol/refs/goodix_brl_spi.c` | SPI frame construction (0xF0/0xF1)|
| goodix_cfg_bin.c | `impl/touch-protocol/refs/goodix_cfg_bin.c` | config bin parsing (read in full)|
| goodix_ts_core.c | `impl/touch-protocol/refs/goodix_ts_core.c` (2470 lines) | core/ioctl/event |
| goodix_ts_core.h | `impl/touch-protocol/refs/goodix_ts_core.h` | goodix_ts_cmd/misc structures |
| goodix_ts_inspect.c | `impl/touch-protocol/refs/goodix_ts_inspect.c` (83KB) | INSPECT data fallback |
| goodix_brl_fwupdate.c | `impl/touch-protocol/refs/goodix_brl_fwupdate.c` (35KB) | firmware update |
| gt9916r-windows/ | `impl/touch-protocol/refs/gt9916r-windows/` | Windows driver |
| official-goodix/ | `impl/touch-protocol/refs/official-goodix/` | official reference |

## 2. Firmware / config bin

| asset | path | size | purpose |
|------|------|------|------|
| goodix_cfg_group_m11a.bin | `scratch/goodix-fw/` | 1627B | **GT9916R config (written back into the chip)** |
| goodix_firmware_m11a.bin | `scratch/goodix-fw/` | 223744B | GT9916R firmware |
| goodix_cfg_bin.c | `impl/touch-protocol/refs/goodix_cfg_bin.c` | 9KB | config parsing |

## 3. Disassembly artefacts

| asset | path | purpose |
|------|------|------|
| goodix_core.ko | `scratch/goodix_core.ko` (98KB) | vendor disassembly (brl_select_spi_mode etc.)|

## 4. Per-hardware reference repositories (references/)

| repository | path | status | notes |
|------|------|--------|------|
| ruby-ios-bringup | `references/ruby-bringup/` | device-verified | **GT9916R touch (same part as K60)** |
| ios-sweet | `references/ios-sweet/` | — | older implementation |
| UniXNU-ruby | `references/UniXNU-ruby/` | catalog | — |
| UniXNU-zizhan | `hackios/UniXNU-zizhan/` | device-verified | same SoC, SM8475 (but touch is ST FTS, not Goodix)|
| UniXNU-mondrian | `hackios/UniXNU-mondrian/` | current working repository | — |

## 5. Existing diagnostics / scripts

| asset | path | purpose |
|------|------|------|
| goodixcfg.sh | `scratch/goodixcfg.sh` | dump the current pong_goodix.c configuration |
| K60-TOUCH-CHECKLIST.md | `docs/` | touch progress |
| RUBY-TOUCH-REFERENCE.md | `docs/` | ruby touch reference analysis |

## 6. Key hardware technical documents (docs/)

| asset | purpose |
|------|------|
| HARD-RULES.md | iron rules (39 items, all-hardware included)|
| PITFALLS.md | excluded hypotheses (P-83~P-87 etc.)|
| LOCAL-ASSETS.md | this index |
| HANDOFF.md | handoff record |

## Maintenance rules (HR-39)
- Update this file before every large task starts
- A key file that was already present locally but was missed → add it at once and log the pitfall in PITFALLS


## 7. External fork reference (yibiya)

| asset | path | notes |
|------|------|------|
| yibiya-unNIXNU-mondrian | `references/yibiya-upstream` | shallow clone depth=50, HEAD 522c6ea, branch upstream-fix |
| adoption analysis | `docs/YIBIYA-PICK.md` | adopt/reject verdict and reason for 40 commits |
| imported scripts | `scripts/pack-boot-jobs.py`, `scripts/data2g-*.sh`, `scripts/diagnostics/rf*.py` | launchd archive, Data 2GiB, resource fork diagnostics |
| imported patch | `patches/xnu/0403-k60-pid26-slide.patch` | shared-region base address diagnostics |

**How it is updated** (a scheduled job runs it twice a day automatically):
```bash
cd <repo> && git fetch yibiya upstream-fix --depth 60
git log --oneline -20 yibiya/upstream-fix
```
