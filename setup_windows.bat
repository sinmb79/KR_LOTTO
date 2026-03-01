@echo off
cd /d "%~dp0"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
if %errorlevel% neq 0 (
  echo [ERROR] 설치 실패
  pause
  exit /b 1
)
echo [OK] 설치 완료
pause
