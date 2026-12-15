# Hank — Latest Progress

**Updated:** 2026-12-15 (Asia/Shanghai)

**Public live page:** https://scade1.github.io/little-eyes-fpga/  
**Repository:** https://github.com/scade1/little-eyes-fpga

## Latest status

- **Board:** MES2L676-BASE-V1.2 + PG2L100H; Double_OV5640 on FMC-LPC-IO J2.
- **Current mode:** ALPHA (mode 3; LD0+LD1 lit); `sync=1`, `pairs/s=30`, `fault=0`; HUD `LCK`; `fps=60`.
- **Current H:** design default (`DEFAULT_L/R`), `active_seq=0`, `mat_reject=0`, `invalid_px=220160`, `seam_rows=548`. **This is not a calibrated H.** ALPHA/DP still show ghosting; real H is not loaded.
- **Live path:** local server at `http://127.0.0.1:8090/` returns HTTP 200; default view is full HDMI 1280×720; capture ~23.5 fps. The public pages link relays the live stream through a Cloudflare Quick Tunnel; the current URL is in `docs/live.json`.
- **Last check:** mode ALPHA, light on, scene visible, no chessboard in view; `seam peak` about 4–21 depending on the scene.

## Current-used inventory

| Item | Where | State |
|---|---|---|
| Current bitstream | `current/bitstream/cam_720p_syncfix.sbit` | SHA-256 `A1823F8ED820E45F7F49EA034F5752981E9A2DD1A5C7061BA062EED1FBF7CA52` |
| Design-default H packet | `current/h_default/parameters.bin` | 97 B, SHA-256 `24246045C2D7B5FBD41188F777EB41742228B6AB4DDF1D86FE42F9370EDB868B`; **not calibrated** |
| Live server | `current/live_server/uvc_mjpeg_server.py` | DirectShow index 1, port 8090; default view full HDMI |
| Calibration/accept tools | `current/tools/` | `host_console.py`, `calibrate_stereo.py`, `accept_corners.py`, `capture_calib.py`, `stitch_golden.py`, `uvc_probe.py` |
| Chessboard | `current/chessboard/chessboard_9x6_22mm_A4.pdf` | A4 landscape, 9×6 inner corners, 22 mm, print at 100 %, 100 mm check ruler |
| Reference frame | `docs/preview.jpg` | fallback preview used by the public live page |

## Remaining / next improvements

**P0 — real H and H2/H3**

- Print the 9×6 chessboard at 100 %; bright even light; place it flat on the test wall so both cameras see it in the overlap.
- Capture raw LEFT_ONLY / RIGHT_ONLY images; compute corner H; load it through UART; keep the current `current/h_default` as fallback only.
- Run independent-pose `accept_corners`; switch to DP_2BAND and check seam/row alignment; replace the default H.
- Produce `calibration.json` and `accept_final.json` from the real-H run.

**P1 — acceptance evidence**

- End-to-end latency ≤100 ms: phone slow-motion with the real timer and HDMI in the same frame (do not use UVC for latency).
- 3-minute demo video; final 5-minute defense PPT; final submission package (real H, calibration, accept, video, final PPT).
- 10-minute on-site setup drill with the printed checklist.

**P2 — project completion**

- Four enhancement tasks (E1–E5 scope) if evidence can be produced; do not treat model-level results as real-camera results.
- Member2/member3 onboarding and independent work areas (unnamed until they claim).
- Stable public live link: replace the Quick Tunnel with a named tunnel/custom domain or a stable service; keep `docs/live.json` current.

**Known open issues**

- ALPHA/DP ghosting and seam are not acceptable; the current image is only a temporary display.
- H2/H3 are not accepted; no real-H calibration evidence yet.
- The Quick Tunnel URL changes when the tunnel restarts; the GitHub Pages link stays the same while `docs/live.json` is updated.
