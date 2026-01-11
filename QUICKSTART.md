# 🚀 Quick Start Guide - Multi-Agent Debate System

## Prerequisites Checklist

✅ Ollama installed and running
✅ Models downloaded: `mistral`, `phi3`, `llama3.1`
✅ Backend server running on port 8001
✅ Frontend running on port 3000

## Start Ollama (if not running)

```bash
# Start Ollama service
ollama serve

# In another terminal, verify models
ollama list
```

## Test Backend

### 1. Health Check
```bash
curl http://localhost:8001/api/health
```

Expected response:
```json
{
  "ollama_status": "running",
  "models_available": {
    "mistral": true,
    "phi3": true,
    "llama3.1": true
  }
}
```

### 2. Run a Debate
```bash
curl -X POST http://localhost:8001/api/debate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is machine learning?"}'
```

### 3. Use Test Script
```bash
cd /app/backend
python3 test_debate.py "Your question here"
```

## API Endpoints Summary

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/` | GET | Health check |
| `/api/health` | GET | Check Ollama status |
| `/api/debate` | POST | Run multi-agent debate |
| `/api/debates` | GET | Get debate history |

## Agent Flow

```
User Question
      ↓
   SOLVER (mistral)
      ↓
   CRITIC (phi3)
      ↓
    [Is OK?]
    ↙     ↘
  YES      NO
   ↓        ↓
Return   REFINER (llama3.1)
Answer      ↓
         JUDGE (mistral)
            ↓
       Final Answer
```

## Typical Response Time

- **With GPU**: 15-30 seconds
- **CPU Only**: 45-90 seconds
- **Per Agent**: 5-15 seconds each

## Frontend Integration

Your React frontend should make requests to:

```javascript
const response = await fetch(`${BACKEND_URL}/api/debate`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ prompt: userQuestion })
});

const data = await response.json();
console.log(data.result);  // Final answer
console.log(data.steps);   // All agent outputs
```

## Troubleshooting

### "Connection refused" on port 11434
→ Start Ollama: `ollama serve`

### "Model not found"
→ Pull models: `ollama pull mistral phi3 llama3.1`

### Slow responses
→ Expected on CPU, faster with GPU
→ Reduce max_tokens in server.py

### Backend not responding
→ Check logs: `tail -f /var/log/supervisor/backend.out.log`
→ Restart: `sudo supervisorctl restart backend`

## Example Questions to Test

1. "What is the speed of light?"
2. "Explain photosynthesis"
3. "What are the benefits of exercise?"
4. "How does the internet work?"
5. "What is artificial intelligence?"

## Monitor Logs

```bash
# Backend logs
tail -f /var/log/supervisor/backend.out.log

# Error logs
tail -f /var/log/supervisor/backend.err.log
```

## Success Indicators

✅ Health endpoint returns `ollama_status: "running"`
✅ All three models show `true` in models_available
✅ Debate request returns result + steps
✅ Response time < 90 seconds
✅ Final answer is coherent and relevant

## Next Steps

1. Test with various prompts
2. Monitor response quality
3. Adjust agent temperatures if needed
4. Build frontend UI for better UX
5. Add streaming responses (optional)
6. Implement caching for repeated questions (optional)

---

**Note**: This is a local system. No cloud APIs, no costs, fully private! 🔒
