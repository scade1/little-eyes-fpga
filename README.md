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
    current/           files currently in use (bitstream, X8 flash images, H parameter, live server, tools, chessboard)
    future/            remaining roadmap
  member2/             reserved work area (unnamed)
  member3/             reserved work area (unnamed)
docs/                  GitHub Pages (public live page)
```

## Flash persistence requirement (2026-12-15)

Every bitstream update must be persisted to the board's dual QSPI Flash (two W25Q128JV, SPI X8, 3.3 V bank), not just SRAM. Flow:

1. Build `.sbit`.
2. `cfg_gen_sfc -is_x8 TRUE -device_name W25Q128 -fast_mode FALSE` 鈫?two `.sfc` files.
3. CDT `cfg_flash_scan_device` 鈫?erase 鈫?assign both `.sfc` 鈫?`cfg_flash_program` 鈫?`cfg_flash_verify`.
4. Power-cycle the board and verify UART/HDMI.

The current `algo/deploy_final.ps1` is SRAM-only; persistent deployment uses `py -3 algo\deploy_flash.py` (PowerShell `.ps1` may be blocked by execution policy). The dual-flash Tcl path needs its first real-board run and power-cycle verification.

## Current snapshot (2026-12-15)

- Board has **no running bitstream** after a power cycle; UART has 0 valid records, HDMI/UVC is all black.
- FTDI downloader is not enumerated; the X8 `.sfc` pair is ready; Flash programming is pending the downloader.
- Chessboard is printed and placed; real H, H2/H3 still pending.
- Local 8090, Cloudflare tunnel and GitHub Pages are healthy.

