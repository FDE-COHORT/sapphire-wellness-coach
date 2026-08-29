"""Tests for route_question and handle_other_node in sapphire-wellness-coach."""

from __future__ import annotations

import pytest


class TestRouteQuestion:
    """route_question is a pure function — no LLM, no I/O."""

    def test_routes_personal_health(self):
        from agent import route_question

        result = route_question({"question_type": "personal_health", "messages": [], "user_email": "", "tool_calls": []})
        assert result == "personal_health"

    def test_routes_general_wellness(self):
        from agent import route_question

        result = route_question({"question_type": "general_wellness", "messages": [], "user_email": "", "tool_calls": []})
        assert result == "general_wellness"

    def test_routes_other(self):
        from agent import route_question

        result = route_question({"question_type": "other", "messages": [], "user_email": "", "tool_calls": []})
        assert result == "other"

    def test_defaults_to_other_when_key_missing(self):
        from agent import route_question

        # question_type key absent
        result = route_question({"messages": [], "user_email": "", "tool_calls": []})
        assert result == "other"

    def test_unknown_type_routes_to_other(self):
        from agent import route_question

        result = route_question({"question_type": "unknown_xyz", "messages": [], "user_email": "", "tool_calls": []})
        assert result == "other"


class TestHandleOtherNode:
    """handle_other_node is synchronous and appends an AIMessage."""

    def test_appends_ai_message(self):
        from agent import handle_other_node
        from langchain_core.messages import AIMessage

        state = {"messages": [], "question_type": "other", "user_email": "", "tool_calls": []}
        result = handle_other_node(state)
        assert len(result["messages"]) == 1
        assert isinstance(result["messages"][0], AIMessage)

    def test_ai_message_content_is_non_empty(self):
        from agent import handle_other_node

        state = {"messages": [], "question_type": "other", "user_email": "", "tool_calls": []}
        result = handle_other_node(state)
        content = result["messages"][0].content
        assert isinstance(content, str)
        assert len(content) > 0

    def test_preserves_existing_messages(self):
        from agent import handle_other_node
        from langchain_core.messages import HumanMessage

        original = HumanMessage(content="What is wellness?")
        state = {"messages": [original], "question_type": "other", "user_email": "", "tool_calls": []}
        result = handle_other_node(state)
        assert result["messages"][0] is original
        assert len(result["messages"]) == 2
