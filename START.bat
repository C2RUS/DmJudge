@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0main.py" goto unzip
if exist "runtime\pythonw.exe" (
  start "" "runtime\pythonw.exe" "main.py"
  exit /b 0
)
if not exist ".venv\Scripts\pythonw.exe" goto none
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit /b 0

:unzip
echo.
echo  압축을 먼저 풀어 주세요.
echo  zip 파일을 오른쪽 클릭하고 [압축 풀기]를 누른 다음, 풀린 폴더에서 다시 켜 주세요.
echo.
pause
exit /b 1

:none
echo.
echo  아직 설치하지 않았어요. INSTALL.bat 을 먼저 더블클릭해 주세요.
echo.
pause
exit /b 1
