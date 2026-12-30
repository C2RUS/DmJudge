# 디맥냥이(DmJudge) 설치 스크립트 — INSTALL.bat 이 실행합니다.
# 하는 일: 파이썬 찾기(없으면 winget으로 설치) → 이 폴더 안에 전용 공간(.venv) → 부품 설치 → 바탕화면 바로가기 → 실행
$ErrorActionPreference = 'Continue'
try { $Host.UI.RawUI.WindowTitle = 'DmJudge 설치' } catch {}
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root
$env:PYTHONPATH = $env:PYTHONHOME = $null      # 다른 프로그램이 정해 둔 값이 있으면 엉뚱한 부품을 불러와 설치가 깨짐
$env:PIP_USER = '0'

# 윈도우가 한국어가 아니면 영어로 (표에 없는 글은 그대로)
$ko = (Get-UICulture).TwoLetterISOLanguageName -eq 'ko'
$EN = @{
    '   디맥냥이 (DmJudge) 설치' = '   DmJudge setup'
    '   디맥냥이 (DmJudge) OBS판 설치' = '   DmJudge OBS edition setup'
    '   디맥냥이 (DmJudge) 클린판 설치' = '   DmJudge Pure edition setup'
    '설치 실패: ' = 'Setup failed: '
    '이 창을 사진으로 찍어서 GitHub의 Issues에 올려 주시면 도와드릴게요.' = 'Take a picture of this window and post it on GitHub Issues, and we will help you.'
    '엔터를 누르면 창이 닫혀요' = 'Press Enter to close this window'
    '처음 한 번은 5~10분쯤 걸려요. 창을 끄지 말고 기다려 주세요.' = 'The first setup takes about 5 to 10 minutes. Please keep this window open.'
    '전용 공간(.venv)이 망가져 있어서 다시 만들게요.' = 'The private Python folder (.venv) is broken, so it will be made again.'
    '[1/4] 파이썬 찾는 중...' = '[1/4] Looking for Python...'
    '      쓸 수 있는 파이썬(3.10~3.14, 64비트)이 없어서 자동으로 설치할게요. (1~3분)' = '      No usable Python (3.10 to 3.14, 64-bit) was found, so it will be installed for you. (1 to 3 minutes)'
    '파이썬을 자동으로 설치하지 못했어요.' = 'Python could not be installed automatically.'
    '   방금 열린 사이트 맨 아래 Files에서 [Windows installer (64-bit)] 를 눌러 받고 설치하세요. (더 새 파이썬은 아직 안 돼요)' = '   On the page that just opened, go to Files at the bottom, download [Windows installer (64-bit)] and run it. (Newer Python versions do not work yet)'
    '   설치 첫 화면 맨 아래 "Add python.exe to PATH" 를 꼭 체크!' = '   On its first screen, be sure to check "Add python.exe to PATH"!'
    '   설치가 끝나면 INSTALL.bat 을 다시 더블클릭하세요.' = '   When it is done, double-click INSTALL.bat again.'
    '      찾았어요: Python ' = '      Found: Python '
    '[2/4] 전용 공간(.venv) 만드는 중...' = '[2/4] Making a private Python folder (.venv)...'
    '전용 공간(.venv)을 만들지 못했어요.' = 'The private Python folder (.venv) could not be made.'
    '[1/4] 파이썬: 이미 준비돼 있어요' = '[1/4] Python: ready'
    '[2/4] 전용 공간: 이미 있어요' = '[2/4] Private Python folder: ready'
    '[3/4] 부품: 이미 들어 있어요' = '[3/4] Components: ready'
    '[3/4] 필요한 부품 받는 중... (처음엔 몇 분 걸려요)' = '[3/4] Downloading components... (takes a few minutes the first time)'
    '부품을 받지 못했어요. 인터넷 연결을 확인하고 INSTALL.bat 을 다시 실행해 주세요.' = 'The components could not be downloaded. Check your internet connection and run INSTALL.bat again.'
    '부품은 받았는데 불러오지 못했어요.' = 'The components were downloaded but could not be loaded.'
    '   윈도우 N 또는 KN 에디션이면 [설정 - 앱 - 선택적 기능]에서 [미디어 기능 팩]을 추가하고 다시 해 주세요.' = '   On Windows N or KN editions, add [Media Feature Pack] in [Settings - Apps - Optional features] and try again.'
    '      부품 준비 완료' = '      Components ready'
    '[4/4] 바탕화면에 바로가기 만드는 중...' = '[4/4] Making a desktop shortcut...'
    '      바로가기는 못 만들었어요. 이 폴더의 START.bat 으로 실행하면 돼요.' = '      The shortcut could not be made. You can start DmJudge with START.bat in this folder.'
    '      바탕화면에 "DmJudge" 바로가기를 만들었어요' = '      Made the "DmJudge" shortcut on the desktop'
    '   다음부터는 바탕화면의 "DmJudge" 를 더블클릭하세요.' = '   From now on, double-click "DmJudge" on the desktop.'
    '엔터를 누르면 디맥냥이를 실행해요' = 'Press Enter to start DmJudge'
    '   설치 끝!' = '   Setup complete!'
    '   (설정과 기록은 이 폴더에 저장돼요. 폴더를 지우지 마세요)' = '   (Your settings and records are kept in this folder. Do not delete it)'
}
function T([string]$m) { if ($ko) { return $m }; (($m -split "`n") | ForEach-Object { if ($EN.ContainsKey($_)) { $EN[$_] } else { $_ } }) -join "`n" }
function Say([string]$m, [string]$c = 'White') { Write-Host (T $m) -ForegroundColor $c }
function Fail([string]$m) {
    Say ''
    Say ((T '설치 실패: ') + (T $m)) 'Red'
    Say ''
    Say '이 창을 사진으로 찍어서 GitHub의 Issues에 올려 주시면 도와드릴게요.' 'Yellow'
    Say '   https://github.com/rne123/DmJudge/issues' 'Yellow'
    Read-Host (T '엔터를 누르면 창이 닫혀요')
    exit 1
}

# 부품이 나와 있는 파이썬(3.10~3.14, 64비트)인지 확인. 더 새 판은 화면 캡처 부품(dxcam)이 아직 없어 설치가 실패함. 맞으면 "3.12" 같은 버전 글자, 아니면 $null
function Test-Py([string]$exe, [string[]]$pre) {
    try {
        # 따옴표 없이 작성 (Windows PowerShell 5.1이 프로그램에 넘길 때 큰따옴표를 깨뜨림)
        $code = 'import sys,sysconfig;v=sys.version_info[:2];print(str(v[0])+chr(46)+str(v[1]) if (3,10)<=v<=(3,14) and sysconfig.get_platform()==''win-amd64'' else 0)'
        $v = & $exe @pre -c $code 2>$null
        if ($LASTEXITCODE -eq 0 -and "$v" -match '^\d+\.\d+$') { return "$v" }
    } catch {}
    return $null
}

function Find-Py {
    $c = @()
    $c += , @('py', @('-3'))
    $c += , @('python', @())
    $dirs = @("$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:LOCALAPPDATA\Python\pythoncore-3*-64\python.exe", "$env:ProgramFiles\Python3*\python.exe")
    Get-ChildItem $dirs -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object { $c += , @($_.FullName, @()) }
    foreach ($x in $c) {
        $v = Test-Py $x[0] $x[1]
        if ($v) { return @{ exe = $x[0]; pre = $x[1]; ver = $v } }
    }
    return $null
}

Say '=============================================' 'Cyan'
Say '   디맥냥이 (DmJudge) 설치' 'Cyan'
Say '=============================================' 'Cyan'
if (-not (Test-Path -LiteralPath (Join-Path $root 'runtime\pythonw.exe'))) { Say '처음 한 번은 5~10분쯤 걸려요. 창을 끄지 말고 기다려 주세요.' }
Say ''

# ---------------------------------------------------------------- 1. 파이썬
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
$venvPyw = Join-Path $root '.venv\Scripts\pythonw.exe'
# 파이썬이 같이 든 압축판(runtime 폴더)이면 받을 것이 없음: 바로가기만 만듦
$ready = Test-Path -LiteralPath (Join-Path $root 'runtime\pythonw.exe')
if ($ready) { $venvPy = Join-Path $root 'runtime\python.exe'; $venvPyw = Join-Path $root 'runtime\pythonw.exe' }
$have = Test-Path -LiteralPath $venvPy
if ($have -and -not $ready) {
    # 파이썬을 지우거나 폴더를 옮겨서 못 쓰게 됐거나, 부품이 없는 판으로 만들어진 전용 공간이면 다시 만듦
    $global:LASTEXITCODE = 1
    try { & $venvPy -c 'import pip' 2>$null } catch {}
    if ($LASTEXITCODE -ne 0 -or -not (Test-Py $venvPy @())) { Say '전용 공간(.venv)이 망가져 있어서 다시 만들게요.' 'Yellow'; $have = $false }
}
if (-not $have) {
    Say '[1/4] 파이썬 찾는 중...' 'Cyan'
    $py = Find-Py
    if (-not $py) {
        Say '      쓸 수 있는 파이썬(3.10~3.14, 64비트)이 없어서 자동으로 설치할게요. (1~3분)' 'Yellow'
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            winget install -e --id Python.Python.3.12 --source winget --architecture x64 --scope user --silent --accept-package-agreements --accept-source-agreements
            $py = Find-Py
        }
        if (-not $py) {
            Start-Process 'https://www.python.org/downloads/release/python-31210/'
            Fail ('파이썬을 자동으로 설치하지 못했어요.' + "`n" +
                  '   방금 열린 사이트 맨 아래 Files에서 [Windows installer (64-bit)] 를 눌러 받고 설치하세요. (더 새 파이썬은 아직 안 돼요)' + "`n" +
                  '   설치 첫 화면 맨 아래 "Add python.exe to PATH" 를 꼭 체크!' + "`n" +
                  '   설치가 끝나면 INSTALL.bat 을 다시 더블클릭하세요.')
        }
    }
    Say ((T '      찾았어요: Python ') + $py.ver) 'Green'

    # ------------------------------------------------------------ 2. 전용 공간
    Say '[2/4] 전용 공간(.venv) 만드는 중...' 'Cyan'
    $pyExe = $py.exe; $pyPre = $py.pre
    & $pyExe @pyPre -m venv --clear .venv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPy)) { Fail '전용 공간(.venv)을 만들지 못했어요.' }
} else {
    Say '[1/4] 파이썬: 이미 준비돼 있어요' 'Green'
    Say '[2/4] 전용 공간: 이미 있어요' 'Green'
}

# ---------------------------------------------------------------- 3. 부품
if ($ready) { Say '[3/4] 부품: 이미 들어 있어요' 'Green' } else { Say '[3/4] 필요한 부품 받는 중... (처음엔 몇 분 걸려요)' 'Cyan' }
if (-not $ready) {
    & $venvPy -m pip install --disable-pip-version-check --upgrade pip
    & $venvPy -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
}
if (-not $ready -and $LASTEXITCODE -ne 0) { Fail '부품을 받지 못했어요. 인터넷 연결을 확인하고 INSTALL.bat 을 다시 실행해 주세요.' }
& $venvPy -c 'import numpy, cv2, dxcam, PIL' 2>$null
if ($LASTEXITCODE -ne 0) { Fail ('부품은 받았는데 불러오지 못했어요.' + "`n" +
                                   '   윈도우 N 또는 KN 에디션이면 [설정 - 앱 - 선택적 기능]에서 [미디어 기능 팩]을 추가하고 다시 해 주세요.') }
Say '      부품 준비 완료' 'Green'

# ---------------------------------------------------------------- 4. 바로가기
Say '[4/4] 바탕화면에 바로가기 만드는 중...' 'Cyan'
try {
    $desk = [Environment]::GetFolderPath('Desktop')
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut((Join-Path $desk 'DmJudge.lnk'))
    $lnk.TargetPath = $venvPyw
    $lnk.Arguments = '"' + (Join-Path $root 'main.py') + '"'
    $lnk.WorkingDirectory = $root
    $lnk.Description = '디맥냥이'
    $lnk.Save()
    Say '      바탕화면에 "DmJudge" 바로가기를 만들었어요' 'Green'
} catch {
    Say '      바로가기는 못 만들었어요. 이 폴더의 START.bat 으로 실행하면 돼요.' 'Yellow'
}

Say ''
Say '=============================================' 'Green'
Say '   설치 끝!' 'Green'
Say '   다음부터는 바탕화면의 "DmJudge" 를 더블클릭하세요.' 'Green'
Say '   (설정과 기록은 이 폴더에 저장돼요. 폴더를 지우지 마세요)' 'Green'
Say '=============================================' 'Green'
Say ''
Read-Host (T '엔터를 누르면 디맥냥이를 실행해요')
Start-Process -FilePath $venvPyw -ArgumentList ('"' + (Join-Path $root 'main.py') + '"') -WorkingDirectory $root
