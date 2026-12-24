@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ==================================================
echo  WhisperWriter-AMD スタートアップ登録
echo ==================================================
echo.

if not exist "create_shortcut.ps1" (
    echo [エラー] create_shortcut.ps1 が見つかりません。
    pause
    exit /b 1
)

if not exist "WhisperWriter.exe" (
    if not exist ".venv\Scripts\pythonw.exe" (
        echo [警告] .venv\Scripts\pythonw.exe が見つかりません。
        echo 先に start.bat または pip install で仮想環境を作成してください。
        echo.
    )
)

powershell -NoProfile -ExecutionPolicy Bypass -File "create_shortcut.ps1" -Autostart
if errorlevel 1 (
    echo.
    echo [エラー] スタートアップ登録に失敗しました。上のメッセージを確認してください。
    pause
    exit /b 1
)

echo.
echo 登録が完了しました。
echo 次回 Windows ログイン時から WhisperWriter が自動起動します。
echo ※ トレイ最小化で起動したい場合は、アプリの設定「出力と入力」で
echo   「ログイン時はトレイに最小化起動」をオンにしてください。
echo.
pause
