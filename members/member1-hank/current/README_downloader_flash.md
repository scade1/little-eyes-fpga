# 下载器与 Flash 固化说明（2026-12-15）

## 当前状态（2026-12-15 14:43）

- **双 QSPI Flash 已写入并校验通过**：当前位流 `stitch_system_board_top.sbit`（SHA-256 `A1823F8ED820E45F7F49EA034F5752981E9A2DD1A5C7061BA062EED1FBF7CA52`）的两份 SPI-X8 `.sfc` 已烧入两颗板载 Flash，`Verify Outer Flash` 两次均 `execute successfully`（各 3.7 s）。
- 成功日志：`F:\pango\tmp_docs\flash_notes\FLASH_PROGRAM_SUCCESS_20261215_144336.log`
  （SHA-256 `3C088DCFEDFFF9544C1A0D3F425DD7B823F74962EF9F5B73D933CFCD0B44B8BB`）。
- **尚未完成**：断电复验（断电 ≥5 s 再上电、不重烧 SRAM，确认 UART/HDMI 从 Flash 启动）。在断电复验前不能宣称固化交付完成。
- 下载器已换回 **Pango USB Cable II**（CDT 识别 `Cable index 0:USB Cable II/fffffffffffffffe`，JTAG 扫描出 `PG2L100H`，done bit = 1）。

## 根因：板载 Flash 不是 Winbond

- 实读 JEDEC ID = `0x0B4018`，对应 **XTX XT25F128F（128 Mb）**，虽然底板 BOM 写的是 W25Q128JV / 兼容 XT25BF128F。
- PDS 2022.2-SP6.1 内置 Flash 表不含 XTX，`cfg_jtag_flash_scan_device` 报
  `JtagServer-0336: Flash id is 0xb4018 ... not supported`。
- 手写 `flash_list_usr_cd.cfl` 加 XTX 条目**无效**（GUI 树能看到，JtagServer 查表仍不认）。
- 正确做法（唯一验证通过的方法）：**PDS GUI → Operations → Flash Operator → Add Flash 向导**：
  - Family: `WINBOND`，Set: `W25Q`
  - Device Name: `XT25F128F`，Id: `b4018`（hex），Flash Volume: `128Mbits`
  - 一路 Next → Finish → OK
  - 向导会把规范条目写入 `F:\pango\PDS_2022.2-SP6.1\arch\vendor\pango\arch\cdt\flash_list_usr_cd.cfl`
    （user flag = true；工作副本已存 `F:\pango\tmp_docs\flash_notes\flash_list_usr_cd.cfl.user_xtx_working`）。
  - 写好后重启 JtagServer（让服务读取新表）即可扫描到器件。

## 已验证的烧写流程（`.sbit → 双 .sfc → 双 QSPI → 断电复验`）

GUI 操作 `Operate Outer Flash Through FPGA` 生成的 Tcl（`F:\pango\tmp_docs\flash_notes\operator_out_flash_through_fpga.tcl`）：

```tcl
cfg_connect -ip 127.0.0.1 -port 65420
cfg_set_cable_property -index 0 -freq 5Mhz
cfg_scan_chain
cfg_assign_file -d 0 -f .../PG2L100H/3V3_f1.sbit
cfg_program -d 0
cfg_jtag_flash_scan_device -d 0
cfg_jtag_flash_assign_file -d 0 -f cam_720p_syncfix_x8_1.sfc
cfg_jtag_flash_erase -d 0
cfg_jtag_flash_program -d 0
cfg_jtag_flash_verify -d 0
cfg_assign_file -d 0 -f .../PG2L100H/3V3_f2.sbit
cfg_program -d 0
cfg_jtag_flash_scan_device -d 0
cfg_jtag_flash_assign_file -d 0 -f cam_720p_syncfix_x8_2.sfc
cfg_jtag_flash_erase -d 0
cfg_jtag_flash_program -d 0
cfg_jtag_flash_verify -d 0
cfg_disconnect
```

要点：
1. **必须先** `cfg_assign_file` + `cfg_program` 对应片的桥接位流（`3V3_f1.sbit` / `3V3_f2.sbit`，PDS 安装目录
   `arch\vendor\pango\arch\cdt\cfg_fpga_voltage_sbit\Logos2\PG2L100H\`），再 scan/assign/erase/program/verify；
   之前的 `cfg_flash_*`（SPI 直连）命令族永远报 No flash device。
2. 两片各做一遍：`f1.sbit + x8_1.sfc`，`f2.sbit + x8_2.sfc`。
3. 成功判定：日志出现两次 `COMMAND[Scan Outer SPI Flash] execute successfully`、
   两次 `COMMAND[Verify Outer Flash] execute successfully`，且存在
   `Executing : cfg_jtag_flash_program -d 0 successfully` 与 `cfg_jtag_flash_verify -d 0 successfully`。

### 一键脚本

```powershell
cd F:\pango\projects\scut_pango_stitch_dot_lab
py -3 algo\deploy_flash.py             # 生成双 sfc（若缺）并按上面的流程烧写
py -3 algo\deploy_flash.py --dry-run   # 只生成 tcl/不碰硬件
py -3 algo\deploy_flash.py --skip-gen  # 复用已有 sfc
```

脚本已内置：若 `flash_list_usr_cd.cfl` 缺 XT25F128F 规范条目，会备份旧文件并写入本次验证通过的条目。
同一脚本已拷贝到 `little_eyes_fpga\members\member1-hank\current\tools\deploy_flash.py`。

## 断电复验（下一步）

> **2026-12-15 14:52 已通过“复位自加载”方式验证**：在 PDS Fabric Configuration 里右键器件 → **Reset FPGA** 后，
> `cfg_verify -d 0` 对照 `stitch_system_board_top.sbit` 通过（`COMMAND[Verify] execute successfully, takes 8.1 secs`），
> 说明 FPGA 以主自加载模式从双 QSPI Flash 重新读入了设计位流（日志 `F:\pango\tmp_docs\flash_notes\verify_sram3.log`）。
> 随后 HDMI 经 UVC 卡实测 **1280×720@60**，左上角 HUD 正常（`FPS:60 RX:802 MOD:0 ... DP:OK`，
> 截图 `F:\pango\tmp_docs\flash_notes\uvc_after_reset.png`）；画面主体黑是因为 FMC 摄像头板还没装回。
> 仍建议在装回 FMC 时做一次真正断电 ≥5 s 的复验，作为最严谨的证据。

1. 板卡 **断电 ≥5 秒**，再上电；**不要**重新下载 SRAM。
2. 接 CP2102 UART（COM9）：
   `py -3 algo\host_console.py --port COM9 --count 1 --timeout 6`
   期望看到 `src=CAM_OV5640, sync=1, pairs/s=30, fault=0` 之类心跳。
3. HDMI 有画面；接回 UVC 采集卡后恢复 8090 直播。
4. 如断电后又回到无位流：检查启动模式引脚、Flash 电压与 X8 连接；用 GUI
   `Operate Outer Flash Through FPGA` 再烧一次并重做断电复验。

## 禁止项

- 禁止用 `algo\deploy_final.ps1` 只烧 SRAM 后当作最终交付。
- 禁止把 connect 的 `successfully` 当成烧写成功。
- 断电复验通过前，不能写"固化完成"。
