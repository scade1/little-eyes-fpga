# Hank - Latest Progress

**Updated:** 2026-12-23 (Asia/Shanghai)

**Public live page:** https://scade1.github.io/little-eyes-fpga/  
**Repository:** https://github.com/scade1/little-eyes-fpga

## Latest status

- **Board right now:** running from the dual QSPI Flash image `cam_720p_full_ext_build`, self-boot verified on 2026-12-17 (`.sbit` SHA-256 `D966834827470FBB17F02EEE5D4F713782E2BFB70D495FBE2EE7A046467CFF0E`, 3,791,112 bytes). No SRAM reflash was needed after power-up.
- **UART COM9 (115200 8N1):** alive. Telemetry 2026-12-23: 720p60, `sys=RUN`, `src=CAM_OV5640`, 30 stereo pairs/s, `dp_ready=1`, `sync_locked=1`, skew 0.08 us, stereo latency ~49.6 ms. The 6-byte UART control commands work (`--cmd mode=6` switched to `SEAM_VIZ`, `seam_peak` 3 → 173).
- **HDMI / UVC:** local UVC server on port 8090 is running (1280x720@60 from the USB capture card). But the capture card currently delivers an all-black frame (mean ~10, max 44, no HUD text) → the board's HDMI signal is not reaching the capture card right now. HDMI cable / port / board output check is the current blocker for the public live page.
- **Tunnel / Pages:** Cloudflare Quick Tunnel current URL `https://rom-ryan-slide-rouge.trycloudflare.com` (stored in `docs/live.json`, 2026-12-23). GitHub Pages reachable; live page shows black image while HDMI is missing.
- **Bitstream baseline in Flash:** `cam_720p_full_ext_build` = full external-pack 720p60 build (E1 two-stage coarse-to-fine registration with auto-E1, E2/E3 2D two-band blend + dynamic DP seam, E4/E5 accelerators: DDR monitor, stereo census depth heatmap `mode=7`, motion overlay, ISP sharpen/histogram, scene HUD, 6B control + 21B ext telemetry). Timing met (`All Constraints Met`), LUT 40%, FF 22%, DRM 79%, APM 38%.
- **Calibration / H:** real chessboard H was computed 2026-12-15 (9x6, 22 mm, display-layout remap) and successfully loaded via UART then (seq=3/4, row residual P95 0.32/0.14 px). H lives in SRAM only: after the latest power-up the board is on the design-default H (`active_seq=0`) until the packet is re-sent. H2/H3 acceptance artifacts still pending.
- **Seam / hand issue (open):** on clean scenes the DP seam tracks the scene (seam ~578–626 in recent SRAM builds). However when a hand enters the overlap, the DP seam still prefers the dark low-gradient hand region and "cuts" it. `seamfix1..8` (adaptive threshold, occlusion detector, edge fallback, E1 auto-drift gating) were SRAM-only experiments and are not flashed; occlusion/edge fallback has not yet triggered reliably in hand tests (occl detector still not firing; see known issues).
- **SRAM-only experiments:** latest test builds `cam_720p_seamfix1..8_build` (2026-12-17 evening) — not persisted; do not treat as current.

## Current-used inventory

| Item | Where | State |
|---|---|---|
| Current bitstream (in Flash) | `current/bitstream/cam_720p_full_ext.sbit` (repo copy) | Flash self-boot 2026-12-17; SHA-256 `D966834827470FBB17F02EEE5D4F713782E2BFB70D495FBE2EE7A046467CFF0E` |
| Flash deployment script | `current/tools/deploy_flash.py` | `py -3` entry; X8 `.sfc` generation + CDT Flash program/verify (worked 2026-12-15/17) |
| SRAM-only script | `current/tools/deploy_final.ps1` | SRAM only; not a final delivery |
| Default H packet | `current/h_default/parameters.bin` | 97 B design default (seq 0) — active after power-up |
| Real H packet | produced by `algo/calibrate_stereo.py` on Hank's PC | not in repo; must be re-sent over UART after power-up |
| Live server | `current/live_server/uvc_mjpeg_server.py` | local 8090 running; capture card black until HDMI restored |
| Live URL | `docs/live.json` | `https://rom-ryan-slide-rouge.trycloudflare.com` |
| Chessboard | `current/chessboard/chessboard_9x6_22mm_A4.pdf` | printed and placed |
| Telemetry/control | `current/tools/host_console.py` | COM9 115200; status + `--cmd mode=/hud=/e1_start` |

## Remaining / next improvements

**P0 - restore HDMI/UVC live chain**
- Check the board HDMI OUT → USB capture card path (cable, port, board power/HDMI output). Confirm the 8090 snapshot shows the stitched 1280x720 frame with HUD.
- After HDMI is back, refresh `docs/live.json` with `scripts/publish_live_url.py` if the tunnel restarted.

**P0 - reload calibrated H, produce H2/H3**
- Re-send the 2026-12-15 real H packet over UART (`accept_corners` on an independent pose → `accept_final.json`), then save `calibration.json`.
- Make H persistent (Flash parameter region, WP4) so it survives power cycles.

**P0 - hand seam occlusion fallback**
- Fix the occlusion detector so a hand/foreground object triggers single-view edge lock (seam → 82 or 1198) instead of DP walking through the hand. Re-test with hand burst frames, then flash + power-cycle verify.
- Keep `cam_720p_full_ext_build` as the rollback point until the new build passes UART/HDMI/flash verification.

**P1 - acceptance evidence**
- End-to-end latency ≤100 ms measured by phone slow-motion; 3-minute demo video; final 5-minute defense PPT; final submission package; 10-minute on-site drill.

**P2 - completion**
- Remaining enhancement tasks with real-camera evidence (full-FOV OV5640, disparity-guided seam, etc.); member2/member3 onboarding; stable public live link (named tunnel / custom domain).

## Known open issues

- HDMI signal missing at the capture card (board UART alive, video black) — 2026-12-23.
- Hand-seam: occlusion fallback not triggering; seam cuts through hand in overlap region.
- H is volatile (SRAM only) and currently back to design default after power-up.
- Real H, H2/H3 artifacts, end-to-end measurement, demo video and final PPT are not complete.
- Quick Tunnel URL changes on restart; update `docs/live.json` each time.
