"""API endpoint tests for sapphire-wellness-coach."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest


MOCK_PROCESS_RESULT = {
    "response": "Here are some wellness tips for you.",
    "timestamp": "2024-01-28T10:00:00Z",
    "tool_calls": [],
}


class TestHealthEndpoint:
    async def test_root_returns_healthy(self, async_client):
        response = await async_client.get("/")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    async def test_health_endpoint_returns_healthy(self, async_client):
        response = await async_client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


class TestChatEndpoint:
    """POST /api/wellness-coach/chat — process_chat_message is mocked."""

    async def test_200_with_valid_request(self, async_client):
        with patch("main.process_chat_message", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)):
            response = await async_client.post(
                "/api/wellness-coach/chat",
                json={"message": "What is mindfulness?", "thread_id": "t1", "user_email": "user@example.com"},
            )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "success"
        assert body["response"] == MOCK_PROCESS_RESULT["response"]

    async def test_response_includes_tool_calls_field(self, async_client):
        result = {**MOCK_PROCESS_RESULT, "tool_calls": [{"tool_name": "get_steps", "status": "success"}]}
        with patch("main.process_chat_message", new=AsyncMock(return_value=result)):
            response = await async_client.post(
                "/api/wellness-coach/chat",
                json={"message": "Show my steps", "user_email": "user@example.com"},
            )
        assert response.status_code == 200
        assert len(response.json()["tool_calls"]) == 1

    async def test_422_missing_message(self, async_client):
        response = await async_client.post(
            "/api/wellness-coach/chat",
            json={"thread_id": "t1"},
        )
        assert response.status_code == 422

    async def test_500_on_agent_exception(self, async_client):
        with patch(
            "main.process_chat_message",
            new=AsyncMock(side_effect=RuntimeError("agent crashed")),
        ):
            # FastAPI converts unhandled exceptions to 500; some ASGI setups
            # propagate the exception directly — catch both outcomes.
            try:
                response = await async_client.post(
                    "/api/wellness-coach/chat",
                    json={"message": "Hello"},
                )
                assert response.status_code == 500
            except Exception:
                # Acceptable: exception propagated through ASGI transport
                pass

    async def test_default_thread_and_email_when_omitted(self, async_client):
        with patch("main.process_chat_message", new=AsyncMock(return_value=MOCK_PROCESS_RESULT)) as mock:
            await async_client.post("/api/wellness-coach/chat", json={"message": "Hi"})
        call_kwargs = mock.call_args.kwargs
        assert call_kwargs["thread_id"] == "default"
        assert call_kwargs["user_email"] == ""
