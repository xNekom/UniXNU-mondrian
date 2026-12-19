# Goodix GT9916R (Berlin-D) power-on → report state machine extraction

Sources: the official vendor Linux driver `<workspace>\impl\touch-protocol\refs\` (hereafter `brl_hw.c` / `core.c` /`fwupdate.c`),
the mainline kernel `refs\linux-master\goodix_berlin_core.c` (hereafter `mainline`),
and our own patch `<repo>\patches\xnu\zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-pong-touch-console.patch` (hereafter `patch`).
All line numbers are measured, not estimated.

---

## 0. The one-line answer (conclusion first)

**After `brl_send_config()` the official driver does nothing — one `msleep(100)` (`brl_hw.c:555`) and it returns;
the caller immediately goes off to register the IRQ (`core.c:2153→2156→2026`). No reset, no mode command, no COORD-MODE.**

Conversely, official Berlin-D **does not even need config downloaded**: the whole probe in `mainline:728-805` is
power on + read version + read IC_INFO + register IRQ, **zero commands, zero bytes of config**, and the comment says so
outright: it only handles multitouch whose firmware is already flashed (`mainline:14-24`).

So the state you need in order to "produce reports" is **already reached the moment `brl_power_on()` returns**
(`brl_hw.c:206-258`; on Berlin-D it is really only 4 steps: power rails → release reset → `brl_dev_confirm` → 100 ms).

### ⚠ But first, one premise in the task brief is wrong

The brief assumes "`k60_touch_minimal=1` skips all commands". **Measured: it does not.** The three minimal runs
(`usblog-20261111-101548 / 115745 / 181651`) have line-for-line identical logs:

```
goodix: CMD-FIX frame 00 00 05 90 81 16 01 00      ← sent, enters rawdata
goodix: CMD-FIX ack=80 OK
goodix: CFG-START frame 00 00 04 04 08 00 00 00    ← sent, enters "waiting for config data"
goodix: CFG-START ack=80 OK-config-ready
goodix: CFG download SKIP (minimal path)           ← only the data is skipped
```

The matching code: `patch:4100-4152` (`0x90/0x81`) and `patch:4164-4195` (`CFG-START`)
**both sit outside the `k60_touch_minimal` guard**; the guard wraps only 4 places (`patch:2866 / 2888 / 4345 / 4487`).

⇒ **Neither path has ever entered "the official normal scanning state".**
minimal stops at "rawdata mode + waiting for config data"; the full flow stops at "config written → invalidated by a hard reset".

And `reports=` is 0 in **every** run (minimal included), with the first byte of `0x10308` permanently `0x00`.
The claimed "INT goes low under minimal" happens 0–2 times in about 24 heartbeats and is unrelated to `reports` —
**INT going low is not a report** (see §4).

So what actually needs explaining is not "the full flow broke minimal's good state" but:
**which step each of the two paths is missing, such that the chip never starts scanning.** The answer is the three root causes in §5.

**The most critical step (the one the brief asked about)**: after `brl_send_config()` the official driver **does nothing**,
neither a reset nor a work-mode command (`brl_hw.c:553-559`).
We added a `CFG-RESET` hard reset after it (`patch:4438-4442`) — that step **does not exist** officially,
and it invalidates the entire config just written to `fw_buffer_addr` (RAM, `brl_hw.c:520`).
**This is a step unique to the full flow, and it points in the wrong direction.**

---

## 1. The official full startup sequence (in order, verbatim)

### Step 1 — power and reset: `brl_power_on()`

```
function: goodix_brl_hw.c:206 brl_power_on(cd, on=true)
op:       iovdd(iovdd_gpio or regulator) on      :214-222
delay:    usleep_range(3000, 3100)               :223
op:       avdd(avdd_gpio or regulator) on        :224-232
delay:    usleep_range(15000, 15100)             :233
op:       gpio_direction_output(reset_gpio, 1)   ← release reset
delay:    usleep_range(4000, 4100)               :235
purpose:  bring up the chip ROM, make the bus usable
evidence: brl_hw.c:213-235
```

### Step 2 — device handshake: `brl_dev_confirm()`

```
function: goodix_brl_hw.c:75 brl_dev_confirm()
op:       write(0x10000, 8×0xAA); read(0x10000, 8) and compare
retries:  3, usleep_range(5000,5100) on each failure
purpose:  confirm "the bus works and the ROM is running", not a decorative test
evidence: brl_hw.c:83-96
      memset(tx_buf, DEV_CONFIRM_VAL, sizeof(tx_buf));      :83
      ret = hw_ops->write(cd, BOOTOPTION_ADDR, tx_buf, 8);  :85
      ret = hw_ops->read (cd, BOOTOPTION_ADDR, rx_buf, 8);  :89
```

> ⚠ **This is the only "initialisation write" that officially runs on Berlin-D.**

### Step 3 — `brl_reset_after()`: **Berlin-D returns immediately**

```
function: goodix_brl_hw.c:107 brl_reset_after()
evidence: brl_hw.c:114-115
      if (cd->bus->ic_type != IC_TYPE_BERLIN_A)
              return 0;
```

⇒ On Berlin-D, hold-cpu(0x0002), clk_sta0(0xD807=0xFF), clk_sta1(0xD806=0x77),
trim_D12(0xD006=0x3C) and soft reset(0xD808=0xFA) **are not executed at all** (they live at `:124-199`, Berlin-A only).

### Step 4 — 100 ms settle

```
function: goodix_brl_hw.c:243
op:       msleep(GOODIX_NORMAL_RESET_DELAY_MS)   // = 100, goodix_ts_core.h:56
purpose:  wait for the firmware to finish booting
```

**The power-on sequence ends here. The chip is already in the state that "can produce reports".**
The mainline driver is structurally identical: `mainline:249-291` power on → `:276 dev_confirm` → `:281 msleep(100)` → straight to reading
the version, reading IC_INFO, registering the interrupt (`mainline:774-797`).

### Step 5 — read version, read IC_INFO (read-only, no state change)

```
function: goodix_brl_hw.c:643 brl_read_version()   → read 0x10014, 28 bytes + checksum
function: goodix_brl_hw.c:892 brl_get_ic_info()     → read 0x10070, length first as 2 bytes
evidence: brl_hw.c:652-658, 901-938
call order: core.c:2106 → 2144
```

### Step 6 — send config (**conditional**, the official driver may skip the whole block)

```
function: core.c:2065 goodix_send_ic_config(cd, CONFIG_TYPE_NORMAL)
key guard: core.c:2081-2085
      config_id = goodix_get_file_config_id(cfg->data);
      if (cd->ic_info.version.config_id == config_id) {
              ts_info("config id is equal 0x%x, skiped", config_id);
              return 0;                      ← equal means nothing is sent
      }
```

If it does need sending, it goes through `brl_send_config()` (`brl_hw.c:493`):

| # | operation | lines | wait condition |
|---|---|---|---|
| 6.1 | `send_cfg_cmd(START=0x04, len=4)` | :511-513 | `ack==0x80` **and** `state==0x80` |
| 6.2 | `write(fw_buffer_addr, cfg, len)` (=0x1205c, 1488B) | :520 | see 6.1 |
| 6.3 | `read(fw_buffer_addr, tmp, len)` + `memcmp` | :525-535 | read-back must match byte for byte |
| 6.4 | `send_cfg_cmd(WRITE=0x05, len=4)` | :537-540 | `ack==0x80` **and** `state==0x80` |
| 6.5 | `send_cfg_cmd(EXIT=0x06, len=4)` (at the `exit:` label, **sent on success and on failure**) | :545-551 | `ack==0x80` **and** `state==0x80` |

### Step 7 — after `brl_send_config()`: **only 100 ms**

```
evidence: brl_hw.c:553-556
      if (!ret) {
              ts_info("success send config");
              msleep(100);
      }
      kfree(tmp_buf);
      return ret;
```

**No `brl_reset()`. No `brl_dev_confirm()`. No `0x90/0x00`. No mode command of any kind.**

The call chain then is `core.c:2153 goodix_send_ic_config(...)` → `core.c:2156 goodix_ts_stage2_init(cd)`
→ `core.c:2026 goodix_ts_irq_setup(cd)` → register the interrupt and start collecting reports.

### Step 8 — interrupt registration and report reads (runtime)

```
function: core.c:1291 goodix_ts_irq_setup()
op:       gpio_to_irq(irq_gpio) → devm_request_threaded_irq(..., ts_bdata->irq_flags | IRQF_ONESHOT, ...)
evidence: core.c:1297-1309
read path: brl_hw.c:1169 brl_event_handler()
      pre_read_len = IRQ_EVENT_HEAD_LEN(8) + BYTES_PER_POINT(8)*2 + 2 = 26   :1179-1180
      read(touch_data_addr, pre_buf, 26)                                     :1181
      if (pre_buf[0] == 0x00) return -EINVAL;   ← only continues when there is a report   :1188
      checksum_cmp(pre_buf, 8, U8_LE)                                        :1193
      if (event_status & GOODIX_TOUCH_EVENT /*0x80*/) → touch_handler         :1199-1202
clear flag: brl_hw.c:1226 brl_after_event_handler()
      write(touch_data_addr, &0, 1)                                          :1234
```

---

## 2. Item-by-item comparison with our implementation

| # | step | official | ours (patch lines) | difference |
|---|---|---|---|---|
| 1 | power rails | iovdd 3ms → avdd 15ms (`brl_hw.c:213-233`) | same order (already implemented around `patch:2440`) | matches |
| 2 | release reset + 4ms | `brl_hw.c:234-235` | matches | matches |
| 3 | `dev_confirm` write 8×0xAA @0x10000 | **mandatory** (`brl_hw.c:236`) | minimal skips it (`patch:2866-2870`), full flow does it (`:2869`) | minimal does less (still reads back when measured; not the root cause) |
| 4 | `brl_reset_after` | **Berlin-D returns immediately** (`brl_hw.c:114-115`) | not implemented | matches (it should never run) |
| 5 | 100 ms settle | `brl_hw.c:243` | `sleep_ms(100)` (`patch:2871`) | matches |
| 6 | `0xC900 = 0x01` + read-back check | **Berlin-A only**, blocked on D by `ic_type != IC_TYPE_BERLIN_A` (`brl_hw.c:59-61`) | **written on every boot**, skipped only by minimal (`patch:2888-2911`, measured `rb=01` passes) | ★ we write, on D, a register the official driver explicitly does not use on D |
| 7 | `0x90/0x81` (enter rawdata) | **only on the capacitance test path** (`brl_hw.c:1313`, triggered by inspect), **and always paired with a `0x90/0x00` exit** (`:1348-1351`) | **sent unconditionally on every boot** (`patch:4100-4152`, **outside the minimal guard**; all three minimal logs carry `CMD-FIX ack=80`) | ★★ **both paths send it**, treating a test-mode entry as a startup step |
| 8 | `CFG-START(0x04)` | conditional (`core.c:2082`, skipped when config_id is equal) | **sent unconditionally** (`patch:4164-4195`, **minimal sends it too**, log `CFG-START ack=80 OK-config-ready`) | ★★ both paths send it; and the config_id equality skip is missing |
| 9 | wait for the config command to complete | `ack==0x80` **and** `state==0x80` (`brl_hw.c:461` `cmd_ack.state == target_status`) | **checks `ack[1]` only** (`patch:4144 / 4189 / 4397 / 4410 / 4500`) | ★★ **the state field is never checked** |
| 10 | config data written to `fw_buffer_addr` | `:520` | `k60_fw_buffer_addr` (`patch:4363`), measured `bad=0` | matches (address already fixed) |
| 11 | read-back memcmp | `:525-535` | read back and compare every 64B (`patch:4367-4375`) | matches |
| 12 | `CFG-WRITE(0x05)` | `:539`, waits for `ack+state` | `patch:4383-4398`, waits for ack only | missing state |
| 13 | `CFG-EXIT(0x06)` | `:547`, waits for `ack+state`, then `msleep(100)` | `patch:4400-4412`, `sleep_ms(100)` after ack | missing state |
| 14 | **reset after config** | **the official driver does not reset** | **we hard-reset gpio20 low 2ms → high → 100ms** (`patch:4438-4442`) | ★★ **a step invented out of nothing** |
| 15 | re-handshake after reset | on the power path, reset release is immediately followed by `dev_confirm` (`brl_hw.c:234-241`); but `brl_reset()` itself does not run it (`:310-323`) | **after the reset we only rewrite 0xC900, no dev_confirm** (`patch:4444-4456`) | secondary risk, see the note in §3.2 |
| 16 | `0x90/0x00` (back to coordinate mode) | sent only when leaving the capacitance test (`brl_hw.c:1348`) | full flow sends it (`patch:4492-4501`), minimal skips it (`:4487`) | this step we "added back" is itself correct, but it cannot rescue steps 14/15 |
| 17 | register IRQ | `core.c:2026 / 1304` | polling (no interrupt registration) | see §4 |

---

## 3. What we are missing (ordered by importance)

### ★★★ 3.1 Missing the **state** "firmware finished applying config": `cmd_ack.state == 0x80`

The official driver **reads two fields** of the command buffer: `ack` (byte 1, was the command frame accepted) and `state` (byte 0, did the firmware finish processing it).
`state` is only read inside `wait_cmd_status()`, and **only the three config stages use it** — and that is exactly the criterion we never implemented.

```
official: goodix_brl_hw.c:450 wait_cmd_status()
      ret = hw_ops->read(cd, misc->cmd_addr, cmd_ack.buf, sizeof(cmd_ack));   :459
      if (!ret && cmd_ack.state == target_status) {                            :461
              ts_debug("status check pass");
              return 0;
      }
      msleep(20);                                                              :466
      ...retry CONFIG_CMD_WAIT_RETRY = 20 times (:448) → up to 400 ms
```

`send_cfg_cmd()` calls it for **each of the three commands START / WRITE / EXIT**:

```
official: goodix_brl_hw.c:484-489
      ret = cd->hw_ops->send_cmd(cd, cfg_cmd);
      ...
      ret = wait_cmd_status(cd, CONFIG_CMD_STATUS_PASS /*0x80*/, CONFIG_CMD_WAIT_RETRY);
```

While `brl_send_cmd()`'s own success criterion is **a different field**:

```
official: goodix_brl_hw.c:398
      if (cmd_ack.ack == CMD_ACK_OK)  { msleep(40); return 0; }
```

⇒ The official driver is **two-stage**: first `ack==0x80` (command frame accepted, `:398`), then `state==0x80` (firmware finished processing, `:461`).
Our `patch` does **only the first stage** in all 5 places (`:4144/4189/4397/4410/4500`).

**Why this produces no reports**: after `CFG-EXIT` we never once observed whether the firmware actually left the "receiving config" state.
The log line `CFG-EXIT ack=80 OK-config-applied` (`usblog-20261111-130708/console.log:759`) —
"OK-config-applied" is a string our own `patch:4411` prints; it only proves the ack byte is 0x80,
**it does not prove the config was applied**.
If the firmware never reaches `state==0x80`, it stays in the "waiting for config / processing config" branch and never assembles report frames.

> This is exactly what the brief asked for: "not a command, but a state".

### ★★★ 3.2 The invented `CFG-RESET` hard reset (the official driver never does this)

```
ours: patch:4438-4442
      printf("goodix: CFG-RESET assert reset (gpio%d)\n", PIN_RESET);
      gpio_set(PIN_RESET, false);
      sleep_ms(2);
      gpio_set(PIN_RESET, true);
      sleep_ms(100);
```

After the official `brl_send_config()` there is **only `msleep(100)`** (`brl_hw.c:555`), no reset anywhere.
We lifted this from `fwupdate.c:924` (`goodix_update_finish()`, which is the tail of the **flash-firmware-to-flash** path,
not the tail of downloading config) — `goodix_send_ic_config()` goes through `brl_send_config()`
(`core.c:2088`) and **never passes through `goodix_update_finish()`** at all.

Two consequences:
1. **The config in RAM is discarded (certain)**. `brl_send_config` writes to `fw_buffer_addr = 0x1205c` (`:520`),
   which is chip RAM. After a hard reset the firmware reloads config from flash, and all 1488 bytes we just wrote are void.
2. **After the reset we write `0xC900` (which the official driver explicitly does not touch on D, `brl_hw.c:59-61`), leaving the chip in
   a state the official driver never defined.** The official `brl_reset()` (`:310-323`) after reset only does
   `return brl_select_spi_mode(cd);` (`:322`, which `:59-61` turns into a no-op on D),
   **and does not run `dev_confirm` either** — so "you must handshake after a reset" is not an official rule, and this item is not a main argument.
   ("Inference": a chip sitting in ROM, un-handshaked, after a reset is one possible cause of `int` staying high; but **point 1 alone already explains the absence of reports**.)

⇒ After the reset the chip is in a state **the official driver never defined**, and the config just written is already void.

### ★ 3.3 Writing `0xC900 = 0x01` on Berlin-D

```
official: goodix_brl_hw.c:52-61
      static int brl_select_spi_mode(struct goodix_ts_core *cd)
      {
              if (cd->bus->bus_type == GOODIX_BUS_TYPE_I2C ||
                              cd->bus->ic_type != IC_TYPE_BERLIN_A)
                      return 0;                      ← D never writes it
```

`0xC900` is the **berlin_A SPI mode** register (`brl_hw.c:19-21`). On D the official driver never writes it.
We wrote it and "verified success" (log `0xc900 SPI-enable write/verify -> OK (rb=01)`),
but reading back the value you wrote only proves that address is readable and writable, **not that it is an SPI mode register** — on D it may be something else entirely.
The real D-side initialisation in `brl_reset_after()` (clk_sta / D12 trim) is in turn skipped wholesale by `:114-115`,
and we do not implement it either.

### ★★★ 3.4 Sending `0x90/0x81` into rawdata at boot, **and the minimal path does not skip it either**

Officially this is only sent in capacitance / raw-data tests (`brl_hw.c:1313`, called from `goodix_cap_test_prepare()` in
`goodix_ts_inspect.c:1419-1429`), **and `brl_send_cmd` always adds a `0x90/0x00` back to coordinate mode at the `exit:` label, success or failure**:

```
official: goodix_brl_hw.c:1347-1351
exit:
      temp_cmd.cmd = 0x90;
      temp_cmd.data[0] = 0;
      temp_cmd.len = 5;
      brl_send_cmd(cd, &temp_cmd);
      /* enable irq & esd */  brl_irq_enbale(cd,true); goodix_ts_blocking_notify(NOTIFY_ESD_ON,NULL);  :1353-1354
```

**Code evidence**: the block at `patch:4100-4152` (`0x90/0x81`) contains no `k60_touch_minimal` test at all;
`k60_touch_minimal` appears in only 4 places (`patch:2866 / 2888 / 4345 / 4487`).
All three minimal run logs contain it:

```
usblog-20261111-101548:758  goodix: CMD-FIX frame 00 00 05 90 81 16 01 00
usblog-20261111-115745:758  goodix: CMD-FIX frame 00 00 05 90 81 16 01 00
usblog-20261111-181651:738  goodix: CMD-FIX frame 00 00 05 90 81 16 01 00
```

And the `COORD-MODE` count in all three is **0** (the minimal guard at `patch:4487` skips `0x90/0x00`).

⇒ **The real state of the minimal path is: "went into rawdata, never came out", plus "sent CFG-START, no data".
It is not the clean "all commands skipped" state, so it cannot prove "the commands are harmless".**

That also directly explains why minimal's `reports` is still 0 — it never ran in coordinate mode at any point.

### 3.5 Missing the "skip the whole block when `config_id` is equal" check

```
official: core.c:2081-2085
      config_id = goodix_get_file_config_id(cfg->data);
      if (cd->ic_info.version.config_id == config_id) { ...; return 0; }
```

We send unconditionally. Our config package `goodix_cfg_group_m11a.bin` carries `cfg_id = 0x640fdf7d`
(offset 139+30, measured), while the chip's IC_INFO `version.config_id` sits in the same structure and we have never printed it,
so **we have not even judged whether it should be sent**.

### 3.6 Command frames are only 8 bytes, the official writes 16

```
official: brl_hw.c:382   hw_ops->write(cd, misc->cmd_addr, cmd->buf, sizeof(*cmd));   // =16
ours:     patch:4133     goodix_write(command_address, f, sizeof(f));                  // f is uint8_t f[8]
```

`struct goodix_ts_cmd` is `state,ack,len,cmd,data[10]`, 16 bytes in total (`core.h:311-324`),
and we measured `cmd_max_len` printed as 16 (log `MISC cmd=0x10174 cmax=16`). When writing 8 bytes,
`data[2..9]` keeps whatever was there from the previous frame. The checksum only covers `buf[2..4]` (`utils.c:42-53`, called from `brl_hw.c:376`
with `&buf[2], len-2`), so content-wise it is enough, but the frame length does not match the official one.

### 3.7 Settle time after ACK differs

```
official: brl_hw.c:399   msleep(40);   // always 40 ms after a successful command
ours:     patch:4133-4142 poll 15 times × 20 ms, break as soon as a non-0/0xff byte is read
```

The official driver **waits 40 ms unconditionally** after `send_cmd` succeeds before continuing; we "read it and go". For commands like config
that need the firmware to actually act, this difference amplifies the problem in §3.1.

---

## 4. INT handling compared

### Official

| item | official implementation | evidence |
|---|---|---|
| trigger type | determined by the DT `irq-flags`, `devm_request_threaded_irq(..., irq_flags \| IRQF_ONESHOT, ...)` | `core.c:1304-1309` |
| shape | **threaded + ONESHOT** (top half passed `NULL`) | `core.c:1305-1307` |
| first thing the handler does | set `ts_esd->irq_status = true`, `irq_trig_cnt++`, then run the external module `irq_event` | `core.c:1249-1262` |
| the real read | `hw_ops->event_handler()` → `brl_event_handler()`, **reads 26 bytes first** (8 header + 2 points + 2 checksum) | `core.c:1266`; `brl_hw.c:1179-1182` |
| check before reading | `if (pre_buf[0] == 0x00) return -EINVAL;` — **first byte 0 means no report, exit immediately** | `brl_hw.c:1188-1191` |
| register that must be cleared | **yes**. After reading, `write(touch_data_addr, 0, 1)` is mandatory, otherwise no further interrupt is produced | `brl_hw.c:1226-1236` |
| precondition for clearing | `if (cd->tools_ctrl_sync) return 0;` — do not clear while a tool holds the sync flag | `brl_hw.c:1232-1233` |

> **The "you must clear some register or you get no further interrupts" mechanism really exists**: it is writing 0 to the first byte of `touch_data_addr`.
> The mainline driver is identical: `mainline:599 regmap_write(cd->regmap, cd->touch_data_addr, 0);`

### Ours

- DT `irq-gpio=21, flags=0x2008` = `IRQF_ONESHOT(0x2000) | IRQ_TYPE_LEVEL_LOW(0x8)`,
  semantically consistent with the official `irq_flags | IRQF_ONESHOT` (`core.c:1307`).
- We do not register an interrupt; we poll the level and blind-read once every 16 ms (inherited from `hakios.goodix.c:1490,1525`).
  That path works on a real PHK110, **so it is not the fault point**.
- We did implement the flag clear (`patch:2931 goodix_write(touch_address, &zero, 1)`, log
  `FRAME clear write -> accepted`). **But note**: the log immediately follows with `FRAME after ... (unchanged)`,
  `FRAME +200ms ... (static)` — after writing 0 the first byte **is still `00 94 b7 56 ...`**,
  which says this "clear" never actually took effect (that is not how the report area should respond).

- **Key observation**: in the `POLL hb int=...` heartbeat, `int` is a level sample, not "is there a report".
  `usblog-20261111-181651` (minimal) has 2 of 24 heartbeats at `int=0` (lines 2739, 2938),
  while `reports=0` never changes — **INT going low does not mean a report came out**.
  `usblog-20261111-130708` (full flow) has `int=1` in all 19 heartbeats.

| run | path | heartbeats | int=0 count | reports | CFG data | CFG-WRITE | CFG-RESET | COORD-MODE | 0xC900 | CMD-FIX(0x81) |
|---|---|---|---|---|---|---|---|---|---|---|
| `101548` | minimal | 17 | 0 | 0 | SKIP | no | no | no | no | **yes** |
| `115745` | minimal | 13 | 1 | 0 | SKIP | no | no | no | no | **yes** |
| `181651` | minimal | 24 | 2 | 0 | SKIP | no | no | no | no | **yes** |
| `011925` | full | 17 | 1 | 0 | sent | yes | yes | no | yes | yes |
| `001337` | full | 23 | 0 | 0 | sent | yes | yes | no | yes | yes |
| `130708` | full | 19 | 0 | 0 | sent | yes | yes | yes | yes | yes |
| `191415` | full | 24 | 0 | 0 | sent | yes | yes | yes | yes | yes |

**Two facts that must be read correctly:**

1. **"INT goes low under minimal" is not accompanied by reports.** All three minimal runs have `reports` 0,
   and `int=0` appears only 0–2 times in 17/13/24 heartbeats. The first byte of `0x10308` is always `0x00`.
   ⇒ The `int` level is **not** the criterion for "is there a report"; the first-byte criterion at `brl_hw.c:1188` is.
2. **Neither minimal nor the full flow ever actually ran in "coordinate mode".** minimal lacks `0x90/0x00` (skipped at `patch:4487`),
   the full flow does `CFG-RESET` (`patch:4438`).

So the comparison "minimal can interrupt, the full flow cannot" **does not hold**: neither can.
The only difference is that minimal skips the config write and the hard reset, so its failure happens earlier, at `0x90/0x81`.

> Correct reading of `int=0`: it is a level sample of "the chip pulled INT low at some point", possibly from a transient after power-on/reset,
> possibly from frame sync in rawdata mode, but none of it is a coordinate report with `event & 0x80`.
> ("Inference": after `0x90/0x81` the chip briefly pulls INT low during rawdata frame periods, which explains the sporadic `int=0`.)

---

## 5. Most likely root causes (three, all with source evidence)

### Root cause 1 (common to both paths): `0x90/0x81` into rawdata at startup, and minimal never returns to coordinate mode

- The official driver uses `0x90/0x81` only as a **test-mode entry**, and `exit:` unconditionally adds `0x90/0x00` (`brl_hw.c:1348-1351`).
- Our `patch:4100-4152` sends `0x90/0x81` unconditionally on the startup path (**no minimal guard**).
- minimal's `0x90/0x00` is skipped by `patch:4487` → all three minimal logs show `CMD-FIX ack=80` and `COORD-MODE=0`.
- The full flow does send `0x90/0x00` (`patch:4492`), but only after doing the `CFG-RESET` hard reset.
- **This explains both observations at once**: why minimal has `reports=0`, and why the full flow has no reports either.
- Hard evidence: `brl_hw.c:1313` (the only `0x81` call site) + `:1348-1351` (mandatory paired exit) + `patch:4487` (the only skip point).

### Root cause 2 (full flow only): a hard reset after config that the official driver never does, voiding the config just written to RAM

- The entire action after the official `brl_send_config()` = `msleep(100)` (`brl_hw.c:553-556`).
- Ours: `patch:4438-4442` hard reset, `:4444-4456` only re-adds `0xC900` (a register the official driver does not touch on D, `brl_hw.c:59-61`).
- config is written to `0x1205c` (**RAM**, `brl_hw.c:520`); after a hard reset the firmware reloads from flash and all 1488 bytes are void.
  This is a hard fact.
- Attendant secondary risk: we do no `dev_confirm` after the reset. ("Inference": the chip may be stuck in ROM.)
- Corroborating data: the two runs that performed `CFG-RESET`, `130708 / 191415`, have `int` high for the whole run (full table in §4); few samples, corroboration only.

### Root cause 3 (full flow only): only `ack` is checked, never `state`, so `CFG-EXIT`'s "applied" was never confirmed

- The official `wait_cmd_status()` reads `cmd_ack.state == 0x80` (`brl_hw.c:461`), once after each of START/WRITE/EXIT,
  up to 400 ms (`:448,466`).
- All 5 of our checks are `ack[1] == 0x80` (`patch:4144/4189/4397/4410/4500`).
- Consequence: we cannot confirm whether the firmware left the "receiving/processing config" branch. That is consistent with the first byte of `0x10308` being constantly `0x00`
  (and `brl_hw.c:1188` is precisely the official "no report" criterion).

### Ruled out (there is evidence; no need to look again)

| claim | basis for ruling it out |
|---|---|
| "config must be downloaded before it scans" | mainline `mainline:728-805` works with zero commands and zero config; `mainline:14-24` states outright that it only handles multitouch whose firmware is already flashed |
| "minimal skips all commands, so the commands are harmless" | **the premise is wrong**: all three minimal runs carry `CMD-FIX 0x90/0x81 ack=80` and `CFG-START ack=80` (`usblog:101548/758-761`, `115745/758-761`, `181651/738-741`), because `patch:4100-4152` and `patch:4164-4195` are outside the minimal guard |
| "`dev_confirm` is harmful" | minimal skips it and can still read version/IC_INFO and show `int=0`; and the official driver lists it as mandatory at power-on (`brl_hw.c:236`) |
| "the config address is wrong" | `patch:4363` already uses `fw_buffer_addr`; log `CFG-DL wrote=1488/1488 bad=0` |
| "the config content is wrong" | local `goodix_cfg_group_m11a.bin` parsed per `goodix_cfg_bin.c:45-98`: `pkg_len=1609`, `head=56+65=121`, body starts at `18+121=139` and is 1488 long, **byte-for-byte the same source** as `k60_cfg[1488]` in `patch:4215`; the body-embedded `goodix_config_head` carries panel name `NM`, `fw_pid=9916R`, `fw_vid=05 80 02 63`, `cfg_id=0x640fdf7d`, `cfg_len=1424`, `cfg_num=66`, checksum `0x08d3` self-check passes |
| "the misc offsets are wrong" | already cross-confirmed by head=8/point=8 (not re-checked in this task) |
| "the INT handling is wrong" | the official DT uses level-low trigger (`core.c:1307`); polling the level is equivalent; `hakios.goodix.c:1525` works on a real device |

---

## 6. Fix order (by root cause, without touching other code)

Ordered by "get the chip into the official scanning state first"; the first three are at the **state** level, and until they are done,
no amount of tuning downstream will produce a report.

1. **Delete `0x90/0x81` from the startup path entirely** (`patch:4100-4152`). At startup the official driver never lets the chip enter rawdata;
   basis `brl_hw.c:1313` (only call site is the capacitance test) + `:1348-1351` (mandatory paired exit).
   Once deleted, both minimal and the full flow return to the official initial state of "powered on, therefore in coordinate mode".
2. **Delete the whole `CFG-RESET` hard reset block** (`patch:4432-4456`). After the official config there is only `msleep(100)` (`brl_hw.c:553-556`);
   this block voids all 1488 bytes of config just written to `0x1205c` (RAM, `:520`).
3. **Turn the 5 ack checks into two-stage checks**: first `ack==0x80` (`brl_hw.c:398`), then poll `state==0x80`
   (`brl_hw.c:450-472`, at most 20 × 20 ms = 400 ms, `:448`).
   This is the only official criterion that can prove "the firmware has applied config".
4. **Do not write `0xC900` on Berlin-D** (`patch:2888-2911`), basis `brl_hw.c:59-61`.
5. **Add the "skip the whole block when `config_id` is equal" check** (`core.c:2081-2085`): first print `ic_info.version.config_id`
   (a u32 starting at byte 5 of `goodix_ic_info_version`, `core.h:146-158`) and compare it with the local `0x640fdf7d`.
6. Write command frames as a full 16 bytes (`brl_hw.c:382` vs the 8 bytes of `patch:4133`).
7. If you want to match the official timing, change the "read it and go" after ack into the official fixed `msleep(40)` (`brl_hw.c:399`).

> Verification watches one criterion only: **does the first byte of `0x10308` become something other than `0x00`**.
> That is the official driver's own "there is a report" criterion (`brl_hw.c:1188`). Stop using the INT level as a success flag — §4 has already shown it is unreliable.
