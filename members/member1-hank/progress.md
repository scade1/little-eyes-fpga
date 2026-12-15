# Hank 鈥?Latest Progress

**Updated:** 2026-12-15 (Asia/Shanghai)

**Public live page:** https://scade1.github.io/little-eyes-fpga/  
**Repository:** https://github.com/scade1/little-eyes-fpga

## Latest status

- **Chessboard:** printed and placed; the earlier blocker is resolved.
- **Board right now:** no running bitstream. UART COM9 has 0 valid records, UVC receives an all-black frame (mean 0), HDMI has no output. Local 8090, the Cloudflare tunnel and GitHub Pages are all healthy. Windows now enumerates an FTDI USB Serial Converter A/B (COM10/11), but PDS CDT reports an empty CableList; prior successful JTAG logs show Pango USB Cable II. The first Flash attempt did not program; the script false-success check is fixed.
- **Cause:** the board was power-cycled; the bitstream and H were only in SRAM.
- **Persistent storage:** two QSPI flashes, Winbond W25Q128JV (compatible XT25BF128FSSIGU-W), 128 Mb each, 256 Mb total, up to 8-bit mode. New rule: every bitstream update must be flashed to these devices and power-cycle verified.
- **Prepared .sfc:** `cfg_gen_sfc -is_x8 TRUE -device_name W25Q128` generated two X8 files: `cam_720p_syncfix_x8_1.sfc` and `cam_720p_syncfix_x8_2.sfc` (1,896,827 bytes each).
- **Current H:** not loaded (board has no bitstream). Real H, H2/H3 still pending.

## Current-used inventory

| Item | Where | State |
|---|---|---|
| Current bitstream | `current/bitstream/cam_720p_syncfix.sbit` | SRAM input only; SHA-256 `A1823F8ED820E45F7F49EA034F5752981E9A2DD1A5C7061BA062EED1FBF7CA52` |
| Dual-flash X8 images | `current/bitstream/cam_720p_syncfix_x8_1.sfc`, `..._2.sfc` | Generated offline; not flashed yet |
| Flash deployment script | `current/tools/deploy_flash.py` | `py -3` entry; `.sfc` generation + CDT `cfg_flash_*` + verify; first real run pending (PowerShell `.ps1` is blocked by execution policy) |
| Old SRAM script | `current/tools/deploy_final.ps1` | SRAM only; do not use as final delivery |
| Default H packet | `current/h_default/parameters.bin` | 97 B design default; not calibrated |
| Live server | `current/live_server/uvc_mjpeg_server.py` | local 8090; waiting for board output |
| Chessboard | `current/chessboard/chessboard_9x6_22mm_A4.pdf` | printed and placed |

## Remaining / next improvements

**P0 鈥?restore the board, persist to Flash**
- Power the board, plug the FTDI downloader (keep the COM9 UART; temporarily unplug the UVC capture card if ports are limited).
- Run `deploy_flash.ps1`: scan the two SPI flashes, erase, assign both X8 `.sfc`, program, verify.
- Power-cycle the board and confirm UART/HDMI/UVC return without reflashing SRAM.
- From now on every bitstream update: `.sbit 鈫?.sfc (X8) 鈫?Flash 鈫?power-cycle verify`.

**P0 鈥?real H and H2/H3**
- Capture raw LEFT_ONLY/RIGHT_ONLY chessboard images; corner H; UART load; `accept_corners`; DP_2BAND seam.
- Produce `calibration.json` and `accept_final.json`.

**P1 鈥?acceptance evidence**
- End-to-end latency 鈮?00 ms via phone slow-motion; 3-minute demo video; final defense PPT; final submission package; 10-minute on-site drill.

**P2 鈥?completion**
- Four enhancement tasks with real-camera evidence; member2/member3 onboarding; stable public live link.

**Known open issues**
- Board has no bitstream; Flash programming not executed yet.
- The dual-flash SPI X8 Tcl path (assign two `.sfc` files) needs its first real-board run and power-cycle check.
- H2/H3, real H, end-to-end, video and final PPT are not complete.


