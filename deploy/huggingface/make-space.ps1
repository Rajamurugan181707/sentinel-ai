# Builds a clean folder that can be pushed to a Hugging Face Space. Run from anywhere:
#   powershell -File deploy\huggingface\make-space.ps1 [-Out C:\path\sentinel-space]
param([string]$Out = (Join-Path (Split-Path (Resolve-Path "$PSScriptRoot\..\..") -Parent) "sentinel-space"))
$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
if (-not (Test-Path "$root\bundle.zip")) { throw "bundle.zip is missing. Create it first: cd backend; ..\.venv\Scripts\python -m app.bundle export ..\bundle.zip" }
if (Test-Path $Out) { throw "$Out already exists; delete it or choose another -Out" }
New-Item -ItemType Directory -Path $Out | Out-Null
robocopy "$root\backend\app" "$Out\backend\app" /E /XD __pycache__ /NFL /NDL /NJH /NJS | Out-Null
Copy-Item "$root\backend\requirements.txt" "$Out\backend\requirements.txt"
robocopy "$root\frontend" "$Out\frontend" /E /XD node_modules dist demo-data /NFL /NDL /NJH /NJS | Out-Null
Copy-Item "$root\bundle.zip" "$Out\bundle.zip"
Copy-Item "$PSScriptRoot\Dockerfile" "$Out\Dockerfile"
Copy-Item "$PSScriptRoot\README.md" "$Out\README.md"
Copy-Item "$root\LICENSE" "$Out\LICENSE" -ErrorAction SilentlyContinue
Set-Content "$Out\.gitattributes" "*.zip filter=lfs diff=lfs merge=lfs -text" -Encoding ascii
Push-Location $Out
git init -q -b main
git lfs install --local | Out-Null
git add -A
git -c user.name="sentinel-deploy" -c user.email="deploy@localhost" commit -q -m "SENTINEL AI Space"
Pop-Location
Write-Host "Space folder ready: $Out"
