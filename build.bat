@echo off
rem Quick developer build of SplitDesk.exe (for a full release with installer: build-release.ps1)
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" set CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe
"%CSC%" /nologo /target:winexe /optimize+ /out:"%~dp0SplitDesk.exe" /win32icon:"%~dp0SplitDesk.ico" /win32manifest:"%~dp0app.manifest" ^
  /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Core.dll ^
  "%~dp0SplitDesk.cs" "%~dp0SplitDesk.Visuals.cs" "%~dp0SplitDesk.Overview.cs" "%~dp0SplitDesk.Gestures.cs" "%~dp0VersionInfo.cs"
if errorlevel 1 (echo BUILD FAILED & exit /b 1)
echo Built "%~dp0SplitDesk.exe"
