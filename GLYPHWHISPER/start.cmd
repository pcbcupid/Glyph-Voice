@echo off
setlocal
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Run GLYPHWHISPER\install.cmd first.
  if not defined CI pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0launcher.py" %*
set "glyph_exit=%ERRORLEVEL%"
if not "%glyph_exit%"=="0" if not defined CI pause
exit /b %glyph_exit%
