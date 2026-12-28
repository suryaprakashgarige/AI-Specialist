# One-click headless rebuild for World_River_Farmland_v1 in Blender 5.2+ / 5.3.1+
$ErrorActionPreference = "Stop"
$Candidates = @(
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe",
    "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe",
    "blender.exe"
)
$Blender = $Candidates | Where-Object { Test-Path $_ -ErrorAction SilentlyContinue } | Select-Object -First 1
if (-not $Blender) { $Blender = "blender" }

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
& $Blender --background --python (Join-Path $ScriptDir "build_river_farmland.py") -- --out-dir $ScriptDir
