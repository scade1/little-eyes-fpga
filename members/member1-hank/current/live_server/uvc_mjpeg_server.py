"""Live MJPEG web viewer for the board's HDMI capture card.

The board's HDMI OUT is connected to a USB UVC capture card ("USB Video").
This script keeps the capture open and serves it at http://127.0.0.1:8090/.
The main page shows the left-camera crop (KEY1 LEFT_ONLY mode occupies the
top-left 640x480 of the 1280x720 HDMI frame); the full HDMI output and a
single-frame snapshot are available as links.

This only displays the capture card on the PC; it is not part of the FPGA
pipeline and does not feed anything back to the board.

Usage:
    python uvc_mjpeg_server.py --index 1 --backend dshow --port 8090

On this PC the capture card is DirectShow index 1 (MSMF index 1 also works
sometimes, but MSMF can block forever in VideoCapture(); DirectShow opens
in about a second). DirectShow index 0 is the laptop camera.
"""
import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import cv2


class FrameStore:
    def __init__(self):
        self.cond = threading.Condition()
        self.frame = None
        self.seq = 0
        self.frames_seen = 0
        self.started = time.time()
        self.stop = threading.Event()


def capture_loop(cap, store):
    while not store.stop.is_set():
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.005)
            continue
        with store.cond:
            store.frame = frame
            store.seq += 1
            store.frames_seen += 1
            store.cond.notify_all()


def select_view(frame, view):
    if view == "full":
        return frame
    h, w = frame.shape[:2]
    return frame[0:min(480, h), 0:min(640, w)]


class Handler(BaseHTTPRequestHandler):
    server_version = "PangoUVC/1.0"

    def log_message(self, fmt, *args):
        # Keep the console readable while streaming.
        pass

    def _view(self, query):
        view = parse_qs(query).get("view", ["left"])[0]
        return view if view in ("left", "full") else "full"

    def _jpeg(self, frame, quality):
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
        return buf.tobytes() if ok else None

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        view = self._view(parsed.query)
        store = self.server.store
        quality = self.server.quality
        rate = self.server.rate

        if path in ("/", "/index.html"):
            html = f"""<!doctype html>
<html lang="zh"><head><meta charset="utf-8">
<title>小眼睛 FPGA 实时相机</title>
<style>
html,body {{ margin:0; height:100%; background:#0b0f14; color:#dbe5ef;
  font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }}
.wrap {{ padding:18px 22px; }}
h1 {{ margin:0 0 6px; font-size:22px; font-weight:600; }}
.sub {{ color:#8fa3b8; font-size:13px; margin-bottom:12px; }}
.cam {{ display:block; max-width:96vw; max-height:76vh; width:auto; height:auto;
  border:1px solid #263241; border-radius:8px; background:#000; }}
.links {{ margin-top:12px; font-size:13px; }}
.links a {{ color:#7ec8ff; margin-right:16px; text-decoration:none; }}
.links a:hover {{ text-decoration:underline; }}
.hint {{ margin-top:8px; color:#7d8fa2; font-size:12px; line-height:1.7; }}
</style></head><body><div class="wrap">
<h1>小眼睛 FPGA 实时相机</h1>
<div class="sub">板卡 HDMI OUT → USB 采集卡 → 浏览器实时 MJPEG（约 {int(rate)} fps）。
页面显示整机 HDMI 全画面（1280×720）；板卡模式以 HUD 为准（MOD:0 DP / 1 左 / 2 右 / 3 ALPHA 等）。
左眼 640×480 裁剪可用下方链接。</div>
<img class="cam" src="/stream?view=full" alt="实时相机画面">
<div class="links">
<a href="/stream?view=full" target="_blank">单独打开整机 HDMI 全画面</a>
<a href="/snapshot.jpg?view=full" target="_blank">查看当前整机帧</a>
<a href="/stream?view=left" target="_blank">单独打开左眼 640×480 裁剪</a>
</div>
<div class="hint">按板子 KEY1 循环模式：0=DP_2BAND，1=左图，2=右图，3=ALPHA，4=ALPHA_DP_SPLIT，
5=MASK，6=SEAM_VIZ；KEY3 开关 HUD。若页面黑屏，先确认采集卡已插好，再刷新本页；
当前板载 H 若不是真实标定，DP/ALPHA 可能发黑，先切 LEFT_ONLY/RIGHT_ONLY 看原始相机。</div>
</div></body></html>"""
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/health":
            with store.cond:
                seq = store.seq
                frame = store.frame
                seen = store.frames_seen
            elapsed = max(time.time() - store.started, 1e-6)
            body = json.dumps({
                "ok": frame is not None,
                "seq": seq,
                "frames_seen": seen,
                "capture_fps": round(seen / elapsed, 2),
                "frame_hw": list(frame.shape[:2]) if frame is not None else None,
                "views": ["left", "full"],
            }).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/snapshot.jpg":
            with store.cond:
                while store.frame is None and not store.stop.is_set():
                    store.cond.wait(0.5)
                frame = store.frame.copy() if store.frame is not None else None
            if frame is None:
                self.send_error(503, "no frame yet")
                return
            jpg = self._jpeg(select_view(frame, view), quality)
            if jpg is None:
                self.send_error(500, "jpeg encode failed")
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpg)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(jpg)
            return

        if path in ("/stream", "/stream.mjpg"):
            self.send_response(200)
            self.send_header("Content-Type",
                             "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                while not store.stop.is_set():
                    with store.cond:
                        while store.frame is None and not store.stop.is_set():
                            store.cond.wait(0.5)
                        frame = store.frame.copy() if store.frame is not None else None
                    if frame is None:
                        break
                    jpg = self._jpeg(select_view(frame, view), quality)
                    if jpg is None:
                        time.sleep(0.01)
                        continue
                    self.wfile.write(b"--frame\r\n")
                    self.wfile.write(b"Content-Type: image/jpeg\r\n")
                    self.wfile.write(
                        ("Content-Length: %d\r\n\r\n" % len(jpg)).encode("ascii"))
                    self.wfile.write(jpg)
                    self.wfile.write(b"\r\n")
                    self.wfile.flush()
                    time.sleep(1.0 / rate)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError,
                    OSError):
                pass
            return

        self.send_error(404, "not found")

    def do_POST(self):
        self.send_error(405, "method not allowed")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--index", type=int, default=1)
    ap.add_argument("--backend", choices=["msmf", "dshow"], default="dshow")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--fps", type=float, default=60.0)
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--rate", type=float, default=30.0,
                    help="Browser MJPEG stream rate (the capture itself is 60 fps)")
    ap.add_argument("--quality", type=int, default=80)
    args = ap.parse_args()

    backend = cv2.CAP_MSMF if args.backend == "msmf" else cv2.CAP_DSHOW
    cap = cv2.VideoCapture(args.index, backend)
    if not cap.isOpened():
        print(f"FAIL: cannot open capture index {args.index} ({args.backend})",
              flush=True)
        return 2
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    if args.fps > 0:
        cap.set(cv2.CAP_PROP_FPS, args.fps)
    print("opened", args.index, "requested", args.width, args.height,
          "actual", int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
          int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
          "fps", cap.get(cv2.CAP_PROP_FPS), flush=True)

    store = FrameStore()
    reader = threading.Thread(target=capture_loop, args=(cap, store), daemon=True)
    reader.start()

    server = ThreadingHTTPServer((args.bind, args.port), Handler)
    server.daemon_threads = True
    server.store = store
    server.rate = max(args.rate, 1.0)
    server.quality = max(1, min(100, args.quality))
    print(f"listening on http://{args.bind}:{args.port}/", flush=True)
    print("press Ctrl+C to stop", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        store.stop.set()
        server.shutdown()
        cap.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
