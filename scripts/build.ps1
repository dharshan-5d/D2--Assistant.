$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
& $python -m PyInstaller --noconfirm --clean --onedir --name D2 `
  --add-data "$(Join-Path $root 'src\d2\ui');d2\ui" `
  --add-data "$(Join-Path $root 'config');config" `
  (Join-Path $root 'src\d2\app.py')
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
Write-Output "Built dist\D2\D2.exe"
