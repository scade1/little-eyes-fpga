# Little Eyes FPGA

**Stereo OV5640 real-time image stitching / fusion on MES2L676-BASE-V1.2 (PG2L100H).**

This is the public collaboration space for three members. Each member has an independent work area; each member may read the others' `progress.md`, but only edits their own folder.

## Public links

- **Live page (GitHub Pages):** https://scade1.github.io/little-eyes-fpga/
- **Repository:** https://github.com/scade1/little-eyes-fpga
- **Local live server (only Hank's PC):** http://127.0.0.1:8090/

The GitHub Pages page is the public landing page. The live image is relayed from the local UVC/FPGA stream through a Cloudflare Quick Tunnel; the current tunnel URL is stored in `docs/live.json`. The page works while Hank's PC, board and tunnel are running. A permanent URL would need a named tunnel with a domain (or another stable tunnel service); the Quick Tunnel URL can change after a restart.

## Members

| Folder | Member | Status |
|---|---|---|
| `members/member1-hank/` | **Hank** | active |
| `members/member2/` | unnamed (reserved) | placeholder |
| `members/member3/` | unnamed (reserved) | placeholder |

- Latest status for member1: [`members/member1-hank/progress.md`](members/member1-hank/progress.md)
- Current state, current-used inventory and remaining improvements use the **latest-only** format: no history of completed work.
- Rules for all members: [`members/README.md`](members/README.md)

## Repository layout

```text
members/
  member1-hank/        Hank's work area
    progress.md        latest status + remaining improvements only
    current/           files currently in use (bitstream, H parameter, live server, tools, chessboard)
  member2/             reserved work area (unnamed)
  member3/             reserved work area (unnamed)
docs/                  GitHub Pages (public live page)
```

## Current snapshot (2026-12-15)

- Board: MES2L676-BASE-V1.2 + PG2L100H; Double_OV5640 on J2.
- Current mode: ALPHA (mode 3, LD0+LD1); sync=1, pairs/s=30, fault=0; HUD LCK, fps 60.
- Current H: design default (`DEFAULT_L/R`), not calibrated; ALPHA/DP still show ghosting; real H pending.
- Live: local 8090 server HTTP 200, full HDMI 1280×720, ~23.5 fps; public GitHub Pages + tunnel.
