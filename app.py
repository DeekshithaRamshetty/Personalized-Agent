from flask import Flask, render_template, request, jsonify, session
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'AI agents from natural language'))

from utils.datapushing import DataPusher
from LLM.ollama_t5 import get_agent_character, get_agent_response
import sqlite3
import json
import ast
import threading
import re
import time
from contextlib import contextmanager

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# Database connection helper
@contextmanager
def get_db_connection(db_path="DB/users.db", timeout=30):
    conn = None
    try:
        conn = sqlite3.connect(db_path, timeout=timeout)
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.execute('PRAGMA synchronous=NORMAL;')
        conn.execute('PRAGMA cache_size=10000;')
        conn.execute('PRAGMA temp_store=MEMORY;')
        yield conn
    except sqlite3.OperationalError as e:
        if conn:
            conn.rollback()
        raise e
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

@app.route('/')
def index():
    if 'authenticated' not in session:
        return render_template('auth.html')
    return render_template('index.html')

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''CREATE TABLE IF NOT EXISTS auth_users (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                username TEXT UNIQUE,
                                password TEXT,
                                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                            )''')
            
            cursor.execute('''SELECT id, username FROM auth_users WHERE username = ? AND password = ?''', 
                          (username, password))
            user = cursor.fetchone()
            
            if user:
                session['authenticated'] = True
                session['auth_user_id'] = user[0]
                session['auth_username'] = user[1]
                return jsonify({'status': 'success'})
            else:
                return jsonify({'error': 'Invalid credentials'}), 401
                
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/register', methods=['POST'])
def register():
    try:
        data = request.json
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'error': 'Username and password required'}), 400
            
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''CREATE TABLE IF NOT EXISTS auth_users (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                username TEXT UNIQUE,
                                password TEXT,
                                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                            )''')
            
            try:
                cursor.execute('''INSERT INTO auth_users (username, password) VALUES (?, ?)''', 
                              (username, password))
                conn.commit()
                
                session['authenticated'] = True
                session['auth_user_id'] = cursor.lastrowid
                session['auth_username'] = username
                return jsonify({'status': 'success'})
                
            except sqlite3.IntegrityError:
                return jsonify({'error': 'Username already exists'}), 400
                
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/logout_auth', methods=['POST'])
def logout_auth():
    session.clear()
    return jsonify({'status': 'success'})

@app.route('/initialize', methods=['POST'])
def initialize_agent():
    if 'authenticated' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
        
    try:
        data = request.json
        username = data.get('username')
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''CREATE TABLE IF NOT EXISTS user_persona (
                                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                username TEXT,
                                age INTEGER,
                                gender TEXT
                            )''')
            cursor.execute('''SELECT user_id FROM user_persona WHERE LOWER(username) = LOWER(?)''', (username,))
            result = cursor.fetchone()
            
            if result:
                # User exists - get complete user data exactly as in signup()
                cursor.execute('''SELECT age FROM user_persona WHERE LOWER(username) = LOWER(?)''', (username,))
                age = cursor.fetchone()
                cursor.execute('''SELECT gender FROM user_persona WHERE LOWER(username) = LOWER(?)''', (username,))
                gender = cursor.fetchone()
                user_id = result[0]
                
                user_data = {
                    'username': username,
                    'user_id': user_id,
                    'age': age[0],
                    'gender': gender[0]
                }
                
                # Replicate fetch_existing_agents logic with pagination
                cursor.execute('''SELECT COUNT(*) FROM agent_details WHERE user_id = ?''', (user_id,))
                total_agents = cursor.fetchone()[0]
                
                if total_agents > 0:
                    # Get first page of agents (limit 3)
                    cursor.execute('''SELECT agent_id, agent_name FROM agent_details WHERE user_id = ? LIMIT 3''', (user_id,))
                    agents = cursor.fetchall()
                    
                    # Store user_data in session for later use
                    session['user_data'] = user_data
                    return jsonify({
                        'status': 'existing_user_with_agents',
                        'user_data': user_data,
                        'agents': [{'id': a[0], 'name': a[1]} for a in agents],
                        'total_agents': total_agents,
                        'has_more': total_agents > 3
                    })
                else:
                    # No agents found - need to create new agent
                    session['user_data'] = user_data
                    return jsonify({
                        'status': 'existing_user_no_agents', 
                        'user_data': user_data
                    })
            else:
                # New user - need additional details
                return jsonify({'status': 'new_user'})
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/create_user', methods=['POST'])
def create_user():
    try:
        data = request.json
        # Replicate the new user creation logic from signup()
        user_data = {
            'username': data['username'],
            'age': int(data['age']),
            'gender': data['gender']
        }
        
        # Don't save to DB yet - just store in session
        # The original logic creates agent first, then saves everything together
        session['user_data'] = user_data
        return jsonify({'status': 'success', 'user_data': user_data})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/create_agent', methods=['POST'])
def create_agent():
    try:
        data = request.json
        user_data = session.get('user_data')
        
        if not user_data:
            return jsonify({'error': 'Session expired'}), 401
        
        # User provides: agent_name, agent_character, model_name
        # AI will generate: agent_username, agent_characteristics
        agent_data = {
            'agent_name': data['agent_name'],
            'agent_character': data['agent_character'],
            'model_name': data['model_name']
        }
        user_data_for_agent= f"Name: {user_data['username']}, Age: {user_data['age']}"

        # Generate agent characteristics using the same prompt as in original
        prompt = f"""
        You are a persona/character generator, you will be provided with several parameters with which you need to develop a character.
        User Persona : {user_data_for_agent}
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
        
        agent_char = get_agent_character(prompt, agent_data['model_name'])
        agent_data['agent_username'] = agent_char.character      # AI-generated username for display
        agent_data['agent_characteristics'] = agent_char.characteristics  # AI-generated characteristics
        
        # Save everything to database using our connection manager
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # If new user, save user data first
            if 'user_id' not in user_data:
                cursor.execute('''INSERT INTO user_persona (username, age, gender) VALUES (?, ?, ?)''',
                              (user_data['username'], user_data['age'], user_data['gender']))
                user_id = cursor.lastrowid
                user_data['user_id'] = user_id
                session['user_data'] = user_data
            
            # Create agent_details table if not exists
            cursor.execute('''CREATE TABLE IF NOT EXISTS agent_details (
                                agent_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id INTEGER,
                                agent_character TEXT,
                                agent_name TEXT,
                                agent_username TEXT,
                                agent_characteristics TEXT,
                                model_name TEXT
                            )''')
            
            # Add agent_username column if it doesn't exist
            cursor.execute("PRAGMA table_info(agent_details)")
            columns = [column[1] for column in cursor.fetchall()]
            if 'agent_username' not in columns:
                cursor.execute('''ALTER TABLE agent_details ADD COLUMN agent_username TEXT''')
            
            # Save agent data
            cursor.execute('''INSERT INTO agent_details (user_id, agent_character, agent_name, agent_username, agent_characteristics, model_name) 
                             VALUES (?, ?, ?, ?, ?, ?)''',
                          (user_data['user_id'], data['agent_character'], data['agent_name'], 
                           agent_data['agent_username'], str(agent_data['agent_characteristics']), data['model_name']))
            agent_id = cursor.lastrowid
            # Update composite_agent_id
            cursor.execute('''UPDATE agent_details SET composite_agent_id = ? WHERE agent_id = ?''',
                          (f"{user_data['user_id']}_{agent_id}", agent_id))
            agent_data['agent_id'] = agent_id
            conn.commit()
        
        session['agent_data'] = agent_data
        # Clear any existing session for new agent
        session.pop('current_session_id', None)
        return jsonify({'status': 'success', 'agent_data': agent_data})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/select_agent', methods=['POST'])
def select_agent():
    try:
        data = request.json
        agent_id = data['agent_id']
        user_data = session.get('user_data')
        
        if not user_data:
            return jsonify({'error': 'Session expired'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''SELECT agent_id, user_id, agent_character, agent_name, agent_username, agent_characteristics, model_name FROM agent_details WHERE agent_id = ?''', (agent_id,))
            agent_row = cursor.fetchone()
            
            if agent_row:
                # Build agent_data exactly as in the original logic
                agent_data = {
                    "agent_id": agent_row[0],
                    "user_id": agent_row[1],
                    "agent_character": agent_row[2],
                    "agent_name": agent_row[3],
                    "agent_username": agent_row[4] if agent_row[4] else agent_row[3],  # Use agent_username from DB or fallback to agent_name
                    "agent_characteristics": agent_row[5],
                    "model_name": agent_row[6]
                }
                session['agent_data'] = agent_data
                # Clear any existing session when selecting different agent
                session.pop('current_session_id', None)
                return jsonify({'status': 'success', 'agent_data': agent_data})
            else:
                return jsonify({'error': 'Agent not found'}), 404
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        message = data['message']
        user_data = session.get('user_data')
        agent_data = session.get('agent_data')
        
        if not user_data or not agent_data:
            return jsonify({'error': 'Session expired'}), 401
        
        user_id = user_data['user_id']
        agent_id = agent_data['agent_id']
        
        # Get current session or create new one when user first interacts with agent
        session_id = session.get('current_session_id')
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Add _id column to existing table if it doesn't exist
            cursor.execute("PRAGMA table_info(chat_history)")
            columns = [column[1] for column in cursor.fetchall()]
            if '_id' not in columns:
                cursor.execute('''ALTER TABLE chat_history ADD COLUMN _id TEXT''')
                # Update existing records with composite _id
                cursor.execute('''UPDATE chat_history SET _id = user_id || '_' || agent_id || '_' || session_id WHERE _id IS NULL''')
                conn.commit()
            
            # Create tables if not exist
            cursor.execute('''CREATE TABLE IF NOT EXISTS sessions (
                                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id INTEGER,
                                agent_id INTEGER,
                                session_name TEXT,
                                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                                pinned INTEGER DEFAULT 0
                            )''')
            
            cursor.execute('''CREATE TABLE IF NOT EXISTS chat_history (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                session_id INTEGER,
                                role TEXT,
                                message TEXT,
                                user_id INTEGER,
                                agent_id INTEGER,
                                session_name TEXT,
                                composite_id TEXT UNIQUE,
                                _id TEXT,
                                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                            )''')
            
            if not session_id:
                # Create new session with first message as name
                session_name = message[:50] + '...' if len(message) > 50 else message
                cursor.execute('''INSERT INTO sessions (user_id, agent_id, session_name) VALUES (?, ?, ?)''',
                              (user_id, agent_id, session_name))
                session_id = cursor.lastrowid
                # Update composite_session_id
                cursor.execute('''UPDATE sessions SET composite_session_id = ? WHERE session_id = ?''',
                              (f"{user_id}_{agent_id}_{session_id}", session_id))
                session['current_session_id'] = session_id
            else:
                # Get existing session name
                cursor.execute('''SELECT session_name FROM sessions WHERE session_id = ?''', (session_id,))
                result = cursor.fetchone()
                session_name = result[0] if result else f"Chat with {agent_data['agent_username']}"
            
            # Save user message
            cursor.execute('''INSERT INTO chat_history (session_id, role, message, user_id, agent_id, session_name) VALUES (?, ?, ?, ?, ?, ?)''',
                          (session_id, "user", message, user_id, agent_id, session_name))
            record_id = cursor.lastrowid
            composite_id = f"{user_id}_{agent_id}_{session_id}_{record_id}"
            cursor.execute('''UPDATE chat_history SET composite_id = ?, _id = ? WHERE id = ?''',
                          (composite_id, composite_id, record_id))
            conn.commit()
        
        # Check for simple patterns
        greeting_patterns = [
            r'^(hi|hello|hey|hiya|sup|yo)\s*[!.]*$',
            r'^(good\s+(morning|afternoon|evening|night))\s*[!.]*$',
            r'^(how\s+(are\s+you|r\s+u))\s*[?!.]*$',
            r'^(what\s*up|whats\s*up|wassup)\s*[?!.]*$'
        ]
        
        thank_you_patterns = [
            r'^(thank\s*you|thanks|thx|ty)\s*[!.]*$',
            r'^(thank\s*you\s+(so\s+)?much)\s*[!.]*$',
            r'^(appreciate\s+it|appreciated)\s*[!.]*$'
        ]
        
        goodbye_patterns = [
            r'^(bye|goodbye|see\s+ya|see\s+you|cya|later)\s*[!.]*$',
            r'^(good\s*bye|take\s+care|catch\s+you\s+later)\s*[!.]*$',
            r'^(gotta\s+go|have\s+to\s+go|gtg)\s*[!.]*$'
        ]
        
        message_lower = message.lower().strip()
        
        if any(re.match(pattern, message_lower) for pattern in greeting_patterns):
            responses = [
                f"Hey {user_data['username']}! How can I help you today?",
                f"Hello {user_data['username']}! What would you like to know?",
                f"Hi there! I'm {agent_data['agent_username']}, ready to assist you.",
                f"Hey! Great to see you again. What can I do for you?"
            ]
            response = responses[hash(message) % len(responses)]
        elif any(re.match(pattern, message_lower) for pattern in thank_you_patterns):
            responses = [
                f"You're welcome, {user_data['username']}! Happy to help.",
                "Glad I could assist you!",
                "Anytime! Feel free to ask if you need anything else.",
                "My pleasure! Let me know if there's anything else."
            ]
            response = responses[hash(message) % len(responses)]
        elif any(re.match(pattern, message_lower) for pattern in goodbye_patterns):
            responses = [
                f"Goodbye, {user_data['username']}! Take care!",
                "See you later! Have a great day!",
                "Bye! Feel free to come back anytime.",
                "Take care! I'll be here when you need me."
            ]
            response = responses[hash(message) % len(responses)]
        else:
            response = None
        
        if response:
            time.sleep(1)  # Add delay to simulate processing
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''INSERT INTO chat_history (session_id, role, message, user_id, agent_id, session_name) VALUES (?, ?, ?, ?, ?, ?)''',
                              (session_id, "bot", response, user_id, agent_id, session_name))
                record_id = cursor.lastrowid
                composite_id = f"{user_id}_{agent_id}_{session_id}_{record_id}"
                cursor.execute('''UPDATE chat_history SET composite_id = ?, _id = ? WHERE id = ?''',
                              (composite_id, composite_id, record_id))
                conn.commit()
            
            return jsonify({
                'response': response,
                'agent_name': agent_data['agent_username'],
                'session_id': session_id
            })
        
        # Check if summarization is needed and get optimized context
        history_context = get_chat_context(session_id, user_id, agent_id)
        
        # Prepare characteristics with flattening
        try:
            characteristics_list = ast.literal_eval(agent_data['agent_characteristics'])
        except:
            characteristics_list = [agent_data['agent_characteristics']]
        
        # Flatten characteristics to handle nested lists
        flat_characteristics = []
        for item in characteristics_list:
            if isinstance(item, list):
                flat_characteristics.extend(item)
            else:
                flat_characteristics.append(item)
        
        characteristics_str = "\n        ".join(map(str, flat_characteristics))
        
        prompt = f"""
    You are a helpful assistant with the name {agent_data['agent_username']}
    and your characteristics are as follows:
        {characteristics_str}
    
    You are helping a user with these details:
        User's Name: {user_data['username']}
        User's Age: {user_data['age']}
        User's Gender: {user_data['gender']}
    {history_context}
    
    RESPONSE FORMAT:
    - Provide clear, structured answers using Markdown formatting
    - Use bullet points and headings where appropriate
    - Make headings bold using **text**
    - Keep responses concise and helpful
    - Avoid long unnecessary explanations
    
    Based on the conversation history and user context, answer the following question:

    {message}
    """
        
        # Get response
        response = get_agent_response(prompt, agent_data['model_name'])
        
        # Save bot response directly
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''INSERT INTO chat_history (session_id, role, message, user_id, agent_id, session_name) VALUES (?, ?, ?, ?, ?, ?)''',
                          (session_id, "bot", response, user_id, agent_id, session_name))
            record_id = cursor.lastrowid
            composite_id = f"{user_id}_{agent_id}_{session_id}_{record_id}"
            cursor.execute('''UPDATE chat_history SET composite_id = ?, _id = ? WHERE id = ?''',
                          (composite_id, composite_id, record_id))
            conn.commit()
            
            # Check if summarization is needed after bot response
            check_and_summarize(session_id, user_id, agent_id, agent_data['model_name'])
        
        return jsonify({
            'response': response,
            'agent_name': agent_data['agent_username'],
            'session_id': session_id
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/history')
def get_history():
    try:
        user_data = session.get('user_data')
        if not user_data:
            return jsonify({'error': 'Session expired'}), 401
        
        session_id = session.get('current_session_id')
        if not session_id:
            return jsonify({'error': 'No active session'}), 401
            
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''SELECT role, message FROM chat_history WHERE session_id = ? ORDER BY timestamp''', (session_id,))
            history = [{'role': row[0], 'message': row[1]} for row in cursor.fetchall()]
        
        return jsonify({'history': history})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/sessions')
def get_sessions():
    try:
        user_data = session.get('user_data')
        agent_data = session.get('agent_data')
        
        if not user_data or not agent_data:
            return jsonify({'error': 'Session expired'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # Add pinned column if it doesn't exist
            cursor.execute("PRAGMA table_info(sessions)")
            columns = [column[1] for column in cursor.fetchall()]
            if 'pinned' not in columns:
                cursor.execute('''ALTER TABLE sessions ADD COLUMN pinned INTEGER DEFAULT 0''')
                conn.commit()
            
            cursor.execute('''SELECT s.session_id, s.session_name, s.created_at, s.pinned
                              FROM sessions s
                              WHERE s.user_id = ? AND s.agent_id = ? 
                              ORDER BY s.pinned DESC, s.created_at DESC LIMIT 10''', 
                          (user_data['user_id'], agent_data['agent_id']))
            sessions = cursor.fetchall()
            
            return jsonify({
                'sessions': [{
                    'session_id': s[0], 
                    'session_name': s[1], 
                    'created_at': s[2],
                    'pinned': bool(s[3])
                } for s in sessions]
            })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/conversation/<int:session_id>')
def get_conversation(session_id):
    try:
        user_data = session.get('user_data')
        agent_data = session.get('agent_data')
        
        if not user_data or not agent_data:
            return jsonify({'error': 'Not authenticated'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Verify session belongs to current user/agent
            cursor.execute('''SELECT session_name FROM sessions 
                             WHERE session_id = ? AND user_id = ? AND agent_id = ?''', 
                          (session_id, user_data['user_id'], agent_data['agent_id']))
            session_info = cursor.fetchone()
            
            if not session_info:
                return jsonify({'error': 'Session not found'}), 404
            
            # Set current session ID in Flask session
            session['current_session_id'] = session_id
            
            # Get conversation messages
            cursor.execute('''SELECT id, role, message, timestamp FROM chat_history 
                             WHERE session_id = ? ORDER BY timestamp''', (session_id,))
            messages = cursor.fetchall()
            
            return jsonify({
                'session_id': session_id,
                'session_name': session_info[0],
                'messages': [{
                    'id': msg[0],
                    'role': msg[1], 
                    'message': msg[2], 
                    'timestamp': msg[3]
                } for msg in messages]
            })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/load_session', methods=['POST'])
def load_session():
    try:
        data = request.json
        session_id = data['session_id']
        
        # Update current session
        session['current_session_id'] = session_id
        
        # Use the new conversation endpoint logic
        user_data = session.get('user_data')
        agent_data = session.get('agent_data')
        
        if not user_data or not agent_data:
            return jsonify({'error': 'Not authenticated'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Verify session belongs to current user/agent
            cursor.execute('''SELECT session_name FROM sessions 
                             WHERE session_id = ? AND user_id = ? AND agent_id = ?''', 
                          (session_id, user_data['user_id'], agent_data['agent_id']))
            session_info = cursor.fetchone()
            
            if not session_info:
                return jsonify({'error': 'Session not found'}), 404
            
            cursor.execute('''SELECT role, message FROM chat_history WHERE session_id = ? ORDER BY timestamp''', (session_id,))
            history = [{'role': row[0], 'message': row[1]} for row in cursor.fetchall()]
        
        return jsonify({'history': history})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/rename_session', methods=['POST'])
def rename_session():
    try:
        data = request.json
        session_id = data['session_id']
        new_name = data['new_name']
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''UPDATE sessions SET session_name = ? WHERE session_id = ?''', 
                          (new_name, session_id))
            conn.commit()
        
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/pin_session', methods=['POST'])
def pin_session():
    try:
        data = request.json
        session_id = data['session_id']
        user_data = session.get('user_data')
        agent_data = session.get('agent_data')
        
        if not user_data or not agent_data:
            return jsonify({'error': 'Session expired'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Check current pinned count
            cursor.execute('''SELECT COUNT(*) FROM sessions WHERE user_id = ? AND agent_id = ? AND pinned = 1''', 
                          (user_data['user_id'], agent_data['agent_id']))
            pinned_count = cursor.fetchone()[0]
            
            if pinned_count >= 3:
                return jsonify({'error': 'Maximum 3 chats can be pinned'}), 400
            
            cursor.execute('''UPDATE sessions SET pinned = 1 WHERE session_id = ?''', (session_id,))
            conn.commit()
        
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/unpin_session', methods=['POST'])
def unpin_session():
    try:
        data = request.json
        session_id = data['session_id']
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''UPDATE sessions SET pinned = 0 WHERE session_id = ?''', (session_id,))
            conn.commit()
        
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/delete_session', methods=['POST'])
def delete_session():
    try:
        data = request.json
        session_id = data['session_id']
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Delete chat history for this session
            cursor.execute('''DELETE FROM chat_history WHERE session_id = ?''', (session_id,))
            
            # Delete the session
            cursor.execute('''DELETE FROM sessions WHERE session_id = ?''', (session_id,))
            
            conn.commit()
        
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/clear_session', methods=['POST'])
def clear_session():
    try:
        # Clear current session from Flask session
        session.pop('current_session_id', None)
        return jsonify({'status': 'success'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/search', methods=['POST'])
def search_conversations():
    try:
        data = request.json
        query = data.get('query', '').strip()
        
        if not query or len(query) < 2:
            return jsonify({'error': 'Search query must be at least 2 characters'}), 400
        
        user_data = session.get('user_data')
        agent_data = session.get('agent_data')
        
        if not user_data or not agent_data:
            return jsonify({'error': 'Not authenticated'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Search in messages and session names
            search_query = f"%{query}%"
            cursor.execute('''
                SELECT DISTINCT 
                    s.session_id, 
                    s.session_name, 
                    s.created_at,
                    ch.id,
                    ch.role,
                    ch.message,
                    ch.timestamp
                FROM sessions s
                JOIN chat_history ch ON s.session_id = ch.session_id
                WHERE s.user_id = ? AND s.agent_id = ? 
                AND (ch.message LIKE ? OR s.session_name LIKE ?)
                ORDER BY ch.timestamp DESC
                LIMIT 50
            ''', (user_data['user_id'], agent_data['agent_id'], search_query, search_query))
            
            results = cursor.fetchall()
            
            # Return individual message matches
            matches = []
            for result in results:
                matches.append({
                    'session_id': result[0],
                    'session_name': result[1],
                    'created_at': result[2],
                    'message_id': result[3],
                    'role': result[4],
                    'message': result[5],
                    'timestamp': result[6]
                })
            
            return jsonify({
                'matches': matches,
                'total': len(matches)
            })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/delete_agent', methods=['POST'])
def delete_agent():
    try:
        data = request.json
        agent_id = data['agent_id']
        user_data = session.get('user_data')
        
        if not user_data:
            return jsonify({'error': 'Session expired'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Delete all chat history for sessions of this agent
            cursor.execute('''DELETE FROM chat_history WHERE session_id IN 
                             (SELECT session_id FROM sessions WHERE agent_id = ?)''', (agent_id,))
            
            # Delete all sessions for this agent
            cursor.execute('''DELETE FROM sessions WHERE agent_id = ?''', (agent_id,))
            
            # Delete the agent
            cursor.execute('''DELETE FROM agent_details WHERE agent_id = ? AND user_id = ?''', 
                          (agent_id, user_data['user_id']))
            
            conn.commit()
        
        return jsonify({'status': 'success'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/get_agents', methods=['POST'])
def get_agents():
    try:
        data = request.json
        page = data.get('page', 1)
        per_page = 3
        offset = (page - 1) * per_page
        
        user_data = session.get('user_data')
        if not user_data:
            return jsonify({'error': 'Session expired'}), 401
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Get total count
            cursor.execute('''SELECT COUNT(*) FROM agent_details WHERE user_id = ?''', (user_data['user_id'],))
            total_agents = cursor.fetchone()[0]
            
            # Get agents for current page
            cursor.execute('''SELECT agent_id, agent_name FROM agent_details WHERE user_id = ? LIMIT ? OFFSET ?''', 
                          (user_data['user_id'], per_page, offset))
            agents = cursor.fetchall()
            
            total_pages = (total_agents + per_page - 1) // per_page
            
            return jsonify({
                'agents': [{'id': a[0], 'name': a[1]} for a in agents],
                'current_page': page,
                'total_pages': total_pages,
                'total_agents': total_agents,
                'has_more': page < total_pages
            })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def check_and_summarize(session_id, user_id, agent_id, model_name):
    """Check if summarization is needed and trigger it every 10 messages"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Create chat_summary table if not exists
        cursor.execute('''CREATE TABLE IF NOT EXISTS chat_summary (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            session_id INTEGER,
                            user_id INTEGER,
                            agent_id INTEGER,
                            summary TEXT,
                            last_message_id INTEGER,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )''')
        
        # Count total messages in this session
        cursor.execute('''SELECT COUNT(*) FROM chat_history WHERE session_id = ?''', (session_id,))
        total_messages = cursor.fetchone()[0]
        
        # Check if we need to summarize (every 10 messages)
        if total_messages % 10 == 0:
            summarize_chat(session_id, user_id, agent_id, model_name)

def summarize_chat(session_id, user_id, agent_id, model_name):
    """Summarize new messages that haven't been summarized yet"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Get the last message ID that was summarized
        cursor.execute('''SELECT MAX(last_message_id) FROM chat_summary WHERE session_id = ?''', (session_id,))
        result = cursor.fetchone()
        last_summarized_id = result[0] if result[0] else 0
        
        # Fetch new messages that haven't been summarized
        cursor.execute('''SELECT id, role, message FROM chat_history 
                         WHERE session_id = ? AND id > ? 
                         ORDER BY timestamp''', (session_id, last_summarized_id))
        new_messages = cursor.fetchall()
        
        if not new_messages:
            return
        
        # Build conversation block for summarization
        conversation_block = ""
        for msg_id, role, message in new_messages:
            role_name = "User" if role == "user" else "Bot"
            conversation_block += f"{role_name}: {message}\n"
        
        # Generate summary using LLM
        summary_prompt = f"""Summarize the following conversation in 2-3 lines maximum. Focus on key topics and important information:

{conversation_block}

Summary:"""
        
        try:
            summary = get_agent_response(summary_prompt, model_name)
            # Clean up summary (remove extra whitespace, limit length)
            summary = ' '.join(summary.split())[:500]  # Max 500 chars
            
            # Store summary in database
            last_message_id = new_messages[-1][0]  # ID of the last message
            cursor.execute('''INSERT INTO chat_summary (session_id, user_id, agent_id, summary, last_message_id) 
                             VALUES (?, ?, ?, ?, ?)''',
                          (session_id, user_id, agent_id, summary, last_message_id))
            conn.commit()
            
        except Exception as e:
            print(f"Error generating summary: {e}")

def get_chat_context(session_id, user_id, agent_id):
    """Get optimized chat context using summaries + recent messages"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Create chat_summary table if not exists
        cursor.execute('''CREATE TABLE IF NOT EXISTS chat_summary (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            session_id INTEGER,
                            user_id INTEGER,
                            agent_id INTEGER,
                            summary TEXT,
                            last_message_id INTEGER,
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        )''')
        
        context = ""
        
        # Get all summaries for this session
        cursor.execute('''SELECT summary FROM chat_summary 
                         WHERE session_id = ? 
                         ORDER BY created_at''', (session_id,))
        summaries = cursor.fetchall()
        
        # Add summaries to context
        if summaries:
            context += "\n\nPrevious conversation summary:\n"
            for summary in summaries:
                context += f"- {summary[0]}\n"
        
        # Get recent messages (last 6 messages)
        cursor.execute('''SELECT role, message FROM chat_history 
                         WHERE session_id = ? 
                         ORDER BY timestamp DESC 
                         LIMIT 6''', (session_id,))
        recent_messages = cursor.fetchall()
        recent_messages.reverse()  # Put in chronological order
        
        # Add recent messages to context
        if recent_messages:
            context += "\n\nRecent conversation:\n"
            for role, message in recent_messages:
                context += f"{role.title()}: {message}\n"
        
        return context

# Agent emojis mapping
AGENT_EMOJIS = {
    'fitness': '🏋️♀️', 'health': '🏥', 'study': '📚', 'tutor': '👨‍🏫', 'teacher': '👩‍🏫',
    'cook': '👨‍🍳', 'chef': '👩‍🍳', 'travel': '✈️', 'music': '🎵', 'art': '🎨',
    'tech': '💻', 'code': '👨‍💻', 'business': '💼', 'finance': '💰', 'game': '🎮'
}

def get_agent_emoji(agent_name, agent_character):
    """Get appropriate emoji for agent based on name and character"""
    text = f"{agent_name} {agent_character}".lower()
    for keyword, emoji in AGENT_EMOJIS.items():
        if keyword in text:
            return emoji
    return '🤖'  # Default emoji

if __name__ == '__main__':
    app.run(debug=True, port=8003)