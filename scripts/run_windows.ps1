Write-Host "Creating virtual environment..."
python -m venv .venv
. .\.venv\Scripts\Activate.ps1

Write-Host "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

& "D:\Ollama\app\ollama.exe" serve
ollama pull llama3.1:8b
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/tags

Write-Host "Ingesting sample project..."
python -m app.rag.ingest --source sample_project --reset

Write-Host "Start API with:"
Write-Host "uvicorn app.api.main:app --reload --port 8000"
Write-Host "Start UI in another terminal with:"
Write-Host "streamlit run ui/streamlit_app.py"
