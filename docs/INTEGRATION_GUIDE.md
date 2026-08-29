# A2A Integration Guide - Sapphire Wellness Coach & Knowledge Agent

This guide explains how to set up and test the A2A (Agent-to-Agent) protocol integration between the Sapphire Wellness Coach and the Knowledge Agent.

## Architecture Overview

```
┌─────────────────────────────────┐
│  Sapphire Wellness Coach        │
│  (A2A Client)                   │
│  - FastAPI Server               │
│  - LangGraph Agent              │
│  - Port: 8004                   │
└────────────┬────────────────────┘
             │
             │ A2A Protocol
             │ (HTTP/JSON-RPC)
             │
             ▼
┌─────────────────────────────────┐
│  Knowledge Agent                │
│  (A2A Server)                   │
│  - LangGraph Agent              │
│  - Motivational Quotes          │
│  - Port: 10001                  │
└─────────────────────────────────┘
```

> **Note**: The Knowledge Agent has its own internal LLM backend (separate deployment).
> The Wellness Coach communicates with it exclusively via the A2A protocol.

## Prerequisites

1. **Python 3.12+** installed
2. **OpenAI API Key** (for the Wellness Coach — required)

## Installation Steps

### 1. Install Dependencies for Both Agents

#### Sapphire Wellness Coach
```bash
cd C:\Work\Offering\sapphire-wellness-coach
pip install -r requirements.txt
```

#### Knowledge Agent
```bash
cd C:\Work\Offering\sapphire-wellness-knowledge-agent
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Both agents use `.env` files for configuration. The default settings should work, but verify:

#### Sapphire Wellness Coach (.env)
```env
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o-mini
API_HOST=0.0.0.0
API_PORT=8005
FRONTEND_URL=http://localhost:5173
KNOWLEDGE_AGENT_URL=http://localhost:10001
```

#### Knowledge Agent (.env)
```env
# Knowledge Agent has its own configuration — see its README
HOST=localhost
PORT=10001
```

## Running the Agents

### Step 1: Start the Knowledge Agent (A2A Server)
```bash
cd C:\Work\Offering\sapphire-wellness-knowledge-agent
python __main__.py
```

Or use the batch file:
```bash
start.bat
```

You should see:
```
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://localhost:10001
```

### Step 2: Start the Wellness Coach (A2A Client)
In a new terminal:
```bash
cd C:\Work\Offering\sapphire-wellness-coach
python main.py
```

Or use the batch file:
```bash
start.bat
```

You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://0.0.0.0:8004
```

## Testing the Integration

### Test 1: Verify Knowledge Agent is Running
Open a browser and navigate to:
```
http://localhost:10001/.well-known/agent.json
```

You should see the agent card JSON with information about the Knowledge Agent.

### Test 2: Run the Integration Test Script
```bash
cd C:\Work\Offering\sapphire-wellness-coach
python test_a2a_integration.py
```

This will:
1. Connect to the Knowledge Agent via A2A protocol
2. Fetch the agent card
3. Request multiple motivational quotes
4. Display the results

Expected output:
```
======================================================================
Testing A2A Connection to Sapphire Wellness Knowledge Agent
======================================================================

✓ Successfully connected to Knowledge Agent
  Agent: Sapphire Wellness Knowledge Agent
  Description: An AI agent that provides motivational health and wellness quotes
  Version: 1.0.0
  URL: http://localhost:10001/

  Available Skills:
    - Motivational Health Quote Generator: Provides inspirational quotes...

----------------------------------------------------------------------
Requesting Motivational Quote...
----------------------------------------------------------------------

✓ Successfully received quote:

  ✨ Every step towards wellness is a step towards a better you! 🌟

======================================================================
A2A Integration Test: PASSED ✓
======================================================================
```

### Test 3: Test via Wellness Coach API
You can also test the integration through the Wellness Coach's chat endpoint:

```bash
curl -X POST http://localhost:8004/api/wellness-coach/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello, I need some motivation!"}'
```

The response should include a motivational quote fetched from the Knowledge Agent.

## How It Works

1. **Client Initialization**: The Wellness Coach initializes an A2A client (`a2a_client.py`) that connects to the Knowledge Agent.

2. **Agent Discovery**: The client fetches the agent card from the Knowledge Agent's well-known endpoint to discover its capabilities.

3. **Message Exchange**: When the Wellness Coach needs a quote, it:
   - Creates a message request following the A2A protocol
   - Sends it to the Knowledge Agent
   - Receives the response with the motivational quote

4. **Quote Generation**: The Knowledge Agent:
   - Receives the A2A request
   - Generates a quote using its own LLM backend
   - Returns the quote as an A2A artifact

## Key Files

### Sapphire Wellness Coach
- `agent.py` - LangGraph agent with A2A integration
- `a2a_client.py` - A2A client for communicating with Knowledge Agent
- `main.py` - FastAPI server
- `test_a2a_integration.py` - Integration test script

### Knowledge Agent
- `agent.py` - LangGraph agent for quote generation
- `agent_executor.py` - A2A protocol executor
- `__main__.py` - A2A server entry point

## Troubleshooting

### Knowledge Agent Not Responding
- Verify it's running on port 10001
- Review logs for errors

### Connection Refused
- Ensure both agents are running
- Check firewall settings
- Verify ports 8004 and 10001 are not in use by other applications

### Quote Generation Fails
- Check Knowledge Agent logs for LLM errors
- Verify the Knowledge Agent's environment configuration

### A2A Protocol Errors
- Ensure a2a-sdk is installed: `pip install a2a-sdk>=0.3.0`
- Verify httpx is installed: `pip install httpx>=0.28.1`
- Check network connectivity between agents

## Next Steps

1. **Extend Functionality**: Add more skills to the Knowledge Agent (e.g., health tips, workout suggestions)
2. **Add Authentication**: Implement authentication for A2A communication
3. **Deploy**: Deploy both agents to production servers
4. **Monitoring**: Add logging and monitoring for A2A communication
5. **Error Handling**: Enhance error handling and retry logic

## References

- [A2A Protocol Documentation](https://github.com/google/a2a)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [OpenAI API Documentation](https://platform.openai.com/docs)