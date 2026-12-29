# Доступ к окнам администратора: включить или выключить. Запускает сама программа, Windows при этом спрашивает разрешение.
param([string]$User = "", [switch]$Off)
$ErrorActionPreference = "Stop"
$task = "OtzovisAdmin"; $dest = Join-Path $env:ProgramFiles "Otzovis"; $exe = Join-Path $dest "OtzovisAdmin.exe"
$me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { exit 5 }
Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
Get-Process OtzovisAdmin -ErrorAction SilentlyContinue | Stop-Process -Force
Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
if ($Off) { Start-Sleep -Milliseconds 400; if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }; exit 0 }
# Сначала копия в защищённую папку, потом сборка из копии: после разрешения исходник уже никто не подменит
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $PSScriptRoot "helper.cs") (Join-Path $dest "helper.cs") -Force
Set-Content -Path (Join-Path $dest "home.txt") -Value (Split-Path $PSScriptRoot -Parent) -Encoding UTF8
$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$env:TEMP = $dest; $env:TMP = $dest
& $csc /nologo /target:winexe /optimize+ "/out:$exe" (Join-Path $dest "helper.cs") | Out-File (Join-Path $dest "build.txt") -Encoding UTF8
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $exe)) { exit 6 }
if (-not $User) { $User = [Security.Principal.WindowsIdentity]::GetCurrent().Name }
$sid = (New-Object Security.Principal.NTAccount($User)).Translate([Security.Principal.SecurityIdentifier]).Value
Register-ScheduledTask -TaskName $task -Force -Description "Otzovis: clicks and keys in administrator windows. Runs only when asked, quits after 15 idle minutes." `
    -Action (New-ScheduledTaskAction -Execute $exe) `
    -Principal (New-ScheduledTaskPrincipal -UserId $sid -LogonType Interactive -RunLevel Highest) `
    -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew) | Out-Null
# Запускать задание может этот пользователь без прав администратора, менять его - только администратор
$s = New-Object -ComObject Schedule.Service; $s.Connect()
$s.GetFolder("\").GetTask($task).SetSecurityDescriptor("D:P(A;;FA;;;BA)(A;;FA;;;SY)(A;;GRGX;;;$sid)", 0)
Start-ScheduledTask -TaskName $task
exit 0
