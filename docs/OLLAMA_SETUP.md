# Ollama Setup

Install Ollama, start it, and pull the current role models:

```powershell
ollama pull qwen3:8b
ollama pull qwen2.5:7b
ollama pull gemma3:4b
ollama pull qwen3-embedding:0.6b
ollama pull qwen3-vl:8b-instruct
ollama serve
```

A.R.I.S. role defaults:

- MAIN_CHAT: `qwen3:8b`
- FAST_COMMAND: `gemma3:4b`
- MEMORY_EMBEDDING: `qwen3-embedding:0.6b`
- VISION_SCREEN: `qwen3-vl:8b-instruct`
- CODING: `qwen3:8b`

Smoke checks:

```powershell
.\.venv\Scripts\python.exe tools\check_ollama.py
.\.venv\Scripts\python.exe tools\check_model_roles.py
.\.venv\Scripts\python.exe tools\check_vision_model.py
```
