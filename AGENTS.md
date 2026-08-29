# Sapphire Wellness Coach - Agent Documentation

## Overview
The Sapphire Wellness Coach is an AI-powered conversational wellness coaching chatbot built with LangGraph and OpenAI. It provides intelligent routing to direct questions to appropriate agents and integrates with the Knowledge Agent via A2A protocol for general wellness queries.

## Purpose & Role in Landscape
This service acts as the **conversational AI interface** for wellness coaching, providing:
- **Intelligent Routing**: Classifies questions and routes to appropriate agents
- **Personal Health Coaching**: Handles user-specific health and telemetry questions
- **A2A Integration**: Connects to Knowledge Agent for general wellness information
- **Conversation History**: Maintains context across chat sessions
- **Quote Generation**: Provides motivational wellness quotes
- **LangGraph Agent**: Stateful conversational AI with conditional routing

The service serves as the primary conversational interface for users seeking wellness guidance and health information.

## Integration Points
- **Upstream**: 
  - React Frontend (port 5173) - Chat interface
  - Any client needing wellness coaching
- **Downstream Services**:
  - OpenAI API (cloud) - LLM inference via ChatGPT
  - `sapphire-wellness-knowledge-agent` (port 10001) - A2A protocol for general wellness queries

## Boundary Conditions

### Routing Logic
- **Personal Health**: Questions about user's own health/telemetry data → Wellness Coach Agent
- **General Wellness**: General health and wellness questions → Knowledge Agent (A2A)
- **Other**: Default questions → Wellness Coach Agent

### Input Constraints
- **Message**: Required, user's question/message
- **History**: Optional, array of previous conversation messages
- **History Format**: Array of {role: "user"|"assistant", content: string}

### LLM Configuration
- **Default Model**: gpt-4o-mini (configurable via `OPENAI_MODEL`)
  - **Provider**: OpenAI cloud API
- **Temperature**: Configurable for response creativity

### A2A Protocol
- **Knowledge Agent URL**: http://localhost:10001
- **Protocol**: Agent-to-Agent communication
- **Fallback**: Returns to wellness coach if A2A fails

### Response Format
- **Success**: {response: string, status: "success"}
- **Error**: {error: string, status: "error"}

### Known Limitations
- **OpenAI Key Required**: Service fails to start without a valid `OPENAI_API_KEY`
- **No Persistent Memory**: Conversation history not stored
- **Single User Session**: No multi-user conversation tracking
- **No Authentication**: Development setup only
- **No Rate Limiting**: Unlimited requests

## Tech Stack

### Core Framework
- **Python 3.10+** - Programming language
- **FastAPI** - Web framework for REST API
- **Uvicorn** - ASGI server

### AI/Agent Framework
- **LangGraph** - Stateful agent workflows
- **LangChain** - LLM orchestration
  - **OpenAI ChatGPT** - Cloud LLM inference (gpt-4o-mini default)

### LLM Models (via OpenAI)
- **gpt-4o-mini** - Default model (fast, cost-effective)
- **gpt-4o** - Larger, higher quality
- Configurable via `OPENAI_MODEL` environment variable
- **FastAPI** - REST endpoints
- **CORS** - Frontend integration
- **A2A Protocol** - Agent-to-agent communication
- **Pydantic** - Request/response validation

### Configuration
- **Environment Variables**:
  - OPENAI_API_KEY (required — service fails to start without this)
  - OPENAI_MODEL (default: gpt-4o-mini)
  - API_HOST (default: 0.0.0.0)
  - API_PORT (default: 8005)
  - FRONTEND_URL (default: http://localhost:5173)
  - KNOWLEDGE_AGENT_URL (default: http://localhost:10001)
  - MCP_SERVER_URL (default: http://localhost:10002/sse)

### Deployment
- **Port 8004** - HTTP REST API
- **Virtual Environment** - Python venv
- **Development Mode** - Hot reload with --reload flag

## Architecture Pattern
- **LangGraph State Machine** - Stateful conversational flow
- **Router Pattern** - Intelligent question classification and routing
- **A2A Pattern** - Agent-to-agent communication protocol
- **Conversation History** - Context maintenance across turns
- **Conditional Routing** - Dynamic flow based on question type
- **REST API** - Synchronous HTTP endpoints
- **CORS-enabled** - Frontend integration support