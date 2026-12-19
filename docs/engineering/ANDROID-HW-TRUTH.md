# Android hardware truth table (measured 2026-11-10 02:55, root adb)

> The device auto-resets back to Android (XNU k60_autoreset=300); measured over root adb.
> This data supplies the ③ (decompile/forensics) and ⑦ (verification) basis for each piece of hardware.

## Touch (major correction)
| Item | Truth | Evidence |
|---|---|---|
| device tree compatible | **`xiaomi,m11a-spi`** | `/proc/device-tree/soc/spi@990000/touchscreen@0/compatible` |
| driver | **`goodix_ts`** (a module name, **not the same as the GTP protocol**; see the measurement below) | `/sys/class/input/event7 -> goodix_ts` |
| xiaomi virtual device | `uinput-goodix` | `/sys/class/input/event1` |
| IOVDD | `pm8350c_l2` enabled 1.8V | `/sys/class/regulator/` |
| AVDD | **not pm8350c_l3 (2.7V disabled)** | same as above |
| conclusion | ~~the chip is GTP~~ **overturned by the 2026-11-11 measurement**: the GTP registers `0x8140/0x8047/0x804E/0x814E` all return 0x00, while BRL `0x10000` reads `BERLIN 9916R 05.80.02.63` back reliably. **BRL is the correct protocol**, see P-129 for details. | see §protocol measurement below |

**Key GTP protocol registers**: version `0x8140` (8B), config checksum `0x8047`, status `0x804E`.

### 2026-11-11 protocol measurement (overturning the GTP conclusion above)

Within the same boot `usblog-20261111-233246`:

```
line 710: goodix: chip "BERLIN", firmware "9916R" 05.80.02.63, sensor 255   ← BRL 0x10000 OK
line 805: Pong touch: GTP 0x8140 id=.... fw=0000                            ← GTP all 0
line 806: Pong touch: GTP 0x8047 config_version=0                           ← 0
line 807: Pong touch: GTP 0x804E status=0                                   ← 0
line 808: Pong touch: GTP 0x814E buffer_status=0 ready=0 points=0           ← 0
```

The probe runs after `resume sequence done`, which means `goodix_probe(true)` has just succeeded
and the chip is in its working state — the GTP registers are still all zero at that point, which
**can only be read as the chip not supporting GTP addressing**.

**Lesson**: `goodix_ts` is only a module name. In vendor kernels Goodix's Berlin chips also
commonly load as `goodix_ts.ko` (internally through `goodix_brl_hw.c`),
**you cannot infer the protocol from the driver file name, you have to measure the registers**. See P-129.

## Display
| Item | Truth |
|---|---|
| resolution/refresh | **`1440x3200x60cmd` + `1440x3200x120cmd` (panel native 120Hz!)** |
| status | `connected` |
| conclusion | **the earlier "software 120Hz only" conclusion has to be corrected: the panel hardware supports 120Hz** |

## WiFi (qca6490 / WCN6855)
| Item | Truth |
|---|---|
| driver | `qca6490` + `cnss2` + `wlan_firmware_service` |
| working state | ✅ **connected on 5G** (`Connecting to Emilelu_5G rssi:-53 freq:5180`) |
| firmware directory | `/vendor/firmware_mnt/image/qca6490/` |
| main firmware | **`amss.bin` 5,470,128 B + `amss20.bin` 5,296,128 B** |
| board data | **`Data.msc` 889,524 B + `Data20.msc` 916,071 B** |
| BT BDF | the `bd_l*.elf` series (~60 KB each), the device uses **`bd_m11agf.elf` 60,000 B** |

## Bluetooth
| Item | Truth |
|---|---|
| kernel | `qbt_handler` + `btpower` |
| firmware | **`/vendor/firmware_mnt/image/qca6490/bd_m11agf.elf` (60,000 B)** ← the B-4 forensics answer |

## Audio
| Item | Truth |
|---|---|
| codec | **`wcd938x_dlkm` + `wcd937x_dlkm`** (WCD938x primary, 937x compatible) |
| amplifier | `aw882xx_dlkm` (AW882xx) + `cs35l41_dlkm` (CS35L41) |
| digital mic | `swr_dmic_dlkm` |
| ADSP | `adsp_loader_dlkm` + `lpass_cdc_*` |

## Power/battery (major correction)
| Item | Truth | Earlier error |
|---|---|---|
| capacity | 100 | — |
| **temp** | **358 (35.8°C), readable!** | ❌ "there is no channel for battery temperature" was wrong |
| status | Charging | — |
| current_now | 836 mA | — |
| voltage_now | 4,333 mV | — |
| charging IC | `qti_battery_charger_main_m81` (m81) | — |
| USB | USB_CDP online | — |

## Camera
| Item | Truth |
|---|---|
| rear main | sensorInfo `[01, E0, 5B]`, fuseID `_aac00321...` |
| rear macro | fuseID `sunn00321...` |
| front main | sensorInfo `[10, BA, 46]`, fuseID `_aac00321...` |
| driver | `camera(O)` + `camcc_waipio` + `msm_eva`/`msm_cvp` |

## Sensors
| Item | Truth |
|---|---|
| architecture | **`sensors_ssc` (SSC sensor coprocessor)** |
| HAL | `vendor.sensors.qti` + `vendor.sensors-hal-2-1-multihal` + `citsensor-hal-2-0` |

## Baseband
| Item | Truth |
|---|---|
| channels | `mhi_dev_netdev` + `ipa` + `rmnet_*` + `qcom_esoc` |
| status | ✅ working (all modules loaded) |

## NFC
| Item | Truth |
|---|---|
| driver | `nfc_i2c` (I2C NFC) |

## Key firmware inventory (forensics complete)
| Firmware | Path | Size |
|---|---|---|
| WiFi amss.bin | /vendor/firmware_mnt/image/qca6490/amss.bin | 5,470,128 |
| WiFi amss20.bin | same directory, amss20.bin | 5,296,128 |
| WiFi Data.msc | same directory, Data.msc | 889,524 |
| WiFi Data20.msc | same directory, Data20.msc | 916,071 |
| BT BDF | same directory, bd_m11agf.elf | 60,000 |
