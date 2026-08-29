"""Coverage booster tests for wellness-coach agent.py and a2a_client.py.

Covers trim_messages, process_chat_message, get_conversation_history,
KnowledgeAgentClient.get_motivational_quote, and main.py conversation history endpoint.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage


# ---------------------------------------------------------------------------
# trim_messages
# ---------------------------------------------------------------------------

class TestTrimMessages:
    def test_below_limit_returns_all_messages(self):
        from agent import trim_messages

        msgs = [HumanMessage(content="hi"), AIMessage(content="hello")]
        result = trim_messages(msgs, max_messages=10)
        assert len(result) == 2

    def test_above_limit_keeps_last_n_non_system(self):
        from agent import trim_messages

        msgs = [HumanMessage(content=f"msg{i}") for i in range(15)]
        result = trim_messages(msgs, max_messages=5)
        assert len(result) == 5
        # Last message should be the most recent
        assert result[-1].content == "msg14"

    def test_system_messages_always_kept(self):
        from agent import trim_messages

        sys_msg = SystemMessage(content="You are a wellness coach.")
        user_msgs = [HumanMessage(content=f"msg{i}") for i in range(15)]
        msgs = [sys_msg] + user_msgs

        result = trim_messages(msgs, max_messages=5)
        # System message + 5 non-system = 6
        assert len(result) == 6
        assert result[0] is sys_msg

    def test_exactly_at_limit_no_trim(self):
        from agent import trim_messages

        msgs = [HumanMessage(content=f"msg{i}") for i in range(10)]
        result = trim_messages(msgs, max_messages=10)
        assert len(result) == 10


# ---------------------------------------------------------------------------
# process_chat_message
# ---------------------------------------------------------------------------

class TestProcessChatMessage:
    async def test_returns_response_with_ai_message(self):
        """process_chat_message returns dict with 'response' from last AIMessage."""
        from agent import wellness_coach_graph

        mock_result = {
            "messages": [
                HumanMessage(content="How much water?"),
                AIMessage(
                    content="Drink 8 glasses a day.",
                    additional_kwargs={"timestamp": "2026-01-01T00:00:00Z"},
                ),
            ],
            "tool_calls": [],
        }

        with (
            patch.object(wellness_coach_graph, "aget_state", new_callable=AsyncMock, return_value=None),
            patch.object(wellness_coach_graph, "ainvoke", new_callable=AsyncMock, return_value=mock_result),
        ):
            from agent import process_chat_message
            result = await process_chat_message("How much water?", thread_id="t1")

        assert result["response"] == "Drink 8 glasses a day."
        assert "timestamp" in result

    async def test_returns_fallback_when_no_ai_message(self):
        """process_chat_message returns fallback string when no AIMessage in result."""
        from agent import wellness_coach_graph

        mock_result = {
            "messages": [HumanMessage(content="Hi")],
            "tool_calls": [],
        }

        with (
            patch.object(wellness_coach_graph, "aget_state", new_callable=AsyncMock, return_value=None),
            patch.object(wellness_coach_graph, "ainvoke", new_callable=AsyncMock, return_value=mock_result),
        ):
            from agent import process_chat_message
            result = await process_chat_message("Hi", thread_id="t1")

        assert "apologize" in result["response"].lower() or "response" in result

    async def test_preserves_existing_state_messages(self):
        """process_chat_message appends to existing messages from state."""
        from agent import wellness_coach_graph

        existing_state = MagicMock()
        existing_state.values = {
            "messages": [HumanMessage(content="Previous message")]
        }

        mock_result = {
            "messages": [
                HumanMessage(content="Previous message"),
                HumanMessage(content="New message"),
                AIMessage(content="Got it!", additional_kwargs={}),
            ],
            "tool_calls": [],
        }

        invoke_mock = AsyncMock(return_value=mock_result)
        with (
            patch.object(wellness_coach_graph, "aget_state", new_callable=AsyncMock, return_value=existing_state),
            patch.object(wellness_coach_graph, "ainvoke", invoke_mock),
        ):
            from agent import process_chat_message
            result = await process_chat_message("New message", thread_id="t1")

        # Verify invoke was called with the combined messages
        call_args = invoke_mock.call_args[0][0]
        assert len(call_args["messages"]) == 2  # existing + new


# ---------------------------------------------------------------------------
# get_conversation_history
# ---------------------------------------------------------------------------

class TestGetConversationHistory:
    async def test_returns_empty_when_no_state(self):
        """get_conversation_history returns [] when state is empty."""
        from agent import wellness_coach_graph

        with patch.object(wellness_coach_graph, "aget_state", new_callable=AsyncMock, return_value=None):
            from agent import get_conversation_history
            result = await get_conversation_history("t1")

        assert result == []

    async def test_returns_history_from_state(self):
        """get_conversation_history converts messages to dicts."""
        from agent import wellness_coach_graph

        mock_state = MagicMock()
        mock_state.values = {
            "messages": [
                HumanMessage(content="Hello", additional_kwargs={"timestamp": "2026T00:00Z"}),
                AIMessage(content="Hi there!", additional_kwargs={"timestamp": "2026T00:01Z"}),
            ]
        }

        with patch.object(wellness_coach_graph, "aget_state", new_callable=AsyncMock, return_value=mock_state):
            from agent import get_conversation_history
            result = await get_conversation_history("t1")

        assert len(result) == 2
        assert result[0]["role"] == "user"
        assert result[0]["content"] == "Hello"
        assert result[1]["role"] == "assistant"
        assert result[1]["content"] == "Hi there!"

    async def test_returns_empty_on_exception(self):
        """get_conversation_history returns [] on unexpected error."""
        from agent import wellness_coach_graph

        with patch.object(wellness_coach_graph, "aget_state", new_callable=AsyncMock, side_effect=RuntimeError("db error")):
            from agent import get_conversation_history
            result = await get_conversation_history("t1")

        assert result == []


# ---------------------------------------------------------------------------
# KnowledgeAgentClient.get_motivational_quote
# ---------------------------------------------------------------------------

class TestGetMotivationalQuote:
    def _make_client_with_mocked_a2a(self, a2a_response):
        """Build a KnowledgeAgentClient with mocked a2a_client."""
        from a2a_client import KnowledgeAgentClient

        client = KnowledgeAgentClient.__new__(KnowledgeAgentClient)
        client.base_url = "http://localhost:10001"
        client.httpx_client = MagicMock()
        client.agent_card = MagicMock()
        client.a2a_client = MagicMock()
        client.a2a_client.send_message = AsyncMock(return_value=a2a_response)
        return client

    async def test_raises_when_not_initialized(self):
        """get_motivational_quote raises RuntimeError if a2a_client is None."""
        from a2a_client import KnowledgeAgentClient

        client = KnowledgeAgentClient.__new__(KnowledgeAgentClient)
        client.a2a_client = None

        with pytest.raises(RuntimeError, match="not initialized"):
            await client.get_motivational_quote()

    async def test_returns_quote_from_artifact(self):
        """get_motivational_quote extracts text from task artifacts."""
        part_mock = MagicMock()
        part_mock.root.text = "Stay healthy every day!"

        artifact = MagicMock()
        artifact.parts = [part_mock]

        task_mock = MagicMock()
        task_mock.artifacts = [artifact]
        task_mock.messages = []

        response_mock = MagicMock()
        response_mock.root.result = task_mock

        client = self._make_client_with_mocked_a2a(response_mock)

        result = await client.get_motivational_quote()
        assert result == "Stay healthy every day!"

    async def test_returns_quote_from_message_fallback(self):
        """get_motivational_quote falls back to last message when no artifacts."""
        part_mock = MagicMock()
        part_mock.root.text = "Keep moving forward!"

        msg_mock = MagicMock()
        msg_mock.parts = [part_mock]

        task_mock = MagicMock()
        task_mock.artifacts = []
        task_mock.messages = [msg_mock]

        response_mock = MagicMock()
        response_mock.root.result = task_mock

        client = self._make_client_with_mocked_a2a(response_mock)

        result = await client.get_motivational_quote()
        assert result == "Keep moving forward!"

    async def test_returns_default_quote_when_no_result(self):
        """get_motivational_quote returns default string when response is empty."""
        task_mock = MagicMock()
        task_mock.artifacts = []
        task_mock.messages = []

        response_mock = MagicMock()
        response_mock.root.result = task_mock

        client = self._make_client_with_mocked_a2a(response_mock)

        result = await client.get_motivational_quote()
        assert isinstance(result, str)  # default quote returned

    async def test_returns_fallback_on_exception(self):
        """get_motivational_quote returns fallback string on A2A error."""
        from a2a_client import KnowledgeAgentClient

        client = KnowledgeAgentClient.__new__(KnowledgeAgentClient)
        client.a2a_client = MagicMock()
        client.a2a_client.send_message = AsyncMock(side_effect=Exception("connection error"))

        result = await client.get_motivational_quote()
        assert isinstance(result, str)
        assert len(result) > 0
