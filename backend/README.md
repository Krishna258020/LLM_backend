# Multi-Agent LLM Debate System Backend

A production-quality FastAPI backend that orchestrates debates between multiple local LLMs using Ollama.

## Architecture

```
User Prompt → FastAPI → Orchestrator → [Solver → Critic → Refiner → Judge] → Final Answer
```

## Agents

### 1. Solver Agent (mistral)
- **Purpose**: Generate initial answer to user prompt
- **Temperature**: 0.7
- **Max Tokens**: 300

### 2. Critic Agent (phi3)
- **Purpose**: Review solver's answer for errors or gaps
- **Temperature**: 0.5
- **Max Tokens**: 50
- **Output**: "OK" if approved, or brief critique (max 40 tokens)

### 3. Refiner Agent (llama3.1)
- **Purpose**: Improve answer based on critique
- **Temperature**: 0.6
- **Max Tokens**: 300

### 4. Judge Agent (mistral)
- **Purpose**: Produce final validated answer
- **Temperature**: 0.5
- **Max Tokens**: 300

## Debate Logic Flow

1. **Solver** generates initial answer
2. **Critic** reviews the answer
3. **IF** Critic says "OK" → Return solver answer
4. **ELSE** → Refiner improves answer
5. **Judge** produces final answer

## API Endpoints

### GET /api/
Health check endpoint
```json
{
  "message": "Multi-Agent LLM Debate System",
  "status": "running"
}
```

### GET /api/health
Check Ollama connection and model availability
```json
{
  "ollama_status": "running",
  "models_available": {
    "mistral": true,
    "phi3": true,
    "llama3.1": true
  },
  "all_models": ["mistral:latest", "phi3:latest", "llama3.1:latest"]
}
```

### POST /api/debate
Run a multi-agent debate

**Request:**
```json
{
  "prompt": "What is the capital of France?"
}
```

**Response:**
```json
{
  "result": "The capital of France is Paris...",
  "steps": [
    {
      "agent": "Solver",
      "model": "mistral",
      "output": "..."
    },
    {
      "agent": "Critic",
      "model": "phi3",
      "output": "OK"
    }
  ]
}
```

### GET /api/debates
Get all debate history from database

## Environment Variables

Create `.env` file in `/app/backend/`:

```env
MONGO_URL="mongodb://localhost:27017"
DB_NAME="test_database"
CORS_ORIGINS="*"
OLLAMA_URL="http://localhost:11434"
```

## Prerequisites

1. **Ollama** must be installed and running
   ```bash
   # Check if running
   curl http://localhost:11434/api/tags
   ```

2. **Models** must be downloaded
   ```bash
   ollama pull mistral
   ollama pull phi3
   ollama pull llama3.1
   ```

## Installation

```bash
cd /app/backend
pip install -r requirements.txt
```

## Running

The backend runs via supervisor on port 8001:

```bash
# Restart backend
sudo supervisorctl restart backend

# Check logs
tail -f /var/log/supervisor/backend.out.log
```

## Testing

### Test health endpoint
```bash
curl http://localhost:8001/api/health
```

### Test debate endpoint
```bash
curl -X POST http://localhost:8001/api/debate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is the speed of light?"}'
```

## Error Handling

- **Ollama not running**: Returns 503 with helpful error message
- **Model unavailable**: Returns 503 with model name
- **Timeout**: 120 second timeout per agent call
- **Network errors**: Gracefully handled with logging

## Logging

All agent calls are logged with:
- Agent name
- Model used
- Prompt preview
- Response preview

View logs:
```bash
tail -f /var/log/supervisor/backend.out.log
```

## Database Schema

### debates collection
```json
{
  "id": "uuid",
  "prompt": "user question",
  "result": "final answer",
  "steps": [
    {
      "agent": "agent name",
      "model": "model name",
      "output": "agent output"
    }
  ],
  "timestamp": "ISO datetime"
}
```

## Performance

- Average debate time: 30-60 seconds (depending on model speed)
- CPU compatible (slower)
- GPU accelerated (faster)
- Max 1 debate iteration per request

## Extending the System

### Add new agent
```python
class MyAgent(OllamaAgent):
    def __init__(self):
        super().__init__(model_name="my_model", temperature=0.7)
    
    def process(self, input_text: str) -> str:
        prompt = f"Custom prompt: {input_text}"
        return self.generate(prompt, max_tokens=200)
```

### Modify debate logic
Edit `DebateOrchestrator.run_debate()` method in `server.py`

### Change models
Update agent `__init__` methods with different model names

## Troubleshooting

### "Connection refused" error
- Ensure Ollama is running: `ollama serve`
- Check OLLAMA_URL in .env

### Model not found
- Pull model: `ollama pull <model_name>`
- List models: `ollama list`

### Slow responses
- Use smaller models
- Enable GPU acceleration
- Reduce max_tokens

## Security Notes

- No authentication (add JWT if needed)
- CORS set to "*" (restrict in production)
- No rate limiting (add if needed)
- Local only (no cloud exposure)
