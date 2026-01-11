from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List
import uuid
from datetime import datetime, timezone
import requests
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============ Ollama Configuration ============
OLLAMA_BASE_URL = os.environ.get('OLLAMA_URL', 'http://localhost:11434')

# ============ Multi-Agent Debate Models ============

class DebateRequest(BaseModel):
    prompt: str

class DebateResponse(BaseModel):
    result: str
    steps: List[dict] = []

class DebateHistory(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    prompt: str
    result: str
    steps: List[dict]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# ============ Agent Classes ============

class OllamaAgent:
    """Base class for all Ollama agents"""
    
    def __init__(self, model_name: str, temperature: float = 0.7):
        self.model_name = model_name
        self.temperature = temperature
        self.base_url = OLLAMA_BASE_URL
    
    def generate(self, prompt: str, max_tokens: int = 512) -> str:
        """Call Ollama API to generate response"""
        try:
            url = f"{self.base_url}/api/generate"
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": max_tokens
                }
            }
            
            logger.info(f"Calling {self.model_name} with prompt: {prompt[:100]}...")
            response = requests.post(url, json=payload, timeout=120)
            response.raise_for_status()
            
            result = response.json()
            generated_text = result.get('response', '').strip()
            logger.info(f"{self.model_name} response: {generated_text[:100]}...")
            
            return generated_text
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error calling {self.model_name}: {str(e)}")
            raise HTTPException(
                status_code=503,
                detail=f"Failed to connect to Ollama. Ensure Ollama is running and {self.model_name} is available."
            )
        except Exception as e:
            logger.error(f"Unexpected error in {self.model_name}: {str(e)}")
            raise HTTPException(status_code=500, detail=str(e))


class SolverAgent(OllamaAgent):
    """Generates initial answer to user prompt"""
    
    def __init__(self):
        super().__init__(model_name="mistral", temperature=0.7)
    
    def solve(self, user_prompt: str) -> str:
        prompt = f"""You are a helpful AI assistant. Provide a clear, concise answer to the following question.

Question: {user_prompt}

Answer:"""
        return self.generate(prompt, max_tokens=300)


class CriticAgent(OllamaAgent):
    """Critiques the solver's answer"""
    
    def __init__(self):
        super().__init__(model_name="phi3", temperature=0.5)
    
    def critique(self, user_prompt: str, solver_answer: str) -> str:
        prompt = f"""You are a critical reviewer. Analyze the following answer for errors, missing information, or logical flaws.

Question: {user_prompt}

Answer to review: {solver_answer}

If the answer is correct and complete, respond with ONLY the word "OK".
If there are issues, provide a brief critique in 40 tokens or less.

Your response:"""
        return self.generate(prompt, max_tokens=50)


class RefinerAgent(OllamaAgent):
    """Refines the answer based on critique"""
    
    def __init__(self):
        super().__init__(model_name="llama3.1", temperature=0.6)
    
    def refine(self, user_prompt: str, solver_answer: str, critique: str) -> str:
        prompt = f"""You are a refiner. Rewrite the answer to address the critique. Be clear and concise.

Question: {user_prompt}

Original answer: {solver_answer}

Critique: {critique}

Refined answer:"""
        return self.generate(prompt, max_tokens=300)


class JudgeAgent(OllamaAgent):
    """Produces final validated answer"""
    
    def __init__(self):
        super().__init__(model_name="mistral", temperature=0.5)
    
    def judge(self, user_prompt: str, refined_answer: str) -> str:
        prompt = f"""You are a judge. Review the refined answer and produce a single, final, authoritative answer.

Question: {user_prompt}

Refined answer: {refined_answer}

Final answer:"""
        return self.generate(prompt, max_tokens=300)


# ============ Multi-Agent Orchestrator ============

class DebateOrchestrator:
    """Orchestrates the multi-agent debate"""
    
    def __init__(self):
        self.solver = SolverAgent()
        self.critic = CriticAgent()
        self.refiner = RefinerAgent()
        self.judge = JudgeAgent()
    
    def run_debate(self, user_prompt: str) -> dict:
        """Run the full debate cycle"""
        steps = []
        
        # Step 1: Solver generates initial answer
        logger.info("Step 1: Solver generating initial answer...")
        solver_answer = self.solver.solve(user_prompt)
        steps.append({
            "agent": "Solver",
            "model": "mistral",
            "output": solver_answer
        })
        
        # Step 2: Critic reviews the answer
        logger.info("Step 2: Critic reviewing answer...")
        critique = self.critic.critique(user_prompt, solver_answer)
        steps.append({
            "agent": "Critic",
            "model": "phi3",
            "output": critique
        })
        
        # Step 3: Check if critique is OK
        if critique.strip().upper() == "OK" or "OK" in critique.upper()[:10]:
            logger.info("Critique approved. Returning solver answer.")
            return {
                "result": solver_answer,
                "steps": steps
            }
        
        # Step 4: Refiner improves the answer
        logger.info("Step 3: Refiner improving answer...")
        refined_answer = self.refiner.refine(user_prompt, solver_answer, critique)
        steps.append({
            "agent": "Refiner",
            "model": "llama3.1",
            "output": refined_answer
        })
        
        # Step 5: Judge produces final answer
        logger.info("Step 4: Judge producing final answer...")
        final_answer = self.judge.judge(user_prompt, refined_answer)
        steps.append({
            "agent": "Judge",
            "model": "mistral",
            "output": final_answer
        })
        
        return {
            "result": final_answer,
            "steps": steps
        }


# Initialize orchestrator
orchestrator = DebateOrchestrator()

# ============ API Routes ============

@api_router.get("/")
async def root():
    return {"message": "Multi-Agent LLM Debate System", "status": "running"}


@api_router.get("/health")
async def health_check():
    """Check if Ollama is running and models are available"""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        response.raise_for_status()
        models = response.json().get('models', [])
        model_names = [m['name'] for m in models]
        
        required_models = ['mistral', 'phi3', 'llama3.1']
        available = {model: any(model in name for name in model_names) for model in required_models}
        
        return {
            "ollama_status": "running",
            "models_available": available,
            "all_models": model_names
        }
    except Exception as e:
        return {
            "ollama_status": "not running",
            "error": str(e)
        }


@api_router.post("/debate", response_model=DebateResponse)
async def create_debate(request: DebateRequest):
    """Run multi-agent debate on user prompt"""
    try:
        logger.info(f"Starting debate for prompt: {request.prompt}")
        
        # Run the debate
        result = orchestrator.run_debate(request.prompt)
        
        # Save to database
        debate_obj = DebateHistory(
            prompt=request.prompt,
            result=result['result'],
            steps=result['steps']
        )
        
        doc = debate_obj.model_dump()
        doc['timestamp'] = doc['timestamp'].isoformat()
        await db.debates.insert_one(doc)
        
        logger.info("Debate completed successfully")
        return DebateResponse(
            result=result['result'],
            steps=result['steps']
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in debate: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@api_router.get("/debates", response_model=List[DebateHistory])
async def get_debates():
    """Get all debate history"""
    debates = await db.debates.find({}, {"_id": 0}).to_list(100)
    
    for debate in debates:
        if isinstance(debate['timestamp'], str):
            debate['timestamp'] = datetime.fromisoformat(debate['timestamp'])
    
    return debates


# ============ Legacy Routes (keep for compatibility) ============

class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.model_dump()
    status_obj = StatusCheck(**status_dict)
    
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    _ = await db.status_checks.insert_one(doc)
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    
    for check in status_checks:
        if isinstance(check['timestamp'], str):
            check['timestamp'] = datetime.fromisoformat(check['timestamp'])
    
    return status_checks

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
