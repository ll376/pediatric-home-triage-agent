param([switch]$NoBrowser,[switch]$RulesOnly,[switch]$Rebuild,[ValidateSet("huatuo3","huatuo-o1")][string]$ModelName="huatuo3")
$ErrorActionPreference="Stop"
if ($PSVersionTable.PSEdition -eq "Desktop") {
 # A Windows PowerShell child can inherit the PowerShell 7 module directory.
 $env:PSModulePath="$PSHOME\Modules;$env:PSModulePath"
}
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8="1"
$env:PYTHONDONTWRITEBYTECODE="1"
function Check-Exit { if ($LASTEXITCODE -ne 0) {throw "Command failed ($LASTEXITCODE)"} }
function Test-Endpoint([string]$Url) {
 try { return (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Uri $Url).StatusCode -eq 200 } catch { return $false }
}
$url="http://127.0.0.1:8774"
if(Test-Endpoint "$url/api/v1/status"){
 if ((Invoke-RestMethod "$url/api/v1/status" -TimeoutSec 3).version -ne '3.1'){throw "8774 in use by a different server."}
 Write-Host "Already running at $url"
 if(!$NoBrowser){Start-Process $url}
 exit 0
}
$tcp=New-Object System.Net.Sockets.TcpClient
try { $tcp.Connect("127.0.0.1",8774) }catch{}
if($tcp.Connected){$tcp.Close();throw "Port 8774 is occupied."}
$tcp.Close()
$runtime=Get-ChildItem -Path "$env:ProgramFiles\WindowsApps\OpenAI.CodexPrimaryRuntime.*\dependencies" -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if(!$runtime -and (Get-Command Get-AppxPackage -ErrorAction SilentlyContinue)){
 $pkg=Get-AppxPackage -Name "OpenAI.CodexPrimaryRuntime*" | Sort-Object Version -Descending | Select-Object -First 1
 if($pkg){$runtime=Get-Item (Join-Path $pkg.InstallLocation "dependencies") -ErrorAction SilentlyContinue}
}
$node=(Get-Command node.exe -ErrorAction SilentlyContinue).Source
if(!$node -and $runtime){$node=Join-Path $runtime.FullName 'node\bin\node.exe'}
if(!$node -or !(Test-Path $node)){throw "Install Node.js 24 x64 first."}
$env:PATH="$(Split-Path $node);$env:PATH"
$venvReady=$false
if(Test-Path .venv\Scripts\python.exe){
 try {
  & .venv\Scripts\python.exe -c "import sys; sys.exit(sys.version_info[:2] != (3,12))" 2>$null
  $venvReady=($LASTEXITCODE -eq 0)
 } catch { $venvReady=$false }
}
if(!$venvReady){
 # A desktop runtime update can remove the base interpreter recorded in pyvenv.cfg.
 # Rebind the local environment in place. Never clear site-packages or user data.
 $candidates=@()
 if($runtime){$candidates+=Join-Path $runtime.FullName 'python\python.exe'}
 $candidates+=Join-Path (Get-Item $node).Directory.Parent.Parent.FullName 'python\python.exe'
 $systemPython=(Get-Command python.exe -ErrorAction SilentlyContinue).Source
 if($systemPython -and $systemPython -notlike '*\Microsoft\WindowsApps\python.exe'){$candidates+=$systemPython}
 $basePython=$null
 foreach($candidate in $candidates){
  if(!(Test-Path -LiteralPath $candidate)){continue}
  & $candidate -c "import sys; sys.exit(sys.version_info[:2] != (3,12))"
  if($LASTEXITCODE -eq 0){$basePython=$candidate;break}
 }
 if($basePython){& $basePython -m venv .venv}
 elseif(Get-Command py.exe -ErrorAction SilentlyContinue){py.exe -3.12 -m venv .venv}
 else {throw "Install Python 3.12 x64 first."}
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
if(!$venvReady -or $Rebuild -or !(Test-Path .runtime\installed) -or (Get-Content .runtime\installed -Raw).Trim() -ne $stamp){
 & $py -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt --index-url https://pypi.tuna.tsinghua.edu.cn/simple --retries 2
 if($LASTEXITCODE -ne 0){& $py -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt; Check-Exit}
 Invoke-ProjectNpm ci --cache=.tools/cache --prefer-offline --no-fund --no-audit
 Invoke-ProjectNpm run build
 Set-Content .runtime\installed $stamp -Encoding ASCII
}
$inputs=Get-ChildItem web,public -File -Recurse
$inputs+=Get-Item index.html,vite.config.ts
if(!(Test-Path dist-v31\index.html) -or ($inputs | Where-Object LastWriteTime -gt (Get-Item dist-v31\index.html).LastWriteTime)){Invoke-ProjectNpm run build}
if(!(Test-Path models/bge/encoder.onnx) -or !(Test-Path models/bge/vocab.txt)){& $py -m backend.semantic}
& $py -m scripts.migrate_v3
Check-Exit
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
  $model=Start-Process -FilePath $node -ArgumentList "inference/watch.mjs $ModelName 18087" -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Hidden
  for($i=0;$i -lt 120;$i++){if($model.HasExited -or (Test-Endpoint "http://127.0.0.1:18087/health")){break};Start-Sleep -Milliseconds 500}
  if(!(Test-Endpoint "http://127.0.0.1:18087/health")){throw "Model not ready"}
 } catch { Write-Warning "Local model unavailable. Rules only. $_" }
}
try {
 Write-Host "Synthetic data only. Local app: $url   API: $url/docs   Ctrl+C to stop."
 if($NoBrowser){& $py run_server.py --no-browser}
 else {& $py run_server.py}
 Check-Exit
} finally {if($model -and !$model.HasExited){Stop-Process -Id $model.Id}}
