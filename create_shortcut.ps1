# Creates Desktop + Start Menu shortcuts that launch WhisperWriter without a console window.
# Supports both the portable build (WhisperWriter.exe) and source install (start_hidden.vbs).
# Run once after installation:  powershell -ExecutionPolicy Bypass -File create_shortcut.ps1
# Add -Autostart to also start WhisperWriter at login (in the tray if "Start in tray at login" is on).
param([switch]$Autostart)
$ErrorActionPreference = 'Stop'
$root   = $PSScriptRoot
$exe    = Join-Path $root 'WhisperWriter.exe'
$vbs    = Join-Path $root 'start_hidden.vbs'
$icon   = Join-Path $root 'assets\whisperwriter.ico'

$isPortable = Test-Path -LiteralPath $exe
if (-not $isPortable -and -not (Test-Path -LiteralPath $vbs)) {
    throw "Neither WhisperWriter.exe nor start_hidden.vbs was found next to this script ($root)."
}

$sh = New-Object -ComObject WScript.Shell
function New-WWShortcut($path, $extraArgs = '') {
    $lnk = $sh.CreateShortcut($path)
    if ($isPortable) {
        $lnk.TargetPath = $exe
        $lnk.Arguments  = $extraArgs.Trim()
    } else {
        $lnk.TargetPath = 'wscript.exe'            # runs the .vbs windowless
        $lnk.Arguments  = ('"' + $vbs + '" ' + $extraArgs).Trim()
    }
    $lnk.WorkingDirectory = $root
    if (Test-Path -LiteralPath $icon) { $lnk.IconLocation = $icon }
    elseif ($isPortable) { $lnk.IconLocation = $exe }
    $lnk.Description = 'Start WhisperWriter (speech-to-text)'
    $lnk.Save()
    Write-Host "Created: $path"
}

New-WWShortcut (Join-Path ([Environment]::GetFolderPath('Desktop'))  'WhisperWriter.lnk')
New-WWShortcut (Join-Path ([Environment]::GetFolderPath('Programs')) 'WhisperWriter.lnk')

if ($Autostart) {
    New-WWShortcut (Join-Path ([Environment]::GetFolderPath('Startup')) 'WhisperWriter.lnk') '--autostart'
}

Write-Host ''
if (-not $Autostart) { Write-Host 'Done. Run again with -Autostart to also start WhisperWriter at login.' }
