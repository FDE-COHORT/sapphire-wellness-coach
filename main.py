"""
Sapphire Wellness Coach - FastAPI Server
Provides REST API endpoints for the wellness coach chatbot
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os
from dotenv import load_dotenv
import structlog

from agent import process_chat_message, get_conversation_history
from guardrails import PIIDetectionMiddleware

# Load environment variables
load_dotenv()

# Configure structlog with profile-switched processors
_profile = os.getenv("PROFILE", "local")
if _profile == "local":
    _processors = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ]
else:
    _processors = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ]
structlog.configure(
    processors=_processors,
    wrapper_class=structlog.stdlib.BoundLogger,
    logger_factory=structlog.PrintLoggerFactory(),
)
logger = structlog.get_logger(__name__)

# Phoenix tracing — optional, skipped gracefully if Phoenix is not reachable
phoenix_endpoint = os.getenv("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006/v1/traces")
try:
    from phoenix.otel import register
    register(
        project_name="sapphire-wellness-coach",
        endpoint=phoenix_endpoint,
        auto_instrument=True
    )
    logger.info("phoenix_tracing_enabled", endpoint=phoenix_endpoint)
except Exception as _phoenix_err:
    logger.warning("phoenix_tracing_unavailable", error=str(_phoenix_err))

# ---------------------------------------------------------------------------
# Startup validation via lifespan (T008)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("startup_failed", reason="OPENAI_API_KEY is not set")
        raise RuntimeError("OPENAI_API_KEY environment variable is required but not set.")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    logger.info("provider_initialised", provider="OpenAI", model=model)
    yield


# Initialize FastAPI app
app = FastAPI(
    title="Sapphire Wellness Coach API",
    description="AI-powered wellness coaching using LangGraph, OpenAI, and InMemorySaver for conversation memory",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS
frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_url, "http://localhost:3000"],  # Add multiple origins if needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Built-in PII Detection Middleware — logs PII types detected in requests (never blocks)
app.add_middleware(PIIDetectionMiddleware)


# Request/Response Models
class ChatRequest(BaseModel):
    """Chat request model - history is now managed by InMemorySaver"""
    message: str
    thread_id: Optional[str] = "default"  # Thread ID for memory persistence
    user_email: Optional[str] = ""        # User email — used as identifier for all personal health tools


class ChatResponse(BaseModel):
    """Chat response model with timestamp, tool calls, and guardrail info"""
    response: str
    timestamp: str
    status: str = "success"
    tool_calls: List[dict] = []  # List of tool calls made during the conversation
    guardrail_info: dict = {}    # Guardrail violations summary (input + output)


# Health check endpoint
@app.get("/")
async def root():
    """Root endpoint - health check"""
    return {
        "status": "healthy",
        "service": "Sapphire Wellness Coach",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "llm_provider": "OpenAI",
        "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        "memory": "InMemorySaver (checkpointer enabled)"
    }


# Main chat endpoint
@app.post("/api/wellness-coach/chat", response_model=ChatResponse)
async def wellness_coach_chat(request: ChatRequest):
    """
    Process a chat message and return the wellness coach's response
    Memory is automatically managed by InMemorySaver using thread_id
    
    Args:
        request: ChatRequest containing the message and thread_id
        
    Returns:
        ChatResponse with the AI's response and tool calls for evals
    """
    try:
        logger.info("chat_request_received", message_preview=request.message[:50], thread_id=request.thread_id)
        
        # Process the message through the LangGraph agent with memory persistence
        # Memory is automatically managed by InMemorySaver using thread_id
        result = await process_chat_message(
            message=request.message,
            thread_id=request.thread_id or "default",
            user_email=request.user_email or "",
        )
        
        logger.info("response_generated", response_preview=result['response'][:50])
        
        # Log tool calls if any were made
        tool_calls = result.get("tool_calls", [])
        if tool_calls:
            logger.info("tool_calls_made", count=len(tool_calls))
            for tc in tool_calls:

                logger.info("tool_call_detail", tool_name=tc.get('tool_name'), status=tc.get('status', 'unknown'))
        
                logger.info(f"  - {tc.get('tool_name')} (status: {tc.get('status', 'unknown')})")

        # Log guardrail info
        guardrail_info = result.get("guardrail_info", {})
        if guardrail_info.get("input_blocked"):
            logger.warning(f"Request blocked by input guardrail: {guardrail_info.get('input_violations')}")
        elif guardrail_info.get("input_violations") or guardrail_info.get("output_violations"):
            logger.info(f"Guardrail violations: {guardrail_info}")

        return ChatResponse(
            response=result["response"],
            timestamp=result["timestamp"],
            status="success",
            tool_calls=tool_calls,
            guardrail_info=guardrail_info,
        )
        
    except Exception as e:
        logger.error("chat_request_failed", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process chat request: {str(e)}"
        )


# Get conversation history endpoint
@app.get("/api/wellness-coach/history/{thread_id}")
async def get_history(thread_id: str):
    """
    Retrieve conversation history for a given thread_id
    
    Args:
        thread_id: Unique identifier for the conversation thread
        
    Returns:
        List of messages in the conversation
    """
    try:
        logger.info("retrieving_conversation_history", thread_id=thread_id)
        
        history = await get_conversation_history(thread_id)
        
        return {
            "status": "success",
            "thread_id": thread_id,
            "history": history,
            "message_count": len(history)
        }
        
    except Exception as e:
        logger.error("history_retrieval_failed", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve conversation history: {str(e)}"
        )


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions"""
    logger.error("http_error", detail=exc.detail)
    return {
        "status": "error",
        "message": exc.detail,
        "status_code": exc.status_code
    }


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions"""
    logger.error("unexpected_error", error=str(exc))
    return {
        "status": "error",
        "message": "An unexpected error occurred",
        "detail": str(exc)
    }


if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    
    logger.info("starting_server", host=host, port=port)
    logger.info("llm_provider", provider="OpenAI", model=os.getenv('OPENAI_MODEL', 'gpt-4o-mini'))
    logger.info("memory_backend", backend="InMemorySaver", max_messages=10)
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )

# Made with Bob
