# Убрать программу из Windows: автозапуск, ярлык, помощник администратора. Чужую живую копию из другой папки не трогает. Саму папку удаляет человек.
Set-Location -LiteralPath $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
. "$PSScriptRoot\wizard.ps1"
Read-Labels
try { $Lang = (Get-Content "$PSScriptRoot\me.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).lang } catch { $Lang = Windows-Lang }
function T([string]$key, $a = @()) { Say $key $Lang $a }
$d = "$PSScriptRoot\"; $left = @()
Write-Host (T "Удаляю программу из Windows")
Stop-Mine
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"; $v = [string](Get-ItemProperty $run -ErrorAction SilentlyContinue).Otzovis
if ($v) { $other = if ($v -match '"([^"]+guard\.py)"') { $Matches[1] }; if (-not $other -or $other.StartsWith($d, "OrdinalIgnoreCase") -or -not (Test-Path -LiteralPath $other)) { Remove-ItemProperty $run Otzovis -ErrorAction SilentlyContinue; if ((Get-ItemProperty $run -ErrorAction SilentlyContinue).Otzovis) { $left += (T "автозапуск") } } }
$desk = [Environment]::GetFolderPath('Desktop'); $sh = New-Object -ComObject Shell.Application
foreach ($n in "Відгукнись", "Vidguknys", "Otzovis") {
    $l = "$desk\$n.lnk"; if (-not (Test-Path -LiteralPath $l)) { continue }
    $to = ""; try { $to = $sh.NameSpace($desk).ParseName("$n.lnk").GetLink.WorkingDirectory } catch { }
    if (-not $to -or "$to\".StartsWith($d, "OrdinalIgnoreCase") -or -not (Test-Path -LiteralPath $to)) { Remove-Item -LiteralPath $l -Force -ErrorAction SilentlyContinue }
}
$box = "$env:ProgramFiles\Otzovis"; $home_ = ""; try { $home_ = (Get-Content "$box\home.txt" -Raw -Encoding UTF8 -ErrorAction Stop).Trim() } catch { }
$task = { [bool](Get-ScheduledTask OtzovisAdmin -ErrorAction SilentlyContinue) }
if (((Test-Path $box) -or (& $task)) -and (-not $home_ -or $home_ -eq $PSScriptRoot -or -not (Test-Path -LiteralPath "$home_\main.py"))) {
    Write-Host (T "Убираю доступ к защищённым программам: нажми «Да» в окне Windows")
    try { Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\admin\install.ps1`" -Off" } catch { }
    if ((Test-Path $box) -or (& $task)) { $left += (T "доступ к защищённым программам") }
}
if ($left.Count) { Write-Host (T "Осталось: {0}. Запусти 3-uninstall.bat ещё раз и нажми «Да» в окне Windows" @($left -join ", ")) -ForegroundColor Yellow; exit 1 }
Write-Host (T "Готово, в Windows ничего не осталось. Теперь можно удалить папку {0}" @($PSScriptRoot)) -ForegroundColor Green
exit 0
