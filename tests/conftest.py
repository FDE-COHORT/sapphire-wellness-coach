"""Shared pytest fixtures for sapphire-wellness-coach unit tests."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient


# ---------------------------------------------------------------------------
# Environment — set OPENAI_API_KEY so get_llm() doesn't raise ValueError
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _set_openai_key(monkeypatch):
    """Ensure OPENAI_API_KEY is present so get_llm() does not raise."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-for-unit-tests")


# ---------------------------------------------------------------------------
# LLM mock
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_llm():
    """A synchronous/async-agnostic MagicMock mimicking ChatOpenAI."""
    llm = MagicMock()
    ai_response = MagicMock()
    ai_response.content = "general_wellness"
    ai_response.tool_calls = []
    llm.invoke.return_value = ai_response
    llm.ainvoke = AsyncMock(return_value=ai_response)
    llm.bind_tools.return_value = llm
    return llm


# ---------------------------------------------------------------------------
# MCP client mock
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_mcp_client():
    """Mock MultiServerMCPClient that returns an empty tool list."""
    client = MagicMock()
    client.get_tools = AsyncMock(return_value=[])
    return client


# ---------------------------------------------------------------------------
# A2A client mock
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_a2a_client():
    """Mock KnowledgeAgentClient context manager."""
    client = AsyncMock()
    # Simulate successful A2A response returning empty artifacts
    mock_task = MagicMock()
    mock_task.artifacts = []
    mock_task.messages = []
    mock_response = MagicMock()
    mock_response.root = MagicMock()
    mock_response.root.result = mock_task
    client.a2a_client = AsyncMock()
    client.a2a_client.send_message = AsyncMock(return_value=mock_response)
    # Support `async with KnowledgeAgentClient() as client:` pattern
    client.__aenter__ = AsyncMock(return_value=client)
    client.__aexit__ = AsyncMock(return_value=False)
    return client


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------


@pytest.fixture
async def async_client():
    """Unauthenticated AsyncClient for the wellness coach FastAPI app."""
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client
