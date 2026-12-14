@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import flask,waitress,jieba,bs4,numpy,requests,onnxruntime,tokenizers,lxml,PIL" 2>nul
  if not errorlevel 1 goto run
)
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3.12 -m venv .venv
)
if errorlevel 1 goto fail
if exist "wheels\*.whl" (
  ".venv\Scripts\python.exe" -m pip install --no-index --find-links=wheels -r requirements.lock
) else (
  ".venv\Scripts\python.exe" -m pip install -r requirements.lock
)
if errorlevel 1 goto fail
:run
".venv\Scripts\python.exe" -u prepare.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -u launch.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Please check Python 3.12 x64 and the error message above.
pause
exit /b 1
