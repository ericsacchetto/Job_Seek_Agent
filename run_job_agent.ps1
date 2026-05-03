# Job Seek Agent - Scheduled Task Runner
# This script is designed to run via Windows Task Scheduler
# It activates the virtual environment and runs the full job search and analysis pipeline

param(
    [switch]$DebugMode = $false
)

# Get script directory
$ScriptDir = Split-Path -Parent -Path $MyInvocation.MyCommand.Definition
Set-Location $ScriptDir

# Logging setup
$LogFile = Join-Path $ScriptDir "logs" "job_agent_$(Get-Date -Format 'yyyyMMdd_HHmmss').log"
$LogDir = Split-Path -Parent -Path $LogFile
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
}

function Log {
    param([string]$Message, [string]$Level = "INFO")
    $Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $LogMessage = "[$Timestamp] [$Level] $Message"
    Add-Content -Path $LogFile -Value $LogMessage
    if ($DebugMode) {
        Write-Host $LogMessage
    }
}

Log "========================================" "INFO"
Log "Job Seek Agent - Scheduled Run Started" "INFO"
Log "========================================" "INFO"

try {
    # Activate virtual environment
    Log "Activating virtual environment..." "INFO"
    & ".\\.venv\\Scripts\\Activate.ps1"
    if (-not $?) {
        throw "Failed to activate virtual environment"
    }
    Log "Virtual environment activated" "INFO"
    
    # Run the agent with full pipeline
    Log "Starting full job search and analysis pipeline..." "INFO"
    & python agent.py full-run
    
    if ($LASTEXITCODE -eq 0) {
        Log "Pipeline completed successfully" "INFO"
        Log "========================================" "INFO"
    } else {
        Log "Pipeline exited with code: $LASTEXITCODE" "ERROR"
        Log "========================================" "ERROR"
        exit $LASTEXITCODE
    }
}
catch {
    Log "Error: $_" "ERROR"
    Log "Stack trace: $($_.ScriptStackTrace)" "ERROR"
    Log "========================================" "ERROR"
    exit 1
}
