"""Open one UVC device with a chosen OpenCV backend and report the result.

Run this in a separate process with an external timeout; MSMF can block
inside VideoCapture() for a long time on some capture cards.
"""
import sys

import cv2


def main():
    backend_name = sys.argv[1] if len(sys.argv) > 1 else "msmf"
    idx = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    backend = cv2.CAP_MSMF if backend_name == "msmf" else cv2.CAP_DSHOW
    cap = cv2.VideoCapture(idx, backend)
    if not cap.isOpened():
        print(f"NOT_OPEN {backend_name} {idx}", flush=True)
        return 2
    print("OPENED", backend_name, idx,
          "size", int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
          int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
          "fps", cap.get(cv2.CAP_PROP_FPS), flush=True)
    for i in range(5):
        ok, frame = cap.read()
        if not ok:
            print("READ_FAIL", i, flush=True)
            continue
        print("FRAME", i, frame.shape, int(frame.mean()), flush=True)
    cap.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
