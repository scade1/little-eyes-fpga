# Future improvements — Hank

Keep this aligned with `../progress.md`; it is the same latest-only roadmap.

## P0 — real H and H2/H3

- Print the 9×6, 22 mm chessboard at 100 %; bright flat placement; raw LEFT_ONLY/RIGHT_ONLY captures.
- Corner H → UART load → independent-pose `accept_corners` → DP_2BAND seam/row alignment.
- Produce `calibration.json` and `accept_final.json`; replace the design-default H.

## P1 — acceptance evidence

- End-to-end latency ≤100 ms via phone slow-motion, timer + HDMI in the same frame.
- 3-minute demonstration video; final 5-minute defense PPT; final submission package.
- 10-minute on-site setup drill.

## P2 — completion

- Four enhancement tasks with real-camera evidence (not only model-level).
- Member2/member3 onboarding; stable public live link (Named Tunnel/custom domain or another stable service).

## Known open issues

- ALPHA/DP ghosting; default H is not calibrated; H2/H3 not accepted.
- Quick Tunnel URL changes on restart; update `docs/live.json` with `scripts/publish_live_url.py`.
