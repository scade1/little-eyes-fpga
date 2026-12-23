# Current-used files - Hank

**Updated:** 2026-12-23 18:25

These are the files currently in use. They are not a history of completed work.

## Bitstreams

| Where | Build | SHA-256 | Notes |
|---|---|---|---|
| Dual QSPI Flash (persistent) | `cam_720p_full_ext_build` | `D966834827470FBB17F02EEE5D4F713782E2BFB70D495FBE2EE7A046467CFF0E` | 3,791,112 bytes; self-boot verified 2026-12-17; repo copy `bitstream/cam_720p_full_ext.sbit` |
| FPGA SRAM (current test) | `cam_720p_seamfix9_build` | `FD4A648EF25F5EA1EC7A9CCCD423655F96D73FCD5ED7E74E614AD79A44D8CBC0` | 3,791,112 bytes; built 2026-12-23 18:13; `All Constraints Met`; LUT 40% / FF 23% / DRM 79% / APM 38%; not in Flash yet |

- Board: MES2L676-BASE-V1.2 + PG2L100H; cameras on the FMC camera board.
- The SRAM copy is lost on power-off and H is volatile; the Flash image is the persistent baseline.
- seamfix9 contains the fix for the horizontal bright line across the top of a hand/arm (two-band blend fallback alpha now a seam hard switch, 8 px transition).

## Flash deployment

- `tools/deploy_flash.py` - `py -3` entry: X8 `.sfc` generation + CDT Flash scan/erase/assign/program/verify. Works on this board (2026-12-15/17).
- `tools/deploy_flash.ps1` - Windows backup (PowerShell execution policy may block it).
- `tools/deploy_final.ps1` - **SRAM only**; do NOT use as final delivery.
- Rule (2026-12-15): every bitstream update must be persisted to Flash and power-cycle verified.

## Current H

- `h_default/parameters.bin` (97 bytes; sequence 0, design default `DEFAULT_L/R`).
- SHA-256: `24246045C2D7B5FBD41188F777EB41742228B6AB4DDF1D86FE42F9370EDB868B`
- The 2026-12-15 real chessboard H (seq 3/4) was sent over UART during calibration and is not stored in Flash. After power-up the board runs the default H until the packet is re-sent.

## Live server

- `live_server/uvc_mjpeg_server.py`
- Start: `py -3 uvc_mjpeg_server.py --index 1 --backend dshow --port 8090`
- Local URL: `http://127.0.0.1:8090/` (view=full = 1280x720 HDMI; view=left = 640x480 crop).
- Current state (2026-12-23 18:25): server running, live 1280x720@60 stitched frame with HUD (mean ~53–56). Note: if HDMI is re-plugged while the server holds the capture device open, the card can latch "no signal" (black frame) until the server is restarted.
- Public tunnel URL: `docs/live.json` (`scripts/publish_live_url.py` updates it). Current: `https://rom-ryan-slide-rouge.trycloudflare.com`.

## Calibration / acceptance tools

- `tools/host_console.py` - UART status + 97-byte H packet sender + `--cmd` (mode/hud/e1_start/...).
- `tools/calibrate_stereo.py` - chessboard corner H estimation and 97-byte packet writer.
- `tools/accept_corners.py` - independent-pose row-alignment / overlap check.
- `tools/capture_calib.py` - mode-checked capture of the 640x480 crop.
- `tools/stitch_golden.py` - golden model helpers.
- `tools/uvc_probe.py` - UVC backend probe.
- Serial: CP2102 COM9, 115200 8N1.

## Chessboard

- `chessboard/chessboard_9x6_22mm_A4.pdf`
- A4 landscape, 9x6 inner corners, 22 mm squares; print at 100 %; verify the 100 mm ruler. Printed and placed.

## Reference image

- `docs/preview.jpg` - fallback preview for the public live page (from an earlier 720p stitched frame).
