<#
  Build (và tuỳ chọn nạp) một sketch trong firmware/.
  Ví dụ:
    .\build.ps1 fw_hello              # chỉ build -> build\fw_hello\fw_hello.ino.uf2
    .\build.ps1 fw_hello -Upload      # build + nạp qua cổng COM của Pico (tự dò)
    .\build.ps1 fw_hello -Upload -Port COM7
  Nạp thủ công: giữ BOOTSEL khi cắm -> ổ RPI-RP2 -> chép file .uf2 vào.
#>
param(
  [Parameter(Mandatory = $true)][string]$Sketch,
  [switch]$Upload,
  [string]$Port = "",
  [string]$Fqbn = "rp2040:rp2040:rpipico"
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $here $Sketch
$out = Join-Path $here "build\$Sketch"
if (-not (Test-Path $src)) { throw "Không thấy sketch: $src" }

arduino-cli compile --fqbn $Fqbn --output-dir $out --warnings default $src
if ($LASTEXITCODE -ne 0) { throw "Build lỗi" }
Get-ChildItem $out -Filter *.uf2 | ForEach-Object { "UF2: $($_.FullName)" }

if ($Upload) {
  if (-not $Port) {
    # Pico (arduino-pico) có VID 2E8A
    $dev = Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPDeviceID -match 'VID_2E8A' -and $_.Name -match '\((COM\d+)\)' } | Select-Object -First 1
    if ($dev) { $Port = ([regex]'\((COM\d+)\)').Match($dev.Name).Groups[1].Value }
  }
  if (-not $Port) { throw "Không dò được cổng COM của Pico. Dùng -Port COMx hoặc nạp UF2 thủ công (BOOTSEL)." }
  "Nạp qua $Port ..."
  arduino-cli upload --fqbn $Fqbn -p $Port --input-dir $out $src
  if ($LASTEXITCODE -ne 0) { throw "Nạp lỗi" }
}
