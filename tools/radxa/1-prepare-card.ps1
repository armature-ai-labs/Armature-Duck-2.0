# One-click card builder (Windows): invokes build-armbian-card.sh inside WSL to generate xxx-duck-card.img for Rufus.
# Usage: edit card.conf in this directory (Wi-Fi SSID/password), right-click this file -> "Run with PowerShell", select Armbian .img.xz.
# Requires WSL2 (run `wsl --install` in an elevated PowerShell and reboot once). No admin privileges needed here.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
if ((Get-Content (Join-Path $PSScriptRoot 'card.conf') -Raw) -match 'YOUR_WIFI_SSID') { Write-Host 'Edit Wi-Fi SSID and password in card.conf first (or leave blank for public image mode)' -ForegroundColor Red; Read-Host 'Press Enter to exit'; exit 1 }
$dlg = New-Object System.Windows.Forms.OpenFileDialog
$dlg.Filter = 'Armbian Image (*.img.xz)|*.img.xz'; $dlg.Title = 'Select Armbian_26.2.1_Radxa-zero3_trixie_vendor_6.1.115_minimal.img.xz'
if ($dlg.ShowDialog() -ne 'OK') { exit }
function ToWsl($p) { '/mnt/' + $p.Substring(0,1).ToLower() + $p.Substring(2).Replace('\','/') }
$distro = ((wsl -l -q) -replace "`0", '' | Where-Object { $_ -and $_ -notlike 'docker-desktop*' } | Select-Object -First 1)
if (-not $distro) { Write-Host 'No Linux distro found in WSL: run `wsl --install` in an elevated PowerShell and reboot first' -ForegroundColor Red; Read-Host 'Press Enter to exit'; exit 1 }
$env:WSL_UTF8 = 1
wsl -d $distro.Trim() -u root -- bash (ToWsl (Join-Path $PSScriptRoot 'build-armbian-card.sh')) (ToWsl $dlg.FileName) (ToWsl (Join-Path $PSScriptRoot 'card.conf'))
if ($LASTEXITCODE -eq 0) { Write-Host "`nDone. Select the generated -duck-card.img in Rufus to flash." -ForegroundColor Green } else { Write-Host "`nFailed. Check the output above for details." -ForegroundColor Red }
Read-Host 'Press Enter to exit'
