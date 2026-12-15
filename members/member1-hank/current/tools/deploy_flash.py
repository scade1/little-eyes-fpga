#!/usr/bin/env python3
"""Persistent dual-QSPI X8 Flash deployment for MES2L676-100HP / PG2L100H.

VERIFIED WORKING FLOW (2026-12-15):
  .sbit -> two .sfc (cfg_gen_sfc -is_x8 TRUE -device_name W25Q128)
  -> JtagServer (cdt_js -port 65420)
  -> for each of the two QSPI chips:
       cfg_assign_file + cfg_program the 3V3 bridge bitstream (3V3_f1.sbit / 3V3_f2.sbit)
       cfg_jtag_flash_scan_device
       cfg_jtag_flash_assign_file <sfc>
       cfg_jtag_flash_erase / program / verify
  -> user power-cycles the board and the design boots from the two flashes.

Root cause of the long "No flash device detected / flash id 0xb4018 not supported":
the board actually carries XTX XT25F128F (JEDEC id 0x0B4018, 128 Mb) which is NOT
in PDS 2022.2's built-in flash table.  The CLI only reads the *canonical* user
flash list written by the GUI "Add Flash" wizard (family WINBOND / set W25Q,
device XT25F128F, id 0xB4018, 128 Mbits, user flag true).  A hand-written JSON
entry (any variant) is NOT accepted by the JtagServer lookup.  This script
therefore verifies (and, if missing, writes) that canonical
flash_list_usr_cd.cfl before programming.

Do not use the old SRAM-only deploy_final.ps1 as the final delivery.
Run with `py -3` so PowerShell execution policy does not block Python.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time

PDS_ROOT = pathlib.Path(r"F:\pango\PDS_2022.2-SP6.1")
PDS_BIN = PDS_ROOT / "bin"
DEFAULT_SBIT = pathlib.Path(
    r"F:\pango\projects\scut_pango_stitch_dot_lab\pds_prj\cam_720p_syncfix_build\generate_bitstream\stitch_system_board_top.sbit"
)
DEFAULT_WORK = pathlib.Path(r"F:\pango\tmp_docs\flash_notes")
DEFAULT_LICENSE = r"F:\pango\license\new_pds_84ba59a04d64.lic"
USER_CFL = PDS_ROOT / "arch" / "vendor" / "pango" / "arch" / "cdt" / "flash_list_usr_cd.cfl"
HELPER_DIR = PDS_ROOT / "arch" / "vendor" / "pango" / "arch" / "cdt" / "cfg_fpga_voltage_sbit" / "Logos2" / "PG2L100H"

# Canonical user flash entry produced by the GUI Add Flash wizard.
# (XTX XT25F128F, JEDEC id 0x0B4018, 128 Mb, user flash flag = true)
XTX_CFL = """{
    "WINBOND": {
        "W25Q": [
            [
                "XT25F128F",
                "0xB4018",
                "0x8000000",
                [
                    "3000",
                    "700",
                    "2000",
                    "150",
                    "1000000",
                    "200000",
                    true
                ],
                [
                    "SPI X1, 24-bit address",
                    "SPI X1, 32-bit address",
                    "SPI X2, 24-bit address",
                    "SPI X2, 32-bit address",
                    "SPI X4, 24-bit address",
                    "SPI X4, 32-bit address"
                ],
                true
            ]
        ]
    }
}
"""


def run(cmd, log_path=None, env=None):
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    out = (result.stdout or "") + (result.stderr or "")
    if log_path:
        pathlib.Path(log_path).write_text(out, encoding="utf-8", errors="replace")
    return result.returncode, out


def ensure_user_flash(work):
    """Make sure the JtagServer will recognise the XTX XT25F128F flash."""
    text = USER_CFL.read_text(encoding="utf-8", errors="replace") if USER_CFL.exists() else ""
    if "XT25F128F" in text and "B4018" in text.upper():
        print("[ok] user flash list already contains XT25F128F (id 0xB4018)")
        return
    backup = work / ("flash_list_usr_cd.cfl.bak_" + time.strftime("%Y%m%d_%H%M%S"))
    try:
        backup.write_text(text, encoding="utf-8")
    except Exception:
        pass
    USER_CFL.write_text(XTX_CFL, encoding="utf-8")
    print("[fix] wrote canonical XT25F128F user flash entry -> %s (backup %s)" % (USER_CFL, backup))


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
        env = dict(os.environ)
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


def build_program_tcl(sfc1, sfc2):
    h1 = (HELPER_DIR / "3V3_f1.sbit").as_posix()
    h2 = (HELPER_DIR / "3V3_f2.sbit").as_posix()
    s1 = sfc1.as_posix()
    s2 = sfc2.as_posix()
    return """cfg_connect -ip 127.0.0.1 -port 65420
cfg_set_cable_property -index 0 -freq 5Mhz
cfg_scan_chain
cfg_assign_file -d 0 -f {h1}
cfg_program -d 0
cfg_jtag_flash_scan_device -d 0
cfg_jtag_flash_assign_file -d 0 -f {s1}
cfg_jtag_flash_erase -d 0
cfg_jtag_flash_program -d 0
cfg_jtag_flash_verify -d 0
cfg_assign_file -d 0 -f {h2}
cfg_program -d 0
cfg_jtag_flash_scan_device -d 0
cfg_jtag_flash_assign_file -d 0 -f {s2}
cfg_jtag_flash_erase -d 0
cfg_jtag_flash_program -d 0
cfg_jtag_flash_verify -d 0
cfg_disconnect
exit
""".format(h1=h1, h2=h2, s1=s1, s2=s2)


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

    ensure_user_flash(args.work)
    sfc1, sfc2 = generate_sfc(args.sbit, args.work, args.device_name, args.skip_gen)
    print("SFC1:", sfc1, sfc1.stat().st_size)
    print("SFC2:", sfc2, sfc2.stat().st_size)

    program_tcl = args.work / "deploy_flash_program.tcl"
    text = build_program_tcl(sfc1, sfc2)
    program_tcl.write_text(text, encoding="ascii")
    print("TCL:", program_tcl)
    print(text)
    if args.dry_run:
        print("DRY RUN: no hardware action")
        return

    env = dict(os.environ)
    env["PANGO_LICENSE_FILE"] = DEFAULT_LICENSE
    js_log = args.work / "cdt_js_flash.log"
    js_err = args.work / "cdt_js_flash.err"
    with open(js_log, "w", encoding="utf-8", errors="replace") as fout, open(
        js_err, "w", encoding="utf-8", errors="replace"
    ) as ferr:
        js = subprocess.Popen(
            [str(PDS_BIN / "cdt_js.exe"), "-port", "65420"],
            cwd=str(PDS_BIN),
            stdout=fout,
            stderr=ferr,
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
    bad = ("cablelist is empty", "operation error", "e: configuration", "tcl execute warning",
           "e: flow-", "execute fail", "tcl command:")
    scans = out.count("Scan Outer SPI Flash] execute successfully")
    verifies = out.count("Verify Outer Flash] execute successfully")
    program_ok = "executing : cfg_jtag_flash_program -d 0 successfully" in low
    verify_ok = (verifies >= 2) and ("executing : cfg_jtag_flash_verify -d 0 successfully" in low)
    if code != 0 or any(k in low for k in bad) or scans < 2 or not program_ok or not verify_ok:
        raise SystemExit(
            "Flash program/verify did not succeed (exit %s; scans=%s; program_ok=%s; verify_ok=%s). See %s"
            % (code, scans, program_ok, verify_ok, log)
        )
    print("\nFLASH PROGRAMMED AND VERIFIED (both QSPI chips, SPI X8, 3V3).")
    print("NEXT: power-cycle the board (OFF >=5 s, then ON) and verify UART/HDMI/UVC.")
    print("Do NOT re-download SRAM before this power-cycle check.")


if __name__ == "__main__":
    main()
