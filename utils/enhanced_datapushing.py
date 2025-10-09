import sqlite3
import json
from datetime import datetime

class EnhancedDataPusher:
    def __init__(self, db_path="DB/users.db"):
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self._create_enhanced_tables()

    def _create_enhanced_tables(self):
        """Create enhanced tables with composite keys and proper foreign keys."""
        
        # User persona table
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS user_persona (
                                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                username TEXT UNIQUE NOT NULL,
                                age INTEGER,
                                gender TEXT
                            )''')

        # Agent details table with composite key
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS agent_details (
                                agent_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id INTEGER NOT NULL,
                                composite_agent_id TEXT UNIQUE,
                                agent_username TEXT,
                                agent_character TEXT,
                                agent_name TEXT,
                                agent_characteristics TEXT,
                                model_name TEXT,
                                FOREIGN KEY(user_id) REFERENCES user_persona(user_id) ON DELETE CASCADE
                            )''')

        # Sessions table with composite key
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS sessions (
                                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                user_id INTEGER NOT NULL,
                                agent_id INTEGER NOT NULL,
                                composite_session_id TEXT UNIQUE,
                                session_name TEXT,
                                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                                pinned INTEGER DEFAULT 0,
                                FOREIGN KEY(user_id) REFERENCES user_persona(user_id) ON DELETE CASCADE,
                                FOREIGN KEY(agent_id) REFERENCES agent_details(agent_id) ON DELETE CASCADE
                            )''')

        # Chat history table with composite key
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS chat_history (
                                message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                session_id INTEGER NOT NULL,
                                user_id INTEGER NOT NULL,
                                agent_id INTEGER NOT NULL,
                                composite_id TEXT UNIQUE,
                                session_name TEXT,
                                role TEXT NOT NULL,
                                message TEXT NOT NULL,
                                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                                pinned INTEGER DEFAULT 0,
                                FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
                                FOREIGN KEY(user_id) REFERENCES user_persona(user_id) ON DELETE CASCADE,
                                FOREIGN KEY(agent_id) REFERENCES agent_details(agent_id) ON DELETE CASCADE
                            )''')

        # Create indexes for better performance
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_agent_user ON agent_details(user_id)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_sessions_user_agent ON sessions(user_id, agent_id)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_history(session_id)')
        self.cursor.execute('CREATE INDEX IF NOT EXISTS idx_chat_composite ON chat_history(composite_id)')

    def add_user(self, username, age, gender):
        """Add a new user and return user_id."""
        try:
            self.cursor.execute('''INSERT INTO user_persona (username, age, gender)
                                  VALUES (?, ?, ?)''', (username, age, gender))
            user_id = self.cursor.lastrowid
            self.conn.commit()
            return user_id
        except sqlite3.IntegrityError as e:
            self.conn.rollback()
            raise Exception(f"User creation failed: {e}")

    def add_agent(self, user_id, agent_username, agent_character, agent_name, agent_characteristics, model_name):
        """Add a new agent with auto-generated composite key."""
        try:
            # Convert list to JSON string if needed
            if isinstance(agent_characteristics, list):
                agent_characteristics = json.dumps(agent_characteristics)

            self.cursor.execute('''INSERT INTO agent_details 
                                  (user_id, agent_username, agent_character, agent_name, agent_characteristics, model_name)
                                  VALUES (?, ?, ?, ?, ?, ?)''',
                               (user_id, agent_username, agent_character, agent_name, agent_characteristics, model_name))
            
            agent_id = self.cursor.lastrowid
            composite_agent_id = f"{user_id}_{agent_id}"
            
            # Update with composite key
            self.cursor.execute('''UPDATE agent_details SET composite_agent_id = ? WHERE agent_id = ?''',
                               (composite_agent_id, agent_id))
            
            self.conn.commit()
            return agent_id, composite_agent_id
        except Exception as e:
            self.conn.rollback()
            raise Exception(f"Agent creation failed: {e}")

    def add_session(self, user_id, agent_id, session_name):
        """Add a new session with auto-generated composite key."""
        try:
            self.cursor.execute('''INSERT INTO sessions (user_id, agent_id, session_name)
                                  VALUES (?, ?, ?)''', (user_id, agent_id, session_name))
            
            session_id = self.cursor.lastrowid
            composite_session_id = f"{user_id}_{agent_id}_{session_id}"
            
            # Update with composite key
            self.cursor.execute('''UPDATE sessions SET composite_session_id = ? WHERE session_id = ?''',
                               (composite_session_id, session_id))
            
            self.conn.commit()
            return session_id, composite_session_id
        except Exception as e:
            self.conn.rollback()
            raise Exception(f"Session creation failed: {e}")

    def add_chat_message(self, session_id, user_id, agent_id, role, message, session_name=None):
        """Add a new chat message with auto-generated composite key."""
        try:
            self.cursor.execute('''INSERT INTO chat_history 
                                  (session_id, user_id, agent_id, session_name, role, message)
                                  VALUES (?, ?, ?, ?, ?, ?)''',
                               (session_id, user_id, agent_id, session_name, role, message))
            
            message_id = self.cursor.lastrowid
            composite_id = f"{user_id}_{agent_id}_{session_id}_{message_id}"
            
            # Update with composite key
            self.cursor.execute('''UPDATE chat_history SET composite_id = ? WHERE message_id = ?''',
                               (composite_id, message_id))
            
            self.conn.commit()
            return message_id, composite_id
        except Exception as e:
            self.conn.rollback()
            raise Exception(f"Message creation failed: {e}")

    def get_user_by_username(self, username):
        """Get user by username."""
        self.cursor.execute('SELECT * FROM user_persona WHERE username = ?', (username,))
        return self.cursor.fetchone()

    def get_agents_by_user(self, user_id):
        """Get all agents for a user."""
        self.cursor.execute('SELECT * FROM agent_details WHERE user_id = ?', (user_id,))
        return self.cursor.fetchall()

    def get_sessions_by_user_agent(self, user_id, agent_id):
        """Get all sessions for a user-agent pair."""
        self.cursor.execute('''SELECT * FROM sessions 
                              WHERE user_id = ? AND agent_id = ? 
                              ORDER BY pinned DESC, created_at DESC''', (user_id, agent_id))
        return self.cursor.fetchall()

    def get_chat_history_by_session(self, session_id):
        """Get all chat messages for a session."""
        self.cursor.execute('''SELECT * FROM chat_history 
                              WHERE session_id = ? 
                              ORDER BY pinned DESC, timestamp''', (session_id,))
        return self.cursor.fetchall()

    def close(self):
        """Close database connection."""
        self.conn.close()

# Migration function to update existing database
def migrate_existing_database(db_path="DB/users.db"):
    """Migrate existing database to add composite keys."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Add composite key columns if they don't exist
        cursor.execute("PRAGMA table_info(agent_details)")
        agent_columns = [col[1] for col in cursor.fetchall()]
        if 'composite_agent_id' not in agent_columns:
            cursor.execute('ALTER TABLE agent_details ADD COLUMN composite_agent_id TEXT')
        
        cursor.execute("PRAGMA table_info(sessions)")
        session_columns = [col[1] for col in cursor.fetchall()]
        if 'composite_session_id' not in session_columns:
            cursor.execute('ALTER TABLE sessions ADD COLUMN composite_session_id TEXT')
        
        cursor.execute("PRAGMA table_info(chat_history)")
        chat_columns = [col[1] for col in cursor.fetchall()]
        if 'composite_id' not in chat_columns:
            cursor.execute('ALTER TABLE chat_history ADD COLUMN composite_id TEXT')
        
        # Update existing records with composite keys
        cursor.execute('SELECT agent_id, user_id FROM agent_details WHERE composite_agent_id IS NULL')
        for agent_id, user_id in cursor.fetchall():
            composite_agent_id = f"{user_id}_{agent_id}"
            cursor.execute('UPDATE agent_details SET composite_agent_id = ? WHERE agent_id = ?',
                          (composite_agent_id, agent_id))
        
        cursor.execute('SELECT session_id, user_id, agent_id FROM sessions WHERE composite_session_id IS NULL')
        for session_id, user_id, agent_id in cursor.fetchall():
            composite_session_id = f"{user_id}_{agent_id}_{session_id}"
            cursor.execute('UPDATE sessions SET composite_session_id = ? WHERE session_id = ?',
                          (composite_session_id, session_id))
        
        cursor.execute('SELECT id, session_id, user_id, agent_id FROM chat_history WHERE composite_id IS NULL')
        for message_id, session_id, user_id, agent_id in cursor.fetchall():
            if user_id and agent_id and session_id:  # Only if all values exist
                composite_id = f"{user_id}_{agent_id}_{session_id}_{message_id}"
                cursor.execute('UPDATE chat_history SET composite_id = ? WHERE id = ?',
                              (composite_id, message_id))
        
        conn.commit()
        print("Database migration completed successfully!")
        
    except Exception as e:
        conn.rollback()
        print(f"Migration failed: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    # Example usage
    db = EnhancedDataPusher()
    
    # Add a user
    user_id = db.add_user("John Doe", 25, "Male")
    print(f"Created user with ID: {user_id}")
    
    # Add an agent
    agent_id, composite_agent_id = db.add_agent(
        user_id, "Fitness Trainer", "Helpful fitness expert", 
        "Alex", ["Patient", "Knowledgeable"], "medium"
    )
    print(f"Created agent with ID: {agent_id}, Composite: {composite_agent_id}")
    
    # Add a session
    session_id, composite_session_id = db.add_session(user_id, agent_id, "Morning Workout")
    print(f"Created session with ID: {session_id}, Composite: {composite_session_id}")
    
    # Add chat messages
    msg_id1, composite_id1 = db.add_chat_message(session_id, user_id, agent_id, "user", "Hello!")
    msg_id2, composite_id2 = db.add_chat_message(session_id, user_id, agent_id, "bot", "Hi there!")
    print(f"Created messages: {msg_id1} ({composite_id1}), {msg_id2} ({composite_id2})")
    
    db.close()