# Hank - Latest Progress

**Updated:** 2026-12-23 18:25 (Asia/Shanghai)

**Public live page:** https://scade1.github.io/little-eyes-fpga/  
**Repository:** https://github.com/scade1/little-eyes-fpga  
**Defense intro (Chinese):** [docs/project-intro-defense.md](../../docs/project-intro-defense.md)

## Latest status

- **Board right now (SRAM):** `cam_720p_seamfix9_build` — built 2026-12-23 18:13, 3,791,112 bytes, SHA-256 `FD4A648EF25F5EA1EC7A9CCCD423655F96D73FCD5ED7E74E614AD79A44D8CBC0`, timing `All Constraints Met`, LUT 40% / FF 23% / DRM 79% / APM 38%. Loaded over JTAG (SRAM only).
- **Flash:** still `cam_720p_full_ext_build` — SHA-256 `D966834827470FBB17F02EEE5D4F713782E2BFB70D495FBE2EE7A046467CFF0E`, self-boot verified 2026-12-17. Persisting seamfix9 to Flash is the next step.
- **UART COM9 (115200 8N1):** alive. Telemetry 2026-12-23 18:20: 720p60, `sys=RUN`, `src=CAM_OV5640`, 30 stereo pairs/s, `dp_ready=1`, `sync_locked=1`, mode `DP_2BAND`.
- **HDMI / UVC / live chain:** restored. Root cause of the earlier black frame: the USB capture card had latched a "no signal" state after the HDMI cable/port was reconnected; restarting the local 8090 server re-opened the card and the 1280x720@60 stitched frame with HUD came back (snapshot mean ~53–56). GitHub Pages and the Cloudflare Quick Tunnel are reachable again.
- **seamfix9 fix (verified on board):** removed the horizontal bright line that crossed the top of a hand/arm. Root cause: in the two-band blend fallback path (used when the validity check fails, e.g. the left view's top ~39 rows are invalid/black), the fallback alpha used the full-overlap ramp instead of the seam, mixing black invalid rows with the right view. The fallback alpha is now a seam hard switch with an 8 px transition. On-board hand test: line gone (row-spike metric ≤3.8 vs 17–18 before).
- **Calibration / H:** real chessboard H was computed 2026-12-15 (9x6, 22 mm, display-layout remap) and successfully loaded via UART then (seq=3/4, row residual P95 0.32/0.14 px). H lives in SRAM only: after power-up the board falls back to the design-default H (`active_seq=0`) until the packet is re-sent. H2/H3 acceptance artifacts still pending.
- **Seam / hand:** on clean scenes the DP seam tracks the scene. In the seamfix9 hand test the seam stayed left of the hand and the frame looked intact, but the hand/foreground occlusion detector (`occl_flag` / `force_edge` edge lock) has never triggered reliably in an automated hand-burst on any build; do not treat that as solved.

## Current-used inventory

| Item | Where | State |
|---|---|---|
| Bitstream in Flash | `current/bitstream/cam_720p_full_ext.sbit` (repo copy) | Flash self-boot 2026-12-17; SHA-256 `D966834827470FBB17F02EEE5D4F713782E2BFB70D495FBE2EE7A046467CFF0E` |
| Bitstream in SRAM (test) | build dir `pds_prj/cam_720p_seamfix9_build/` on Hank's PC | SHA-256 `FD4A648EF25F5EA1EC7A9CCCD423655F96D73FCD5ED7E74E614AD79A44D8CBC0`; not yet in Flash |
| Flash deployment script | `current/tools/deploy_flash.py` | `py -3` entry; X8 `.sfc` generation + CDT Flash program/verify (worked 2026-12-15/17) |
| SRAM-only script | `current/tools/deploy_final.ps1` | SRAM only; not a final delivery |
| Default H packet | `current/h_default/parameters.bin` | 97 B design default (seq 0) — active after power-up |
| Real H packet | produced by `algo/calibrate_stereo.py` on Hank's PC | not in repo; must be re-sent over UART after power-up |
| Live server | `current/live_server/uvc_mjpeg_server.py` | local 8090 running; live 1280x720@60 after restart (2026-12-23 17:25) |
| Live URL | `docs/live.json` | `https://rom-ryan-slide-rouge.trycloudflare.com` |
| Chessboard | `current/chessboard/chessboard_9x6_22mm_A4.pdf` | printed and placed |
| Telemetry/control | `current/tools/host_console.py` | COM9 115200; status + `--cmd mode=/hud=/e1_start` |

## Remaining / next improvements

**P0 - flash seamfix9 and power-cycle verify**
- Regenerate `.sfc` for the seamfix9 bitstream, program dual QSPI Flash via `py -3 algo\deploy_flash.py`, power-cycle and verify UART + HDMI without SRAM reload.
- Keep `cam_720p_full_ext_build` as rollback point until the new build passes verification.

**P0 - reload calibrated H, produce H2/H3**
- Re-send the 2026-12-15 real H packet over UART (`accept_corners` on an independent pose → `accept_final.json`), then save `calibration.json`.
- Make H persistent (Flash parameter region, WP4) so it survives power cycles.

**P0 - hand seam occlusion fallback**
- Make the occlusion detector actually trigger on a hand/foreground object (single-view edge lock, seam → 82 or 1198; `occl_flag` not firing reliably yet). Re-test with hand-burst frames.

**P1 - acceptance evidence**
- End-to-end latency ≤100 ms measured by phone slow-motion; 3-minute demo video; final 5-minute defense PPT; final submission package; 10-minute on-site drill.

**P2 - completion**
- Remaining enhancement tasks with real-camera evidence (full-FOV OV5640 capture, disparity-guided seam, local disparity warp, E1 census upgrade); member2/member3 onboarding; stable public live link (named tunnel / custom domain).

## Known open issues

- H is volatile (SRAM only) and currently back to design default after power-up; H2/H3 not accepted.
- Hand-seam occlusion fallback not firing reliably; the hand test passed visually on seamfix9 but the automated occlusion path is unverified.
- Live chain depends on Hank's PC + UVC server + Cloudflare Quick Tunnel; if the capture card is re-plugged while the server holds the device open it may latch "no signal" — restart the 8090 server after HDMI re-plug.
- Real H, H2/H3 artifacts, end-to-end measurement, demo video and final PPT are not complete.
- Quick Tunnel URL changes on restart; update `docs/live.json` each time.
