"""Unit tests for agent.py — router_node, handle_other_node, process_chat_message.

All OpenAI calls are mocked; no live API calls.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _base_state(**overrides):
    """Return a minimal AgentState-compatible dict."""
    state = {
        "messages": [HumanMessage(content="How can I improve my sleep?")],
        "question_type": "",
        "user_email": "user@example.com",
        "tool_calls": [],
        "error": None,
    }
    state.update(overrides)
    return state


# ---------------------------------------------------------------------------
# router_node
# ---------------------------------------------------------------------------


class TestRouterNode:
    """router_node — classification via mocked ChatOpenAI."""

    async def test_classifies_general_wellness(self, mock_llm):
        from agent import router_node

        mock_llm.invoke.return_value = MagicMock(content="general_wellness")
        state = _base_state()
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "general_wellness"
        assert result.get("error") is None

    async def test_classifies_personal_health(self, mock_llm):
        from agent import router_node

        mock_llm.invoke.return_value = MagicMock(content="personal_health")
        state = _base_state(messages=[HumanMessage(content="What were my steps yesterday?")])
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "personal_health"

    async def test_classifies_other_after_two_attempts(self, mock_llm):
        from agent import router_node

        mock_llm.invoke.return_value = MagicMock(content="nonsense")
        state = _base_state(messages=[HumanMessage(content="Write me a poem about dragons")])
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "other"

    async def test_error_path_sets_error_field(self):
        """When get_llm() raises, state['error'] must be set."""
        from agent import router_node

        state = _base_state()
        with patch("agent.get_llm", side_effect=Exception("OpenAI key missing")):
            result = await router_node(state)

        assert result["error"] is not None
        assert "OpenAI key missing" in result["error"]
        assert result["question_type"] == "other"

    async def test_empty_messages_defaults_to_other(self, mock_llm):
        from agent import router_node

        state = _base_state(messages=[])
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "other"


# ---------------------------------------------------------------------------
# handle_other_node
# ---------------------------------------------------------------------------


class TestHandleOtherNode:
    """handle_other_node — pure synchronous node; no LLM."""

    def test_appends_ai_message(self):
        from agent import handle_other_node

        state = _base_state(messages=[])
        result = handle_other_node(state)
        ai_msgs = [m for m in result["messages"] if isinstance(m, AIMessage)]
        assert len(ai_msgs) == 1

    def test_ai_message_content_non_empty(self):
        from agent import handle_other_node

        state = _base_state(messages=[])
        result = handle_other_node(state)
        content = result["messages"][0].content
        assert isinstance(content, str) and len(content) > 0

    def test_preserves_existing_messages(self):
        from agent import handle_other_node

        original = HumanMessage(content="Hello")
        state = _base_state(messages=[original])
        result = handle_other_node(state)
        assert result["messages"][0] is original
        assert len(result["messages"]) == 2


# ---------------------------------------------------------------------------
# process_chat_message
# ---------------------------------------------------------------------------


class TestProcessChatMessage:
    """process_chat_message — graph.ainvoke is fully mocked."""

    async def test_returns_structured_response_dict(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import process_chat_message

        ai_msg = AIMessage(content="Sleep 8 hours a night.")
        mock_result = {
            "messages": [HumanMessage(content="How do I sleep better?"), ai_msg],
            "question_type": "general_wellness",
            "tool_calls": [],
            "error": None,
        }

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=MagicMock(values={}))
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await process_chat_message("How do I sleep better?")

        assert "response" in result
        assert "timestamp" in result
        assert "tool_calls" in result
        assert result["response"] == "Sleep 8 hours a night."

    async def test_error_state_returns_error_status(self, monkeypatch):
        """When result has error set, response status should be 'error'."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import process_chat_message

        mock_result = {
            "messages": [],
            "question_type": "other",
            "tool_calls": [],
            "error": "LLM failure",
        }

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=MagicMock(values={}))
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await process_chat_message("Tell me something")

        assert result.get("status") == "error"
        assert "response" in result

    async def test_uses_thread_id_in_config(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import process_chat_message

        ai_msg = AIMessage(content="Good morning!")
        mock_result = {
            "messages": [ai_msg],
            "question_type": "other",
            "tool_calls": [],
            "error": None,
        }

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=MagicMock(values={}))
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("agent.wellness_coach_graph", mock_graph):
            await process_chat_message("Hello", thread_id="thread-abc")

        call_args = mock_graph.ainvoke.call_args
        config = call_args[0][1]
        assert config["configurable"]["thread_id"] == "thread-abc"


# ---------------------------------------------------------------------------
# get_llm
# ---------------------------------------------------------------------------


class TestGetLlm:
    def test_returns_chat_openai_when_key_set(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import get_llm

        llm = get_llm()
        assert llm is not None

    def test_raises_when_key_missing(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        from agent import get_llm

        with pytest.raises(ValueError, match="OPENAI_API_KEY"):
            get_llm()


# ---------------------------------------------------------------------------
# route_question
# ---------------------------------------------------------------------------


class TestRouteQuestion:
    def _state(self, question_type):
        return {
            "messages": [],
            "question_type": question_type,
            "user_email": "",
            "tool_calls": [],
            "error": None,
        }

    def test_routes_personal_health(self):
        from agent import route_question

        assert route_question(self._state("personal_health")) == "personal_health"

    def test_routes_general_wellness(self):
        from agent import route_question

        assert route_question(self._state("general_wellness")) == "general_wellness"

    def test_routes_other_for_unknown(self):
        from agent import route_question

        assert route_question(self._state("unknown_type")) == "other"

    def test_routes_other_for_empty(self):
        from agent import route_question

        assert route_question(self._state("")) == "other"


# ---------------------------------------------------------------------------
# trim_messages
# ---------------------------------------------------------------------------


class TestTrimMessages:
    def test_trims_to_max_non_system_messages(self):
        from agent import trim_messages
        from langchain_core.messages import HumanMessage, SystemMessage

        msgs = [SystemMessage(content="System")] + [
            HumanMessage(content=f"msg {i}") for i in range(15)
        ]
        result = trim_messages(msgs, max_messages=10)
        system_msgs = [m for m in result if isinstance(m, SystemMessage)]
        non_system = [m for m in result if not isinstance(m, SystemMessage)]
        assert len(system_msgs) == 1
        assert len(non_system) == 10

    def test_preserves_all_when_under_limit(self):
        from agent import trim_messages
        from langchain_core.messages import HumanMessage

        msgs = [HumanMessage(content=f"msg {i}") for i in range(5)]
        result = trim_messages(msgs, max_messages=10)
        assert len(result) == 5


# ---------------------------------------------------------------------------
# query_general_wellness_node — additional paths
# ---------------------------------------------------------------------------


class TestQueryGeneralWellnessNode:
    def _make_state(self):
        return {
            "messages": [HumanMessage(content="What is mindfulness meditation?")],
            "question_type": "general_wellness",
            "user_email": "user@example.com",
            "tool_calls": [],
            "error": None,
        }

    def _build_artifact_mock_client(self, answer_text: str):
        part = MagicMock()
        part.root.text = answer_text
        artifact = MagicMock()
        artifact.parts = [part]
        task = MagicMock()
        task.artifacts = [artifact]
        task.messages = []
        response = MagicMock()
        response.root = MagicMock()
        response.root.result = task
        mock_client = AsyncMock()
        mock_client.a2a_client = AsyncMock()
        mock_client.a2a_client.send_message = AsyncMock(return_value=response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        return mock_client

    async def test_success_path_appends_ai_message(self):
        from agent import query_general_wellness_node

        state = self._make_state()
        mock_client = self._build_artifact_mock_client(
            "Mindfulness is the practice of being present."
        )
        with patch("agent.KnowledgeAgentClient", return_value=mock_client):
            result = await query_general_wellness_node(state)

        ai_msgs = [m for m in result["messages"] if isinstance(m, AIMessage)]
        assert len(ai_msgs) == 1
        assert "Mindfulness" in ai_msgs[0].content

    async def test_empty_messages_returns_unchanged(self):
        from agent import query_general_wellness_node

        state = self._make_state()
        state["messages"] = []
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        with patch("agent.KnowledgeAgentClient", return_value=mock_client):
            result = await query_general_wellness_node(state)

        assert result["messages"] == []


# ---------------------------------------------------------------------------
# personal_health_insight_node
# ---------------------------------------------------------------------------


class TestPersonalHealthInsightNode:
    def _make_state(self):
        return {
            "messages": [HumanMessage(content="What are my step counts this week?")],
            "question_type": "personal_health",
            "user_email": "user@example.com",
            "tool_calls": [],
            "error": None,
        }

    async def test_success_path_no_tool_calls(self, mock_llm):
        """LLM returns answer immediately (no tool calls)."""
        from agent import personal_health_insight_node

        state = self._make_state()
        response = MagicMock()
        response.content = "You walked 8000 steps yesterday."
        response.tool_calls = []
        mock_llm.ainvoke = AsyncMock(return_value=response)
        mock_llm.bind_tools.return_value = mock_llm

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value=[])

        with (
            patch("agent.get_llm", return_value=mock_llm),
            patch("agent.MultiServerMCPClient", return_value=mock_mcp),
        ):
            result = await personal_health_insight_node(state)

        ai_msgs = [m for m in result["messages"] if isinstance(m, AIMessage)]
        assert len(ai_msgs) == 1
        assert "8000" in ai_msgs[0].content

    async def test_error_sets_state_error(self):
        """When MCP client raises, error is stored and question_type falls back."""
        from agent import personal_health_insight_node

        state = self._make_state()
        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(side_effect=RuntimeError("MCP server unreachable"))

        with patch("agent.MultiServerMCPClient", return_value=mock_mcp):
            result = await personal_health_insight_node(state)

        assert result.get("error") is not None
        assert "MCP server unreachable" in result["error"]
        assert result["question_type"] == "other"

    async def test_empty_messages_returns_early(self, mock_llm):
        """No user messages → node returns without LLM call."""
        from agent import personal_health_insight_node

        state = self._make_state()
        state["messages"] = []

        mock_mcp = MagicMock()
        mock_mcp.get_tools = AsyncMock(return_value=[])

        with (
            patch("agent.get_llm", return_value=mock_llm),
            patch("agent.MultiServerMCPClient", return_value=mock_mcp),
        ):
            result = await personal_health_insight_node(state)

        assert result["messages"] == []


# ---------------------------------------------------------------------------
# get_conversation_history
# ---------------------------------------------------------------------------


class TestGetConversationHistory:
    async def test_returns_empty_list_when_no_state_values(self):
        from agent import get_conversation_history

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=MagicMock(values={}))

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await get_conversation_history("test-thread")

        assert result == []

    async def test_returns_messages_from_state(self):
        from agent import get_conversation_history

        human = HumanMessage(
            content="Hello", additional_kwargs={"timestamp": "2026-01-01T00:00:00Z"}
        )
        ai = AIMessage(
            content="Hi there!", additional_kwargs={"timestamp": "2026-01-01T00:00:01Z"}
        )
        mock_state = MagicMock()
        mock_state.values = {"messages": [human, ai]}

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=mock_state)

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await get_conversation_history("test-thread")

        assert len(result) == 2
        assert result[0]["role"] == "user"
        assert result[1]["role"] == "assistant"

    async def test_returns_empty_list_on_exception(self):
        from agent import get_conversation_history

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(side_effect=RuntimeError("DB error"))

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await get_conversation_history("test-thread")

        assert result == []


# ---------------------------------------------------------------------------
# process_chat_message — edge cases
# ---------------------------------------------------------------------------


class TestProcessChatMessageEdgeCases:
    async def test_no_ai_messages_returns_apology(self, monkeypatch):
        """When result has no AIMessage, return apology."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import process_chat_message

        mock_result = {
            "messages": [HumanMessage(content="Hello")],
            "question_type": "other",
            "tool_calls": [],
            "error": None,
        }
        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=MagicMock(values={}))
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await process_chat_message("Hello")

        assert "response" in result
        assert len(result["response"]) > 0

    async def test_preserves_existing_messages_from_checkpointer(self, monkeypatch):
        """Checkpointer's existing messages are prepended to initial_state."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import process_chat_message

        existing = [HumanMessage(content="Prior message")]
        ai_msg = AIMessage(content="New response")
        mock_result = {
            "messages": [*existing, ai_msg],
            "question_type": "general_wellness",
            "tool_calls": [],
            "error": None,
        }
        mock_state = MagicMock()
        mock_state.values = {"messages": existing}

        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=mock_state)
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await process_chat_message("New message")

        call_args = mock_graph.ainvoke.call_args
        initial_state = call_args[0][0]
        # existing (1) + new (1) message = 2
        assert len(initial_state["messages"]) == 2

    async def test_ai_message_without_timestamp_gets_one(self, monkeypatch):
        """AIMessage without timestamp in additional_kwargs gets a timestamp assigned."""
        monkeypatch.setenv("OPENAI_API_KEY", "test-key")
        from agent import process_chat_message

        ai_msg = AIMessage(content="Hello!", additional_kwargs={})
        mock_result = {
            "messages": [ai_msg],
            "question_type": "other",
            "tool_calls": [],
            "error": None,
        }
        mock_graph = AsyncMock()
        mock_graph.aget_state = AsyncMock(return_value=MagicMock(values={}))
        mock_graph.ainvoke = AsyncMock(return_value=mock_result)

        with patch("agent.wellness_coach_graph", mock_graph):
            result = await process_chat_message("Hello")

        assert "timestamp" in result
        assert result["response"] == "Hello!"

