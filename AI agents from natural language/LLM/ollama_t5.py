# ollama_client.py
import requests
from pydantic import BaseModel
from typing import List


# Define schema
class Agent_Char(BaseModel):
    character: str
    characteristics: List[str]


def get_agent_character(prompt: str, model: str = None) -> Agent_Char:
    """
    Call Ollama API and validate response against Agent_Char schema.
    """
    if model=='small':
        model = "phi:2.7b"
    if model=='medium':
        model = "gemma3:4b"
    if model=='high':
        model = "gemma2:9b"
    if model==None:
        model = "phi:2.7b"
    url = "http://54.245.235.198:8000/ollama_call"

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "format": Agent_Char.model_json_schema()
    }

    response = requests.post(url, json=payload)
    response.raise_for_status()
    result = response.json()

    # Ollama usually wraps JSON in message.content
    content = result["message"]["content"]

    # Strict validation
    agent = Agent_Char.model_validate_json(content)
    return agent

# agent_data={'agent_name': 'Gym Trainer', 'agent_character': 'A Gym Trainer who understands the problem clearly and provides appropriate exercises to work with', 'model_name': 'medium'}
# user_data={'username': 'Sankalp', 'age': 24, 'gender': 'Male'}
# prompt_for_agent_character=f"""
# You are a persona/character generator, you will be provided with several parameters with which you need to develop a character.
# User Persona : {user_data}
# Agent Persona : {agent_data}

# Instructions:
# 1. You need to develop a characteristics for a character.
# 2. Provide a characteristics of a character who would suit best for helping or assisting the user with provided "User Persona" for a character with provided "Agent Persona".
# 3. You also need to provide a name for that character based on the same parameter.
# 4. You need to provide me the output in the following JSON format:
#     {{
#         "character" : <appropriate_name>,
#         "characteristics" :[<characteristics_1>,<characteristics_2>,<characteristics_3>......<characteristics_n>]
#     }}
# Strictly provide output in JSON format
# """
# print(get_agent_character(prompt_for_agent_character,"medium"))

