# Multi-Agent Debate System - Architecture Overview

## System Components

```
┌─────────────────────────────────────────────────────────────┐
│                     React Frontend                          │
│                    (Port 3000)                              │
│                                                             │
│  • User inputs question                                     │
│  • Displays debate steps                                    │
│  • Shows final answer                                       │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP POST /api/debate
                       │ {prompt: "question"}
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                   FastAPI Backend                           │
│                    (Port 8001)                              │
│                                                             │
│  ┌───────────────────────────────────────────────────┐     │
│  │         Debate Orchestrator                       │     │
│  │                                                   │     │
│  │  Coordinates all agents in sequence               │     │
│  │  Manages debate flow logic                        │     │
│  │  Handles error recovery                           │     │
│  └────────┬──────────────────────────────────────────┘     │
│           │                                                 │
│           ▼                                                 │
│  ┌───────────────────────────────────────────────────┐     │
│  │              Agent Layer                          │     │
│  │                                                   │     │
│  │  ┌──────────────┐  ┌──────────────┐             │     │
│  │  │   Solver     │  │   Critic     │             │     │
│  │  │  (mistral)   │  │   (phi3)     │             │     │
│  │  │  Temp: 0.7   │  │  Temp: 0.5   │             │     │
│  │  │  300 tokens  │  │   50 tokens  │             │     │
│  │  └──────────────┘  └──────────────┘             │     │
│  │                                                   │     │
│  │  ┌──────────────┐  ┌──────────────┐             │     │
│  │  │   Refiner    │  │    Judge     │             │     │
│  │  │ (llama3.1)   │  │  (mistral)   │             │     │
│  │  │  Temp: 0.6   │  │  Temp: 0.5   │             │     │
│  │  │  300 tokens  │  │  300 tokens  │             │     │
│  │  └──────────────┘  └──────────────┘             │     │
│  └───────────┬───────────────────────────────────────┘     │
└──────────────┼─────────────────────────────────────────────┘
               │ HTTP POST to http://localhost:11434/api/generate
               ▼
┌─────────────────────────────────────────────────────────────┐
│                    Ollama Runtime                           │
│                   (Port 11434)                              │
│                                                             │
│  • Runs models locally                                      │
│  • CPU/GPU compatible                                       │
│  • No external API calls                                    │
│                                                             │
│  Models:                                                    │
│    • mistral:latest                                         │
│    • phi3:latest                                            │
│    • llama3.1:latest                                        │
└─────────────────────────────────────────────────────────────┘


                   ┌───────────────────┐
                   │   MongoDB         │
                   │   (Port 27017)    │
                   │                   │
                   │ • Stores debates  │
                   │ • Stores history  │
                   └───────────────────┘
```

## Debate Flow Sequence

```
START: User submits question
   │
   ▼
┌──────────────────────────────────────────────┐
│ STEP 1: Solver Agent                        │
│                                             │
│ Model: mistral                              │
│ Task: Generate initial answer               │
│ Output: "Paris is the capital of France..." │
└────────────────┬─────────────────────────────┘
                 │
                 ▼
┌──────────────────────────────────────────────┐
│ STEP 2: Critic Agent                        │
│                                             │
│ Model: phi3                                 │
│ Task: Review for errors                     │
│ Output: "OK" or "critique text"             │
└────────────────┬─────────────────────────────┘
                 │
        ┌────────┴────────┐
        │                 │
        ▼                 ▼
    Is "OK"?          Is NOT "OK"?
        │                 │
        │                 ▼
        │    ┌──────────────────────────────────┐
        │    │ STEP 3: Refiner Agent            │
        │    │                                  │
        │    │ Model: llama3.1                  │
        │    │ Task: Improve answer             │
        │    │ Output: Refined answer           │
        │    └────────────┬─────────────────────┘
        │                 │
        │                 ▼
        │    ┌──────────────────────────────────┐
        │    │ STEP 4: Judge Agent              │
        │    │                                  │
        │    │ Model: mistral                   │
        │    │ Task: Final validation           │
        │    │ Output: Final answer             │
        │    └────────────┬─────────────────────┘
        │                 │
        └────────┬────────┘
                 │
                 ▼
         ┌───────────────┐
         │ Return Result │
         │   to User     │
         └───────────────┘
```

## Data Flow

### Request
```json
POST /api/debate
{
  "prompt": "What is machine learning?"
}
```

### Processing
1. **Solver** generates answer → saved to steps[]
2. **Critic** reviews → saved to steps[]
3. **IF** approved → return Solver answer
4. **ELSE** Refiner improves → saved to steps[]
5. **Judge** finalizes → saved to steps[]

### Response
```json
{
  "result": "Machine learning is a subset of AI...",
  "steps": [
    {
      "agent": "Solver",
      "model": "mistral",
      "output": "Initial answer..."
    },
    {
      "agent": "Critic",
      "model": "phi3",
      "output": "The answer lacks..."
    },
    {
      "agent": "Refiner",
      "model": "llama3.1",
      "output": "Improved answer..."
    },
    {
      "agent": "Judge",
      "model": "mistral",
      "output": "Final validated answer..."
    }
  ]
}
```

## Key Features

✅ **Fully Local**: No cloud APIs, complete privacy
✅ **Modular**: Easy to add/modify agents
✅ **Flexible**: CPU and GPU compatible
✅ **Efficient**: Single debate iteration, minimal tokens
✅ **Observable**: Full debate history in response
✅ **Persistent**: All debates saved to MongoDB
✅ **Robust**: Error handling and timeout management

## Performance Characteristics

| Component | Time (GPU) | Time (CPU) |
|-----------|------------|------------|
| Solver    | 5-10s      | 15-25s     |
| Critic    | 3-5s       | 8-15s      |
| Refiner   | 5-10s      | 15-25s     |
| Judge     | 5-10s      | 15-25s     |
| **Total** | **15-30s** | **45-90s** |

## Extension Points

1. **Add More Agents**: Inherit from `OllamaAgent`
2. **Change Models**: Update agent `__init__` methods
3. **Modify Logic**: Edit `DebateOrchestrator.run_debate()`
4. **Add Streaming**: Use Ollama streaming API
5. **Implement Caching**: Add Redis for repeated questions
6. **Multi-round Debates**: Extend debate iterations

## Security & Privacy

🔒 All processing happens locally
🔒 No data sent to external services
🔒 Models run on your hardware
🔒 Full control over all components
