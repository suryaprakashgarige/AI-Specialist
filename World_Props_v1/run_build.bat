@echo off
setlocal enabledelayedexpansion

REM ============================================================================
REM SYNC-PILOT World Props Kit v1 — Headless Blender 5.3.1+ Build Runner
REM Usage:
REM   run_build.bat                 (fast headless build -> GLB + manifest + blend)
REM   run_build.bat --render-preview (also renders Cycles CPU output\preview.png)
REM ============================================================================

cd /d "%~dp0"

if defined BLENDER_EXE (
    set "BLENDER=%BLENDER_EXE%"
) else if exist "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" (
    set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
) else if exist "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" (
    set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
) else (
    where blender >nul 2>&1
    if !errorlevel! equ 0 (
        set "BLENDER=blender"
    ) else (
        echo [ERROR] Blender 5.3+ not found. Set BLENDER_EXE or add blender.exe to PATH.
        exit /b 1
    )
)

echo [SYNC-PILOT] Using Blender: "%BLENDER%"
"%BLENDER%" -b --python-exit-code 1 -P build_world_props.py -- --base-dir "%CD%" %*
if %errorlevel% neq 0 (
    echo [ERROR] Build failed with exit code %errorlevel%.
    exit /b %errorlevel%
)

echo [SYNC-PILOT] Build complete! Outputs written to "%CD%\output\"
