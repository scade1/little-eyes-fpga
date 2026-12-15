# Live tunnel scripts

## Local live server

```powershell
py -3 F:\pango\projects\scut_pango_stitch_dot_lab\algo\uvc_mjpeg_server.py --index 1 --backend dshow --port 8090
```

Local URL: http://127.0.0.1:8090/

## Quick tunnel

```powershell
F:\pango\tools\cloudflared.exe tunnel --url http://127.0.0.1:8090 --no-autoupdate
```

Copy the `https://*.trycloudflare.com` URL printed by cloudflared, then publish it:

```powershell
py -3 F:\pango\projects\little_eyes_fpga\scripts\publish_live_url.py https://YOUR-TUNNEL.trycloudflare.com
```

This updates `docs/live.json`, commits and pushes to GitHub. GitHub Pages picks it up after the next build.

## Why GitHub Pages alone is not enough

GitHub Pages can only host static files. It cannot receive the live MJPEG from the local board. The Pages site is the stable public landing page; the live image is relayed through the tunnel. The Quick Tunnel URL changes when the tunnel restarts. For a permanent live URL, use a Cloudflare Named Tunnel with a domain (or another stable tunnel service), then update `docs/live.json`.

The live source is only available while the board, the PC and the tunnel are running.
