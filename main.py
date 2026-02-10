import os
import json
import requests

from typing import List, Optional
from datetime import datetime

import yaml
from fastapi import FastAPI, HTTPException, Header, Depends, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from pydantic import BaseModel, ConfigDict
from dotenv import load_dotenv


# Load environment variables
load_dotenv()

DEFAULT_SYSTEM_PROMPT = """You are an expert in YAML configuration for an Agent Platform. 
Your goal is to take a user's raw input (which might include a URL and a description) and convert it into a valid YAML format.

The YAML structure must be exactly like this:
```yaml
app:
  name: "Agent Name"
  description: "Short description"
  icon: "robot" # Choose a relevant lucide icon name (e.g. robot, code, search, web, chat, etc.)
  icon_background: "#EFEFEF" # Choose a nice pastel interface color
data:
  class: "Category" # e.g. Office, Coding, Search, various
  src: "The URL provided by user"
```

Rules:
1. Extract the URL from the input. If multiple, use the most likely main application URL.
2. Infer a good name and description if not explicitly provided.
3. Choose an icon that fits the description.
4. ONLY return the YAML code block. Do not include markdown formatting like ```yaml ... ``` if possible, or just the raw YAML.
"""


DEFAULT_SYSTEM_PROMPT = """You are an expert in YAML configuration for an Agent Platform. 
Your goal is to take a user's raw input (which might include a URL and a description) and convert it into a valid YAML format.

The YAML structure must be exactly like this:
```yaml
app:
  name: "Agent Name"
  description: "Short description"
  icon: "robot" # Choose a relevant lucide icon name (e.g. robot, code, search, web, chat, etc.)
  icon_background: "#EFEFEF" # Choose a nice pastel interface color
data:
  class: "Category" # e.g. Office, Coding, Search, various
  src: "The URL provided by user"
```

Rules:
1. Extract the URL from the input. If multiple, use the most likely main application URL.
2. Infer a good name and description if not explicitly provided.
3. Choose an icon that fits the description.
4. ONLY return the YAML code block. Do not include markdown formatting like ```yaml ... ``` if possible, or just the raw YAML.
"""


# Configuration
DB_URL = os.getenv("DB_URL", "mysql+pymysql://user:password@localhost/db_name")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "CHANGE_ME_PLEASE")

# Database Setup
engine = create_engine(DB_URL, pool_recycle=3600)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Models
class Agent(Base):
    __tablename__ = "agents"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), index=True)
    description = Column(Text)
    icon = Column(String(50))
    icon_background = Column(String(50))
    category = Column(String(100), index=True) # Mapped from 'class'
    iframe_url = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

class VisitLog(Base):
    __tablename__ = "visit_logs"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, index=True)
    agent_name = Column(String(255))
    ip_address = Column(String(50))
    visited_at = Column(DateTime, default=datetime.utcnow)

class SystemConfig(Base):
    __tablename__ = "system_configs"

    key = Column(String(50), primary_key=True)
    value = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Pydantic Schemas
class AgentCreateRequest(BaseModel):
    yaml_content: str

class AgentResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    icon: Optional[str]
    icon_background: Optional[str]
    category: Optional[str]
    iframe_url: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)



class SystemConfigItem(BaseModel):
    key: str
    value: str

class GenerateConfigRequest(BaseModel):
    prompt: str

class TestLLMRequest(BaseModel):
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None


class LogResponse(BaseModel):
    id: int

    agent_name: str
    ip_address: str
    visited_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

# App Setup

app = FastAPI(title="Smart Agent Middleware")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Auth Dependency
def verify_admin(x_admin_token: str = Header(...)):
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="Invalid Admin Token")

# Routes

@app.post("/api/agents/{agent_id}/visit")
def log_visit(agent_id: int, request: Request, db: Session = Depends(get_db)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    client_ip = request.client.host
    # Try to get real IP if behind proxy (like Nginx)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        client_ip = forwarded.split(",")[0]

    log = VisitLog(
        agent_id=agent.id,
        agent_name=agent.name,
        ip_address=client_ip
    )
    db.add(log)
    db.commit()
    return {"status": "ok"}

@app.get("/api/admin/logs", response_model=List[LogResponse])
def get_logs(db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    logs = db.query(VisitLog).order_by(VisitLog.id.desc()).limit(100).all()
    return logs

@app.get("/api/admin/config")
def get_system_config(db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    configs = db.query(SystemConfig).all()
    config_dict = {c.key: c.value for c in configs}
    # Ensure default prompt is returned if not set
    if 'llm_system_prompt' not in config_dict or not config_dict['llm_system_prompt']:
        config_dict['llm_system_prompt'] = DEFAULT_SYSTEM_PROMPT
    return config_dict


@app.post("/api/admin/config")
def set_system_config(config: SystemConfigItem, db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    item = db.query(SystemConfig).filter(SystemConfig.key == config.key).first()
    if item:
        item.value = config.value
    else:
        item = SystemConfig(key=config.key, value=config.value)
        db.add(item)
    db.commit()
    return {"status": "ok"}

@app.post("/api/admin/test-llm")
def test_llm_connection(payload: TestLLMRequest, db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    # Use provided config or fallback to saved config
    api_key = payload.api_key
    base_url = payload.base_url
    model = payload.model

    if not api_key:
        configs = db.query(SystemConfig).all()
        config_dict = {c.key: c.value for c in configs}
        api_key = config_dict.get('llm_api_key')
        base_url = config_dict.get('llm_base_url')
        model = config_dict.get('llm_model')

    if not api_key:
        raise HTTPException(status_code=400, detail="API Key not provided and not found in settings.")
    
    base_url = base_url or "https://api.deepseek.com"
    model = model or "deepseek-chat"

    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        data = {
            "model": model,
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
            "max_tokens": 10
        }
        
        url = base_url
        if not url.endswith("/chat/completions"):
             url = f"{url.rstrip('/')}/chat/completions"

        response = requests.post(url, headers=headers, json=data, timeout=10)
        response.raise_for_status()
        return {"status": "ok", "message": "Connection successful!"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Connection failed: {str(e)}")


@app.post("/api/agents/generate-config")
def generate_agent_config(payload: GenerateConfigRequest, db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    # 1. Get LLM Settings
    configs = db.query(SystemConfig).all()
    config_dict = {c.key: c.value for c in configs}
    
    api_key = config_dict.get('llm_api_key')
    base_url = config_dict.get('llm_base_url')
    model = config_dict.get('llm_model', 'deepseek-chat')
    custom_system_prompt = config_dict.get('llm_system_prompt')

    if not api_key or not base_url:
        raise HTTPException(status_code=400, detail="LLM not configured. Please go to settings.")

    # Use custom prompt if available, otherwise default
    system_prompt = custom_system_prompt if custom_system_prompt and custom_system_prompt.strip() else DEFAULT_SYSTEM_PROMPT

    user_prompt = f"User Input:\n{payload.prompt}\n\nPlease generate the YAML."



    # 3. Call LLM
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": False
        }
        
        # Ensure base_url ends with /chat/completions if not present, or use as is if user provided full path
        # Common convention: base_url is "https://api.deepseek.com", we append "/chat/completions"
        url = base_url
        if not url.endswith("/chat/completions"):
             url = f"{url.rstrip('/')}/chat/completions"

        response = requests.post(url, headers=headers, json=data, timeout=30)
        response.raise_for_status()
        
        result = response.json()
        content = result['choices'][0]['message']['content']
        
        # Cleanup code blocks if present
        if "```yaml" in content:
            content = content.split("```yaml")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.replace("```", "").strip()
            
        return {"yaml": content}

    except Exception as e:
        print(f"LLM Call Error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate config: {str(e)}")


# ... (create_agent, delete_agent)


@app.get("/api/agents", response_model=List[AgentResponse])
def get_agents(search: str = Query(None), db: Session = Depends(get_db)):
    query = db.query(Agent)
    if search:
        query = query.filter(
            (Agent.name.ilike(f"%{search}%")) |
            (Agent.description.ilike(f"%{search}%")) |
            (Agent.category.ilike(f"%{search}%"))
        )
    return query.order_by(Agent.id.desc()).all()

@app.post("/api/agents", response_model=AgentResponse)
def create_agent(payload: AgentCreateRequest, db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    try:
        data = yaml.safe_load(payload.yaml_content)
    except yaml.YAMLError as e:
        raise HTTPException(status_code=400, detail=f"Invalid YAML: {str(e)}")

    if not data or 'app' not in data or 'data' not in data:
         raise HTTPException(status_code=400, detail="Invalid YAML Structure: Missing 'app' or 'data' keys")

    app_info = data.get('app', {})
    agent_data = data.get('data', {})

    # Extract fields with safe defaults
    name = app_info.get('name', 'Untitled Agent')
    description = app_info.get('description', '')
    icon = app_info.get('icon', 'robot')
    icon_background = app_info.get('icon_background', '#EFEFEF')
    
    category = agent_data.get('class', 'Uncategorized')
    
    # Handle possible typo in YAML (src vs scr)
    iframe_url = agent_data.get('src') or agent_data.get('scr')
    if not iframe_url:
         raise HTTPException(status_code=400, detail="Missing iframe URL (src or scr) in YAML")

    new_agent = Agent(
        name=name,
        description=description,
        icon=icon,
        icon_background=icon_background,
        category=category,
        iframe_url=iframe_url
    )
    
    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)
    return new_agent

@app.put("/api/agents/{agent_id}", response_model=AgentResponse)
def update_agent(agent_id: int, payload: AgentCreateRequest, db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    try:
        data = yaml.safe_load(payload.yaml_content)
    except yaml.YAMLError as e:
        raise HTTPException(status_code=400, detail=f"Invalid YAML: {str(e)}")

    if not data or 'app' not in data or 'data' not in data:
        raise HTTPException(status_code=400, detail="Invalid YAML Structure: Missing 'app' or 'data' keys")

    app_info = data.get('app', {})
    agent_data = data.get('data', {})

    agent.name = app_info.get('name', agent.name)
    agent.description = app_info.get('description', agent.description)
    agent.icon = app_info.get('icon', agent.icon)
    agent.icon_background = app_info.get('icon_background', agent.icon_background)
    agent.category = agent_data.get('class', agent.category)

    iframe_url = agent_data.get('src') or agent_data.get('scr')
    if iframe_url:
        agent.iframe_url = iframe_url

    db.commit()
    db.refresh(agent)
    return agent

@app.delete("/api/agents/{agent_id}")
def delete_agent(agent_id: int, db: Session = Depends(get_db), token: str = Depends(verify_admin)):
    agent = db.query(Agent).filter(Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    db.delete(agent)
    db.commit()
    return {"message": "Agent deleted successfully"}

# Static Files
# app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_index():
    return FileResponse('static/index.html')

@app.get("/chat/{agent_id}")
async def read_chat(agent_id: int):
    # We serve the same html, the frontend will derive ID from URL or query
    # But since user wants /chat/{agent_id}, we serve a specific chat html
    return FileResponse('static/chat.html')

if __name__ == "__main__":
    import uvicorn
    # Create tables if they don't exist (Quick dev mode)
    Base.metadata.create_all(bind=engine)
    uvicorn.run(app, host="0.0.0.0", port=8000)
