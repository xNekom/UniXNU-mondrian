# Battery / charging eight-step research (① same model / ② official / ④ wide search)

> Target subsystem: battery and charging (IOPMPowerSource)
> Date: 2026-11-12
> Status: ①②④ done, ③ awaiting measurement, ⑤⑥⑦⑧ pending

---

## ① Same model: yibiya's K60Battery

Source: `fix(touch,power): land the handshake, config download and battery link`
on yibiya `fix/touch-gpu-bringup`

| File | Size | Role |
|---|---|---|
| `drivers/PongPower/K60Battery.cpp` | 446 lines | IOPMPowerSource subclass: initProperties / publish / updateAdapter / three timers |
| `drivers/PongPower/K60BatteryConfig.h` | 3,137 B | `K60BatteryConfig` (112 B) and `K60AdspGlinkHandoff` (104 B) structures |
| `drivers/PongPower/K60BatteryConfig.c` | 5,032 B | parsing of the config and of the handoff lease |
| `drivers/PongPower/K60BatterySmoke.c` | 6,677 B | smoke test |
| `scripts/build-k60-physical-battery.py` | 17,875 B | generates the config and its embedding |
| `patches/xnu/0602-k60-physical-battery.patch` | 1,274 B | kernel integration |

### Hard prerequisite: ADSP GLINK handoff

The signature of `K60Battery::begin()` states the dependency outright:

```cpp
bool K60Battery::begin(IOService *provider, const K60BatteryConfig &config,
                       const K60AdspGlinkHandoff &handoff)
{
    ...
    const K60PmicGlink::Client callbacks = {state, receive};
    if (!transport.open(config, handoff, callbacks, this)) {
        IOLog("K60Battery: physical transport initialization rejected ...");
        return false;
    }
}
```

The header comment for `K60AdspGlinkHandoff` says:

> A real platform/loader PAS1 owner, not a boot argument, supplies this lease.
> It must initialize the APSS FIFOs while ADSP is stopped, authenticate PAS1,
> retain its power/XO/interconnect requirements and relinquish GLINK completely.

**The four flags the PAS1 owner must supply**:
```c
K60AdspAuthenticated  = 1u << 0
K60AdspResourcesHeld  = 1u << 1
K60AdspGlinkExclusive = 1u << 2
K60AdspFreshHostFifos = 1u << 3
K60AdspHandoffRequired = 15u   // all four
```

**Conclusion: battery depends on ADSP, ADSP depends on PAS1. We have no ADSP.**
That explains why battery cannot advance on its own.

---

## ② Official: the component catalog

`components.toml` carries 25 components and no battery component. The official
implementation lives entirely under the board-level `package/` in UniXNU-sheng
(`ShengBattmgr.c/h`, `ShengBattery.cpp`, `BatteryProbe.cpp`).

---

## ④ Wide search: the battery chapter of the official power page

Source: https://unixnu.com/zh/porting/power (read 2026-11-12)

### Six-step flow (section 4 of the document)

1. Implement the target fuel-gauge read or the firmware request. When using the
   reference PMIC GLINK protocol, check **owner, message type, opcode, property ID
   and response length** before accepting a value.
   **Keep one outstanding request at a time; handle its timeout before advancing the refresh cycle.**
2. Store the valid reading and the missing/failure state separately. The snapshot
   covers: battery present, external power, charging state, capacity, voltage,
   current, temperature, time remaining. **Record the conversion from each raw
   value to the OS value.**
3. Subclass `IOPMPowerSource` with the selected XNU header and create the work
   loop, the response queue and the request/refresh timers.
4. **Call `registerService()` once the initial valid properties are ready, and
   `updateStatus()` for later changes.**
5. Subscribe to change notifications and schedule the periodic refresh. When the
   transport drops, cancel the requests and mark the readings stale.
6. Compare the raw readings and the published properties against the target fuel
   gauge or the stock system readings.

### Unit conversions of the reference implementation (reusable as-is)

| Quantity | Conversion |
|---|---|
| Voltage / current | micro-units → milli-units |
| Capacity | 0.01% → percent |
| Time | seconds → minutes |

**Confirm the charge-current sign of the target protocol before use.**

### Reference source files

| Source | Use |
|---|---|
| `ShengBattmgr.h/.c` | request/response format, refresh state machine, unit conversion |
| `ShengBattery.cpp` | IOPMPowerSource properties, work loop, timers, notifications |
| `BatteryProbe.cpp` | class registration and service startup |
| XNU `IOPMPowerSource.h` | power-source property setting and state publication API |
| Linux `qcom_battmgr.c` | Qualcomm battery-manager protocol variant |

### Result criteria

> The OS receives measurements with unambiguous units that are updated promptly.
> Where the firmware owns charge control, it keeps that ownership and the driver
> only publishes measurements. A host-controlled charger needs its own control
> protocol, limits and thermal policy.

---

## Conclusion and unlock conditions

**Battery is blocked behind ADSP.** The order of work has to be:

```
PAS1 (ADSP authentication and boot)
  -> GLINK channel
    -> PMIC GLINK
      -> battery protocol
        -> IOPMPowerSource
```

Any approach that skips the first two layers only yields `physical transport initialization rejected`.

**Unlock condition**: finish the audio DSP transport first (the `ShengAdsp`
shape), because both share the same PAS1 + SMEM + SMP2P + GLINK infrastructure.

---

## ⑤⑥⑦⑧ pending

- [ ] ③ Reverse engineering: K60's PMIC GLINK owner / message type / property ID (measured)
- [ ] ⑤ Plan: implement the official six steps once the DSP transport works
- [ ] ⑥ Deep dive: how to determine the current sign
- [ ] ⑦ Verification: offline unit test of the unit conversions (can be done first, no device needed)
- [ ] ⑧ On device: compare against the Android-side readings
