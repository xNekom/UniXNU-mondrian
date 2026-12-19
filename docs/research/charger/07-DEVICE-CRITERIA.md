# 07 — ⑧ on-device acceptance criteria (subscription / four properties / same-window Android)

> Purpose: once the lease lands, the Lead flies it and decides by grep directly, without coming back to ask.
> Boundary: **read-only criteria** — no driver changes, no kernel changes, no image produced; the boot action stays in the Lead's hands.
> Sourcing: the format strings are copied verbatim from the source (P-204, line numbers against `feat/charger @ 08b08fd`); the thresholds are recorded as-is from the Lead's final call of 2026-11-15 23:27.
> Execution order is fixed: C1 subscription → C2 four properties → C3 Android comparison. **If C1 fails, do not read C2; if C2 fails, do not do C3.**

## 0. Criteria summary table

| # | Criterion | Evidence line | Condition for it to hold | Minimum hits |
| --- | --- | --- | --- | --- |
| C1 | subscription holds | `K60Battery.cpp:276` (channel up) + `:209-214` (the sample line's tail `subscribed=`) | `subscription-ack=1/16`, followed by `subscribed=1` | 1 channel-up line + 1 sample line |
| C2 | the four properties are readable | `K60Battery.cpp:209-214` | each of voltage/current/capacity/temperature inside the §2.2 range | 1 line (the first frame) |
| C3 | consistent with Android in the same window | paired samples on both sides | same charging state, time difference ≤10 s, all four deviations within threshold | ≥3 valid pairs |

**Startup precondition**: the same usblog must contain `K60Handoff: published authenticated PAS1 epoch=N bytes=104 flags=15`
(`K60HandoffRuntime.cpp:57`, in the sibling trees k60-adsp-handoff / k60-gates / k60-display / k60-lead; this tree, k60-charger, only has consumers).
Without that line do not judge C1: the Battery side necessarily prints `K60Battery: blocked rc=-4: ...` (`K60Battery.cpp:432`),
so record **INVALID(no lease)** rather than FAIL. The current `adsp-20261115e` measurement has exactly this shape
(`K60ADSP owner stage=1 rc=-1000`, `K60AdspOwnerStages.c:71`); the gap is the implementation of the 21 K60OwnerOps
callbacks in `K60AdspPlatform.c` (already dispatched to the adsp line).

## 1. C1 subscription holds

### 1.1 Evidence lines (verbatim)

channel up (`K60Battery.cpp:276-277`, triggered by the ready callback `state()` of `K60PmicGlink`):

```
K60Battery: actual PMIC_RTR_ADSP_APPS channel up; measured sign=%d subscription-ack=%u/%u
```

sample line tail (`K60Battery.cpp:209-214`, the last `%u` is `manager.subscribed`):

```
K60Battery: %s sample=%u SOC=%u.%02u%% charge=%u/%umAh design=%umAh cycles=%u voltage=%umV current=%dmA temp=%d.%02uC external=%d charging=%d full=%d subscribed=%u
```

### 1.2 What each of these two lines proves (P-204: configuration ≠ reply)

- `subscription-ack=%u/%u` prints `manager.notify_reply_type` / `notify_reply_bytes` (`:277` reads the fields directly),
  i.e. **the configuration constants**. It proves the generator wrote `(1,16)` into the kernel and `k60_battmgr_init()` accepted the pair
  (allow-list `K60Battmgr.c:47-56`, which only accepts `type ∈ {1,2}` and `bytes ∈ {12,16,24,28}`; see `06-SUBSCRIPTION-CONSTANT.md` §1).
  **It cannot prove the ADSP ever replied.**
- `subscribed=1` is the consequence of an accepted ACK: `K60Battmgr.c:162-171` requires `opcode == 4`, `flight == FLIGHT_SUBSCRIBE`,
  `bytes == 16`, `type == 1`, and every 4-byte word of `data[12..16)` zero; only then `subscribed = 1`.
  Any non-zero 4-byte word → `errors++`, `flight = FLIGHT_NONE`: the subscription fails but the channel survives (property polling continues).
- `subscribed` has no log line of its own and **can only be read from the sample line**; so C1's evidence that "the ACK really arrived" depends on at least one valid sample frame.

### 1.3 Pass conditions

1. ≥1 line of `... channel up; measured sign=±1 subscription-ack=1/16`; when it repeats within the same epoch every occurrence must be `1/16`.
2. The first sample frame appears within ≤10 s after that line, with `subscribed=1` at its tail (`kRefreshMs = 5000`, `K60Battery.cpp:25`, one refresh round is 5 s).

`sign` must be `+1` or `-1`; `0` means the polarity is undetermined, `k60_battmgr_sample()` returns 0 straight away (`K60Battmgr.c:216`),
and C2 then necessarily prints no sample line.

### 1.4 Failure shapes (grep them verbatim)

| Line observed | Source | Meaning / next step |
| --- | --- | --- |
| `subscription-ack=0/0` | `K60Battery.cpp:276` | the constant did not reach the kernel (generator not run / still an old image): subscription silently off, only property polling left |
| `subscribed=0` with `errors=` increasing | `:209-214`, `:295-297` | ACK rejected: type/bytes/result mismatch (`K60Battmgr.c:162-171`); check whether the values in 06 are overridden somewhere else |
| `no publication sample=%u fresh=%x errors=%u sign=%d raw-current=%d raw-temp=%d` | `:295-297` | this round is incomplete/unqualified; `sign=0` or the raw values point straight at the missing field |
| `blocked rc=-4: no authenticated exclusive PAS1/SMEM/GLINK platform handoff; ...` | `:432` | the lease was not published → INVALID(no lease), fix the ⑧ precondition first |
| `physical transport initialization rejected error=%d; no publication` | `:366` | `transport.open()` failed: desc/tx/rx do not match the handoff |
| `GLINK epoch never became ready; platform owner must supply a new authenticated session` | `:318` | handshake timeout (`kChannelMs = 5000`, `:25`) |
| `physical PMIC request timeout op=%x property=%u; quarantining old channel` | `:333-334` | no reply → `poisoned=1` (`K60Battmgr.c:194-200`), the channel must be reopened |
| `physical transport stopped error=%d; no DSP/FIFO reset` | `:311` | lease invalidated / reclaimed |
| `hardware sample unavailable (<why>); preserving last measured values as stale` | `:141` | there are old values but this round is void; for the `why` values see §2.4 |

**Positive precondition line** (if it appears you may continue):
`K60Battery: adopting authenticated PAS1 GLINK epoch=%llu desc=%x tx=%x/%x rx=%x/%x (no FIFO reset)` (`K60PmicGlink.cpp:128-129`).

## 2. C2 the four properties are readable (each with its own floor)

### 2.1 Sample-line field mapping (`K60Battery.cpp:209-214` → `K60BatterySample`)

| Position | Format | Source (`K60Battmgr.c` line) | Notes |
| --- | --- | --- | --- |
| 1 | `%s` | `:210` | `physical source published` (first frame) / `physical source updated` |
| 2 | `sample=%u` | `manager.generations` (`:144`) | complete-round counter (one round is 18 fields) |
| 3-4 | `SOC=%u.%02u%%` | `capacity_hundredths / 100`, `% 100` (`:229`) | 0.01 % resolution |
| 5-7 | `charge=%u/%umAh`, `design=%umAh` | `current_mah` / `full_mah` / `design_mah` (`:230`, `:233`) | `current_mah` is derived as SOC×full, not a raw fuel-gauge count |
| 8 | `cycles=%u` | `:238` | |
| 9 | `voltage=%umV` | `voltage_mv = value / 1000` (`:235`) | the wire unit is µV |
| 10 | `current=%dmA` | `current_ma = sign × value / 1000` (`:236`) | for the sign see `K60Battmgr.h:52`: +1 = wire charging positive |
| 11-12 | `temp=%d.%02uC` | `temperature_hundredths` (`:238`, `:212-213`) | integer part `%d`, fraction as an absolute value `%02u`; a negative temperature prints as `-3.05` |
| 13-15 | `external=%d charging=%d full=%d` | `:223-228` | charging state machine: `status==1` charging, `==4` full |
| 16 | `subscribed=%u` | `manager.subscribed` | the evidence bit for C1 |

**Printed only on a state change** (`K60Battery.cpp:207-208`: `first || external/charging/full/capacity changed`).
In steady state with the charger plugged in, a whole run produces one line — **do not judge it a failure just because there is only one line**; what is judged is whether the four properties on that line are right.
More lines come from plugging/unplugging USB (flipping `external`) or SOC crossing 1 % (flipping `capacity_hundredths`).

### 2.2 Pass ranges (the ⑧ acceptance window; kept separate from the ranges enforced in code)

| Property | Field on the line | ⑧ pass range | Already enforced in code (`K60Battmgr.c:106-124`, the field is dropped if it misses) | Reason |
| --- | --- | --- | --- | --- |
| voltage | `voltage=%u` | **3300–5000 mV** | 2 000 000–5 500 000 µV (`:112`) | 3.3 V = the open-circuit floor of a lithium cell; >5 V means USB/PD voltage leaked into the cell model |
| current | `current=%d` | **\|I\| 100–6000 mA** | −20 000 000–20 000 000 µA (`:113`) | <100 mA is undecidable inside ADC noise; 6 A = the upper bound of a 65 W cell |
| capacity | `SOC=%u.%02u` | **1.00–100.00 %** (100–10000) | 0–10000 (`:111`) | 0 cannot be told apart from "uninitialised"; `status==0` also makes `K60Battmgr.c:218` reject the frame outright |
| temperature | `temp=%d.%02u` | **0.0–60.0 °C** (0–6000) | −4000–9000 (`:114`) | 0.00 cannot be told apart from a sensor that is not ready; 60 °C is close to charge protection |

Additional (not judged on their own, but their appearance means the fields contradict each other):

- `charge=<current>/<full>` requires `current ≤ full` (`:234` clamps, but an extreme value means SOC and full are inconsistent);
- `full×2 ≥ design ≥ full×2/3` (`:220`'s sample qualification condition; if it fails no sample is produced at all);
- while charging, `charging=1` and `external=1` must hold at the same time (`:227-228`).

### 2.3 Number of hits

- **Minimum 1 line** (the first frame `physical source published`); C2 passes when all four properties fall inside the §2.2 ranges.
- **Ideally ≥3 lines** (in the same usblog) to look at the sign and thermal drift; extra lines only appear on a plug/unplug or SOC crossing 1 %, so not reaching it is not a failure.
- Every line's `external/charging` must match the action of that moment; `subscribed=1` must appear at least in the first frame.

### 2.4 Failure shapes

| Line | Source | Meaning |
| --- | --- | --- |
| `hardware sample unavailable (incomplete/unqualified sample)` | `:141` + `:294` | `k60_battmgr_sample()` returned 0: some field is not valid, or `poisoned/sample_dirty` |
| `no publication sample=%u fresh=%x errors=%u sign=%d raw-current=%d raw-temp=%d` | `:295-297` | same as above, and it gives the `last_fresh` bitmap and the raw values directly — start by checking whether `raw-current` / `raw-temp` are 0 |
| `measured battery absent; last pack measurements are unavailable` | `:160` | `present == 0` (`K60Battmgr.c:211-215`): the battery was not recognised, only the adapter properties remain |
| `hardware sample unavailable (platform lease invalidated)` | `:309` | lease invalidated |
| `hardware sample unavailable (GLINK FIFO/intent backpressure)` | `:323` | send-side backpressure (`QcomGlinkAgain`, `:258-261`) |
| `hardware sample unavailable (PMIC response timed out)` | `:336` | quarantined after a timeout |
| `hardware sample unavailable (GLINK send refused)` | `:263` | the send was not `QcomGlinkOk` |
| `hardware sample unavailable (property allocation failed)` | `:149`, `:181` | allocating the immutable property object failed, the old sample is kept |
| `source setup rejected; no power-source publication` | `:441` | `begin()` failed (transport / timer initialisation) |
| `captured board config invalid rc=%d; no hardware access/publication` | `:424` | board configuration parsing failed |

## 3. C3 comparison with the Android side in the same window

### 3.1 Reading the Android side (either of the two channels, note which one in the evidence)

```
adb shell dumpsys battery            # level / voltage(mV) / temperature(0.1 °C) / status
adb shell cat /sys/class/power_supply/battery/{capacity,voltage_now,current_now,temp,status}
```

sysfs unit conversions: `voltage_now` µV ÷1000 → mV; `current_now` µA ÷1000 → mA; `temp` 0.1 °C ÷10 → °C; `capacity` is already %.
`status`: 2 = Charging, 3 = Discharging, 4 = Not charging, 5 = Full.

Ground-truth anchor (`docs/engineering/ANDROID-HW-TRUTH.md:68-77`, measured 2026-11-15): capacity 100, temp 358 (35.8 °C),
status Charging, current_now 836 mA, voltage_now 4 333 mV, USB CDP online.

**A third channel: Android's own dmesg** (for when root/adb access to sysfs is unavailable). The judge consumes this dmesg directly;
the matched lines are the battery frames printed by the charger driver (`/mnt/e/k60-work/evidence/wifi-trial/dmesg-android-20261114.txt`, 117 lines measured):

```
[ 6380.688186] BATTERY_CHG: handle_message: [ADSP] fg_update_status:: ssoc:100, rsoc:99,
    raw_soc:9806, vbat:4332, ibat:350, temp:286, ffc:0, rm:4412, bf:4499, bc:3, ...
[ 6380.100000] BATTERY_CHG: xm_charger_debug_info_print_work: usb_present: 1
```

The units are **different** from sysfs: `vbat` is already mV, `ibat` already mA, `temp` is 0.1 °C, `ssoc` is %. Two fields are missing,
and that has to be stated explicitly rather than guessed: ① dmesg does not print the battery `status`, so the charging state is replaced
by `usb_present` (power present or not) and the current sign is therefore not checked; ② dmesg only has relative seconds like `[ 6380.688186]`
and no wall clock, so the pairing window is delimited in dmesg-relative seconds (`--window-start 6380 --window-end 6420`), not epoch seconds.
`--android` recognises both input kinds by content.

### 3.2 Pairing rules (any one unmet → that pair is void, not a criterion failure)

1. **Same power source**: record the supply on both sides (host USB port / charger head / wireless); if they differ the pair is void.
2. **Same charging state**: Android `status ∈ {2,5}` ↔ XNU `charging=1` or `full=1`; Android `{3,4}` ↔ XNU `charging=0 and full=0`.
3. **Time difference ≤10 s**: record `date +%s` on the Android side; on the XNU side use the time the line was captured; with no timestamp use the capture window of the same usblog, and anything outside the window is void.
4. **Current window**: compare current only in a steady-state window where XNU `|current| ≥ 100 mA`; otherwise skip the current item and compare the other three as usual.

### 3.3 Thresholds (the Lead's call, as-is)

| Property | Threshold | Notes |
| --- | --- | --- |
| voltage | **±60 mV** | compared pair by pair |
| current | **±150 mA** | steady state with `\|I\| ≥ 100 mA` only; normalise the sign by charging state first |
| capacity | **±3 percentage points (pp)** | both sides compared in % (XNU uses `SOC=%u.%02u`) |
| temperature | **±3 °C** | Android 0.1 °C divided by 10, then compared |

Sign convention: XNU `current_ma` is already normalised by `charging_current_sign`, and `K60Battmgr.h:52` records **+1 = wire charging positive**.
While charging both sides should be positive with the same sign; **a mismatched sign direction is an outright FAIL** (it exposes a wrong sign constant earlier than an out-of-range value would).

### 3.4 Number of hits

- **≥3 valid sample pairs** (three boots, or three plug/unplug cycles flipping the state within one boot).
- A pair counts only if all four items are inside the thresholds; fewer than 3 pairs within 30 min → **INVALID(insufficient samples)**, not FAIL.
- Any pair over a threshold → that pair is void and one line of out-of-range detail is recorded; 3 consecutive pairs out of range in the same direction (for example voltage consistently 200 mV low) → **FAIL(systematic)**.

### 3.5 Failure shapes

| Symptom | Verdict | Action |
| --- | --- | --- |
| only 1–2 pairs | INVALID | add samples |
| charging state flips inside the window | the pair is void | pick a steady-state window and re-take |
| voltage difference >60 mV with current ≈0 on both sides | the pair is void | no load / just plugged in, wait 30 s and re-take |
| capacity difference >3 pp with temperature difference <1 °C | the pair is void | sampling is not synchronised (SOC climbs while charging), re-take; if it persists, FAIL |
| current signs opposite while charging | **FAIL** | the `charging_current_sign` constant or the ADSP polarity is wrong |
| temperature difference >3 °C but `\|ΔI\| < 100 mA` | the pair is void | at low current the temperature-rise criterion does not hold |

## 4. Verdicts and evidence archiving

- **PASS** = C1 ∧ C2 ∧ C3 all hold; **FAIL** = a systematic/sign failure on any of them; **INVALID** = missing precondition or insufficient samples.

**Making the criteria executable**: C1–C3 are judged by `scripts/judge-battery.py`. Input is one
`console.log` (or a whole usblog directory, it finds `console.log` itself); each criterion gets its own line
`C1 订阅成立 : PASS (命中 1 次, 证据 :3, :4)`, and the last line is always
`TOTAL: n PASS / n FAIL / n INVALID` (no TOTAL line means it never ran).

```
python3 scripts/judge-battery.py --log E:/k60-work/evidence/usblog-20261116-xxxxxx
python3 scripts/judge-battery.py --log <usblog-dir> --android android-samples.tsv \
    --window-start 1763000000 --window-end 1763001800
python3 scripts/judge-battery.py --log <usblog-dir> --android dmesg-android.txt \
    --window-start 6380 --window-end 6420
```

**The order cannot be inverted**: C3 is only evaluated when C1/C2 both PASS; otherwise `INVALID`, stating plainly
"first judge whether there is anything, then judge how far off it is" — computing deltas against a log that never subscribed successfully
yields a confident set of numbers pulled from thin air. When C3 passes it prints, besides PASS, one line with the largest measured deviations
(`|ΔV|/±60mV、|ΔSOC|/±3pp、|ΔT|/±3C、|ΔI|/±150mA`), and on failure it gives, for each out-of-range pair, detail of the shape
`:行号 ΔV=…mV/±60mV`; when there is no window where both sides are ≥100 mA it states "|ΔI| not compared" explicitly.
`--android` recognises both input kinds by content (the transcribed TSV of §3.1 and the Android dmesg).

Self-test `python3 scripts/tests/test-judge-battery.py` (20 cases: INVALID when the lease was not published,
FAIL for `subscribed=0`, the first frame alone not judged a failure, voltage out of range, `temp=0.00C` treated as not ready,
the two constant shapes `subscription-ack=0/0` and `2/24`, the four C3 outcomes, C3 blocked by C1,
the dmesg channel PASS and the supply-mismatch FAIL, current compared only when both sides carry a steady-state load). Two offline limits
are written in the script docstring: IOLog lines carry no timestamp, so C1's ≤10 s window can only be judged by line order;
C3's pairing instants can only be delimited by `--window-start/--window-end`.
- Minimum evidence set: ① one complete usblog (including the handoff line, the channel-up line and all sample lines); ② the verbatim Android-side commands plus timestamps; ③ the comparison table below, filled in.

grep template:

```
grep -nE 'K60Handoff: published authenticated|K60ADSP owner stage=|K60Battery: actual PMIC_RTR_ADSP_APPS|K60Battery: .* sample=|K60Battery: (blocked|no publication|physical transport|GLINK epoch|hardware sample|measured battery|source setup|captured board config)' usblog-*.txt
```

Comparison table template:

| # | time (both sides) | XNU V/mV I/mA SOC/% T/°C charging | Android V/mV I/mA level/% T/°C status | ΔV/ΔI/ΔSOC/ΔT | verdict |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | | |

## 5. Note on how the thresholds and preconditions were recorded

- The thresholds come from the Lead's final call of 2026-11-15 23:27 (voltage ±60 mV / current ±150 mA and only `|I| ≥ 100 mA` / capacity ±3 pp /
  temperature ±3 °C / sampling interval ≤10 s on both sides with a matching charging state); this document records them as-is. Changing them requires updating the reply md and saying so in the commit message.
- C1's `(1,16)` comes from `docs/research/charger/06-SUBSCRIPTION-CONSTANT.md` §0 (the ADSP handler `0x60155910`, instruction by instruction).
- The device stage of ⑧ is still `done=false`; this document is only the criteria and does not change the state in `EIGHT-STEPS.toml`.
