# Audio / DSP gap analysis (SA-02)

> Source: subagent SA-02, 2026-11-12
> Status: read-only research complete, conclusions recorded in the repository
> Related: `docs/research/audio/RESEARCH.md` (①②③④⑤⑥ research), `docs/research/EIGHT-STEPS.toml`

---

## 1. Does upstream have an audio stack we can use directly

**No.** yibiya upstream has only a skeleton that "compiles and does not run"; the UniXNU-upstream mirror has 0 lines of audio code.

Scanned 19 refs (8 branches + 5 tags + origin/*). Real audio files exist on 4 branches only:
`fix/boot-v4-repack`, `fix/touch-gpu-bringup`, `upstream-fix`, `fix/ui-startup-blob`.

| File | Size | Notes |
|---|---|---|
| `patches/xnu/0503-k60-audio-aw882xx.patch` | 25,561 B | 823 lines of aw882xx.c: GENI I2C + GCC/TLMM + chip-id; **every register number is `AW882XX_TODO_*`**, `g_aw882xx_apply_todo_init=false` |
| `patches/xnu/0504-k60-audio-pong-audio.patch` | 29,471 B | 970 lines of pong_audio.c: GPR encode/decode plus all 11 AudioReach message builders, but `pong_audio_start()` only does 4 `ml_io_map` calls and then prints `skeleton stage=ADSP_WINDOWS (PAS1 loader TODO)`; `pong_audio_submit()` returns ENOTSUP outright |
| `patches/xnu/0505-k60-audio-integration.patch` | 730 B | only adds `bsd/conf/files` + a `bsd_init` call to `pong_audio_bootstrap()` (closed by a boot-arg) |
| `docs/plans/BT-AUDIO-PORT-PLAN.md` | 61,991 B | port plan |

Introducing commit: `abd9eaa feat(patches): stage BT/audio/120Hz patch sets (0500-0506)`

**0504's own file header**: `compileable skeleton, not a working audio driver` (line 8).

**Strong references (local, not upstream)**:
- `UniXNU-sheng`: `AdspProbe.cpp` 34,367 / `AudioProbe.cpp` 64,915 / `ShengAudioReach.c` 17,119 / `ShengGpr.c` 4,165 / `ShengAudioPlugIn.c` 45,679
- `phk110-port`: `hakios.adsp.c` 123,950 (3,244 lines PAS1→SMP2P→GLINK→QRTR→APR) / sound 59,740 / speaker 43,467 / mic 73,999
  but `devices/phk110/README.md:34` says of itself "audio not attempted yet", `device.conf:27` `adsp=0`

---

## 2. The real eight-step state: **5/8, and the file headers contradict themselves**

| Step | done | Actual content |
|---|---|---|
| ① same model | true | Pong audio stack ~107 KB (PongAdsp 34,547 / PongAudio 29,263 / PongIOAudio2.h 23,857 / PongWcd938.h 6,262 / PongAudioService 7,509) |
| ② official | true | components.toml's 25 components have no audio; the whole official implementation is board-level in UniXNU-sheng |
| ③ reverse engineering | **false** | codec model / PAS id / PMIC rail / SWR / GPIO all unmeasured; zero precedent for aw882xx |
| ④ wide search | true | official power page; ShengAdsp channel/send, MAX_MESSAGE=512; AudioReach/GPR |
| ⑤ plan | true | four-step plan + two SM8550 hard facts |
| ⑥ deep dive | true | DT node created (9 zero placeholders) + three conclusions |
| ⑦ verification | **false** | not done |
| ⑧ on device | **false** | never on device |

**Contradiction**: the head of `[hardware.audio]` writes `status="planned"` / `parked_why="not started yet"`, which conflicts with the 5 `done=true`.

**"documented but not coded" = ①④⑤⑥ all produced documentation/DTS only**; the whole repository has zero audio driver source.
**③ is underestimated instead**: the live FDT can already fill 8 of the 9 placeholders.

---

## 3. What audio code our repository has

**Only the three upstream patches 0503-0505** (sha256 byte-identical to upstream:
`e83f02dd…` / `3c4bb560…` / `1a2b39a3…`), **not one line of our own audio driver**.

- Build artefacts: `pong_audio.o` 182,032 B, `aw882xx.o` 37,880 B (2026-11-12 11:07)
- `kernel.macho` contains `"PongAudio: skeleton stage=ADSP_WINDOWS (PAS1 loader TODO)"`
- On-device record: `docs/ops/PITFALLS.md` P-58/P-59/P-63 — `pong_audio=1 pong_aw882xx=1` → **0 log, whole machine dead**;
  root cause: `io_submap` is only 8 MiB kernel-wide, and `ml_io_map` fills it and panics (4 maps in 0503, 5 in 0504). The boot-arg has been removed.
- `userland/` has no audio HAL; no PongAudioService; no `drivers/audio`

### ⚠️ Found a real bug: `adsp-base` / `adsp-size` are wrong

```
our dts:       adsp-base = 0x0a000000   adsp-size = 0x01c00000
K60 live FDT /reserved-memory/adsp_region@9fd00000 = 0x9fd00000 + 0x3100000
Pong actually uses: 0x85700000 + 0x2800000 (PongAdsp.cpp:45)
```

**Neither value is right. PAS1 will load into the wrong physical region.**

Source evidence: `live-fdt.dts:191-193`, `UEFI MemoryMapLib.c:34`.

### DTS status

`dts/mondrian.dts` 3,903 B, with only two nodes: `pong-audio` + `ufs`.
`pong-audio` has 17 properties, **9 of them zero placeholders**:
`tx-master-base`, `codec-reset-gpio`, `codec-i2c-address`, `amp-i2c-address`,
`tx-core-clock-id`, `codec-supply-rail`, `mic-bias`, `mic-adc`, `swr-device-index`.

Non-zero: `rsc-base` 0x17a20000, `cmd-db-base` 0x80860000, `adsp-base` 0x0a000000,
`adsp-size` 0x01c00000, `timebase-hz` 19200000, `coreaudio-assumed-hz` 24000000,
`period-buffer-limit` 0x100000000.

---

## 4. PAS1 ownership: **no code authenticates or starts the ADSP**

Battery and audio are stuck on the same missing PAS1 owner.

- Repo-wide, PAS1 is documentation only, plus the GPU's PAS13 (`PongAdrenoCp.cpp:210`, `PongAdrenoZap.c:115`,
  which is ZAP shader authentication, not the ADSP)
- `K60AdspGlinkHandoff` appears in three places:
  - `K60BatteryConfig.h:14-54` (structure + flags=0xf)
  - `K60BatteryConfig.c` (parsing)
  - `K60Battery.cpp:426-432` (reads `k60-adsp-glink-handoff` from `/chosen`, reports blocked when missing)
  - `K60PmicGlink.cpp:110-116` (opens `PMIC_RTR_ADSP_APPS` only when flags==0xf and epoch!=0)
- **That property has no producer**: only `K60BatteryConfig.h:17` defines it, repo-wide; the dts has no `/chosen`
- `build-k60-physical-battery.py:286-287` states outright `No firmware/PAS startup or synthetic handoff is generated`
- grep for `scm|pas_|auth_and_reset` inside `drivers/PongPower` = **0 hits**
- upstream `porting.toml:159` admits: `A live ADSP owns PAS1 on this board and no firmware-owned fresh GLINK handoff has been established`

**What already exists**: `QcomGlink.c` 21,672 B (adopt/channel/poll/send/reopen, the hardened version) + `K60Smem.c` 4,667 B,
but **not in conf/files, not linked** (0602 only changes `IOKitBSDInit.cpp` and waits for `libK60PhysicalBattery.a`).

---

## 5. Minimum path to sound (10 steps, none optional)

| # | What to do | Step | Dependency | Possible now |
|---|---|---|---|---|
| 1 | fix `adsp-base`/`adsp-size` → `0x9fd00000`/`0x03100000`; fill 8 DT values (amp 0x34/0x35, amp reset 1/3, irq 88/63, spksw 52, codec reset 43, codec-supply pm8350_s10, TDM clk 0x177000=1.536 MHz / tx-lines=3 / dev-id=2, TDM pins 121/123/122/124) | ③⑥ | live FDT already has the values | **yes** (`tx-core-clock-id` is missing, needs a read of the K60 Android audio-kernel) |
| 2 | fix the `io_submap` 8 MiB budget (P-63) | ⑦ prerequisite | P-63's fix plan | **yes** (not done) |
| 3 | PAS1 owner: port `PongAdsp.cpp:523-600` (SCM `PAS_INIT_IMAGE`→`MEM_SETUP`→per-segment load→`AUTH_AND_RESET`; PAS id 1; SMP2P 443/429/423; GLINK 478/479/480; IPCC LPASS) | ⑤⑦ | SCM PIL + `adsp.mbn` + `adsp.b02..b36` | **firmware missing** (find on this machine: 0 hits, must be taken from the K60's `/vendor/firmware_mnt/image`) |
| 4 | SMP2P + GLINK + IPCC channels | ⑦ | PAS1 done | PAS1 missing (`QcomGlink.c` already exists) |
| 5 | GPR/APM graph: the 0504 messages are usable, but every SG/IID is Pong's topology (0504:250-258 states outright that K60's enums must be used) | ③⑦ | APM + measurement | measurement missing |
| 6 | low 4 GiB DMA: K60 memory starts at `0x900000000`(36 GiB), so the kernel ring is necessarily >4 GiB; needs a 64 KiB UEFI reservation + `/chosen/pong-audio-dma` | ⑤⑦ | UEFI change | UEFI change missing (`MemoryMapLib` has no audio entry today) |
| 7 | AW882xx init: 0503 has only the GENI path + probing, with no register map/ID/timing at all | ⑦ | vendor register map | missing (needs Xiaomi's `aw882xx_dlkm` or a datasheet) |
| 8 | TDM/PRM: K60 1.536 MHz vs Pong 3.072 MHz/0x104 | ⑦ | amplifier + measurement | amplifier missing |
| 9 | CoreAudio hookup: `PongAudioService.cpp` + `PongAudioPlugIn.c` + `PongAudioRoute.h` | ⑤⑦ | graph usable + HAL | HAL missing |
| 10 | time-base correction 24→19.2 MHz | ⑦ | — | yes (not done) |

**Criterion**: even the notification sound goes CoreAudio→HAL→audio service, so item 9 cannot be skipped. **Doing only 3+5 produces no sound.**

---

## Conclusions

1. **Audio is not a case of "upstream fixed it and we did not take it"** — upstream does not have it either, only a skeleton. This is a genuine blank area, which matches the division-of-labour judgement (he has only 2 audio commits).
2. **Two real bugs that can be fixed immediately**: `adsp-base/size` wrong, and the `io_submap` 8 MiB budget (P-63).
3. **PAS1 is a hard blocker**, shared by battery and audio; there is no `adsp.mbn` firmware.
4. The audio section of `EIGHT-STEPS.toml` contradicts itself from head to tail and needs fixing.
