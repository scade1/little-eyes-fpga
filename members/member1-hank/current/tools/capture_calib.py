"""Capture one 640x480 camera frame for stereo calibration.

The board's HDMI output is shown on the live MJPEG server.  In LEFT_ONLY /
RIGHT_ONLY mode the selected camera occupies the top-left 640x480 of the
1280x720 HDMI frame.  This tool reads the board mode from the UART status
stream, refuses to capture unless the board is in the requested mode, then
downloads the 640x480 crop from the live server.

It needs both the USB-UART (COM9) and the local MJPEG server (default
http://127.0.0.1:8090/) to be available.  Turn the OSD HUD off with KEY3
before acquiring calibration images.

Examples:
    python capture_calib.py --expected left  --label 01 --out F:\\pango\\calib
    python capture_calib.py --expected right --label 01 --out F:\\pango\\calib
"""
import argparse
import sys
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import serial

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host_console import Telemetry  # noqa: E402


EXPECTED_MODE = {"left": "LEFT_ONLY", "right": "RIGHT_ONLY"}


def wait_for_mode(port, baud, expected, timeout):
    seen = None
    deadline = time.time() + timeout
    telemetry = Telemetry()
    with serial.Serial(port=port, baudrate=baud, timeout=0.25) as ser:
        while time.time() < deadline:
            for info in telemetry.feed(
                    ser.read(max(1, min(4096, ser.in_waiting)))):
                if info.get("kind") != "status":
                    continue
                seen = info.get("mode_name")
                if seen == expected:
                    return info
    return None if seen is None else (seen,)


def fetch_snapshot(server):
    url = server.rstrip("/") + "/snapshot.jpg?view=left"
    with urllib.request.urlopen(url, timeout=5) as response:
        data = response.read()
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise RuntimeError("snapshot decode failed")
    return frame


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--expected", choices=["left", "right"], required=True)
    ap.add_argument("--label", default=time.strftime("%m%d_%H%M%S"))
    ap.add_argument("--out", type=Path, default=Path(r"F:\pango\calib"))
    ap.add_argument("--port", default="COM9")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--server", default="http://127.0.0.1:8090")
    ap.add_argument("--mode-timeout", type=float, default=8.0)
    args = ap.parse_args()

    expected_mode = EXPECTED_MODE[args.expected]
    try:
        status = wait_for_mode(args.port, args.baud, expected_mode,
                               args.mode_timeout)
    except serial.SerialException as exc:
        print(f"UART open failed: {exc}; is the USB-UART connected?",
              file=sys.stderr)
        return 2
    if not isinstance(status, dict):
        got = "no status" if status is None else status[0]
        print(f"mode is {got}, expected {expected_mode}; press KEY1 to "
              f"switch, then retry", file=sys.stderr)
        return 3

    try:
        frame = fetch_snapshot(args.server)
    except Exception as exc:  # noqa: BLE001 - print a useful message
        print(f"snapshot failed: {exc}; is the live server running?",
              file=sys.stderr)
        return 4
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{args.expected}_{args.label}.png"
    cv2.imwrite(str(path), frame)
    mean = float(frame.mean())
    print(f"saved {path} shape={frame.shape} mean={mean:.1f} "
          f"mode={status.get('mode_name')} sync={status.get('sync_locked')}")
    if mean < 25:
        print("WARNING: image is dark; use a brighter white light for "
              "chessboard detection.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
