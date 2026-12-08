@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "NOTEBOOKLM_HOME=%~dp0dados\notebooklm"
set "PLAYWRIGHT_BROWSERS_PATH=%~dp0dados\ms-playwright"
set "NOTEBOOKLM_LOG_LEVEL=INFO"

echo.
echo Conta dedicada: notebooklmtoolagent@gmail.com
echo Uma janela do Edge vai abrir. Entre com a conta dedicada e conclua a verificacao.
echo A sessao fica em dados\notebooklm e nunca vai para o git.
echo.
echo Nao use --master-token: o Google rejeita a reemissao a partir de outro IP
echo e revoga a sessao inteira. Aqui geramos apenas cookies.
echo.

".venv\Scripts\notebooklm.exe" login --browser msedge --fresh --browser-timeout 900
set "EXITCODE=%ERRORLEVEL%"

echo.
echo Saida: %EXITCODE%
pause
exit /b %EXITCODE%
