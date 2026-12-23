# Little Eyes FPGA

**Stereo OV5640 real-time image stitching / fusion on MES2L676-BASE-V1.2 (PG2L100H).**

This is the public collaboration space for three members. Each member has an independent work area; each member may read the others' `progress.md`, but only edits their own folder.

## Public links

- **Live page (GitHub Pages):** https://scade1.github.io/little-eyes-fpga/
- **Repository:** https://github.com/scade1/little-eyes-fpga
- **Local live server (only Hank's PC):** http://127.0.0.1:8090/

The GitHub Pages page is the public landing page. It reads the current live endpoint from `live.json` (in the same `docs/` folder as the page). The live image is relayed from the local UVC/FPGA stream through a Cloudflare Quick Tunnel. The page works while Hank's PC, board and tunnel are running. A permanent URL would need a named tunnel with a domain (or another stable tunnel service); the Quick Tunnel URL can change after a restart, so update `live.json` with `scripts/publish_live_url.py`.

## How to join this project

1. **Get write access (invitation).** The repository owner opens
   https://github.com/scade1/little-eyes-fpga/settings/access
   → **Add people** → enter the invitee's GitHub username or email → role **Write** → **Send invitation**.
   The invitee accepts the invitation in GitHub notifications or email.
2. **Or contribute without an invitation:** fork the repository on GitHub, create a branch, and open a pull request.
3. **After joining:**
   - `git clone https://github.com/scade1/little-eyes-fpga.git`
   - Read [`members/README.md`](members/README.md), then claim your folder (`members/member2/` or `members/member3/`).
   - Edit only your own folder; keep your `progress.md` in the latest-only format; prefix commit messages with your folder name.
4. Current members: see the table below.

## Members

| Folder | Member | Status |
|---|---|---|
| `members/member1-hank/` | **Hank** | active |
| `members/member2/` | unnamed (reserved) | placeholder |
| `members/member3/` | unnamed (reserved) | placeholder |

- Latest status for member1: [`members/member1-hank/progress.md`](members/member1-hank/progress.md)
- Current-used inventory for member1: [`members/member1-hank/current/README.md`](members/member1-hank/current/README.md)
- Rules for all members: [`members/README.md`](members/README.md)
- Latest status, current-used items and remaining improvements use the **latest-only** format: no history of completed work.

## Repository layout

```text
members/
  member1-hank/        Hank's work area
    progress.md        latest status + remaining improvements only
    current/           files currently in use (bitstream, H parameter, live server, tools, chessboard)
    future/            remaining roadmap
  member2/             reserved work area (unnamed)
  member3/             reserved work area (unnamed)
docs/                  GitHub Pages (public live page, live.json, preview.jpg)
scripts/               live URL publish helper
```

## Flash persistence requirement (2026-12-15)

Every bitstream update must be persisted to the board's dual QSPI Flash (two 128 Mb QSPI flashes, SPI X8, 3.3 V bank), not just SRAM. Flow:

1. Build `.sbit`.
2. Generate the two X8 `.sfc` images with the PDS `cfg_gen_sfc` tool.
3. CDT Flash flow: scan device → erase → assign both `.sfc` → program → verify.
4. Power-cycle the board and verify UART/HDMI without reflashing SRAM.

Persistent deployment uses `py -3 algo\deploy_flash.py` (`deploy_flash.ps1` is a Windows backup; PowerShell execution policy may block `.ps1`). `algo/deploy_final.ps1` is **SRAM only** and is not a final delivery.

## Current snapshot (2026-12-23)

- **Board:** running the Flash self-boot image `cam_720p_full_ext_build` (dual QSPI Flash, programmed and self-boot verified on 2026-12-17; `.sbit` SHA-256 `D966834827470FBB17F02EEE5D4F713782E2BFB70D495FBE2EE7A046467CFF0E`, 3,791,112 bytes).
- **UART COM9 (115200 8N1):** live. Reports 720p60, `sys=RUN`, `src=CAM_OV5640`, 30 stereo pairs/s, `dp_ready=1`; UART control commands work (`mode=6` switched the overlay to `SEAM_VIZ`).
- **Live chain:** the local 8090 server is running and the Cloudflare Quick Tunnel URL is current in `docs/live.json`; GitHub Pages is reachable. **However the USB capture card currently receives an all-black 1280x720 frame (no HUD)** — the board-to-capture-card HDMI link is being checked, so the live page shows black until HDMI is restored.
- **Calibration / H:** the calibrated H packet (2026-12-15, chessboard 9x6, 22 mm) is not in Flash; after power-up the design-default H (`active_seq=0`) is active until the packet is sent again over UART. Acceptance artifacts H2/H3 are still to be produced.
- **Known open issue:** on clean scenes the dynamic DP seam works, but a foreground object such as a hand can still be cut by the seam in the overlap region. The `seamfix1..8` experiments were SRAM-only tests and are **not** flashed; the Flash image is still `cam_720p_full_ext_build`.
- **Remaining:** restore HDMI/UVC output, reload real H, finish hand-seam occlusion fallback + re-flash, acceptance evidence (H2/H3, end-to-end latency, demo video, final PPT), and onboarding member2/member3.
