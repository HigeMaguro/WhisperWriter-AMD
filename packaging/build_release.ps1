# Builds the portable Windows release: dist\WhisperWriter-AMD-<version>-win64.zip
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_release.ps1 `
#       -WhisperServer C:\tools\whisper.cpp\build\bin\whisper-server.exe
#
# Needs the .venv from the README (plus `pip install pyinstaller`) and a whisper.cpp build
# with Vulkan. For a MinGW build the runtime DLLs are taken from the folder of g++.exe
# (or -MinGWBin). The ggml model is not bundled by default (1.6 GB); the app downloads it
# on first start.
param(
    [string]$Version = '2.0.3-amd-ja',
    [Parameter(Mandatory = $true)][string]$WhisperServer,
    [string]$MinGWBin = '',
    [switch]$SkipSource
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$dist = Join-Path $root 'dist'
$app = Join-Path $dist 'WhisperWriter'

if (-not (Test-Path -LiteralPath $python)) { throw ".venv not found: create it as described in the README." }
if (-not (Test-Path -LiteralPath $WhisperServer)) { throw "whisper-server.exe not found: $WhisperServer" }

Write-Host '== PyInstaller'
& $python -m PyInstaller --noconfirm --clean --distpath $dist --workpath (Join-Path $root 'build\pyinstaller') `
    (Join-Path $PSScriptRoot 'whisperwriter.spec')
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }

Write-Host '== Program folder'
Move-Item -Force (Join-Path $dist 'whisperwriter-mcp.exe') $app
New-Item -ItemType Directory -Force (Join-Path $app 'assets') | Out-Null
foreach ($f in 'whisperwriter.ico', 'whisperwriter.png', 'beep.wav') {
    Copy-Item (Join-Path $root "assets\$f") (Join-Path $app 'assets')
}
foreach ($f in 'LICENSE', 'README.md', 'README.ja.md', 'INSTALL.md', 'INSTALL.ja.md',
               'create_shortcut.ps1', 'register_startup.bat', 'unregister_startup.bat') {
    $srcPath = Join-Path $root $f
    if (Test-Path -LiteralPath $srcPath) { Copy-Item -LiteralPath $srcPath -Destination $app }
}
foreach ($f in 'NOTICE_MODIFICATIONS.txt', 'THIRD_PARTY_LICENSES.txt') {
    $srcPath = Join-Path $PSScriptRoot $f
    if (Test-Path -LiteralPath $srcPath) { Copy-Item -LiteralPath $srcPath -Destination $app }
}

Write-Host '== whisper.cpp server'
$server = Join-Path $app 'whisper.cpp'
New-Item -ItemType Directory -Force $server | Out-Null
Copy-Item -LiteralPath $WhisperServer -Destination $server
Get-ChildItem -LiteralPath (Split-Path $WhisperServer) -Filter *.dll -ErrorAction SilentlyContinue | Copy-Item -Destination $server
if (-not $MinGWBin) {
    $gpp = Get-Command g++.exe -ErrorAction SilentlyContinue
    if ($gpp) { $MinGWBin = Split-Path $gpp.Source }
}
foreach ($dll in 'libgcc_s_seh-1.dll', 'libstdc++-6.dll', 'libwinpthread-1.dll', 'libgomp-1.dll', 'libdl.dll') {
    $path = if ($MinGWBin) { Join-Path $MinGWBin $dll } else { '' }
    if ($path -and (Test-Path -LiteralPath $path)) { Copy-Item -LiteralPath $path -Destination $server }
    else { Write-Warning "$dll not found (only needed for MinGW builds of whisper-server)" }
}

Write-Host '== models folder'
$models = Join-Path $app 'models'
New-Item -ItemType Directory -Force $models | Out-Null
@'
WhisperWriter は初回起動時に ggml-large-v3-turbo.bin (約 1.6 GB) をこのフォルダーへ自動ダウンロードします。
別の whisper.cpp ggml モデルを使いたい場合は、このフォルダーに ggml-*.bin を配置してください（自動認識されます）。

AMD / Intel / NVIDIA の Vulkan 対応 GPU で高速動作し、Vulkan 非対応 PC では自動的に CPU へフォールバックします。

手動ダウンロード例 (既定モデル 1.6 GB):
  curl.exe -L -o ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin

その他のモデル候補:
  ggml-large-v3.bin (最高精度・約 3.1 GB)
  ggml-small.bin    (軽量・約 466 MB、GPU なし／メモリ少環境向け)

---
WhisperWriter downloads ggml-large-v3-turbo.bin into this folder on the first start.
To use another whisper.cpp ggml model, put it here; it is picked up automatically.
'@ | Set-Content -Encoding UTF8 (Join-Path $models 'README.txt')

if (-not $SkipSource) {
    Write-Host '== Corresponding Source (GPL v3.0)'
    $srcDest = Join-Path $app 'source'
    New-Item -ItemType Directory -Force $srcDest | Out-Null
    foreach ($f in 'run.py', 'requirements.txt', 'config.yaml.example', 'LICENSE', 'CHANGELOG.md',
                   'README.md', 'README.ja.md', 'INSTALL.md', 'INSTALL.ja.md',
                   'start.bat', 'start_hidden.vbs', 'create_shortcut.ps1',
                   'register_startup.bat', 'unregister_startup.bat') {
        $p = Join-Path $root $f
        if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p -Destination $srcDest }
    }
    # Copy src/ excluding personal src/config.yaml and __pycache__
    $srcCodeDest = Join-Path $srcDest 'src'
    Get-ChildItem -LiteralPath (Join-Path $root 'src') -Recurse -File | Where-Object {
        $_.FullName -notmatch '\\__pycache__\\' -and
        $_.Name -ne 'config.yaml' -and
        $_.Extension -ne '.pyc'
    } | ForEach-Object {
        $rel = $_.FullName.Substring((Join-Path $root 'src').Length).TrimStart('\')
        $target = Join-Path $srcCodeDest $rel
        New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
        Copy-Item -LiteralPath $_.FullName -Destination $target
    }
    # Copy packaging/
    $pkgDest = Join-Path $srcDest 'packaging'
    Get-ChildItem -LiteralPath (Join-Path $root 'packaging') -Recurse -File | Where-Object {
        $_.FullName -notmatch '\\__pycache__\\' -and $_.Extension -ne '.pyc'
    } | ForEach-Object {
        $rel = $_.FullName.Substring((Join-Path $root 'packaging').Length).TrimStart('\')
        $target = Join-Path $pkgDest $rel
        New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
        Copy-Item -LiteralPath $_.FullName -Destination $target
    }
}

Write-Host '== Zip'
$zip = Join-Path $dist "WhisperWriter-AMD-$Version-win64.zip"
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip }
& $python -c "
import os, sys, zipfile
src, dst = sys.argv[1], sys.argv[2]
base = os.path.dirname(src)
with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for root, dirs, files in os.walk(src):
        if not dirs and not files:
            rel = os.path.relpath(root, base).replace(os.sep, '/') + '/'
            zf.writestr(rel, '')
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, base).replace(os.sep, '/')
            zf.write(full, rel)
" $app $zip
if ($LASTEXITCODE -ne 0) { throw 'Creating zip failed' }
$size = [math]::Round((Get-Item -LiteralPath $zip).Length / 1MB, 1)
Write-Host "Done: $zip ($size MB)"
