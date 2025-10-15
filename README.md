# AI Agent Chat Application

A Flask-based AI agent chat application with user authentication, agent creation, and conversation management.

## Features

- **User Authentication** - Login/register system with session management
- **Agent Creation** - Create personalized AI agents with custom characteristics
- **Chat Interface** - Real-time chat with AI agents using Ollama LLM
- **Conversation History** - Save, load, pin, and manage chat sessions
- **Agent Management** - Create, select, and delete multiple agents
- **Auto Summarization** - Automatic chat summarization every 10 messages for context optimization

## Quick Start

1. **Install Dependencies**
```bash
pip install flask sqlite3 requests pydantic python-dotenv
```

2. **Configure Environment**
Create `.env` file:
```
OLLAMA_URL=http://your-ollama-server:port/ollama_call
```

3. **Run Application**
```bash
python app.py
```

4. **Access Application**
Open http://localhost:8003

## Project Structure

```
├── app.py                 # Main Flask application
├── templates/
│   ├── index.html        # Main chat interface
│   └── auth.html         # Authentication page
├── static/
│   ├── css/style.css     # Application styling
│   └── js/main.js        # Frontend JavaScript
├── LLM/
│   └── ollama_t5.py      # Ollama API integration
├── DB/
│   └── users.db          # SQLite database (auto-created)
├── .env                  # Environment configuration
└── .gitignore           # Git ignore rules
```

## Database Schema

- **auth_users** - User authentication
- **user_persona** - User profiles
- **agent_details** - AI agent configurations
- **sessions** - Chat sessions
- **chat_history** - Message history
- **chat_summary** - Auto-generated summaries

## Model Options

- **Small**: phi4-mini:latest
- **Medium**: llama3.2:3b (default)
- **Large**: llama3.1:8b

## Usage

1. Register/Login with credentials
2. Enter username and create profile (if new user)
3. Create AI agent with name and character description
4. Start chatting with your personalized AI assistant
5. Manage multiple agents and conversation sessions

## Configuration

Update `.env` file to change Ollama server URL or other settings.