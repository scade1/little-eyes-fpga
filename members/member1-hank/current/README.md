# Current-used files 鈥?Hank

**Updated:** 2026-12-15

These are the files currently in use. They are not a history of completed work.

## Bitstream (SRAM input)

- `bitstream/cam_720p_syncfix.sbit`
- Size: 3,791,112 bytes
- SHA-256: `A1823F8ED820E45F7F49EA034F5752981E9A2DD1A5C7061BA062EED1FBF7CA52`
- Board: MES2L676-BASE-V1.2 + PG2L100H; camera module on J2.
- The board loses SRAM bitstream and H on power-off; do not use SRAM as the final delivery.

## Persistent Flash images (dual QSPI, SPI X8)

- `bitstream/cam_720p_syncfix_x8_1.sfc` (1,896,827 bytes)
- `bitstream/cam_720p_syncfix_x8_2.sfc` (1,896,827 bytes)
- Generated offline with `cfg_gen_sfc -is_x8 TRUE -device_name W25Q128 -fast_mode FALSE`.
- Board storage: two Winbond W25Q128JV (or XT25BF128FSSIGU-W) QSPI flashes, 128 Mb each, 256 Mb total, 8-bit mode. Flash bank 3.3 V.
- Not programmed yet. Programming path: CDT `cfg_flash_scan_device` 鈫?erase 鈫?assign both `.sfc` 鈫?program 鈫?verify; then power-cycle verify.

## Flash deployment

- `tools/deploy_flash.ps1` 鈥?`.sfc` generation + CDT Flash program/verify. First real-board run pending.
- `tools/deploy_final.ps1` 鈥?**SRAM only**; do not use as final delivery.
- Requirement from 2026-12-15: every bitstream update must be persisted to Flash and power-cycle verified.

## Current H

- `h_default/parameters.bin` (97 bytes; sequence 0)
- SHA-256: `24246045C2D7B5FBD41188F777EB41742228B6AB4DDF1D86FE42F9370EDB868B`
- This is the RTL design default (`DEFAULT_L/R`), **not a calibration**. The board currently has no bitstream; H is not loaded.
- Real H is still pending; ALPHA/DP currently show ghosting when the board is programmed.

## Live server

- `live_server/uvc_mjpeg_server.py`
- Start: `py -3 uvc_mjpeg_server.py --index 1 --backend dshow --port 8090`
- Current local URL: `http://127.0.0.1:8090/`
- Default view: full HDMI 1280脳720 (`view=full`); left-eye 640脳480 crop link is still available (`view=left`).
- Current board has no HDMI output, so the live frame is black until Flash programming succeeds.

## Calibration / acceptance tools

- `tools/host_console.py` 鈥?UART status, 97-byte H packet sender; needs `calibrate_stereo.py` alongside.
- `tools/calibrate_stereo.py` 鈥?chessboard corner H estimation and 97-byte packet writer.
- `tools/accept_corners.py` 鈥?independent-pose row-alignment / overlap check.
- `tools/capture_calib.py` 鈥?mode-checked capture of the 640脳480 crop.
- `tools/stitch_golden.py` 鈥?golden model helpers.
- `tools/uvc_probe.py` 鈥?UVC backend probe.
- Serial: CP2102 COM9, 115200 8N1.

## Chessboard

- `chessboard/chessboard_9x6_22mm_A4.pdf`
- A4 landscape, 9脳6 inner corners, 22 mm squares; print at 100 %; verify the 100 mm ruler. Printed and placed as of 2026-12-15.

## Reference image

- `docs/preview.jpg` 鈥?current fallback preview for the public live page.


