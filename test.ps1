# test.ps1: renders a 10 second sample lesson in English and Pidgin and checks the two videos.
# Run it from the kit folder:  powershell -ExecutionPolicy Bypass -File .\test.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location -LiteralPath $root

function Fail($message) {
    Write-Host "FAIL: $message" -ForegroundColor Red
    exit 1
}

$vidkit = Join-Path $root ".venv\Scripts\vidkit.exe"
if (-not (Test-Path -LiteralPath $vidkit)) { Fail "The kit is not installed yet. Run setup.ps1 first." }
if (-not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { Fail "ffprobe (part of ffmpeg) was not found. Run: winget install Gyan.FFmpeg, then reopen PowerShell." }

Write-Host "Rendering the sample lesson in English and Pidgin. This takes a few minutes."
$out = Join-Path $root "videos"
$lesson = Join-Path $root "tests\fixtures\smoke_lesson"
$format = Join-Path $root "tests\fixtures\smoke_format"
$ErrorActionPreference = 'Continue'
$result = & $vidkit render $lesson --format $format --lang both --out $out 2>&1
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($code -ne 0) {
    $text = ($result | ForEach-Object { "$_" } | Out-String).Trim()
    Fail "The render did not finish. $text"
}

foreach ($lang in @("en", "pcm")) {
    $file = Join-Path $out "_smoke\$lang.mp4"
    if (-not (Test-Path -LiteralPath $file)) { Fail "The $lang video was not made ($file)." }
    $streams = (& ffprobe -v error -show_entries stream=codec_type -of csv=p=0 $file | Out-String)
    if ($streams -notmatch "video") { Fail "The $lang video has no picture." }
    if ($streams -notmatch "audio") { Fail "The $lang video has no sound track." }
    $dur = (& ffprobe -v error -show_entries format=duration -of csv=p=0 $file | Out-String).Trim()
    $seconds = 0.0
    $parsed = [double]::TryParse($dur, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$seconds)
    if (-not $parsed -or $seconds -le 0) { Fail "The $lang video has no length." }
}
Write-Host "PASS" -ForegroundColor Green
Write-Host "Two sample videos are in $out\_smoke (en.mp4 and pcm.mp4). The Pidgin one is silent on purpose."
exit 0
