@echo off
REM Copies the built importer + exporter into the 3ds Max 2024 plugins
REM directory.  Run as administrator if the target path is UAC-protected.

setlocal
set MAX_PLUGINS="C:\Program Files\Autodesk\3ds Max 2024\plugins"
set BUILD_DIR=%~dp0..\build\Release

if not exist %MAX_PLUGINS% (
    echo 3ds Max plugins directory not found: %MAX_PLUGINS%
    exit /b 1
)

if not exist "%BUILD_DIR%\GlbImporter.dli" (
    echo Importer not built yet.  Run `cmake --build build --config Release` first.
    exit /b 1
)
if not exist "%BUILD_DIR%\GlbExporter.dle" (
    echo Exporter not built yet.  Run `cmake --build build --config Release` first.
    exit /b 1
)

copy /Y "%BUILD_DIR%\GlbImporter.dli" %MAX_PLUGINS% || exit /b 1
copy /Y "%BUILD_DIR%\GlbExporter.dle" %MAX_PLUGINS% || exit /b 1

echo Installed to %MAX_PLUGINS%.
endlocal
