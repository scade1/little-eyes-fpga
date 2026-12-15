#!/usr/bin/env python3
"""Persistent dual-QSPI X8 Flash deployment for MES2L676-100HP / PG2L100H.

Flow: .sbit -> two .sfc (cfg_gen_sfc, X8) -> CDT cfg_flash_* (scan, erase,
assign both, program, verify) -> user power-cycles the board.

The board has two W25Q128JV (or XT25BF128) QSPI flashes, 128 Mb each,
SPI X8, 3.3 V bank.  Do not use the old SRAM-only deploy_final.ps1 as the
final delivery.  Run this script with `py -3` so PowerShell execution policy
does not block it.
"""
import argparse
import pathlib
import subprocess
import sys
import time

PDS_BIN = pathlib.Path(r"F:\pango\PDS_2022.2-SP6.1\bin")
DEFAULT_SBIT = pathlib.Path(
    r"F:\pango\projects\scut_pango_stitch_dot_lab\pds_prj\cam_720p_syncfix_build\generate_bitstream\stitch_system_board_top.sbit"
)
DEFAULT_WORK = pathlib.Path(r"F:\pango\tmp_docs\flash_notes")
DEFAULT_LICENSE = r"F:\pango\license\new_pds_84ba59a04d64.lic"


def run(cmd, log_path=None, env=None):
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    out = (result.stdout or "") + (result.stderr or "")
    if log_path:
        pathlib.Path(log_path).write_text(out, encoding="utf-8", errors="replace")
    return result.returncode, out


def generate_sfc(sbit, work, device_name, skip):
    base = work / "cam_720p_syncfix_x8"
    sfc1 = pathlib.Path(str(base) + "_1.sfc")
    sfc2 = pathlib.Path(str(base) + "_2.sfc")
    if not skip or not sfc1.exists() or not sfc2.exists():
        tcl = work / "gen_sfc.tcl"
        tcl.write_text(
            "cfg_gen_sfc -sbit {} -sfc {}.sfc -device_name {} -is_x8 TRUE -fast_mode FALSE\n"
            "exit\n".format(str(sbit).replace("\\", "/"), str(base).replace("\\", "/"), device_name),
            encoding="ascii",
        )
        env = dict(**__import__("os").environ)
        env["PANGO_LICENSE_FILE"] = DEFAULT_LICENSE
        code, out = run(
            [str(PDS_BIN / "cdt_cfg_shell.exe"), "-file", str(tcl), "-work_dir", str(work)],
            work / "gen_sfc.log",
            env,
        )
        if code != 0 or not sfc1.exists() or not sfc2.exists():
            print(out[-3000:])
            raise SystemExit("SFC generation failed")
    return sfc1, sfc2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sbit", type=pathlib.Path, default=DEFAULT_SBIT)
    ap.add_argument("--work", type=pathlib.Path, default=DEFAULT_WORK)
    ap.add_argument("--device-name", default="W25Q128")
    ap.add_argument("--skip-gen", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    if not args.sbit.exists():
        raise SystemExit("Missing bitstream: %s" % args.sbit)

    sfc1, sfc2 = generate_sfc(args.sbit, args.work, args.device_name, args.skip_gen)
    print("SFC1:", sfc1, sfc1.stat().st_size)
    print("SFC2:", sfc2, sfc2.stat().st_size)

    program_tcl = args.work / "deploy_flash_program.tcl"
    text = """cfg_connect -ip 127.0.0.1 -port 65420
cfg_set_cable_property -index 0 -freq 5Mhz
cfg_scan_chain
cfg_flash_scan_device
cfg_flash_erase -mode 2
cfg_flash_assign_file -file {sfc1}
cfg_flash_assign_file -file {sfc2}
cfg_flash_program
cfg_flash_verify
cfg_disconnect
exit
""".format(
        sfc1=str(sfc1).replace("\\", "/"), sfc2=str(sfc2).replace("\\", "/")
    )
    program_tcl.write_text(text, encoding="ascii")
    print("TCL:", program_tcl)
    print(text)
    if args.dry_run:
        print("DRY RUN: no hardware action")
        return

    env = dict(**__import__("os").environ)
    env["PANGO_LICENSE_FILE"] = DEFAULT_LICENSE
    js_log = args.work / "cdt_js_flash.log"
    js_err = args.work / "cdt_js_flash.err"
    with open(js_log, "w", encoding="utf-8", errors="replace") as fout, open(
        js_err, "w", encoding="utf-8", errors="replace"
    ) as ferr:
        js = subprocess.Popen(
            [str(PDS_BIN / "cdt_js.exe"), "-port", "65420"],
            stdout=fout,
            stderr=ferr,
            creationflags=0x08000000,
        )
        time.sleep(3)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        log = args.work / ("deploy_flash_program_%s.log" % stamp)
        code, out = run(
            [str(PDS_BIN / "cdt_cfg_shell.exe"), "-file", str(program_tcl), "-work_dir", str(args.work)],
            log,
            env,
        )
        js.terminate()
        try:
            js.wait(timeout=5)
        except Exception:
            js.kill()
    print(out[-4000:])
    low = out.lower()
    bad = ("cablelist is empty", "operation error", "e: configuration", "tcl execute warning", "e: flow-")
    program_ok = "executing : cfg_flash_program successfully" in low
    verify_ok = "executing : cfg_flash_verify successfully" in low
    if code != 0 or any(k in low for k in bad) or not program_ok or not verify_ok:
        raise SystemExit(
            "Flash program/verify did not succeed (exit %s; program_ok=%s; verify_ok=%s). See %s"
            % (code, program_ok, verify_ok, log)
        )
    print("\nFLASH PROGRAMMED AND VERIFIED.")
    print("NEXT: power-cycle the board (OFF >=5 s, then ON) and verify UART/HDMI/UVC.")
    print("If the board does not boot from Flash, check the boot mode and the SPI X8 setting.")


if __name__ == "__main__":
    main()
