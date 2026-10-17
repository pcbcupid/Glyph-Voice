@echo off
setlocal
call "%~dp0..\installation\install.cmd" --glyph-whisper %*
exit /b %ERRORLEVEL%
