param(
    [ValidateSet("all", "erp", "checkin", "guest")]
    [string]$Only = "all"
)

$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DefaultDatabasePath = Join-Path $Root "instance\sindcon.db"
$GuestRoot = Join-Path $Root "GuestCheckIn_SindCON"
$ErpPort = if ($env:SINDCON_ERP_PORT) { [int]$env:SINDCON_ERP_PORT } else { 5000 }
$CheckInPort = if ($env:CHECKIN_PORT) { [int]$env:CHECKIN_PORT } else { 5050 }
$CheckInHttps = $env:CHECKIN_HTTPS -eq "1"
$CheckInScheme = if ($CheckInHttps) { "https" } else { "http" }
$ManagedPorts = @($ErpPort, $CheckInPort, 4000, 5051) | Sort-Object -Unique

function Resolve-CheckInDatabasePath {
    $ConfiguredPath = if ($env:CHECKIN_DATABASE_PATH) { $env:CHECKIN_DATABASE_PATH } else { $DefaultDatabasePath }
    $ConfiguredPath = [Environment]::ExpandEnvironmentVariables($ConfiguredPath.Trim('"').Trim("'"))

    if ([string]::IsNullOrWhiteSpace($ConfiguredPath)) {
        return $DefaultDatabasePath
    }

    $FullPath = [System.IO.Path]::GetFullPath($ConfiguredPath)
    $PathRoot = [System.IO.Path]::GetPathRoot($FullPath)
    if ($PathRoot -and !(Test-Path -LiteralPath $PathRoot)) {
        Write-Warning "CHECKIN_DATABASE_PATH aponta para uma unidade inexistente ($PathRoot). Usando banco local: $DefaultDatabasePath"
        return $DefaultDatabasePath
    }

    return $FullPath
}

$CheckInDatabasePath = Resolve-CheckInDatabasePath

function Resolve-ProjectPython {
    $NamedVenvPython = Join-Path $Root "sindcon\Scripts\python.exe"
    if (Test-Path -LiteralPath $NamedVenvPython) {
        return $NamedVenvPython
    }

    $VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $VenvPython) {
        return $VenvPython
    }

    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($PythonCommand) {
        return $PythonCommand.Source
    }

    throw "Python nao encontrado. Crie a virtualenv com: py -3.12 -m venv sindcon"
}

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Command
    )

    Write-Host ""
    Write-Host "==> $Title"
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao executar: $Title"
    }
}

function Start-DevServer {
    param(
        [string]$Name,
        [scriptblock]$Command,
        [object[]]$Arguments
    )

    Start-Job -Name $Name -ScriptBlock $Command -ArgumentList $Arguments
}

function Stop-DevServers {
    param([object[]]$Jobs)

    foreach ($Job in $Jobs) {
        if ($Job.State -eq "Running") {
            Stop-Job -Job $Job -ErrorAction SilentlyContinue
        }
        Receive-Job -Job $Job -ErrorAction SilentlyContinue | ForEach-Object {
            Write-Host "[$($Job.Name)] $_"
        }
        Remove-Job -Job $Job -Force -ErrorAction SilentlyContinue
    }

    Stop-ManagedPortProcesses
}

function Stop-ManagedPortProcesses {
    foreach ($Port in $ManagedPorts) {
        $Connections = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        foreach ($Connection in $Connections) {
            $Process = Get-CimInstance Win32_Process -Filter "ProcessId = $($Connection.OwningProcess)" -ErrorAction SilentlyContinue
            if (!$Process) {
                continue
            }
            $CommandLine = [string]$Process.CommandLine
            $ExecutablePath = [string]$Process.ExecutablePath
            $IsProjectPython = $ExecutablePath.StartsWith((Join-Path $Root "sindcon"), [System.StringComparison]::OrdinalIgnoreCase) -or
                $ExecutablePath.StartsWith((Join-Path $Root ".venv"), [System.StringComparison]::OrdinalIgnoreCase)
            $IsProjectNode = $CommandLine.IndexOf($GuestRoot, [System.StringComparison]::OrdinalIgnoreCase) -ge 0
            $IsProjectCommand = $CommandLine.IndexOf($Root, [System.StringComparison]::OrdinalIgnoreCase) -ge 0
            if ($IsProjectPython -or $IsProjectNode -or $IsProjectCommand) {
                Stop-Process -Id $Connection.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
    }
}

function Test-GuestCheckInAvailable {
    return (
        (Test-Path -LiteralPath (Join-Path $GuestRoot "package.json")) -and
        (Test-Path -LiteralPath (Join-Path $GuestRoot "client\package.json")) -and
        (Test-Path -LiteralPath (Join-Path $GuestRoot "server\package.json"))
    )
}

function Ensure-GuestCheckInDependencies {
    if (!(Test-GuestCheckInAvailable)) {
        if ($Only -eq "guest") {
            throw "GuestCheckIn_SindCON nao encontrado em $GuestRoot."
        }
        return
    }

    $NodeModules = Join-Path $GuestRoot "node_modules"
    if (!(Test-Path -LiteralPath $NodeModules)) {
        Invoke-Step "Instalando dependencias Node do GuestCheckIn_SindCON" {
            Push-Location $GuestRoot
            try {
                & npm install
            }
            finally {
                Pop-Location
            }
        }
    }
}

Set-Location $Root
$Python = Resolve-ProjectPython
Stop-ManagedPortProcesses

if (!(Test-Path -LiteralPath (Join-Path $Root ".env")) -and (Test-Path -LiteralPath (Join-Path $Root ".env.example"))) {
    Copy-Item -LiteralPath (Join-Path $Root ".env.example") -Destination (Join-Path $Root ".env")
    Write-Host "Arquivo .env criado a partir de .env.example."
}

$DatabaseDirectory = Split-Path -Parent $CheckInDatabasePath
if ($DatabaseDirectory -and !(Test-Path -LiteralPath $DatabaseDirectory)) {
    New-Item -ItemType Directory -Path $DatabaseDirectory -Force | Out-Null
}

if ($Only -eq "guest") {
    Ensure-GuestCheckInDependencies
}

if ($Only -ne "guest" -and $env:SINDCON_SKIP_MIGRATIONS -ne "1") {
    Invoke-Step "Atualizando banco de dados com Flask-Migrate" {
        $env:FLASK_APP = "app.py"
        & $Python -m flask --app app.py db upgrade
    }
}

$Jobs = @()

try {
    if ($Only -eq "all" -or $Only -eq "erp") {
        $Jobs += Start-DevServer -Name "SindCON_ERP" -Command {
            param($RootPath, $PythonPath, $Port)
            Set-Location $RootPath
            $env:FLASK_APP = "app.py"
            $env:FLASK_DEBUG = "1"
            & $PythonPath -m flask --app app.py run --host 0.0.0.0 --port $Port --no-reload
            if ($LASTEXITCODE -ne 0) {
                throw "SindCON_ERP encerrou com codigo $LASTEXITCODE. Verifique se a porta $Port esta livre."
            }
        } -Arguments @($Root, $Python, $ErpPort)
    }

    if ($Only -eq "all" -or $Only -eq "checkin") {
        $Jobs += Start-DevServer -Name "CheckIn_SindCON" -Command {
            param($RootPath, $PythonPath, $Port, $DatabasePath, $UseHttps)
            Set-Location $RootPath
            $env:CHECKIN_PORT = [string]$Port
            $env:CHECKIN_DATABASE_PATH = $DatabasePath
            $env:CHECKIN_HTTPS = if ($UseHttps) { "1" } else { "0" }
            $env:CHECKIN_DEBUG = "0"
            $env:FLASK_DEBUG = "0"
            & $PythonPath ".\CheckIn_SindCON\app.py"
            if ($LASTEXITCODE -ne 0) {
                throw "CheckIn_SindCON encerrou com codigo $LASTEXITCODE. Verifique se a porta $Port esta livre."
            }
        } -Arguments @($Root, $Python, $CheckInPort, $CheckInDatabasePath, $CheckInHttps)
    }

    if ($Only -eq "guest" -and (Test-GuestCheckInAvailable)) {
        $Jobs += Start-DevServer -Name "GuestCheckIn_API" -Command {
            param($GuestPath)
            Set-Location $GuestPath
            $env:PORT = "4000"
            $env:CORS_ORIGIN = "https://127.0.0.1:5051,https://localhost:5051,http://127.0.0.1:5051,http://localhost:5051"
            & npm run dev:server
        } -Arguments @($GuestRoot)

        $Jobs += Start-DevServer -Name "GuestCheckIn_Portaria" -Command {
            param($GuestPath)
            Set-Location $GuestPath
            $env:VITE_API_URL = "http://127.0.0.1:4000"
            & npm run dev:portaria
        } -Arguments @($GuestRoot)
    }

    Write-Host ""
    Write-Host "Servidores iniciados. Pressione Ctrl+C para encerrar todos."
    if ($Only -eq "all" -or $Only -eq "erp") {
        Write-Host "- SindCON_ERP:     http://localhost:$ErpPort"
    }
    if ($Only -eq "all" -or $Only -eq "checkin") {
        Write-Host "- CheckIn_SindCON: ${CheckInScheme}://localhost:$CheckInPort"
        Write-Host "  Banco CheckIn:   $CheckInDatabasePath"
    }
    if ($Only -eq "guest" -and (Test-GuestCheckInAvailable)) {
        Write-Host "- GuestCheckIn API:      http://localhost:4000"
        Write-Host "- GuestCheckIn Portaria: https://127.0.0.1:5051"
    }
    Write-Host ""

    while ($true) {
        foreach ($Job in $Jobs) {
            Receive-Job -Job $Job -ErrorAction SilentlyContinue | ForEach-Object {
                Write-Host "[$($Job.Name)] $_"
            }

            if ($Job.State -in @("Failed", "Completed", "Stopped")) {
                Receive-Job -Job $Job -ErrorAction SilentlyContinue | ForEach-Object {
                    Write-Host "[$($Job.Name)] $_"
                }
                throw "Servidor $($Job.Name) foi encerrado com estado $($Job.State)."
            }
        }

        Start-Sleep -Milliseconds 800
    }
}
finally {
    Stop-DevServers -Jobs $Jobs
}
