# Sapphire Wellness Coach - Routing Guide

## Overview

The Sapphire Wellness Coach now includes intelligent routing that directs user questions to the appropriate processing flow based on the question type.

## Routing Logic

The agent uses a **router node** that classifies incoming questions into three categories:

### 1. Personal Health Questions (`personal_health`)
Questions about the user's own health data, telemetry, personal metrics, or specific health records.

**Examples:**
- "What is my current heart rate?"
- "How many steps did I walk today?"
- "Show me my sleep data from last night"
- "What's my blood pressure reading?"

**Flow:** Router → Wellness Coach Agent → Response

### 2. General Wellness Questions (`general_wellness`)
General questions about health, wellness, fitness, nutrition, or medical information.

**Examples:**
- "What are the benefits of drinking water?"
- "How much protein should I eat daily?"
- "What are good exercises for back pain?"
- "Tell me about the Mediterranean diet"

**Flow:** Router → Knowledge Agent (via A2A) → Response

### 3. Other Questions (`other`)
Questions that don't fit the above categories (default behavior).

**Examples:**
- "Tell me a joke"
- "What's the weather like?"
- "Hello, how are you?"

**Flow:** Router → Wellness Coach Agent → Response (default)

## Architecture

```
User Question
     ↓
[Router Node]
     ↓
  ┌──┴──┐
  │     │
  ↓     ↓
Personal  General
Health    Wellness
  ↓         ↓
Wellness  Knowledge
Coach     Agent (A2A)
  ↓         ↓
Response  Response
```

## Implementation Details

### Router Node
The router node uses the OpenAI ChatGPT LLM to classify questions:
- Analyzes the user's question
- Determines the question type
- Sets the `question_type` in the agent state

### Conditional Edges
LangGraph's conditional edges route the flow based on the classification:
```python
workflow.add_conditional_edges(
    "router",
    route_question,
    {
        "personal_health": "generate_response",
        "general_wellness": "query_general_wellness",
        "other": "generate_response",
    }
)
```

### A2A Integration
For general wellness questions:
- The agent sends the question to the Knowledge Agent via A2A protocol
- The Knowledge Agent processes the query using its wellness knowledge base
- The response is returned directly to the user

## Testing

Run the test script to verify routing:
```bash
python test_routing.py
```

This will test all three routing paths with sample questions.

## Configuration

The routing behavior is automatic and requires no configuration. However, you can adjust:

1. **Classification Prompt**: Modify the prompt in `router_node()` to change classification logic
2. **Knowledge Agent URL**: Set `KNOWLEDGE_AGENT_URL` in `.env` to point to your Knowledge Agent instance
3. **LLM Model**: Change `OPENAI_MODEL` in `.env` to use a different OpenAI model for classification

## Benefits

1. **Efficient Resource Usage**: General wellness questions are handled by the specialized Knowledge Agent
2. **Personalized Responses**: Personal health questions get contextual responses from the Wellness Coach
3. **Flexible Fallback**: Unknown question types default to the Wellness Coach for a conversational experience
4. **Scalable Architecture**: Easy to add new routing paths or question types

## Future Enhancements

Potential improvements:
- Add more question categories (e.g., "appointment_scheduling", "medication_reminders")
- Implement multi-agent collaboration for complex queries
- Add confidence scoring for classification
- Cache common general wellness questions for faster responses

---

**Note**: Ensure both the Wellness Coach and Knowledge Agent are running for full functionality. The system gracefully falls back to the Wellness Coach if the Knowledge Agent is unavailable.