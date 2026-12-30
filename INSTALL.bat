@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0install.ps1" goto unzip
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 pause
exit /b

:unzip
echo.
echo  압축을 먼저 풀어 주세요.
echo  zip 파일을 오른쪽 클릭하고 [압축 풀기]를 누른 다음, 풀린 폴더에서 다시 켜 주세요.
echo  Please extract the zip file first, then run this again from the extracted folder.
echo.
pause
exit /b 1
