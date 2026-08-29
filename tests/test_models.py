"""Tests for Pydantic models in sapphire-wellness-coach."""

from __future__ import annotations

import pytest
from pydantic import ValidationError


class TestChatRequest:
    def test_valid_with_message_only(self):
        from main import ChatRequest

        req = ChatRequest(message="How is my health?")
        assert req.message == "How is my health?"
        assert req.thread_id == "default"
        assert req.user_email == ""

    def test_valid_with_all_fields(self):
        from main import ChatRequest

        req = ChatRequest(message="Test", thread_id="thread-abc", user_email="user@example.com")
        assert req.thread_id == "thread-abc"
        assert req.user_email == "user@example.com"

    def test_missing_message_raises(self):
        from main import ChatRequest

        with pytest.raises(ValidationError):
            ChatRequest()


class TestChatResponse:
    def test_valid_response(self):
        from main import ChatResponse

        resp = ChatResponse(response="You are doing great!", timestamp="2024-01-28T10:00:00Z")
        assert resp.status == "success"
        assert resp.tool_calls == []

    def test_custom_status_and_tool_calls(self):
        from main import ChatResponse

        resp = ChatResponse(
            response="Error",
            timestamp="2024-01-28T10:00:00Z",
            status="error",
            tool_calls=[{"tool_name": "get_steps", "result": "500"}],
        )
        assert resp.status == "error"
        assert len(resp.tool_calls) == 1
