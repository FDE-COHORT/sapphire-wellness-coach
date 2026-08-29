# Quick Start Guide - Sapphire Wellness Coach Backend

Get the wellness coach backend running in 5 minutes!

## Prerequisites Check

Before starting, ensure you have:

- [ ] Python 3.10 or higher installed
- [ ] An OpenAI API key (from https://platform.openai.com/api-keys)

## Step 1: Configure OpenAI API Key

Create a `.env` file in the project root (copy from `.env.example`):
```bash
copy .env.example .env
```

Edit `.env` and set your OpenAI API key:
```env
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o-mini
```

This key is **required** — the service will fail to start without it.

## Step 2: Start the Backend

### Option A: Using the Startup Script (Recommended)

Simply double-click `start.bat` or run:
```bash
start.bat
```

The script will:
- Create a virtual environment
- Install all dependencies
- Verify `OPENAI_API_KEY` is set in `.env`
- Start the FastAPI server

### Option B: Manual Setup

```bash
# 1. Create virtual environment
python -m venv venv

# 2. Activate it
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the server
python main.py
```

## Step 3: Verify It's Working

### Check the Health Endpoint

Open your browser and go to:
```
http://localhost:8004/health
```

You should see:
```json
{
  "status": "healthy",
  "llm_provider": "OpenAI",
  "model": "gpt-4o-mini"
}
```

### Test the Chat Endpoint

Open another terminal and run:
```bash
curl -X POST http://localhost:8004/api/wellness-coach/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"message\": \"Hello!\", \"history\": []}"
```

You should get a response from the wellness coach!

### View API Documentation

Go to:
```
http://localhost:8004/docs
```

This shows the interactive API documentation where you can test endpoints.

## Step 4: Connect to Frontend

Make sure your frontend is configured to call:
```
http://localhost:8004/api/wellness-coach/chat
```

The backend is now ready to receive requests from the Sapphire frontend!

## Troubleshooting

### "Service fails to start" / startup error
Make sure `OPENAI_API_KEY` is set in your `.env` file:
```bash
# Verify the key is set
grep OPENAI_API_KEY .env
```

### "Port 8004 already in use"
Edit `.env` and change:
```env
API_PORT=8005
```

### "Module not found" errors
Make sure virtual environment is activated:
```bash
venv\Scripts\activate
pip install -r requirements.txt
```

### Slow responses
- Use a faster model: set `OPENAI_MODEL=gpt-4o-mini` in `.env` (already the default)
- Check OpenAI API status at https://status.openai.com

## What's Next?

1. **Test with Frontend**: Open the Sapphire app and click "Sapphire Wellness Coach"
2. **Customize Responses**: Edit `agent.py` to modify the agent's behavior
3. **Add Features**: Extend the LangGraph workflow with new nodes
4. **Monitor Logs**: Watch the terminal for request/response logs

## Common Commands

```bash
# Start the server
python main.py

# Test the agent directly
python agent.py

# View API docs
# Open http://localhost:8005/docs in browser
```

## Need Help?

- Check `README.md` for detailed documentation
- Review `agent.py` to understand the LangGraph workflow
- Check `main.py` for API endpoint details
- OpenAI docs: https://platform.openai.com/docs
- LangGraph docs: https://langchain-ai.github.io/langgraph/

## Success! 🎉

If you can:
1. ✅ See the health check response
2. ✅ Get a chat response from the API
3. ✅ View the API docs

Then your backend is ready to use with the Sapphire Wellness Coach frontend!