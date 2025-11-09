# PowerShell script to set up environment variables for the Agentic RAG system
# Run this script before using the system

Write-Host "Setting up environment variables for Agentic RAG system..." -ForegroundColor Green

# Set Groq API Key
$env:GROQ_API_KEY="YOUR_GROK_API_KEY"
Write-Host "✓ GROQ_API_KEY set" -ForegroundColor Green

# Disable telemetry for Chroma
$env:CHROMADB_ALLOW_TELEMETRY="false"
$env:CHROMA_TELEMETRY_DISABLED="1"
Write-Host "✓ Telemetry disabled" -ForegroundColor Green

Write-Host "`nEnvironment setup complete!" -ForegroundColor Green
Write-Host "You can now run the system with:" -ForegroundColor Yellow
Write-Host "  python -m app.main --tenant U1 --query 'What is genomics?'" -ForegroundColor Cyan
Write-Host "  python -m app.main --tenant U1 --chat" -ForegroundColor Cyan
Write-Host "`nTo verify setup, run:" -ForegroundColor Yellow
Write-Host "  echo `$env:GROQ_API_KEY" -ForegroundColor Cyan
