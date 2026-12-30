# Ставит всё в эту папку. Без -Open и -Ask ничего не спрашивает. -Open - так запускает 1-install.bat: открыть окно установки (wizard.ps1) без чёрного терминала, окно само вызовет этот файл с выбранным. -Ask - спросить строками. Повторный запуск продолжает с места, где остановилось.
#   install.ps1 -Lang uk -Langs "uk,ru,en" -NoAutostart -Admin -Share
# Доступ к окнам администратора сначала выключен. -Admin - включить, Windows один раз спросит разрешение; -NoAdmin - выключить. Не названо ни то, ни другое - остаётся прежний выбор.
# Все надписи - на выбранном языке, из labels.txt. Язык не назван или неизвестен - украинский.
param([string]$Lang = "", [string]$Langs = "", [switch]$Languages, [switch]$NoAutostart, [switch]$AutoUpdate, [switch]$Admin, [switch]$NoAdmin, [switch]$Share, [switch]$Ask, [switch]$Open, [switch]$Window, [switch]$FromWindow, [switch]$Outside)
Set-Location -LiteralPath $PSScriptRoot
$env:UV_CACHE_DIR = "$PSScriptRoot\cache"
$env:UV_PYTHON_INSTALL_DIR = "$PSScriptRoot\python"
$env:UV_TOOL_DIR = "$PSScriptRoot\tools"
$env:HF_HOME = "$PSScriptRoot\models\hf"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$uv = "$PSScriptRoot\uv\uv.exe"
$py = "$PSScriptRoot\venv\Scripts\python.exe"
. "$PSScriptRoot\wizard.ps1"
Read-Labels

if ($Window) { if (Open-Window) { exit 0 } else { exit 7 } }
if ($Open) {
    # Окно живёт в своём скрытом процессе, а этот терминал закрывается, как только оно появилось. Не появилось - спрашиваем здесь, строками
    Write-Host (Say "Открываю окно установки" (Windows-Lang)); if (In-Bubble) { Start-Process explorer.exe "`"$PSScriptRoot\1-install.bat`""; exit 0 }      # запустило приложение Claude: открываем через проводник, снаружи
    $p = Start-Process powershell "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Window" -PassThru -WindowStyle Hidden; [void]$p.Handle
    for ($i = 0; $i -lt 150 -and -not $p.HasExited; $i++) { $p.Refresh(); if ($p.MainWindowHandle -ne 0) { exit 0 }; Start-Sleep -Milliseconds 300 }
    if (-not $p.HasExited -or $p.ExitCode -eq 0) { exit 0 }
    $Ask = $true
}
if ($Ask) {
    $a = Ask-Four
    $Lang = $a.Lang; $Langs = $a.Langs -join ","; $NoAutostart = -not $a.Autostart; $Admin = $a.Admin; $NoAdmin = -not $a.Admin; $Share = $a.Share
}
if (-not $Outside -and -not $FromWindow -and -not $Ask -and (In-Bubble)) {      # ставит Claude из своего приложения
    $line = "-Outside" + $(if ($Lang -match "^[a-zA-Z]+$") { " -Lang $Lang" }) + $(if ($Langs -match "^[a-zA-Z, ]+$") { " -Langs `"$Langs`"" }) + (("Languages", "NoAutostart", "AutoUpdate", "Admin", "NoAdmin", "Share" | Where-Object { (Get-Variable $_ -ValueOnly) } | ForEach-Object { " -$_" }) -join "")
    $code = Run-Outside $line; if ($null -ne $code) { exit $code }
}
$NoAdmin = $NoAdmin -or -not ($Admin -or (Past).admin -eq $true)
$Lang = $Lang.Trim().ToLower()
if (-not $Lang) { try { $Lang = (Get-Content "$PSScriptRoot\me.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).lang } catch { } }
if ($script:Order -notcontains $Lang) { $Lang = "uk" }
if (-not $Langs) { $Langs = (Past).langs -join ","; if (-not $Langs) { $Langs = $Lang } }
function T([string]$key, $a = @()) { Say $key $Lang $a }
function Stop-Here([string]$what) { Write-Host (T "ОСТАНОВИЛОСЬ: {0}" @($what)) -ForegroundColor Red; exit 1 }
function Need-Space {
    # Язык не русский и не английский - нужна вторая модель речи, это ещё 1,2 ГБ и голоса
    $all = @($Lang) + @($Langs.ToLower() -split "[,\s]+" | Where-Object { $script:Order -contains $_ })
    if ($Languages -or @($all | Where-Object { $_ -notin "ru", "en" }).Count) { 8 } else { 6 }
}

Write-Host "[0/6] $(T 'Проверка компьютера')"
# Архив распаковали не до конца: лучше сказать сразу, чем упасть посередине
$list = try { (Get-Content "$PSScriptRoot\release.json" -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).files } catch { @("release.json") }
$lost = @($list | Where-Object { $f = Get-Item -LiteralPath (Join-Path $PSScriptRoot $_) -Force -ErrorAction SilentlyContinue; -not $f -or $f.Length -eq 0 })
if ($lost.Count) { Write-Host ("  " + (($lost | Select-Object -First 5) -join ", ")) -ForegroundColor DarkGray; Stop-Here (T "в папке не все файлы программы: архив распаковался не до конца. Распакуй его заново целиком и запусти установку снова") }
if (-not [Environment]::Is64BitOperatingSystem) { Stop-Here (T "нужна 64-битная Windows 10 или 11") }
$need = Need-Space
$disk = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($PSScriptRoot))
if ($disk.AvailableFreeSpace / 1GB -lt $need) { Stop-Here (T "нужно {0} ГБ свободного места на диске {1}" @($need, $disk.Name)) }
$ram = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB
if ($ram -lt 6 -and (Need-Space) -eq 8) { Write-Host (T "Для этого языка нужно не меньше 8 ГБ памяти, а здесь {0}. Поставлю, но понимать, скорее всего, буду только русский и английский" @([math]::Round($ram))) -ForegroundColor Yellow }
elseif ($ram -lt 7) { Write-Host (T "Мало оперативной памяти ({0} ГБ), может работать медленно" @([math]::Round($ram))) -ForegroundColor Yellow }
if (-not (Has-Claude)) {
    Write-Host (T "Ставлю Claude Code от Anthropic")
    try { & powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://claude.ai/install.ps1 | iex" | Out-Host } catch { Write-Host $_ -ForegroundColor DarkGray }
}
if (-not (Has-Claude)) {
    Write-Host (T "Claude Code не найден. Поставь его с {0}, войди в свой аккаунт и запусти установку снова" @("https://claude.com/claude-code")) -ForegroundColor Yellow
    Stop-Here (T "нет Claude Code")
}

Stop-Mine      # ставим поверх работающей копии: она держит свои файлы
Write-Host "[1/6] $(T 'Установщик Python и библиотек')"
if (-not (Test-Path $uv)) {
    $env:UV_UNMANAGED_INSTALL = "$PSScriptRoot\uv"
    try { Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression } catch { Write-Host $_ -ForegroundColor DarkGray }
}
if (-not (Test-Path $uv)) { Stop-Here (T "не скачался установщик uv, проверь интернет") }

Write-Host "[2/6] $(T 'Python и библиотеки')"
& $uv venv --python 3.12 --allow-existing venv
if ($LASTEXITCODE -eq 0) { & $uv pip install --python $py -r requirements.txt }
if ($LASTEXITCODE -ne 0) { Stop-Here (T "Python или библиотеки не поставились, проверь интернет и запусти установку ещё раз") }

Write-Host "[3/6] $(T 'Руки помощника (Windows MCP)')"
& $uv tool run --python 3.14 "windows-mcp@0.9.1" --help | Out-Null
if ($LASTEXITCODE -ne 0) { Stop-Here (T "Windows MCP не поставился, проверь интернет и запусти установку ещё раз") }

Write-Host "[4/6] $(T 'Сохраняю твой выбор')"
$me = @("setup_me.py", "--lang", $Lang, "--share", $(if ($Share) { "on" } else { "off" }), "--admin", $(if ($NoAdmin) { "off" } else { "on" }), $(if ($NoAutostart) { "--no-autostart" } else { "--autostart" }))
if ($Langs) { $me += @("--langs", $Langs) }
if ($AutoUpdate) { $me += "--auto-update" }
& $py @me
if ($LASTEXITCODE -ne 0) { Stop-Here (T "настройки не записались") }

Write-Host "[5/6] $(T 'Модели речи, это самое долгое')"
if ($Languages) { & $py fetch.py all } else { & $py fetch.py }
if ($LASTEXITCODE -eq 3) { Stop-Here (T "библиотеки распознавания речи не запустились. Антивирус мог их заблокировать: разреши папку программы и запусти установку ещё раз") }
if ($LASTEXITCODE -ne 0) { Stop-Here (T "модели речи не скачались. Запусти установку ещё раз, она продолжит с этого места") }
& $py update.py --base

Write-Host "[6/6] $(T 'Проверка')"
& $py check.py --quiet
$ok = $LASTEXITCODE
& $py autostart.py --shortcut
if ($LASTEXITCODE -ne 0) { Write-Host (T "Ярлык на рабочем столе не создался, запускай {0}" @("2-start.bat")) }
if (-not $NoAdmin -and -not $FromWindow -and -not (Admin-Ready)) {      # когда ставит окно, разрешение просит оно само
    Write-Host (T "Доступ к окнам администратора: нажми «Да» в окне Windows")
    try { (Start-Admin).WaitForExit() }
    catch { & $py setup_me.py --admin off | Out-Null; Write-Host (T "Доступ не включён. Включить можно потом голосом: «включи доступ администратора»") -ForegroundColor Yellow }      # нажали «Нет». Не собрался - останется включённым: программа поставит его сама, когда понадобится
}
if ($ok -eq 2) {                                            # всё работает, осталось войти в Claude. Открываем вход сами: команду claude в новом терминале Windows часто не находит
    Write-Host (T "УСТАНОВЛЕНО. Остался один шаг: войти в свой аккаунт Claude. Вход откроется в браузере. Войди и запускай ярлык «{0}» на рабочем столе" @((Own-Name $Lang))) -ForegroundColor Yellow
    if ($Ask) { try { Start-Process (Claude-Path) "auth login" } catch { } }
    exit 0
}
if ($ok -ne 0) { Stop-Here (T "проверка не прошла, подробности в check.txt") }
Write-Host (T "УСТАНОВЛЕНО. Запуск: ярлык «{0}» на рабочем столе или {1}. Потом скажи: «Клод, привет»" @((Own-Name $Lang), "2-start.bat")) -ForegroundColor Green
