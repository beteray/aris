$models = @(
    "qwen3:8b",
    "qwen3-embedding:0.6b",
    "gemma3:4b",
    "qwen3-vl:8b-instruct"
)

foreach ($model in $models) {
    Write-Host "Pulling $model..."
    & ollama pull $model
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "ollama pull failed for $model. Continuing."
    }
}

Write-Host "Installed Ollama models:"
& ollama list
if ($LASTEXITCODE -ne 0) {
    Write-Warning "ollama list failed. Check that Ollama is installed and running."
}
