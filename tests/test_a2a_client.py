"""Tests for KnowledgeAgentClient in sapphire-wellness-coach."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestKnowledgeAgentClient:
    """KnowledgeAgentClient wraps A2AClient — httpx network calls are mocked."""

    def test_default_base_url_from_env(self, monkeypatch):
        monkeypatch.setenv("KNOWLEDGE_AGENT_URL", "http://knowledge-agent:10001")
        from importlib import reload

        import a2a_client as m

        reload(m)
        client = m.KnowledgeAgentClient()
        assert "10001" in client.base_url

    def test_custom_base_url_overrides_env(self):
        from a2a_client import KnowledgeAgentClient

        client = KnowledgeAgentClient(base_url="http://custom-host:9999")
        assert client.base_url == "http://custom-host:9999"

    async def test_context_manager_initializes_and_closes(self):
        """Verify __aenter__/__aexit__ lifecycle without hitting the network."""
        from a2a_client import KnowledgeAgentClient

        client = KnowledgeAgentClient(base_url="http://localhost:10001")

        mock_httpx_client = AsyncMock()
        mock_a2a = AsyncMock()
        mock_agent_card = MagicMock()

        with (
            patch("a2a_client.httpx.AsyncClient", return_value=mock_httpx_client),
            patch(
                "a2a_client.A2ACardResolver",
                return_value=MagicMock(
                    get_agent_card=AsyncMock(return_value=mock_agent_card)
                ),
            ),
            patch("a2a_client.A2AClient", return_value=mock_a2a),
        ):
            async with client as c:
                assert c is client

        # httpx client should have been closed
        mock_httpx_client.aclose.assert_called()


class TestGetMotivationalQuote:
    """get_motivational_quote — A2A paths: artifact extract, message fallback, error."""

    def _make_initialized_client(self):
        """Return a KnowledgeAgentClient with mocked a2a_client."""
        from a2a_client import KnowledgeAgentClient

        client = KnowledgeAgentClient(base_url="http://localhost:10001")
        client.httpx_client = AsyncMock()
        client.a2a_client = AsyncMock()
        return client

    def _build_artifact_response(self, quote_text: str):
        """Build a mock A2A response with a quote in task.artifacts[0].parts[0].root.text."""
        part = MagicMock()
        part.root.text = quote_text

        artifact = MagicMock()
        artifact.parts = [part]

        task = MagicMock()
        task.artifacts = [artifact]
        task.messages = []

        response = MagicMock()
        response.root = MagicMock()
        response.root.result = task
        return response

    def _build_message_fallback_response(self, quote_text: str):
        """Build a mock A2A response with a quote in task.messages[-1].parts[0].root.text."""
        part = MagicMock()
        part.root.text = quote_text

        message = MagicMock()
        message.parts = [part]

        task = MagicMock()
        task.artifacts = []
        task.messages = [message]

        response = MagicMock()
        response.root = MagicMock()
        response.root.result = task
        return response

    async def test_successful_a2a_extracts_artifact_text(self):
        """A2A success path: quote is extracted from task.artifacts[0].parts[0].root.text."""
        client = self._make_initialized_client()
        expected_quote = "Every step counts on the road to wellness!"
        client.a2a_client.send_message = AsyncMock(
            return_value=self._build_artifact_response(expected_quote)
        )

        result = await client.get_motivational_quote()
        assert result == expected_quote

    async def test_fallback_extracts_from_messages(self):
        """A2A fallback path: quote is extracted from task.messages[-1].parts[0].root.text."""
        client = self._make_initialized_client()
        expected_quote = "Take care of your body, it's the only place you have to live."
        client.a2a_client.send_message = AsyncMock(
            return_value=self._build_message_fallback_response(expected_quote)
        )

        result = await client.get_motivational_quote()
        assert result == expected_quote

    async def test_error_path_returns_fallback_string(self):
        """A2A error path: network failure returns a static fallback string, not an exception."""
        client = self._make_initialized_client()
        client.a2a_client.send_message = AsyncMock(
            side_effect=Exception("Connection refused")
        )

        result = await client.get_motivational_quote()
        # Should return a fallback quote, not raise
        assert isinstance(result, str)
        assert len(result) > 0


class TestQueryGeneralWellnessErrorSetsStateError:
    """query_general_wellness_node sets state['error'] when A2A client fails."""

    async def test_a2a_exception_sets_state_error(self):
        from agent import query_general_wellness_node
        from langchain_core.messages import HumanMessage

        error_client = AsyncMock()
        error_client.__aenter__ = AsyncMock(side_effect=RuntimeError("A2A server down"))
        error_client.__aexit__ = AsyncMock(return_value=False)

        state = {
            "messages": [HumanMessage(content="What is mindfulness?")],
            "question_type": "general_wellness",
            "user_email": "user@example.com",
            "tool_calls": [],
            "error": None,
        }
        with patch("agent.KnowledgeAgentClient", return_value=error_client):
            result = await query_general_wellness_node(state)

        assert result["error"] is not None
        assert "A2A server down" in result["error"]
        assert result["question_type"] == "other"

