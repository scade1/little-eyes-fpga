# Future improvements - Hank

Keep this aligned with `../progress.md`; it is the same latest-only roadmap.

## P0 - restore HDMI/UVC live chain

- Check board HDMI OUT → USB capture card cable/port; confirm the 8090 snapshot shows the stitched 1280x720 frame with HUD.
- Refresh `docs/live.json` after tunnel restarts.

## P0 - real H and H2/H3

- Re-send the 2026-12-15 chessboard H over UART; run independent-pose `accept_corners`; produce `calibration.json` and `accept_final.json`.
- Persist H in Flash so it survives power cycles.

## P0 - hand seam occlusion fallback

- Fix occlusion detection so a hand/foreground object forces single-view edge seam (82 or 1198) instead of DP cutting the hand.
- Re-test with hand-burst frames, flash and power-cycle verify.

## P1 - acceptance evidence

- End-to-end latency ≤100 ms via phone slow-motion, timer + HDMI in the same frame.
- 3-minute demonstration video; final 5-minute defense PPT; final submission package.
- 10-minute on-site setup drill.

## P2 - completion

- Remaining enhancement tasks with real-camera evidence (full-FOV OV5640 capture, disparity-guided seam, local disparity warp, E1 census upgrade).
- Member2/member3 onboarding; stable public live link (named tunnel / custom domain).

## Known open issues

- HDMI signal missing at the capture card (2026-12-23).
- Hand-seam occlusion fallback not triggering; seam cuts through hand.
- H volatile / back to default after power-up; H2/H3 not accepted.
- Quick Tunnel URL changes on restart; update `docs/live.json` with `scripts/publish_live_url.py`.
