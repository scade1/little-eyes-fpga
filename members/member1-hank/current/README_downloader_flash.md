# 下载器与 Flash 固化说明（2026-12-15）

## 当前状态（2026-12-15 12:50 左右）

- 板卡当前**无运行位流**：UART COM9 0 条有效数据；HDMI/UVC 全黑。
- `py -3 algo\deploy_flash.py` 已生成双 QSPI X8 `.sfc`（W25Q128 ×2，各 1,896,827 字节）和完整 Flash Tcl；但第一次执行**未烧写成功**。
- 第一次失败的直接原因：CDT 报告 `The cable List :` 为空 → `cfg_set_cable_property` 报 `CableList is empty / Operation error`。
- **脚本误报已修**：现在必须同时看到 `cfg_flash_program successfully` 和 `cfg_flash_verify successfully` 才算成功，出现 `CableList is empty`、`Operation error`、`E: Configuration` 等直接失败。旧版本打印的 `FLASH PROGRAMMED AND VERIFIED` 不成立。

## 下载器型号证据

| 项目 | 之前成功烧录日志 | 现在插入的设备 |
| --- | --- | --- |
| CDT 识别 | `Cable index 0: USB Cable II/fffffffffffffffe` | `The cable List :` 为空 |
| 驱动 | `PANGO USB CABLE II cable driver: D2XX DLL` | — |
| 设备描述 | — | FTDI D2XX: `Dual RS232-HS A` / `Dual RS232-HS B` |
| USB | — | VID_0403 PID_6010，COM10/COM11，FTDI VCP 驱动 |

现在这根是**通用 FTDI FT2232H 双串口适配器**，不是 PDS 能用的 **Pango USB Cable II** 下载器。PDS CDT 只列 Pango USB Cable II；换驱动不会把 `Dual RS232-HS` 变成 `USB Cable II`。

## 需要现场确认

1. 板卡已上电（电源灯、FPGA done 灯）。
2. 使用**之前成功烧录那根 Pango USB Cable II 下载器**（CDT 日志中出现 `USB Cable II` 的那根）。现在这根 FTDI `Dual RS232-HS` 不是它。
3. 电脑只有 2 个 USB 口：临时拔掉采集卡，保留 COM9（CP2102 UART）和 Pango 下载器。
4. 若换回 Pango 线后 CDT 仍列不出现：管理员运行 PDS 驱动安装 `F:\pango\PDS_2022.2-SP6.1\driver\dpinst-amd64.exe`，再重插线；并确认使用的是 USB 2.0 数据线而不是仅充电线。

## 烧写与断电复验步骤（下载器就绪后）

```powershell
cd F:\pango\projects\scut_pango_stitch_dot_lab
py -3 algo\deploy_flash.py
```

1. 脚本会重新生成两份 `.sfc`（若不存在），启动 `cdt_js`，执行：
   `cfg_connect → cfg_set_cable_property → cfg_scan_chain → cfg_flash_scan_device → cfg_flash_erase -mode 2 → cfg_flash_assign_file（两次）→ cfg_flash_program → cfg_flash_verify`。
2. 只有日志出现 **`cfg_flash_program successfully` 和 `cfg_flash_verify successfully`** 且无 `CableList is empty / Operation error` 才算完成；当前脚本已强制此判定。
3. 若 CDT 接受了线但两次 `cfg_flash_assign_file` 的 X8 双片烧录报错：改用 **PDS Fabric Configuration GUI → SPI Flash Configuration → SPI X8 → Sfc File / Sfc2 File → CFG BANK VOLTAGE 3V3 → Erase / Program / Verify**。工具曾成功离线生成双片 X8 `.sfc`，但 Tcl 双 assign 的首次实机仍需验证。
4. verify 通过后**断电 ≥5 秒再上电**，不重新烧 SRAM，检查：
   - UART：`py -3 algo\host_console.py --port COM9 --count 1 --timeout 6`，应有 `src=CAM_OV5640, sync=1, pairs/s=30, fault=0` 等；
   - HDMI 有画面；接回 UVC 后直播恢复；
   - 重新上电后仍能启动才算固化完成。
5. 若断电后回到无位流状态：检查启动模式选择、Flash 电压/焊接和 X8 模式设置；不要用 `deploy_final.ps1`（只写 SRAM）当作持久化结果。

## 禁止项

- 禁止用 `algo\deploy_final.ps1` 只烧 SRAM 后当作最终交付。
- 禁止把 connect 的 `successfully` 当成烧写成功。
- 当前状态是**未烧写 Flash**；在 verify 通过并断电复验之前，不能声称已固化。
