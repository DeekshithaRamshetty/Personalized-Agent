import sqlite3
import json

class AgentDetails:
    def __init__(self):
        self.agent_details = {}

    def build_agent(self):
        agent_name = input("Please provide your Agent name: ")
        agent_character = input("Please provide characteristics of your agent: ")
        model_label = int(input("Please select one of the models below:\nEnter 1 for model-small\nEnter 2 for model-medium\nEnter 3 for model-large\n"))
        
        if model_label == 1:
            model_name = "small"
        elif model_label == 2:
            model_name = "medium"
        elif model_label == 3:
            model_name = "large"
        else:
            model_name = "unknown"

        self.agent_details['agent_username'] = agent_name
        self.agent_details['agent_character'] = agent_character
        self.agent_details['model_name'] = model_name
        return self.agent_details

    def fetch_existing_agents(self, user_id):
        """Fetch and display existing agents for a given user ID."""
        conn = sqlite3.connect("DB/users.db")
        cursor = conn.cursor()
        cursor.execute('''SELECT agent_id, agent_name FROM agent_details WHERE user_id = ?''', (user_id,))
        agents = cursor.fetchall()
        conn.close()

        if agents:
            print("Existing agents:")
            for idx, (agent_id, agent_username) in enumerate(agents, start=1):
                print(f"{idx}. {agent_username}")

            choice = input("Enter the number of the agent you want to use, or type 'new' to create a new agent: ")

            if choice.lower() == 'new':
                print("Creating a new agent.")
                return self.build_agent()
            else:
                try:
                    choice = int(choice)
                    if 1 <= choice <= len(agents):
                        selected_agent = agents[choice - 1]
                        print(f"Selected agent: {selected_agent[1]}")
                        return {
                            'agent_id': selected_agent[0],
                            'agent_name': selected_agent[1]
                        }
                    else:
                        print("Invalid choice. Starting with a new agent.")
                        return self.build_agent()
                except ValueError:
                    print("Invalid input. Starting with a new agent.")
                    return self.build_agent()
        else:
            print("No existing agents found. Creating a new agent.")
            return self.build_agent()

class UserPersona:
    def __init__(self):
        self.user_persona = {}

    def signup(self):
        username = input("Provide your name: ")

        # Check if username already exists in the database
        conn = sqlite3.connect("DB/users.db")
        cursor = conn.cursor()
        cursor.execute('''CREATE TABLE IF NOT EXISTS user_persona (
                            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                            username TEXT,
                            age INTEGER,
                            gender TEXT
                        )''')
        cursor.execute('''SELECT user_id FROM user_persona WHERE username = ?''', (username,))
        result = cursor.fetchone()

        if result:
            cursor.execute('''SELECT age FROM user_persona WHERE username = ?''', (username,))
            age = cursor.fetchone()
            cursor.execute('''SELECT gender FROM user_persona WHERE username = ?''', (username,))
            gender = cursor.fetchone()
            user_id = result[0]
            print(f"Username '{username}' already exists. Proceeding with existing user.")
            self.user_persona['username'] = username
            self.user_persona['user_id'] = user_id
            self.user_persona['age']=age[0]
            self.user_persona['gender']=gender[0]
            # Fetch and display existing agents
            agent_details = AgentDetails()
            agent_info = agent_details.fetch_existing_agents(user_id)
            if isinstance(agent_info, dict):
                self.user_persona['selected_agent_id'] = agent_info['agent_id']
                self.user_persona['selected_agent_name'] = agent_info['agent_name']
            else:
                self.user_persona['new_agent'] = agent_info
        else:
            print("Username not found. Please provide additional details.")
            age = int(input("Provide your age: "))
            gender = input("Provide your gender: ")
            self.user_persona['username'] = username
            self.user_persona['age'] = age
            self.user_persona['gender'] = gender

            agent_details = AgentDetails()
            self.user_persona['new_agent'] = agent_details.build_agent()

        conn.close()
        return self.user_persona

class DataPusher:
    def __init__(self):
        self.conn = sqlite3.connect("DB/users.db")
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        """Create tables if they do not exist."""
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS user_persona (
                                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                username TEXT UNIQUE,
                                age INTEGER,
                                gender TEXT
                            )''')

        self.cursor.execute('''CREATE TABLE IF NOT EXISTS agent_details (
                                agent_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id INTEGER,
                                agent_username TEXT,
                                agent_character TEXT,
                                agent_name TEXT,
                                agent_characteristics TEXT,
                                model_name TEXT,
                                FOREIGN KEY(user_id) REFERENCES user_persona(user_id) ON DELETE CASCADE
                            )''')

        self.cursor.execute('''CREATE TABLE IF NOT EXISTS sessions (
                                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id INTEGER,
                                agent_id INTEGER,
                                session_name TEXT,
                                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                                FOREIGN KEY(user_id) REFERENCES user_persona(user_id) ON DELETE CASCADE,
                                FOREIGN KEY(agent_id) REFERENCES agent_details(agent_id) ON DELETE CASCADE
                            )''')

        self.cursor.execute('''CREATE TABLE IF NOT EXISTS chat_history (
                                message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                session_id INTEGER,
                                user_id INTEGER,
                                agent_id INTEGER,
                                session_name TEXT,
                                role TEXT,
                                message TEXT,
                                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                                composite_id TEXT UNIQUE,  -- userID_agentID_sessionID_messageID
                                FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
                                FOREIGN KEY(user_id) REFERENCES user_persona(user_id) ON DELETE CASCADE,
                                FOREIGN KEY(agent_id) REFERENCES agent_details(agent_id) ON DELETE CASCADE
                            )''')

    def push_user_data(self, user_data):
        """Insert user data into the user_persona table."""
        if 'user_id' in user_data:
            return user_data['user_id']

        self.cursor.execute('''INSERT INTO user_persona (username, age, gender)
                              VALUES (?, ?, ?)''',
                           (user_data['username'], user_data['age'], user_data['gender']))

        # Return the generated user_id
        return self.cursor.lastrowid

    def push_agent_data_raw(self, user_id, agent_data):
        """Insert agent data into the agent_details table."""
        # Convert list to JSON string if agent_characteristics is a list
        if isinstance(agent_data['agent_characteristics'], list):
            agent_data['agent_characteristics'] = json.dumps(agent_data['agent_characteristics'])

        self.cursor.execute('''INSERT INTO agent_details (user_id, agent_username, agent_character, agent_name, agent_characteristics, model_name)
                              VALUES (?, ?, ?, ?, ?, ?)''',
                           (user_id, agent_data['agent_username'], agent_data['agent_character'],
                            agent_data['agent_name'], agent_data['agent_characteristics'], agent_data['model_name']))

    def create_session(self, user_id, agent_id, session_name):
        """Create a new session and return session_id."""
        self.cursor.execute('''INSERT INTO sessions (user_id, agent_id, session_name)
                              VALUES (?, ?, ?)''', (user_id, agent_id, session_name))
        return self.cursor.lastrowid

    def save_message(self, session_id, role, message, user_id=None, agent_id=None, session_name=None):
        """Save a message under the correct session."""
        # Add new columns if they don't exist
        self.cursor.execute("PRAGMA table_info(chat_history)")
        columns = [column[1] for column in self.cursor.fetchall()]
        if 'user_id' not in columns:
            self.cursor.execute('''ALTER TABLE chat_history ADD COLUMN user_id INTEGER''')
            self.cursor.execute('''ALTER TABLE chat_history ADD COLUMN agent_id INTEGER''')
            self.cursor.execute('''ALTER TABLE chat_history ADD COLUMN session_name TEXT''')
            self.cursor.execute('''ALTER TABLE chat_history ADD COLUMN pinned INTEGER DEFAULT 0''')
            self.conn.commit()
        
        self.cursor.execute('''INSERT INTO chat_history (session_id, user_id, agent_id, session_name, role, message)
                              VALUES (?, ?, ?, ?, ?, ?)''', (session_id, user_id, agent_id, session_name, role, message))

    def get_session_history(self, session_id):
        """Get all messages for a session in the required format."""
        self.cursor.execute('''SELECT role, message FROM chat_history 
                              WHERE session_id = ? ORDER BY timestamp''', (session_id,))
        rows = self.cursor.fetchall()
        return [{"role": row[0], "message": row[1]} for row in rows]

    def commit_and_close(self):
        """Commit changes and close the database connection."""
        self.conn.commit()
        self.conn.close()
        print("Data successfully inserted into the database.")