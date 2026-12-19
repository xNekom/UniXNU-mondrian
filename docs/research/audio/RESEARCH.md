# Audio eight-step research (① same model / ② official / ③ reverse engineering)

> Target subsystem: audio (WCD938x codec + ADSP + AudioReach)
> Date: 2026-11-12
> Status: ①②③ done, ④⑤⑥ to do

---

## ① Same model: Pong's audio implementation

**Source**: `references/pong-power`, branch `origin/port/ios18e-native-302`

| File | Size | Role |
|---|---|---|
| `PongAdsp.cpp` | **34,547 B** | ADSP PAS1 bring-up + SMEM/SMP2P/GLINK transport |
| `PongAudio.cpp` | **29,263 B** | AudioReach / PRM command channel and period fill |
| `PongIOAudio2.h` | 23,857 B | IOAudio2 driver interface |
| `PongAudioService.cpp` | 7,509 B | audio service registration |
| `PongWcd938.h` | 6,262 B | WCD938x codec prerequisites and PRM votes |
| `PongFirmware.c` | 5,488 B | firmware loading |
| `PongGlyph.cpp` | 6,466 B | AW20036 Glyph LED (not audio, but the same repository) |

**About 107 KB in total.**

### Key hardware truths (code comments verbatim)

```
/* Pong SM8475 WCD938x prerequisites. Hardware inputs are the actual Pong
 * DTS and NothingOSS c402fcdb audio-kernel SWR/LPASS implementations.
 * AudioReach/PRM encoding is shared with UniXNU-sheng. Do not publish a
 * microphone until the physical capture graph actually returns PCM. */

// Actual DT: PM8350 S10B supplies WCD RXTX/buck/IO at 1.8V.
```

**Three key points:**
1. The hardware inputs come from the **actual DT**, not from inference
2. SWR/LPASS references the audio-kernel of **NothingOSS `c402fcdb`**
3. AudioReach/PRM encoding is **shared with UniXNU-sheng**
4. **Explicit warning**: "do not announce a microphone until the physical capture graph actually returns PCM"

### Platform addresses

| Block | Base | Size | Code location |
|---|---|---|---|
| CMD DB (RPMh resource) | `0x80860000` | `0x20000` | `PongWcd938.h` `rail()` |

**PM8350 S10B** supplies WCD RXTX/buck/IO, 1.8V.

### PRM voting mechanism

`PongWcd938::prmClock(id, rate)` tries two frequencies per rate (`rate` with `19200000` or `9600000`) × two attributes (1 and 0) for each vote;
whichever is accepted counts as success. Every vote logs:

```
Pong WCD938: physical PRM clock=%x Hz=%u attribute=%u ACK=%u error=%d
```

**This is a reusable diagnostic pattern.**

---

## ② Official: the UniXNU component catalog

**Checked the 25 components in `components.toml`: no audio component.**

The only official audio-related code lives in the `UniXNU-sheng` device repository (`sheng_audio_service_start()` is referenced by Pong),
but that is a Novatek/SM8550 board implementation, not a reusable component.

**Conclusion**: there is no official audio component; the reference chain is **Pong + UniXNU-sheng + NothingOSS audio-kernel**.

### Official documentation

`https://unixnu.com/zh/porting/power` (DSP, audio and power) — read at stage ④

---

## ③ Reverse engineering: this K60's own truths

### Known (from ANDROID-HW-TRUTH.md)

K60 and Pong are both SM8475, so the audio codec is most likely **WCD938x** as well,
but **it must be confirmed by measurement**.

### ③ items still missing

- [ ] K60's audio codec model (`/proc/asound/cards` or DT `qcom,wcd938x`)
- [ ] K60's ADSP PAS ID (Pong uses PAS1)
- [ ] K60's PMIC rail names (Pong uses PM8350 S10B)
- [ ] K60's SWR master/slave configuration
- [ ] K60's speaker/earpiece/microphone GPIOs
- [ ] K60's `aw882xx` smart amplifier (K60 has a separate smart PA, Pong may not)

---

## ④⑤⑥ to do

- ④ Wide search: read `unixnu.com/zh/porting/power`; check UniXNU-sheng's audio implementation;
  check NothingOSS audio-kernel's `c402fcdb`
- ⑤ Plan: decide whether to do the codec or the ADSP first
- ⑥ Deep dive: diagnostic path for an ADSP PAS bring-up failure

---

## Risks and constraints

1. **The ADSP is a separate processor** and needs the PAS (Peripheral Authentication Service) bring-up flow,
   similar to the GPU's GMU but more complex (it involves three transport layers: SMEM/SMP2P/GLINK).
2. **AudioReach/PRM is a Qualcomm proprietary protocol** and needs the correct IID and command encoding.
3. **K60 has a separate smart PA (aw882xx)** that Pong may not have — that is an extra driver.
4. **Pong explicitly warns against announcing the microphone too early** — a sign that this line is easily misled by "it looks like it works".

---

## Priority recommendation

Audio is P3 (a new subsystem), below:
- P0 touch ⑦ verification
- P1 GPU Metal catch-up
- P2 UFS alignment with the official architecture (the wait-policy part is done)

**And ADSP bring-up is more complex than the GPU's GMU**, so it should come after WiFi.

---

## ④ Wide search: the full path from the official power page and SM8550 hard facts

Source: https://unixnu.com/zh/porting/power (read 2026-11-12)

### Hard prerequisites

> Complete [platform memory, interrupts and DMA](/zh/porting/platform) first.

Same as WiFi: audio comes after the platform. Our UFS already provides DMA and interrupts.

### The four classes of input to confirm (document section 1)

| Function | Required inputs | Artefact |
|---|---|---|
| DSP | firmware/PAS ID, memory reservation, mailbox interrupt, shared-memory layout, clock and power ownership | firmware loader + message transport |
| Audio | codec/amplifier ID, bus, clocks, routing, DSP topology, supported formats, OS audio ABI | endpoint configuration, stream engine, OS service |
| Battery | fuel gauge or firmware protocol, property IDs, units, current sign, notification messages | measurement decoder + power-source service |
| Power | clock domains, OPP table, regulators, firmware votes, thermal limits | board policy |

### DSP transport (`ShengAdsp` / `AdspProbe.cpp`)

```c
sheng_adsp_channel(name, intent_size, intent_count, initiator, callbacks, context);
sheng_adsp_send(...);   // 0=enqueued  -1=queue full or message too long  -2=bad argument
#define SHENG_ADSP_MAX_MESSAGE 512
```

**Ownership**: callbacks run on the DSP thread, so the bytes must be **copied into a bounded queue** before the consumer work loop is woken;
request handling and waiting belong on the consumer side.

**Result criteria**: the channel opens, one request/response with a timeout completes, a failure is reported and the channel reconnects.

### Audio streams (AudioReach / GPR)

**Five details on SM8550 that decide whether a path can start (document verbatim)**:

1. **The buffer address the DSP receives is 32-bit, with the stream index in the upper 32 bits (`0x1001 & 0xf`). Period buffers must sit below 4 GiB.**
2. The DSP first gives a small GLINK intent and a large one after the request. **A newly given intent must be kept even when the remote intent table is full.**
3. PRM requests go out from PRM's own port, using the PRM clock ID; **the TX core clock is `0x30c`, not the number in the device tree.**
4. **Both the VA macro and the TX macro must enable clock gating on the TX SoundWire master.**
5. **CoreAudio assumes a 24 MHz host clock. When the time base is 19.2 MHz, the audio service must correct this constant at startup,
   otherwise the audio server's IO period is 25% too long and both playback and recording stutter.**

**Item 5 matters especially for our K60** — the SM8475 time base is 19.2 MHz as well;
if we do audio without correcting this constant we get the false success of "it makes sound but stutters".

### Reference route for microphone capture (SM8550)

| Stage | Reference value |
|---|---|
| Codec | WCD938x, reset gpio108, supply ldob15, SoundWire device 1 on the TX master (`0x6d30000`) |
| Analogue | AMIC3, micbias 3, ADC2 |
| Link | codec data port 1 channel 2 → master port 2 |
| Digital | TX decimator 0 reads `SWR_MIC1`, codec DMA TX3 |
| Format | mono, 48 kHz |
| iOS | the HAL plugin's input port; **iOS accepts it only under the Thunderbolt transport type** |

**Verification command**: `audio=4` reads for two seconds at boot; the `[mic]` and `[mic capture]` log lines report
the returned period, byte count, non-zero sample ratio and peak.

### Differences from K60

| Item | sheng (SM8550) | K60 (SM8475) |
|---|---|---|
| Codec | WCD938x | **to be measured** (Pong also uses WCD938x; same SoC, most likely identical) |
| Amplifier | CS35L43 (I2C) | **K60 has a separate aw882xx smart PA** |
| reset gpio | 108 | to be measured |
| Supply | ldob15 | to be measured (Pong comment: PM8350 S10B supplies WCD RXTX/buck/IO 1.8V) |
| TX master | `0x6d30000` | to be measured |
| Time base | 19.2 MHz | **19.2 MHz (same, hard fact 5 applies directly)** |

---

## ⑤ Plan (first draft, to be refined after the ③ measurements)

Following the official order, the prerequisite is a working DSP transport:

**Step one: DSP transport (`ShengAdspClient` shape)**
- firmware loading (PAS1) + SMEM + SMP2P + GLINK + mailbox
- establish the **ready/crash notification path** first, then open the channel
- criteria: the channel opens + one request/response with a timeout

**Step two: the AudioReach graph**
- do **playback** first (fewer SoundWire links than capture)
- period buffers must sit **below 4 GiB** (hard fact 1)
- correct CoreAudio's 24 MHz constant (item 5)

**Step three: capture (microphone)**
- needs four segments: codec power-up + SoundWire enumeration + analogue path + digital path

**Step four: hook into the OS**
- confirm the audio provider, the required methods and the request layout from the kernelcache and the frameworks

---

## ⑥ Deep-dive to do

- [ ] K60's DSP PAS ID (Pong uses PAS1)
- [ ] K60's codec model, reset gpio, supply rail (measured)
- [ ] the aw882xx smart PA's I2C address and register map on K60
- [ ] K60's TX SoundWire master base
- [ ] K60's time-base confirmation (if it is not 19.2 MHz, item 5 must be recomputed)

---

## ⑥ Deep dive (offline part): three hard conclusions

### 1. The DT side must have the node first, or the driver fails silently

Measured on our board DT:

```
/opt/k60/trees/usb-cdc-mainline/device/dts/mondrian.dts   3,032 B
contains: memory / ufs / pong-touch / pong-buttons
does not contain: audio / codec / wcd / sound / adsp / swr / aw8 / mic / spk
```

And both existing drivers **look up an exact node name and assert every value**:

```c
// pong_goodix configuration()
if (SecureDTLookupEntry(NULL, "/arm-io/pong-touch", &entry) != kSuccess) return false;

// pong_buttons configuration()
if (SecureDTLookupEntry(NULL, "/arm-io/pong-buttons", &e) != kSuccess) return false;
```

**If the audio driver follows the same style, a missing node makes it return false silently, exactly like the physical buttons.**
In the physical-button round we already turned that silence into per-condition diagnostics (P-142); audio must be written that way from the start.

**To do**: create `/arm-io/pong-audio` in `mondrian.dts` (or follow UniXNU's ADT convention),
listing the codec, the amplifier, the TX master base, the reset gpio and the supply rail.

### 2. Two of the five SM8550 hard facts apply directly to SM8475

| # | Hard fact | Applicability to K60 |
|---|---|---|
| 1 | the DSP takes a 32-bit buffer address with the stream index in the upper 32 bits (`0x1001 & 0xf`); period buffers must be < 4 GiB | ✅ **applies directly** (also a Qualcomm DSP) |
| 2 | the DSP gives a small GLINK intent first and a large one after the request; a new intent is kept even when the remote table is full | ✅ applies directly (GLINK layer) |
| 3 | the TX core clock is `0x30c`, not the device-tree number | ⚠️ **to be measured** (the clock ID may differ) |
| 4 | both the VA macro and the TX macro must enable TX SoundWire master clock gating | ⚠️ to be measured (the macro layout may differ) |
| 5 | CoreAudio assumes a 24 MHz host clock; it must be corrected when the time base is 19.2 MHz | ✅ **applies directly** (the SM8475 time base is 19.2 MHz too) |

**Item 5 is the most dangerous**: without the correction you get the false success of "it makes sound but stutters" —
harder to judge than a total failure, because at first listen it sounds fine.

### 3. K60 has a separate aw882xx smart PA

```
sheng: CS35L43 (I2C amplifier)
K60:   aw882xx (smart PA, separate I2C address and register map)
```

**This is an extra driver that sheng does not have** and it must be handled separately in the DT and in the code.
Pong's `PongWcd938.h` covers only the codec and has no smart PA — which means Pong's board may not have one,
or handles it some other way.

**To do**: confirm the aw882xx I2C address and init sequence from K60's Android side.

---

## ⑥ Deep-dive to do (needs the device)

- [ ] K60's DSP PAS ID (Pong uses PAS1, K60 to be confirmed)
- [ ] K60's codec model (Pong uses WCD938x; same SoC, most likely identical, but it must be measured)
- [ ] K60's TX SoundWire master base (sheng is `0x6d30000`)
- [ ] K60's time-base confirmation (if it is not 19.2 MHz, item 5 must be recomputed)
- [ ] the aw882xx I2C address and register map
- [ ] the TX core clock ID (sheng is `0x30c`)
