# Current-used files — Hank

**Updated:** 2026-12-15

These are the files currently in use. They are not a history of completed work.

## Bitstream

- `bitstream/cam_720p_syncfix.sbit`
- Size: 3,791,112 bytes
- SHA-256: `A1823F8ED820E45F7F49EA034F5752981E9A2DD1A5C7061BA062EED1FBF7CA52`
- Board: MES2L676-BASE-V1.2 + PG2L100H; camera module on J2.
- The board loses SRAM bitstream and H on power-off.

## Current H

- `h_default/parameters.bin` (97 bytes; sequence 0)
- SHA-256: `24246045C2D7B5FBD41188F777EB41742228B6AB4DDF1D86FE42F9370EDB868B`
- This is the RTL design default (`DEFAULT_L/R`), **not a calibration**. Current state: `active_seq=0`, `mat_reject=0`, `invalid_px=220160`, `seam_rows=548`.
- Real H is still pending; ALPHA/DP currently show ghosting.

## Live server

- `live_server/uvc_mjpeg_server.py`
- Start: `py -3 uvc_mjpeg_server.py --index 1 --backend dshow --port 8090`
- Current local URL: `http://127.0.0.1:8090/`
- Default view: full HDMI 1280×720 (`view=full`); left-eye 640×480 crop link is still available (`view=left`).
- Capture: ~23.5 fps; board HDMI output: 60 fps.
- UVC capture card must use DirectShow index 1; MSMF index 1 can hang on this PC.

## Calibration / acceptance tools

- `tools/host_console.py` — UART status, 97-byte H packet sender; needs `calibrate_stereo.py` alongside.
- `tools/calibrate_stereo.py` — chessboard corner H estimation and 97-byte packet writer.
- `tools/accept_corners.py` — independent-pose row-alignment / overlap check.
- `tools/capture_calib.py` — mode-checked capture of the 640×480 crop.
- `tools/stitch_golden.py` — golden model helpers.
- `tools/uvc_probe.py` — UVC backend probe.
- Serial: CP2102 COM9, 115200 8N1.

## Chessboard

- `chessboard/chessboard_9x6_22mm_A4.pdf`
- A4 landscape, 9×6 inner corners, 22 mm squares; print at 100 %; verify the 100 mm ruler. Not printed as of 2026-12-15.

## Reference image

- `docs/preview.jpg` — current fallback preview for the public live page.
