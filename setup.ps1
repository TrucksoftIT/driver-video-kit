# setup.ps1: one-time setup for the driver video kit. Safe to run twice.
# Run it in PowerShell from the kit folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location -LiteralPath $root

function Stop-Setup($message) {
    Write-Host ""
    Write-Host "SETUP STOPPED: $message" -ForegroundColor Red
    exit 1
}

Write-Host "Step 1 of 5: checking Python 3.12 and ffmpeg"
$pyOk = $false
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.12 --version *> $null
    if ($LASTEXITCODE -eq 0) { $pyOk = $true }
}
if (-not $pyOk) {
    Write-Host "Python 3.12 was not found. Install it with this line, then close and reopen PowerShell and run setup.ps1 again:"
    Write-Host "    winget install Python.Python.3.12"
    Stop-Setup "Python 3.12 is missing."
}
$ffOk = ($null -ne (Get-Command ffmpeg -ErrorAction SilentlyContinue)) -and ($null -ne (Get-Command ffprobe -ErrorAction SilentlyContinue))
if (-not $ffOk) {
    Write-Host "ffmpeg was not found. Install it with this line, then close and reopen PowerShell and run setup.ps1 again:"
    Write-Host "    winget install Gyan.FFmpeg"
    Stop-Setup "ffmpeg is missing."
}
Write-Host "  Python 3.12 and ffmpeg are installed."

Write-Host "Step 2 of 5: creating the kit's private Python environment (.venv)"
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    & py -3.12 -m venv (Join-Path $root ".venv")
    if ($LASTEXITCODE -ne 0) { Stop-Setup "Could not create the .venv folder." }
}

Write-Host "Step 3 of 5: installing the kit and the English voice engine (a few minutes the first time)"
& $venvPython -m pip install --disable-pip-version-check --quiet --upgrade pip
& $venvPython -m pip install --disable-pip-version-check --quiet -e "$root[voice]"
if ($LASTEXITCODE -ne 0) { Stop-Setup "The install failed. Check your internet connection and run setup.ps1 again." }

Write-Host "Step 4 of 5: English voice model"
$localAppData = $env:LOCALAPPDATA
if (-not $localAppData) { $localAppData = Join-Path $env:USERPROFILE "AppData\Local" }
$modelDir = Join-Path $localAppData "vidkit\models\piper"
New-Item -ItemType Directory -Force -Path $modelDir | Out-Null
$base = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ljspeech/high/"
foreach ($name in @("en_US-ljspeech-high.onnx", "en_US-ljspeech-high.onnx.json")) {
    $target = Join-Path $modelDir $name
    if ((Test-Path -LiteralPath $target) -and ((Get-Item -LiteralPath $target).Length -gt 0)) {
        Write-Host "  $name is already there."
        continue
    }
    Write-Host "  Downloading $name (the voice file is about 110 MB)"
    $partial = "$target.part"
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -Uri ($base + $name) -OutFile $partial -UseBasicParsing
        Move-Item -LiteralPath $partial -Destination $target -Force
    } catch {
        if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial -Force }
        Stop-Setup "Could not download $name. Check your internet connection and run setup.ps1 again. See TROUBLESHOOTING.md."
    }
}

Write-Host "Step 5 of 5: installing the Claude Code skills"
$skillsTarget = Join-Path $env:USERPROFILE ".claude\skills"
New-Item -ItemType Directory -Force -Path $skillsTarget | Out-Null
foreach ($skill in Get-ChildItem -LiteralPath (Join-Path $root "skills") -Directory) {
    $dest = Join-Path $skillsTarget $skill.Name
    if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
    Copy-Item -LiteralPath $skill.FullName -Destination $dest -Recurse -Force
    Write-Host "  Installed skill: $($skill.Name)"
}

Write-Host ""
Write-Host "SETUP DONE." -ForegroundColor Green
Write-Host "Next steps:"
Write-Host "  1. Run the check:  powershell -ExecutionPolicy Bypass -File .\test.ps1   (it must print PASS)"
Write-Host "  2. Open Claude Code in this folder and follow SETUP_GUIDE.md, part 'Make your first video'."
Write-Host "  3. If Claude Code was already open, close it and open it again so it sees the new skills."
