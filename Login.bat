@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "NOTEBOOKLM_HOME=%~dp0dados\notebooklm"
set "PLAYWRIGHT_BROWSERS_PATH=%~dp0dados\ms-playwright"
set "NOTEBOOKLM_LOG_LEVEL=INFO"

echo.
echo Conta dedicada: notebooklmtoolagent@gmail.com
echo Uma janela do Chromium vai abrir. Entre com a conta dedicada e conclua a verificacao.
echo O token fica em dados\notebooklm e nunca vai para o git.
echo.

".venv\Scripts\notebooklm.exe" login --master-token --account notebooklmtoolagent@gmail.com --fresh --browser msedge --browser-timeout 900
set "EXITCODE=%ERRORLEVEL%"

echo.
echo Saida: %EXITCODE%
pause
exit /b %EXITCODE%
