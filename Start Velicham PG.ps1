$ErrorActionPreference = 'Stop'
trap {
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show($_.Exception.Message, 'Velicham PG') | Out-Null
  exit 1
}
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontendUrl = 'http://127.0.0.1:5174/'

function Test-LocalPort($port) {
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $client.Connect('127.0.0.1', [int]$port)
    return $true
  } catch {
    return $false
  } finally {
    $client.Dispose()
  }
}

if (-not (Test-LocalPort 5001)) {
  $python = Join-Path $projectRoot 'backend\venv\Scripts\python.exe'
  if (-not (Test-Path $python)) { $python = Join-Path $projectRoot '.venv\Scripts\python.exe' }
  if (-not (Test-Path $python)) { throw 'Python setup is missing. Reopen this project folder and install the backend requirements.' }
  $env:PORT = '5001'
  Start-Process -FilePath $python -ArgumentList @('app.py') -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden
}

if (-not (Test-LocalPort 5174)) {
  $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
  if (-not $npm) { $npm = Get-Command npm -ErrorAction SilentlyContinue }
  if (-not $npm) { throw 'Node.js is missing. Install Node.js, then start Velicham PG again.' }
  Start-Process -FilePath $npm.Source -ArgumentList @('run', 'dev', '--', '--host', '127.0.0.1', '--port', '5174', '--strictPort') -WorkingDirectory (Join-Path $projectRoot 'frontend') -WindowStyle Hidden
}

$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
  try {
    $response = Invoke-WebRequest -Uri $frontendUrl -TimeoutSec 2
    if ($response.StatusCode -eq 200) { $ready = $true; break }
  } catch { Start-Sleep -Seconds 1 }
}

if (-not $ready) { throw 'Velicham PG did not start. Check that ports 5001 and 5174 are available.' }

Start-Process $frontendUrl

try {
  $health = Invoke-RestMethod -Uri 'http://127.0.0.1:5001/api/health' -TimeoutSec 4
  if ($health.database -ne 'connected') { throw 'The database is not connected.' }
} catch {
  Add-Type -AssemblyName PresentationFramework
  [System.Windows.MessageBox]::Show('Velicham PG is open, but the database could not be reached. Start MySQL and check the backend database settings.', 'Velicham PG') | Out-Null
}
