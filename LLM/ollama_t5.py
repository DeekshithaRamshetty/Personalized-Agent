# ollama_client.py
import requests
import os
from dotenv import load_dotenv
from pydantic import BaseModel
from typing import List

# Load environment variables
load_dotenv()


# Define schema
class Agent_Char(BaseModel):
    character: str
    characteristics: List[str]


def get_agent_character(prompt: str, model: str = None) -> Agent_Char:
    """
    Call local Ollama API and validate response against Agent_Char schema.
    """
    if model=='small':
        model = "phi4-mini:latest"
    if model=='medium':
        model = "llama3.2:3b"
    if model=='large':
        model = "llama3.1:8b"
    if model==None:
        model = "llama3.2:3b"
    
    url = os.getenv('OLLAMA_URL', 'http://54.245.235.198:8002/ollama_call')
    print("r555555555555555555555555555555555555555555555555555555555555555555555555555")
    print(model)
    print("r555555555555555555555555555555555555555555555555555555555555555555555555555")

    payload = {
        "model": "llama3.2:3b",
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "format": Agent_Char.model_json_schema(),
        "stream": False
    }

    response = requests.post(url, json=payload)
    response.raise_for_status()
    result = response.json()

    # Local Ollama response format
    content = result["message"]["content"]

    # Strict validation
    agent = Agent_Char.model_validate_json(content)
    return agent

def get_agent_response(prompt: str, model: str = None) -> str:
    """
    Call local Ollama API for general text responses.
    """
    if model=='small':
        model = "phi4-mini:latest"
    if model=='medium':
        model = "llama3.2:3b"
    if model=='large':
        model = "llama3.1:8b"
    if model==None:
        model = "llama3.2:3b"
    url = os.getenv('OLLAMA_URL', 'http://54.245.235.198:8002/ollama_call')
    print("r555555555555555555555555555555555555555555555555555555555555555555555555555")
    print(model)
    print("r555555555555555555555555555555555555555555555555555555555555555555555555555")
    payload = {
        "model": "llama3.2:3b",
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "stream": False
    }

    response = requests.post(url, json=payload)
    response.raise_for_status()
    result = response.json()

    return result["message"]["content"]
