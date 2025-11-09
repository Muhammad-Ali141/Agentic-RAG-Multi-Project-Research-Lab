# PowerShell script to run evaluation tests
Write-Host "🚀 Starting Agentic RAG Evaluation Tests" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Green

# Check if Python is available
try {
    $pythonVersion = python --version 2>&1
    Write-Host "✅ Python found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Python not found. Please install Python first." -ForegroundColor Red
    exit 1
}

# Check if required files exist
$evalFiles = @("eval/U1.json", "eval/U2.json", "eval/U3.json", "eval/U4.json")
$missingFiles = @()

foreach ($file in $evalFiles) {
    if (Test-Path $file) {
        Write-Host "✅ Found $file" -ForegroundColor Green
    } else {
        Write-Host "❌ Missing $file" -ForegroundColor Red
        $missingFiles += $file
    }
}

if ($missingFiles.Count -gt 0) {
    Write-Host "❌ Missing required files. Cannot run evaluation." -ForegroundColor Red
    exit 1
}

# Run the evaluation script
Write-Host "`n🏃 Running evaluation tests..." -ForegroundColor Yellow
Write-Host "=========================================" -ForegroundColor Yellow

try {
    python run_eval.py
    $exitCode = $LASTEXITCODE
    
    if ($exitCode -eq 0) {
        Write-Host "`n✅ Evaluation completed successfully!" -ForegroundColor Green
        Write-Host "Check eval/detailed_results.json for detailed results." -ForegroundColor Cyan
    } else {
        Write-Host "`n❌ Evaluation completed with failures." -ForegroundColor Red
        Write-Host "Check the output above for details." -ForegroundColor Yellow
    }
    
    exit $exitCode
} catch {
    Write-Host "`n❌ Error running evaluation: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
