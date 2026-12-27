param(
    [string]$BlenderExe = $env:BLENDER_EXECUTABLE,
    [string]$Variant = "USAF_BLOCK50",
    [int]$Samples = 96,
    [switch]$Clean,
    [switch]$SkipRender
)
$ErrorActionPreference = "Stop"
if (-not $BlenderExe) {
    $cmd = Get-Command blender -ErrorAction SilentlyContinue
    if ($cmd) { $BlenderExe = $cmd.Source }
    else {
        $found = Get-ChildItem "C:\Program Files\Blender Foundation\Blender*\blender.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | Select-Object -First 1
        if ($found) { $BlenderExe = $found.FullName }
    }
}
if (-not $BlenderExe -or -not (Test-Path $BlenderExe)) {
    throw "Blender executable not found. Add blender to PATH or set `$env:BLENDER_EXECUTABLE."
}
$argsList = @("--background", "--factory-startup", "--python-exit-code", "1", "--python", "build_all.py", "--", "--variant", $Variant, "--samples", "$Samples", "--qa", "--export-glb")
if ($Clean) { $argsList += "--clean" }
if (-not $SkipRender) { $argsList += "--render" }
& $BlenderExe @argsList
