@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0main.py" goto unzip
if exist "runtime\pythonw.exe" (
  start "" "runtime\pythonw.exe" "main.py"
  exit /b 0
)
if not exist ".venv\Scripts\pythonw.exe" goto none
".venv\Scripts\python.exe" -c "" >nul 2>&1
if errorlevel 1 goto broken
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit /b 0

:unzip
echo.
echo  압축을 먼저 풀어 주세요.
echo  zip 파일을 오른쪽 클릭하고 [압축 풀기]를 누른 다음, 풀린 폴더에서 다시 켜 주세요.
echo  Please extract the zip file first, then run this again from the extracted folder.
echo.
pause
exit /b 1

:broken
echo.
echo  파이썬이 지워졌거나 폴더를 옮겨서 켤 수 없어요. INSTALL.bat 을 다시 더블클릭해 주세요.
echo  (설정과 기록은 그대로 남아요)
echo  Python was removed or the folder was moved. Double-click INSTALL.bat again. ^(Your settings and records stay^)
echo.
pause
exit /b 1

:none
echo.
echo  아직 설치하지 않았어요. INSTALL.bat 을 먼저 더블클릭해 주세요.
echo  Not set up yet. Double-click INSTALL.bat first.
echo.
pause
exit /b 1
