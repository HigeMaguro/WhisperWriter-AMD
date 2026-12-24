@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ==================================================
echo  WhisperWriter-AMD スタートアップ解除
echo ==================================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'WhisperWriter.lnk'; if (Test-Path -LiteralPath $lnk) { Remove-Item -LiteralPath $lnk -Force; Write-Host ('削除しました: ' + $lnk) } else { Write-Host ('スタートアップにショートカットは見つかりませんでした: ' + $lnk) }"
if errorlevel 1 (
    echo.
    echo [エラー] スタートアップ解除に失敗しました。
    pause
    exit /b 1
)

echo.
echo スタートアップからの自動起動を解除しました。
echo ※ デスクトップおよびスタートメニューのショートカットは残ります。
echo.
pause
