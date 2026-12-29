@echo off
chcp 65001 >nul
if not exist "%~dp0install.ps1" goto lost
if not exist "%~dp0wizard.ps1" goto lost
if not exist "%~dp0labels.txt" goto lost
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Open
if errorlevel 1 pause
exit /b
:lost
echo.
echo  Спочатку розпакуй архів: натисни на нього правою кнопкою миші, "Видобути все".
echo  Потім відкрий нову папку й запусти 1-install.bat звідти.
echo.
echo  Unzip the archive first: right-click it and choose "Extract all".
echo  Then open the new folder and run 1-install.bat from there.
echo.
echo  Сначала распакуй архив: нажми на него правой кнопкой мыши, "Извлечь все".
echo  Потом открой новую папку и запусти 1-install.bat оттуда.
echo.
pause
