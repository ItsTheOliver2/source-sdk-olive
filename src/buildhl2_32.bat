@echo off
setlocal

rem Build the HL2 game projects as 32-bit Windows binaries.
rem This is the Windows/MSVC counterpart to buildhl2_32.

cd /d "%~dp0"
if errorlevel 1 (
    echo ERROR: Could not enter the source directory.
    exit /b 1
)

if not exist "devtools\bin\vpc.exe" (
    echo ERROR: devtools\bin\vpc.exe was not found.
    exit /b 1
)

where msbuild >nul 2>nul
if errorlevel 1 (
    echo ERROR: MSBuild was not found on PATH.
    echo Run this from a Visual Studio Developer Command Prompt
    echo with the C++ desktop development workload installed.
    exit /b 1
)

echo.
echo [1/2] Generating 32-bit Windows game solution...
"devtools\bin\vpc.exe" /hl2 +game /mksln games
if errorlevel 1 (
    echo ERROR: VPC solution generation failed.
    exit /b 1
)

if not exist "games.sln" (
    echo ERROR: VPC did not generate games.sln.
    exit /b 1
)

echo.
echo [2/2] Building Release Win32 game projects...
msbuild "games.sln" /m /p:Configuration=Release /p:Platform=Win32 /verbosity:minimal
if errorlevel 1 (
    echo ERROR: Windows game build failed.
    exit /b 1
)

echo.
echo Build completed successfully.
exit /b 0
