from utils.datapushing import DataPusher, UserPersona
from LLM.ollama_t5 import get_agent_character, get_agent_response
import sqlite3
import json
import ast

def create_session(user_id, agent_id, session_name, conn):
    """Create a new session and return session_id."""
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO sessions (user_id, agent_id, session_name)
                      VALUES (?, ?, ?)''', (user_id, agent_id, session_name))
    conn.commit()
    return cursor.lastrowid

def save_message(session_id, role, message, conn):
    """Save a message under the correct session."""
    cursor = conn.cursor()
    cursor.execute('''INSERT INTO chat_history (session_id, role, message)
                      VALUES (?, ?, ?)''', (session_id, role, message))
    conn.commit()

def get_session_history(session_id, conn):
    """Get all messages for a session in the required format."""
    cursor = conn.cursor()
    cursor.execute('''SELECT role, message FROM chat_history 
                      WHERE session_id = ? ORDER BY timestamp''', (session_id,))
    rows = cursor.fetchall()
    return [{"role": row[0], "message": row[1]} for row in rows]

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
    else:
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
    data_pusher = DataPusher()
    user_id = user_data.get('user_id') or user_data.get('selected_agent_id')
    agent_id = agent_data.get('agent_id')
    
    # Create a new session for this conversation
    session_name = f"Chat with {agent_data['agent_name']}"
    session_id = data_pusher.create_session(user_id, agent_id, session_name)
    print(f"Started new session: {session_name} (ID: {session_id})")
    
    while True:
        query = input("\nEnter your query (or 'quit' to exit): ")
        if query.lower() == 'quit':
            break
            
        # Save user query to chat history
        data_pusher.save_message(session_id, "user", query)
        
        # Get chat history for context
        chat_history = data_pusher.get_session_history(session_id)
        
        try:
            characteristics_list = ast.literal_eval(agent_data['agent_characteristics'])
        except Exception as e:
            characteristics_list = [agent_data['agent_characteristics']]
        
        characteristics_str = "\n        ".join(characteristics_list)
        
        # Build context from chat history
        history_context = ""
        if len(chat_history) > 1:
            history_context = "\n\nPrevious conversation context:\n"
            for msg in chat_history[:-1]:
                history_context += f"{msg['role'].title()}: {msg['message']}\n"
        
        prompt_for_main_agent = f"""
    You are a helpful assistant with the name {agent_data['agent_name']}
    and your characteristics are as follows:
        {characteristics_str}
    
    You are helping a user with these details:
        User's Name: {user_data['username']}
        User's Age: {user_data['age']}
        User's Gender: {user_data['gender']}
    {history_context}
    
    Based on the conversation history and user context, provide helpful suggestions and answer the following question:
    {query}
    """
        
        # Get response from LLM
        response = get_agent_response(prompt_for_main_agent, agent_data['model_name'])
        print(f"\n{agent_data['agent_name']}: {response}")
        
        # Save bot response to chat history
        data_pusher.save_message(session_id, "bot", response)
        
        # Display current session's chat history
        print(f"\n=== Session {session_id} Chat History ===")
        current_history = data_pusher.get_session_history(session_id)
        for msg in current_history:
            role_display = "You" if msg['role'] == "user" else agent_data['agent_name']
            print(f"{role_display}: {msg['message']}")
        print("==================\n")
    
    data_pusher.commit_and_close()

if __name__ == "__main__":
    start()