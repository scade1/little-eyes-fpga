# Future improvements - Hank

Keep this aligned with `../progress.md`; it is the same latest-only roadmap.

## P0 - flash seamfix9 and power-cycle verify

- Generate `.sfc` for the seamfix9 bitstream, program dual QSPI Flash via `py -3 algo\deploy_flash.py`, power-cycle and verify UART + HDMI without SRAM reload.
- Keep `cam_720p_full_ext_build` as rollback point until verified.

## P0 - real H and H2/H3

- Re-send the 2026-12-15 chessboard H over UART; run independent-pose `accept_corners`; produce `calibration.json` and `accept_final.json`.
- Persist H in Flash so it survives power cycles.

## P0 - hand seam occlusion fallback

- Make the occlusion detector actually trigger on a hand/foreground object (single-view edge seam 82 or 1198 instead of DP cutting the hand); re-test with hand-burst frames.

## P1 - acceptance evidence

- End-to-end latency ≤100 ms via phone slow-motion, timer + HDMI in the same frame.
- 3-minute demonstration video; final 5-minute defense PPT; final submission package.
- 10-minute on-site setup drill.

## P2 - completion

- Remaining enhancement tasks with real-camera evidence (full-FOV OV5640 capture, disparity-guided seam, local disparity warp, E1 census upgrade).
- Member2/member3 onboarding; stable public live link (named tunnel / custom domain).

## Known open issues

- Hand-seam occlusion fallback not firing reliably (visual pass on seamfix9 hand test, automated occlusion path unverified).
- H volatile / back to default after power-up; H2/H3 not accepted.
- Quick Tunnel URL changes on restart; update `docs/live.json` with `scripts/publish_live_url.py`.
- Capture card can latch "no signal"; restart the 8090 server after HDMI re-plug.
