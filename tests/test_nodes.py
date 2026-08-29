"""Tests for LangGraph node functions in sapphire-wellness-coach."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage


class TestRouterNode:
    """router_node uses LLM to classify a question — LLM is fully mocked."""

    async def test_classifies_general_wellness(self, mock_llm):
        from agent import router_node

        mock_llm.invoke.return_value = MagicMock(content="general_wellness")
        state = {
            "messages": [HumanMessage(content="How much sleep do adults need?")],
            "question_type": "",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "general_wellness"

    async def test_classifies_personal_health(self, mock_llm):
        from agent import router_node

        mock_llm.invoke.return_value = MagicMock(content="personal_health")
        state = {
            "messages": [HumanMessage(content="What were my step counts yesterday?")],
            "question_type": "",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "personal_health"

    async def test_classifies_other_after_two_attempts(self, mock_llm):
        from agent import router_node

        # Both classification attempts return "other"
        mock_llm.invoke.return_value = MagicMock(content="other nonsense")
        state = {
            "messages": [HumanMessage(content="Write me a poem about dragons")],
            "question_type": "",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "other"

    async def test_empty_messages_defaults_to_other(self, mock_llm):
        from agent import router_node

        state = {
            "messages": [],
            "question_type": "",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.get_llm", return_value=mock_llm):
            result = await router_node(state)
        assert result["question_type"] == "other"


class TestQueryGeneralWellnessNode:
    """query_general_wellness_node communicates via A2A — KnowledgeAgentClient is mocked."""

    async def test_appends_ai_message_on_success(self, mock_a2a_client):
        from agent import query_general_wellness_node

        state = {
            "messages": [HumanMessage(content="What is mindfulness?")],
            "question_type": "general_wellness",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.KnowledgeAgentClient", return_value=mock_a2a_client):
            result = await query_general_wellness_node(state)

        ai_msgs = [m for m in result["messages"] if isinstance(m, AIMessage)]
        assert len(ai_msgs) >= 1

    async def test_fallback_to_other_on_exception(self):
        from agent import query_general_wellness_node

        error_client = AsyncMock()
        error_client.__aenter__ = AsyncMock(side_effect=RuntimeError("A2A server down"))
        error_client.__aexit__ = AsyncMock(return_value=False)

        state = {
            "messages": [HumanMessage(content="What is mindfulness?")],
            "question_type": "general_wellness",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.KnowledgeAgentClient", return_value=error_client):
            result = await query_general_wellness_node(state)

        # Falls back gracefully
        assert result["question_type"] == "other"

    async def test_empty_messages_returns_state_unchanged(self, mock_a2a_client):
        from agent import query_general_wellness_node

        state = {
            "messages": [],
            "question_type": "general_wellness",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with patch("agent.KnowledgeAgentClient", return_value=mock_a2a_client):
            result = await query_general_wellness_node(state)
        assert result["messages"] == []


class TestPersonalHealthInsightNode:
    """personal_health_insight_node uses MultiServerMCPClient — fully mocked."""

    async def test_appends_ai_message_after_no_tool_calls(self, mock_llm, mock_mcp_client):
        from agent import personal_health_insight_node

        # LLM ainvoke returns a final response with no tool_calls
        ai_response = MagicMock()
        ai_response.content = "Here are your health insights."
        ai_response.tool_calls = []
        mock_llm.ainvoke = AsyncMock(return_value=ai_response)
        mock_llm.bind_tools.return_value = mock_llm

        state = {
            "messages": [HumanMessage(content="How was my sleep last week?")],
            "question_type": "personal_health",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with (
            patch("agent.get_llm", return_value=mock_llm),
            patch("agent.MultiServerMCPClient", return_value=mock_mcp_client),
        ):
            result = await personal_health_insight_node(state)

        ai_msgs = [m for m in result["messages"] if isinstance(m, AIMessage)]
        assert len(ai_msgs) >= 1

    async def test_fallback_on_mcp_exception(self, mock_llm):
        from agent import personal_health_insight_node

        bad_client = MagicMock()
        bad_client.get_tools = AsyncMock(side_effect=RuntimeError("MCP server unavailable"))

        state = {
            "messages": [HumanMessage(content="What were my steps yesterday?")],
            "question_type": "personal_health",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with (
            patch("agent.get_llm", return_value=mock_llm),
            patch("agent.MultiServerMCPClient", return_value=bad_client),
        ):
            result = await personal_health_insight_node(state)

        # Falls back gracefully — question_type set to "other"
        assert result["question_type"] == "other"

    async def test_empty_messages_returns_state_unchanged(self, mock_llm, mock_mcp_client):
        from agent import personal_health_insight_node

        state = {
            "messages": [],
            "question_type": "personal_health",
            "user_email": "user@example.com",
            "tool_calls": [],
        }
        with (
            patch("agent.get_llm", return_value=mock_llm),
            patch("agent.MultiServerMCPClient", return_value=mock_mcp_client),
        ):
            result = await personal_health_insight_node(state)
        assert result["messages"] == []
