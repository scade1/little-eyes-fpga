"""Post-calibration H2/H3 acceptance helper for the real camera rig.

Uses a *held-out* chessboard pair (a different board position/orientation on
the same scene plane as the calibration board) and the H that was loaded into
the FPGA (calibration.json).  It does not estimate a new H for the row metric:
the point is to test the already-loaded mapping.

Checks reported:
  * row alignment of right->left mapped corners (sensor px and 720p output px)
  * overlap of the two views (source FOV, union, output canvas)
  * optional UART: active parameter sequence, mode, sync, seam peak / seam rows

The seam value is the FPGA's own stitch_metrics_monitor metric (the HUD PK /
seam telemetry); this script does not hide the fact that it is an internal
metric.  Use the test wall for visual confirmation.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calibrate_stereo import board_corners, transform, display_maps
from host_console import Telemetry


def read_uart(port, seconds=2.5):
    import serial
    t = Telemetry()
    latest = {}
    end = time.time() + seconds
    with serial.Serial(port=port, baudrate=115200, timeout=.25) as ser:
        while time.time() < end:
            for info in t.feed(ser.read(max(1, min(4096, ser.in_waiting)))):
                if info.get("kind") in ("status", "quality"):
                    latest[info["kind"]] = info
    return latest


def overlap_stats(maps, output):
    if output == "native":
        w, h = 640, 480
    elif output == "720p":
        w, h = 1280, 720
    elif output == "1080p":
        w, h = 1920, 1080
    else:
        raise ValueError("unknown output raster")
    yy, xx = np.mgrid[0:h, 0:w]
    xy = np.stack([xx.ravel(), yy.ravel()], -1).astype(np.float64)
    ml = transform(maps[0], xy)
    mr = transform(maps[1], xy)
    valid_l = (ml[:, 0] >= 0) & (ml[:, 0] < 640) & (ml[:, 1] >= 0) & (ml[:, 1] < 480)
    valid_r = (mr[:, 0] >= 0) & (mr[:, 0] < 640) & (mr[:, 1] >= 0) & (mr[:, 1] < 480)
    both = valid_l & valid_r
    union = valid_l | valid_r

    left_seen = np.zeros((480, 640), bool)
    right_seen = np.zeros((480, 640), bool)
    left_over = np.zeros((480, 640), bool)
    right_over = np.zeros((480, 640), bool)
    for mask, src, target, over in ((valid_l, ml, left_seen, left_over),
                                    (valid_r, mr, right_seen, right_over)):
        pix = np.floor(src[mask]).astype(int)
        inside = (pix[:, 0] >= 0) & (pix[:, 0] < 640) & (pix[:, 1] >= 0) & (pix[:, 1] < 480)
        target[pix[inside, 1], pix[inside, 0]] = True
        b = both[mask]
        pixb = np.floor(src[mask][b]).astype(int)
        insideb = (pixb[:, 0] >= 0) & (pixb[:, 0] < 640) & (pixb[:, 1] >= 0) & (pixb[:, 1] < 480)
        over[pixb[insideb, 1], pixb[insideb, 0]] = True

    l_over_pct = 100.0 * left_over.sum() / max(int(left_seen.sum()), 1)
    r_over_pct = 100.0 * right_over.sum() / max(int(right_seen.sum()), 1)
    return dict(
        fov_left_pct=float(l_over_pct),
        fov_right_pct=float(r_over_pct),
        fov_min_pct=float(min(l_over_pct, r_over_pct)),
        union_pct=float(100.0 * both.sum() / max(int(union.sum()), 1)),
        canvas_pct=float(100.0 * both.sum() / (w * h)),
        output_canvas=[w, h],
        left_seen_px=int(left_seen.sum()),
        right_seen_px=int(right_seen.sum()),
        overlap_px=int(both.sum()),
        union_px=int(union.sum()),
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--left", type=Path, required=True,
                    help="held-out left chessboard image (or sensor frame with board)")
    ap.add_argument("--right", type=Path, required=True)
    ap.add_argument("--calibration", type=Path, required=True,
                    help="calibration.json from the H loaded into the FPGA")
    ap.add_argument("--pattern", type=int, nargs=2, default=(9, 6))
    ap.add_argument("--port", default="", help="UART COM port for mode/seam/sequence")
    ap.add_argument("--out", type=Path, default=None, help="write JSON result")
    args = ap.parse_args()

    cal = json.loads(args.calibration.read_text(encoding="utf-8"))
    h_loaded = np.asarray(cal["right_to_left"], np.float64)
    h_loaded /= h_loaded[2, 2]
    output = cal.get("output", "native")
    sequence = int(cal.get("sequence", 0))
    left = cv2.imread(str(args.left), cv2.IMREAD_GRAYSCALE)
    right = cv2.imread(str(args.right), cv2.IMREAD_GRAYSCALE)
    if left is None or right is None:
        raise SystemExit("cannot read the held-out board images")
    if left.shape[:2] != right.shape[:2]:
        raise SystemExit("held-out pair size mismatch")
    cl = board_corners(left, tuple(args.pattern))
    cr = board_corners(right, tuple(args.pattern))
    if cl is None or cr is None:
        raise SystemExit("chessboard not found in both held-out images")
    if len(cl) != len(cr):
        raise SystemExit("corner count differs")
    if np.dot((cl[-1] - cl[0]).ravel(), (cr[-1] - cr[0]).ravel()) < 0:
        cr = cr[::-1].copy()
    delta = transform(h_loaded, cr) - cl
    err = np.linalg.norm(delta, axis=1)
    row = np.abs(delta[:, 1])
    maps = display_maps(h_loaded, output)
    scale = float(maps[0][0, 0])
    row_out = row / scale
    err_out = err / scale
    ov = overlap_stats(maps, output)

    uart = {}
    if args.port:
        try:
            uart = read_uart(args.port)
        except Exception as exc:  # noqa: BLE001
            print(f"UART read skipped: {exc}", file=sys.stderr)
    st = uart.get("status", {})
    q = uart.get("quality", {})
    active_seq = st.get("active_seq")
    mode = st.get("mode_name")
    seam_peak = st.get("seam_peak")
    seam_rows = st.get("seam_rows")
    flat_rows = q.get("flat_rows")

    checks = {
        "row_max_output_le_2px": bool(row_out.max() <= 2.0),
        "row_p95_output_le_2px": bool(np.percentile(row_out, 95) <= 2.0),
        "overlap_fov_min_ge_15pct": bool(ov["fov_min_pct"] >= 15.0),
    }
    if args.port:
        checks["active_sequence_matches"] = bool(active_seq == sequence)
        checks["parameter_reject_zero"] = bool(st.get("mat_reject", 0) == 0)
        if mode == "DP_2BAND":
            checks["seam_peak_le_5"] = bool(seam_peak is not None and seam_peak <= 5)
        else:
            checks["seam_peak_le_5"] = None
    else:
        checks["active_sequence_matches"] = None
        checks["parameter_reject_zero"] = None
        checks["seam_peak_le_5"] = None

    result = {
        "kind": "h2_h3_acceptance",
        "calibration": str(args.calibration),
        "heldout_left": str(args.left),
        "heldout_right": str(args.right),
        "output": output,
        "sequence_expected": sequence,
        "board_sequence": active_seq,
        "board_mode": mode,
        "corners": int(len(cl)),
        "row_sensor_px": dict(p95=float(np.percentile(row, 95)), max=float(row.max())),
        "row_output_px": dict(p95=float(np.percentile(row_out, 95)), max=float(row_out.max())),
        "reprojection_sensor_px": dict(p95=float(np.percentile(err, 95)), max=float(err.max())),
        "overlap": ov,
        "uart": {
            "sync_locked": st.get("sync_locked"),
            "seam_peak": seam_peak,
            "seam_rows": seam_rows,
            "flat_peak": q.get("flat_peak"),
            "flat_rows": flat_rows,
            "invalid_px": st.get("invalid_px"),
            "mat_reject": st.get("mat_reject"),
            "active_seq": active_seq,
        },
        "checks": checks,
        "notes": [
            "Use a board pose not used for calibration, on the same plane as the calibration board.",
            "row_output_px scales sensor row error by the 720p display map; the official <=2px is checked on both.",
            "seam_peak is the FPGA internal stitch_metrics_monitor metric (HUD PK), not an external lab measurement.",
            "Ghost/ablation remains a separate E3 visual test.",
        ],
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
