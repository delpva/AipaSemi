# ============================================================
# AipaSemi Installer for Windows
# Run this script once to set up the full app.
# Usage: powershell -ExecutionPolicy Bypass -File install.ps1
# ============================================================

$ErrorActionPreference = "Stop"

function Write-OK($msg)   { Write-Host "[OK]   $msg" -ForegroundColor Green }
function Write-Fail($msg)  { Write-Host "[FAIL] $msg" -ForegroundColor Red; exit 1 }
function Write-Info($msg)  { Write-Host "[INFO] $msg" -ForegroundColor Yellow }

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "=============================================="
Write-Host "   AipaSemi Installer for Windows"
Write-Host "=============================================="
Write-Host ""

# -- Step 1: Check Python 3.10+ --
Write-Info "Checking for Python 3..."
try {
    $pyVer = python --version 2>&1
    if ($pyVer -match "Python (\d+)\.(\d+)") {
        $major = [int]$Matches[1]
        $minor = [int]$Matches[2]
        if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 10)) {
            Write-Fail "Python 3.10 or higher is required. Found: $pyVer"
        }
        Write-OK "Found $pyVer"
    } else {
        Write-Fail "Could not parse Python version. Output: $pyVer"
    }
} catch {
    Write-Fail "Python is not installed or not in PATH. Please install Python 3.10+ from python.org"
}

# -- Step 2: Install pip packages --
Write-Info "Installing Python packages (this may take several minutes)..."
try {
    python -m pip install --upgrade pip --quiet
    python -m pip install -r "$ScriptDir\requirements.txt" --quiet
    Write-OK "Python packages installed"
} catch {
    Write-Fail "Failed to install Python packages. Check your internet connection."
}

# -- Step 3: Check / Install Ollama --
Write-Info "Checking for Ollama..."
$ollamaPath = Get-Command ollama -ErrorAction SilentlyContinue
if (-not $ollamaPath) {
    Write-Info "Ollama not found. Downloading installer..."
    $installerPath = "$env:TEMP\OllamaSetup.exe"
    try {
        Invoke-WebRequest -Uri "https://ollama.com/download/OllamaSetup.exe" -OutFile $installerPath -UseBasicParsing
        Write-Info "Running Ollama installer (this may take a moment)..."
        Start-Process -FilePath $installerPath -ArgumentList "/VERYSILENT" -Wait
        Write-OK "Ollama installed"
    } catch {
        Write-Fail "Failed to download or install Ollama. Please install it manually from https://ollama.com"
    }
} else {
    Write-OK "Ollama already installed"
}

# -- Step 4: Wait for Ollama service --
Write-Info "Waiting for Ollama service to start..."
$maxWait = 30
$waited = 0
while ($waited -lt $maxWait) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:11434" -UseBasicParsing -TimeoutSec 2 -ErrorAction SilentlyContinue
        if ($response.StatusCode -eq 200) {
            break
        }
    } catch {}
    Start-Sleep -Seconds 2
    $waited += 2
}
if ($waited -ge $maxWait) {
    Write-Info "Ollama service may not be running yet. Trying to start it..."
    Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 5
}
Write-OK "Ollama service ready"

# -- Step 5: Pull LLM models --
Write-Host ""
Write-Info "Downloading AI models. This will take several minutes depending on your internet speed."
Write-Info "Models being downloaded:"
Write-Info "  - Qwen 2.5 3B (~2GB)   - for fast conversation and routing"
Write-Info "  - Qwen 2.5 7B (~4.7GB) - for complex reasoning and web search summaries"
Write-Host ""

Write-Info "Downloading Qwen 2.5 3B..."
ollama pull qwen2.5:3b
if ($LASTEXITCODE -ne 0) { Write-Fail "Failed to download Qwen 2.5 3B. Check internet connection." }
Write-OK "Qwen 2.5 3B downloaded"

Write-Info "Downloading Qwen 2.5 7B..."
ollama pull qwen2.5:7b
if ($LASTEXITCODE -ne 0) { Write-Fail "Failed to download Qwen 2.5 7B. Check internet connection." }
Write-OK "Qwen 2.5 7B downloaded"

# -- Step 6: Create Desktop shortcut --
Write-Info "Creating Desktop shortcut..."
try {
    $WshShell = New-Object -ComObject WScript.Shell
    $desktopPath = [Environment]::GetFolderPath("Desktop")
    $shortcut = $WshShell.CreateShortCut("$desktopPath\AipaSemi.lnk")
    $shortcut.TargetPath = (Get-Command python).Source
    $shortcut.Arguments = "`"$ScriptDir\main.py`""
    $shortcut.WorkingDirectory = $ScriptDir
    $shortcut.Description = "AipaSemi AI Assistant"
    $shortcut.Save()
    Write-OK "Desktop shortcut created"
} catch {
    Write-Info "Could not create Desktop shortcut: $_"
}

# -- Step 7: Create Start Menu shortcut --
Write-Info "Creating Start Menu shortcut..."
try {
    $startMenuPath = [Environment]::GetFolderPath("Programs")
    $shortcut = $WshShell.CreateShortCut("$startMenuPath\AipaSemi.lnk")
    $shortcut.TargetPath = (Get-Command python).Source
    $shortcut.Arguments = "`"$ScriptDir\main.py`""
    $shortcut.WorkingDirectory = $ScriptDir
    $shortcut.Description = "AipaSemi AI Assistant"
    $shortcut.Save()
    Write-OK "Start Menu shortcut created"
} catch {
    Write-Info "Could not create Start Menu shortcut: $_"
}

# -- Done --
Write-Host ""
Write-Host "=============================================="
Write-Host "   Installation Complete!" -ForegroundColor Green
Write-Host "=============================================="
Write-Host ""
Write-Host "To start AipaSemi:"
Write-Host "  Option 1: Double-click the 'AipaSemi' shortcut on your Desktop"
Write-Host "  Option 2: python `"$ScriptDir\main.py`""
Write-Host ""
Write-Host "Ollama runs as a background service on Windows — no need to start it manually."
Write-Host ""
