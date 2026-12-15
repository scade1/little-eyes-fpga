# Persistent Flash deployment for MES2L676-100HP / PG2L100H.
#
# Board: two W25Q128JV (or XT25BF128FSSIGU-W) QSPI flashes, 128 Mb each, dual flash SPI X8.
# Flow:
#   1) cfg_gen_sfc (offline) -sbit -> two .sfc files (-is_x8 TRUE)
#   2) CDT cfg_flash_scan_device -> erase -> assign both .sfc -> program -> verify
#   3) Power-cycle the board and verify UART/HDMI (not done by this script).
#
# The old deploy_final.ps1 only programs SRAM; use this script for persistent deployment.
param(
    [string]$Sbit = 'F:\pango\projects\scut_pango_stitch_dot_lab\pds_prj\cam_720p_syncfix_build\generate_bitstream\stitch_system_board_top.sbit',
    [string]$Work = 'F:\pango\tmp_docs\flash_notes',
    [string]$PdsBin = 'F:\pango\PDS_2022.2-SP6.1\bin',
    [string]$License = 'F:\pango\license\new_pds_84ba59a04d64.lic',
    [string]$DeviceName = 'W25Q128',
    [switch]$SkipGen,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Sbit)) { throw "Missing bitstream: $Sbit" }
$workDir = $Work
New-Item -ItemType Directory -Force -Path $workDir | Out-Null
$sfcBase = Join-Path $workDir 'cam_720p_syncfix_x8'
$sfc1 = "${sfcBase}_1.sfc"
$sfc2 = "${sfcBase}_2.sfc"

if (-not $SkipGen -or -not (Test-Path $sfc1) -or -not (Test-Path $sfc2)) {
    $genTcl = Join-Path $workDir 'deploy_flash_gen.tcl'
    $genText = @"
cfg_gen_sfc -sbit $($Sbit -replace '\\','/') -sfc $($sfcBase -replace '\\','/').sfc -device_name $DeviceName -is_x8 TRUE -fast_mode FALSE
exit
"@
    Set-Content -LiteralPath $genTcl -Value $genText -Encoding ASCII
    & (Join-Path $PdsBin 'cdt_cfg_shell.exe') -file $genTcl -work_dir $workDir |
        Out-Host
    if (-not (Test-Path $sfc1) -or -not (Test-Path $sfc2)) {
        throw "SFC generation failed: expected $sfc1 and $sfc2"
    }
}

$tcl = Join-Path $workDir 'deploy_flash_program.tcl'
$programText = @"
cfg_connect -ip 127.0.0.1 -port 65420
cfg_set_cable_property -index 0 -freq 5Mhz
cfg_scan_chain
cfg_flash_scan_device
cfg_flash_erase -mode 2
cfg_flash_assign_file -file $($sfc1 -replace '\\','/')
cfg_flash_assign_file -file $($sfc2 -replace '\\','/')
cfg_flash_program
cfg_flash_verify
cfg_disconnect
exit
"@
Set-Content -LiteralPath $tcl -Value $programText -Encoding ASCII

Write-Host "BITSTREAM : $Sbit"
Write-Host "SFC 1     : $sfc1"
Write-Host "SFC 2     : $sfc2"
Write-Host "DEVICE    : $DeviceName (dual QSPI, SPI X8)"
if ($DryRun) {
    Write-Host 'DRY RUN: no hardware action. Flash Tcl:'
    Write-Host $programText
    exit 0
}

$env:PANGO_LICENSE_FILE = $License
Get-Process cdt_js -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$jsLog = Join-Path $workDir "deploy_flash_cdt_js_$stamp.log"
$jsErr = Join-Path $workDir "deploy_flash_cdt_js_$stamp.err"
$js = Start-Process -FilePath (Join-Path $PdsBin 'cdt_js.exe') -ArgumentList '-port', '65420' -PassThru -WindowStyle Hidden -RedirectStandardOutput $jsLog -RedirectStandardError $jsErr
Start-Sleep -Seconds 3
$log = Join-Path $workDir "deploy_flash_program_$stamp.log"
& (Join-Path $PdsBin 'cdt_cfg_shell.exe') -file $tcl -work_dir $workDir 2>&1 |
    Out-File -Encoding utf8 $log
$exit = $LASTEXITCODE
if ($js -and -not $js.HasExited) { Stop-Process -Id $js.Id -Force -ErrorAction SilentlyContinue }
$text = Get-Content -LiteralPath $log -ErrorAction SilentlyContinue
$text | Select-Object -Last 30
if ($exit -ne 0 -or -not ($text | Select-String -Pattern 'successfully|verify|PASS|SUCCESS' -Quiet)) {
    throw "Flash programming/verification did not report success (exit $exit). See $log"
}
Write-Host ''
Write-Host 'FLASH PROGRAMMED AND VERIFIED.'
Write-Host 'NEXT: power-cycle the board (OFF >=5 s, then ON) and verify:'
Write-Host '  - UART COM9: src=CAM_OV5640, sync=1, pairs/s=30, fault=0'
Write-Host '  - HDMI/UVC: live image should return without re-flashing SRAM'
Write-Host '  - If power-cycle does not boot, check the FPGA boot mode / .sfc X8 configuration.'
