$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ($env:OS -ne 'Windows_NT') { throw 'Run this build on Windows.' }
if (-not (Test-Path '.build-venv\Scripts\python.exe')) {
    py -3.12 -m venv .build-venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 with Tkinter is required.' }
}
$Python = Join-Path $PSScriptRoot '.build-venv\Scripts\python.exe'
& $Python -m pip install 'pyinstaller==6.11.1'
if ($LASTEXITCODE -ne 0) { throw 'Build dependency installation failed.' }
& $Python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
& $Python -m PyInstaller --noconfirm --clean --onefile --name Universal_GA_EHSI_Setup_Manager Setup_Manager.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
& '.\dist\Universal_GA_EHSI_Setup_Manager.exe' --version
if ($LASTEXITCODE -ne 0) { throw 'Executable smoke test failed.' }
Write-Host 'Build complete. Windows GUI acceptance still required.'
