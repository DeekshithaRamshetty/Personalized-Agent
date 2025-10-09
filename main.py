from utils.datapushing import DataPusher, UserPersona
from LLM.ollama_t5 import get_agent_character
import sqlite3
import json
import ast

def start():
    user_persona = UserPersona()
    user_data = user_persona.signup()
    print("User Data:", user_data)

    data_pusher = DataPusher()

    # Push user data and get user_id
    user_id = data_pusher.push_user_data(user_data)

    # Check if a new agent was created or an existing agent was selected
    if 'new_agent' in user_data:
        agent_data = user_data['new_agent']
        agent_char = prompting_agent_designer(user_data, agent_data)
        agent_data['agent_name'] = agent_char.character
        agent_data['agent_characteristics'] = agent_char.characteristics
        data_pusher.push_agent_data_raw(user_id, agent_data)
    
    elif 'selected_agent_id' in user_data:
        # Fetch the entire row of the selected agent
        conn = sqlite3.connect("DB/users.db")
        cursor = conn.cursor()
        cursor.execute('''SELECT * FROM agent_details WHERE agent_id = ?''', (user_data['selected_agent_id'],))
        agent_row = cursor.fetchone()
        conn.close()

        if agent_row:
            agent_data = {
                "agent_id": agent_row[0],
                "user_id": agent_row[1],
                "agent_name": agent_row[2],
                "agent_character": agent_row[3],
                "agent_name" : agent_row[4],
                "agent_characteristics" :agent_row[5],
                "model_name": agent_row[6]
            }
        else:
            agent_data = None

    if agent_data:
        prompting_main_agent(user_data, agent_data)

    data_pusher.commit_and_close()

def prompting_agent_designer(user_data, agent_data):
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    print(agent_data)
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    prompt_for_agent_character=f"""
    You are a persona/character generator, you will be provided with several parameters with which you need to develop a character.
    User Persona : {user_data}
    Agent Persona : {agent_data}

    Instructions:
    1. You need to develop a characteristics for a character.
    2. Provide a characteristics of a character who would suit best for helping or assisting the user with provided "User Persona" for a character with provided "Agent Persona".
    3. You also need to provide a name for that character based on the same parameter.
    4. You need to provide me the output in the following JSON format:
        {{
            "character" : <appropriate_name>,
            "characteristics" :[<characteristics_1>,<characteristics_2>,<characteristics_3>......<characteristics_n>]
        }}
    Strictly provide output in JSON format
    """
    agent_char=get_agent_character(prompt_for_agent_character,agent_data['model_name'])
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    print(agent_char)
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    print(type(agent_char))
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    return agent_char

def prompting_main_agent(user_data, agent_data):
    query = input("Enter your query: ")
    #print(user_data)
    try:
        characteristics_list = ast.literal_eval(agent_data['agent_characteristics'])
    except Exception as e:
        print("Error parsing characteristics:", e)
        characteristics_list = [agent_data['agent_characteristics']]  # fallback
    # Join the list into a formatted string
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    print(characteristics_list)
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    characteristics_str = "\n        ".join(characteristics_list)
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    print(characteristics_str)
    print("+++++++++++++++++++++++++++++++++++++++++++++++++++=")
    prompt_for_main_agent=f"""
    You are a helpful assistant with the name {agent_data['agent_name']}
    and
    your characteristics are as follows:
    {characteristics_str}
    you will be helping out a user with the user details :
        User's Name : {user_data['username']}
        User's Age : {user_data['age']}
        User's Gender : {user_data['gender']}

    Now answer the following question based on the above provided details:
    {query}
    """
    print(prompt_for_main_agent)

if __name__ == "__main__":
    start()