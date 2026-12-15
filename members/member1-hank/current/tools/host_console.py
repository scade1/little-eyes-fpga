"""PC Host Console for SCUT Pango Stitch FPGA (UART 21B status decoder, 97B calibration loader & HDMI SBS test generator)."""

import argparse
from pathlib import Path
import json
import struct
import time
from functools import reduce
from operator import xor

import cv2
import numpy as np

from calibrate_stereo import packet, unpacket, display_maps
from gen_synth_stereo import make_pair
from stitch_golden import save_rgb

STATUS_HEADER = b"\xa5\x5a\x53\x10"
STATUS_LEN = 21

PAIR_HEADER = b"\xa5\x5a\x54\x10"
QUALITY_HEADER = b"\xa5\x5a\x55\x10"
SYS_STATES = dict(enumerate(("RESET","WAIT_PLL","DDR_INIT","HDMI_INIT","SRC_INIT","RUN","RECAL","FAULT")))
RECAL_STATES = dict(enumerate(("IDLE","SEND_REQ","WAIT_MATRIX","COMMIT_WAIT")))
SRC_NAMES = dict(enumerate(("SYNTH_PAT","HDMI_SBS","CAM_OV5640","RESERVED")))
MODE_NAMES = dict(enumerate(("DP_2BAND","LEFT_ONLY","RIGHT_ONLY","ALPHA","ALPHA_DP_SPLIT","MASK","SEAM_VIZ","RESERVED")))


def record(header, payload):
    if len(payload) != 16:
        raise ValueError("expected a 16-byte telemetry payload")
    return header + payload + bytes((reduce(xor, header[2:] + payload),))


def decode_pair_frame(raw: bytes) -> dict:
    """DDR clock is 125 MHz. Frame-start skew is right minus left."""
    if (len(raw)!=STATUS_LEN or raw[:4]!=PAIR_HEADER
            or record(PAIR_HEADER, raw[4:20])!=raw):
        raise ValueError("stereo frame header/length/XOR")
    rate,flags,rejects,errors,drops,repeats,skew,latency=struct.unpack(">BBHHHHhI",raw[4:20])
    return dict(kind="stereo",pair_fps=rate, cameras=bool(flags&128),
                configured=bool(flags&64), init_error=bool(flags&32),
                capture_fault=(flags>>3)&3, bad_pair=bool(flags&4), timeout=bool(flags&2),
                rejects=rejects, capture_errors=errors, overwritten=drops, repeats=repeats,
                skew_ticks=skew, skew_us=skew/125, skew_saturated=skew in (-32768,32767),
                latency_ticks=latency if flags&1 else None,
                latency_ms=latency/125000 if flags&1 else None)


def decode_quality_frame(raw: bytes) -> dict:
    if (len(raw)!=STATUS_LEN or raw[:4]!=QUALITY_HEADER
            or record(QUALITY_HEADER, raw[4:20])!=raw):
        raise ValueError("quality frame header/length/XOR")
    version,peak,rows,period,skew,nl,nr,timeouts,rejected=struct.unpack(">BBHHiHHBB",raw[4:20])
    if version!=1:
        raise ValueError("unknown quality version")
    debug=(rows>>12)&0xF
    rows&=0xFFF
    return dict(kind="quality",flat_peak=peak if rows else None,flat_rows=rows,
                line_ticks=period or None,line_us=period/125 if period else None,
                pixel_skew_ticks=skew,pixel_skew_us=skew/125,
                left_vs=nl,right_vs=nr,recal_timeouts=timeouts,recal_rejects=rejected,
                sync_locked_dbg=(debug>>3)&1, bad_pix_dbg=(debug>>2)&1,
                sync_bad_line=(debug>>1)&1, sync_diff_zero=debug&1)


class Telemetry:
    """Accept arbitrary serial read sizes. Resync after noise, a truncated or invalid frame."""
    def __init__(self):
        self.buf=bytearray()
        self.corrupt=0

    def feed(self,chunk):
        self.buf.extend(chunk)
        while len(self.buf)>=STATUS_LEN:
            idx=self.buf.find(STATUS_HEADER[:2])
            if idx<0:
                del self.buf[:-1]
                break
            if idx:
                del self.buf[:idx]
            if len(self.buf)<STATUS_LEN:
                break
            raw=bytes(self.buf[:STATUS_LEN])
            try:
                decoder={PAIR_HEADER:decode_pair_frame,QUALITY_HEADER:decode_quality_frame}
                info=decoder.get(raw[:4],decode_status_frame)(raw)
            except ValueError:
                self.corrupt+=1
                del self.buf[:1]
                continue
            del self.buf[:STATUS_LEN]
            yield info


def encode_status_frame(
    fps=60,
    seam_peak=4,
    seam_rows=480,
    invalid_px=0,
    gain_r_q4_8=0x100,
    gain_g_q4_8=0x100,
    gain_b_q4_8=0x100,
    sync_locked=1,
    sync_err=0,
    sync_tout=0,
    wl_under=0,
    wr_under=0,
    mat_reject=0,
    mode=0,
    dp_ready=1,
    dp_err=0,
    l_new_rdy=1,
    sys_state=5,
    recal_state=0,
    active_src=1,
    fault_code=0,
    recal_ok_cnt=0,
    active_seq=0,
    reserved=0x14,
):
    """Pack bitfields matching stitch_system_core.v pixel_stats[119:0] & uart_status 21B wire format."""
    stats = (
        ((seam_peak & 0xFF) << 112)
        | ((seam_rows & 0xFFF) << 100)
        | ((invalid_px & 0x3FFFFF) << 78)
        | ((gain_r_q4_8 & 0xFFF) << 66)
        | ((gain_g_q4_8 & 0xFFF) << 54)
        | ((gain_b_q4_8 & 0xFFF) << 42)
        | ((sync_locked & 0x1) << 41)
        | ((sync_err & 0x1) << 40)
        | ((sync_tout & 0x1) << 39)
        | ((wl_under & 0x1) << 38)
        | ((wr_under & 0x1) << 37)
        | ((mat_reject & 0x1) << 36)
        | ((mode & 0x7) << 33)
        | ((dp_ready & 0x1) << 32)
        | ((dp_err & 0x1) << 31)
        | ((l_new_rdy & 0x1) << 30)
        | ((sys_state & 0x7) << 27)
        | ((recal_state & 0x3) << 25)
        | ((active_src & 0x3) << 23)
        | ((fault_code & 0xF) << 19)
        | ((recal_ok_cnt & 0xF) << 15)
        | ((active_seq & 0xF) << 11)
        | ((active_seq & 0xF0) << 3) | (reserved & 0x7F)
    )
    snap = ((fps & 0xFF) << 120) | stats
    payload = snap.to_bytes(16, "big")
    return record(STATUS_HEADER,payload)


def decode_status_frame(raw: bytes) -> dict:
    """Validate and unpack one 21-byte uart_status telemetry frame."""
    if len(raw) != STATUS_LEN:
        raise ValueError(f"expected {STATUS_LEN} bytes, got {len(raw)}")
    if raw[:4] != STATUS_HEADER:
        raise ValueError(f"bad status header: {raw[:4].hex()}")
    chk = 0
    for b in raw[2:20]:
        chk ^= b
    if chk != raw[20]:
        raise ValueError(f"checksum mismatch: calc=0x{chk:02x} rx=0x{raw[20]:02x}")

    snap = int.from_bytes(raw[4:20], "big")
    fps = (snap >> 120) & 0xFF
    s = snap & ((1 << 120) - 1)
    gain_r_raw = (s >> 66) & 0xFFF
    gain_g_raw = (s >> 54) & 0xFFF
    gain_b_raw = (s >> 42) & 0xFFF
    sys_state = (s >> 27) & 0x7
    recal_state = (s >> 25) & 0x3
    active_src = (s >> 23) & 0x3
    mode = (s >> 33) & 0x7
    extended=(s & 0x3f)==0x14
    return dict(
        kind="status", output=("1080p" if s & 64 else "720p") if extended else None,
        fps=fps,
        seam_peak=(s >> 112) & 0xFF,
        seam_rows=(s >> 100) & 0xFFF,
        invalid_px=(s >> 78) & 0x3FFFFF,
        gain_r_raw=gain_r_raw,
        gain_g_raw=gain_g_raw,
        gain_b_raw=gain_b_raw,
        gain_rgb=[round(v / 256.0, 4) for v in (gain_r_raw, gain_g_raw, gain_b_raw)],
        sync_locked=(s >> 41) & 1,
        sync_err=(s >> 40) & 1,
        sync_tout=(s >> 39) & 1,
        wl_under=(s >> 38) & 1,
        wr_under=(s >> 37) & 1,
        mat_reject=(s >> 36) & 1,
        mode=mode,
        mode_name=MODE_NAMES.get(mode, f"M{mode}"),
        dp_ready=(s >> 32) & 1,
        dp_err=(s >> 31) & 1,
        l_new_rdy=(s >> 30) & 1,
        sys_state=sys_state,
        sys_name=SYS_STATES.get(sys_state, f"S{sys_state}"),
        recal_state=recal_state,
        recal_name=RECAL_STATES.get(recal_state, f"R{recal_state}"),
        active_src=active_src,
        src_name=SRC_NAMES.get(active_src, f"SRC{active_src}"),
        fault_code=(s >> 19) & 0xF,
        recal_ok_cnt=(s >> 15) & 0xF,
        active_seq=((s >> 11) & 0xF) | (((s >> 7) & 0xF) << 4 if extended else 0),
    )


def format_status(d: dict) -> str:
    if d["kind"]=="quality":
        peak="n/a" if not d["flat_rows"] else str(d["flat_peak"])
        return (f"flat_peak={peak} flat_rows={d['flat_rows']} line_us={d['line_us']} "
                f"first_pixel_skew_us={d['pixel_skew_us']:+.3f} "
                f"vs=({d['left_vs']},{d['right_vs']}) "
                f"recal_tout={d['recal_timeouts']} recal_rejects={d['recal_rejects']}")
    if d["kind"]=="stereo":
        age="n/a" if d["latency_ms"] is None else f"{d['latency_ms']:.3f} ms"
        return (f"pairs/s={d['pair_fps']} vs_skew={d['skew_us']:+.3f} us latency={age} "
                f"rejected={d['rejects']} capture_err={d['capture_errors']} "
                f"overwritten={d['overwritten']} repeated={d['repeats']} "
                f"timeout={int(d['timeout'])} init_err={int(d['init_error'])} "
                f"eye_fault={d['capture_fault']} bad_pair={int(d['bad_pair'])}")
    return (
        f"output={d['output']} fps={d['fps']} sys={d['sys_name']} src={d['src_name']} mode={d['mode_name']} "
        f"sync={d['sync_locked']}(err={d['sync_err']},tout={d['sync_tout']}) "
        f"dp_rdy={d['dp_ready']}(err={d['dp_err']},new={d['l_new_rdy']}) "
        f"under=({d['wl_under']},{d['wr_under']}) recal={d['recal_name']}(ok={d['recal_ok_cnt']},seq={d['active_seq']},rej={d['mat_reject']}) "
        f"fault={d['fault_code']} gains={d['gain_rgb']} seam=(peak={d['seam_peak']},rows={d['seam_rows']},inv={d['invalid_px']})"
    )


def run_self_test() -> None:
    fields = dict(
        fps=60,
        seam_peak=4,
        seam_rows=94,
        invalid_px=496,
        gain_r_q4_8=0x16B,
        gain_g_q4_8=0x1A2,
        gain_b_q4_8=0x1D9,
        sync_locked=1,
        sync_err=0,
        sync_tout=0,
        wl_under=0,
        wr_under=0,
        mat_reject=0,
        mode=0,
        dp_ready=1,
        dp_err=0,
        l_new_rdy=1,
        sys_state=5,
        recal_state=3,
        active_src=1,
        fault_code=0,
        recal_ok_cnt=5,
        active_seq=165,
    )
    frame = encode_status_frame(**fields)
    dec = decode_status_frame(frame)
    assert dec["fps"] == 60
    assert dec["seam_peak"] == 4 and dec["seam_rows"] == 94 and dec["invalid_px"] == 496
    assert (dec["gain_r_raw"], dec["gain_g_raw"], dec["gain_b_raw"]) == (0x16B, 0x1A2, 0x1D9)
    assert dec["sys_name"] == "RUN" and dec["recal_name"] == "COMMIT_WAIT"
    assert dec["recal_ok_cnt"] == 5 and dec["active_seq"] == 165

    bad_xor = bytearray(frame)
    bad_xor[-1] ^= 0xFF
    try:
        decode_status_frame(bytes(bad_xor))
        raise AssertionError("corrupted XOR frame must fail")
    except ValueError:
        pass

    pair = make_pair(640, 480, ev=-1.0, motion=True, frame=0)
    pkt = packet([pair.inv_l, pair.inv_r], sequence=7)
    assert len(pkt) == 97
    seq, mats = unpacket(pkt)
    assert seq == 7 and mats.shape == (2, 3, 3)
    inv_r_norm = pair.inv_r / pair.inv_r[2, 2]
    assert np.max(np.abs(mats[0] - pair.inv_l)) < 1e-6
    assert np.max(np.abs(mats[1] - inv_r_norm)) < 1e-6

    bad_crc = bytearray(pkt)
    bad_crc[10] ^= 0x01
    try:
        unpacket(bytes(bad_crc))
        raise AssertionError("corrupted CRC packet must fail")
    except ValueError:
        pass
    print("SELF_TEST PASS: 21B status frame + XOR reject + 97B Q16.24 packet + CRC reject verified")
    print("  decoded sample:", format_status(dec))


    stereo=record(PAIR_HEADER,struct.pack(">BBHHHHhI",30,0xc1,4,2,5,9,-231,2250000))
    t=Telemetry()
    sample=b"noise"+frame[:10]+frame+bytes(bad_xor)+stereo+frame
    decoded=[]
    for i in range(0,len(sample),3):
        decoded.extend(t.feed(sample[i:i+3]))
    assert [d['kind'] for d in decoded]==['status','stereo','status']
    assert t.corrupt==2 and decoded[1]['latency_ms']==18 and decoded[1]['skew_ticks']==-231
    assert decoded[0]['active_seq']==165 and decoded[0]['sys_name']=='RUN'
    assert decoded[0]['src_name']=='HDMI_SBS' and decoded[0]['mode_name']=='DP_2BAND'
    assert decode_pair_frame(record(PAIR_HEADER,bytes(16)))['latency_ms'] is None
    empty=record(QUALITY_HEADER,struct.pack(">BBHHiHHBB",1,0,0,5631,-117,3,3,0,1))
    q=decode_quality_frame(empty)
    assert q['flat_peak'] is None and q['pixel_skew_ticks']==-117 and q['left_vs']==q['right_vs']==3
    print("PASS Telemetry noise, split reads, signed skew, full sequence ID and invalid latency")


def generate_sbs_bundle(out_dir: Path, output='720p', kind='texture') -> None:
    """Two uncombined feeds. Display the whole 1280x720 raster at 1:1 and 60 Hz."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pair=make_pair(640,480,ev=-1.5,angle=.65,seed=2026,motion=(kind=='texture'),
                   frame=0,kind=kind,aligned=(kind=='ramp'))
    joined=np.hstack([pair.left,pair.right])
    raster=np.zeros((720,1280,3),np.uint8)
    raster[:480]=joined
    save_rgb(out_dir/"sbs_1280x480.png",joined)
    save_rgb(out_dir/"hdmi_1280x720.png",raster)
    save_rgb(out_dir/"left.png",pair.left)
    save_rgb(out_dir/"right.png",pair.right)
    for mode in ("720p","1080p"):
        mats=display_maps(np.linalg.inv(pair.inv_r),mode)
        pkt=packet(mats,sequence=1 if mode=='720p' else 2)
        (out_dir/f"calib_{mode}.bin").write_bytes(pkt)
        (out_dir/f"calib_{mode}.hex").write_text("".join(f"{x:02x}\n" for x in pkt),encoding="ascii")
        if mode==output:
            (out_dir/"calib.bin").write_bytes(pkt)
            (out_dir/"calib.hex").write_text("".join(f"{x:02x}\n" for x in pkt),encoding="ascii")
            print(f"PASS {out_dir} HDMI 1280x720 (top-left 1280x480 SBS), output={mode}, packet={len(pkt)} B")


def emit(info, as_json):
    print(json.dumps(info,ensure_ascii=False) if as_json else format_status(info),flush=True)


def run_serial_console(port, baud, send_pkt=None, max_frames=0, as_json=False, timeout=0):
    import serial
    pkt=send_pkt.read_bytes() if send_pkt else None
    if pkt:
        seq,matrices=unpacket(pkt)
        if not np.all(matrices[:,2,2] == 1):
            raise ValueError("the FPGA requires H[2,2] = 1 in both maps")
    elif pkt is not None:
        raise ValueError("empty calibration file")
    t=Telemetry()
    count=0
    start=time.monotonic()
    with serial.Serial(port=port,baudrate=baud,timeout=.25,write_timeout=1) as ser:
        if pkt:
            if ser.write(pkt)!=len(pkt):
                raise OSError("partial calibration write")
            ser.flush()
        while True:
            for info in t.feed(ser.read(max(1,min(4096,ser.in_waiting)))):
                emit(info,as_json)
                count+=1
                if max_frames and count>=max_frames:
                    return
            if timeout and time.monotonic()-start>=timeout:
                raise TimeoutError(f"{count} valid records, {t.corrupt} malformed records")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--gen-sbs",type=Path,help="Generate two sensor views in a native 1280x720 HDMI frame")
    p.add_argument("--output",choices=("720p","1080p"),default="720p")
    p.add_argument("--kind",choices=("texture","ramp","fiducial"),default="texture")
    p.add_argument("--port",help="UART COM port")
    p.add_argument("--baud",type=int,default=115200)
    p.add_argument("--send-pkt",type=Path,help="97-byte packet, requires --port")
    p.add_argument("--count",type=int,default=0,help="Valid record count, 0 for continuous")
    p.add_argument("--timeout",type=float,default=0,help="Overall serial time limit in seconds, 0 for continuous")
    p.add_argument("--decode-hex",type=Path,help="Read a ModelSim byte dump instead of UART")
    p.add_argument("--jsonl",action="store_true")
    args=p.parse_args()
    if args.send_pkt and not args.port:
        p.error("--send-pkt requires --port")
    if not any((args.self_test,args.gen_sbs,args.decode_hex,args.port)):
        p.print_help()
        return
    if args.self_test:
        run_self_test()
    if args.gen_sbs:
        generate_sbs_bundle(args.gen_sbs,args.output,args.kind)
    if args.decode_hex:
        t=Telemetry()
        stream=bytes.fromhex(args.decode_hex.read_text(encoding="ascii"))
        records=list(t.feed(stream))
        if not records or t.corrupt or len(stream)!=len(records)*STATUS_LEN:
            raise ValueError("missing, incomplete or corrupt telemetry")
        for info in records:
            emit(info,args.jsonl)
    if args.port:
        run_serial_console(args.port,args.baud,args.send_pkt,args.count,args.jsonl,args.timeout)


if __name__ == "__main__":
    main()
