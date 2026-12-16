param([switch]$NoBrowser,[switch]$RulesOnly,[switch]$Rebuild,[ValidateSet("huatuo3","huatuo-o1")][string]$ModelName="huatuo3")
$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8="1"
$env:PYTHONDONTWRITEBYTECODE="1"
function Check-Exit { if ($LASTEXITCODE -ne 0) {throw "Command failed ($LASTEXITCODE)"} }
function Test-Endpoint([string]$Url) {
 try { return (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri $Url).StatusCode -eq 200 } catch { return $false }
}
$url="http://127.0.0.1:8767"
if(Test-Endpoint "$url/api/v1/status"){
 Write-Host "Already running at $url"
 if(!$NoBrowser){Start-Process $url}
 exit 0
}
$runtime=Get-ChildItem -Path "$env:ProgramFiles\WindowsApps\OpenAI.CodexPrimaryRuntime.*\dependencies" -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if(!$runtime -and (Get-Command Get-AppxPackage -ErrorAction SilentlyContinue)){
 $pkg=Get-AppxPackage -Name "OpenAI.CodexPrimaryRuntime*" | Sort-Object Version -Descending | Select-Object -First 1
 if($pkg){$runtime=Get-Item (Join-Path $pkg.InstallLocation "dependencies") -ErrorAction SilentlyContinue}
}
$node=(Get-Command node.exe -ErrorAction SilentlyContinue).Source
if(!$node -and $runtime){$node=Join-Path $runtime.FullName 'node\bin\node.exe'}
if(!$node -or !(Test-Path $node)){throw "Install Node.js 24 x64 first."}
$env:PATH="$(Split-Path $node);$env:PATH"
if(!(Test-Path .venv\Scripts\python.exe)){
 if(Get-Command py.exe -ErrorAction SilentlyContinue){py.exe -3.12 -m venv .venv}
 elseif($runtime){& (Join-Path $runtime.FullName "python\python.exe") -m venv .venv}
 else {python.exe -m venv .venv}
 Check-Exit
}
$py=(Resolve-Path .venv\Scripts\python.exe).Path
[void](New-Item -ItemType Directory .runtime -Force)
[void](New-Item -ItemType Directory .tools -Force)
$npm=Join-Path $PSScriptRoot '.tools\package\bin\npm-cli.js'
function Invoke-ProjectNpm {
 if(!(Test-Path $npm)){
  curl.exe -fsSL --retry 2 https://registry.npmjs.org/npm/-/npm-10.9.2.tgz -o .tools/npm.tgz
  Check-Exit
  if((Get-FileHash .tools/npm.tgz).Hash -ne '5CD1E5AB971EA6333F910BC2D50700167C5EF4E66DA279B2A3EFC874C6B116E4'){throw "npm archive hash mismatch"}
  tar.exe -xzf .tools/npm.tgz -C .tools
  Check-Exit
 }
 & $node $npm @args
 Check-Exit
}
$stamp=(Get-FileHash requirements.txt,package-lock.json).Hash -join "-"
if($Rebuild -or !(Test-Path .runtime\installed) -or (Get-Content .runtime\installed -Raw).Trim() -ne $stamp){
 & $py -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt --index-url https://pypi.tuna.tsinghua.edu.cn/simple --retries 2
 if($LASTEXITCODE -ne 0){& $py -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt; Check-Exit}
 Invoke-ProjectNpm ci --cache=.tools/cache --prefer-offline --no-fund --no-audit
 Invoke-ProjectNpm run build
 Set-Content .runtime\installed $stamp -Encoding ASCII
}
$inputs=Get-ChildItem web -File -Recurse
$inputs+=Get-Item index.html,vite.config.ts
if(!(Test-Path dist-v2\index.html) -or ($inputs | Where-Object LastWriteTime -gt (Get-Item dist-v2\index.html).LastWriteTime)){Invoke-ProjectNpm run build}
$stamp=(Get-FileHash inference/package-lock.json).Hash
$model=$null
if($RulesOnly){$env:MODEL_URL="http://127.0.0.1:1/v1"}
elseif(!$env:MODEL_URL -and !(Test-Endpoint "http://127.0.0.1:18087/health")){
 try {
  if(!(Test-Path inference\node_modules\node-llama-cpp\dist\index.js) -or !(Test-Path .runtime\modelstamp) -or (Get-Content .runtime\modelstamp -Raw).Trim() -ne $stamp){
   Push-Location inference
   try {Invoke-ProjectNpm install --cache=../.tools/cache --prefer-offline --omit=optional --ignore-scripts --no-fund --no-audit} finally {Pop-Location}
   Set-Content .runtime\modelstamp $stamp -Encoding ASCII
  }
  & $py medical_weights.py $ModelName
  Check-Exit
  $model=Start-Process -FilePath $node -ArgumentList "inference/server.mjs $ModelName 18087" -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Hidden
  for($i=0;$i -lt 120;$i++){if($model.HasExited -or (Test-Endpoint "http://127.0.0.1:18087/health")){break};Start-Sleep -Milliseconds 500}
  if(!(Test-Endpoint "http://127.0.0.1:18087/health")){throw "Model not ready"}
 } catch { Write-Warning "Local model unavailable. Rules only. $_" }
}
try {
 Write-Host "Synthetic data only. Local app: $url   API: $url/docs   Ctrl+C to stop."
 if(!$NoBrowser){Start-Process -FilePath powershell.exe -WindowStyle Hidden -ArgumentList '-NoProfile -Command "for($i=0;$i -lt 40;$i++){try{if((Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8767/api/v1/status).StatusCode -eq 200){Start-Process http://127.0.0.1:8767;break}}catch{};Start-Sleep -Milliseconds 500}"'}
 & $py -m uvicorn backend.main:app --host 127.0.0.1 --port 8767 --no-access-log
 Check-Exit
} finally {if($model -and !$model.HasExited){Stop-Process -Id $model.Id}}
