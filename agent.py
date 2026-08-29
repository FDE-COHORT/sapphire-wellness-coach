"""
Sapphire Wellness Coach - LangGraph Agent
Uses OpenAI for LLM inference and A2A protocol to fetch motivational quotes
Implements short-term memory using InMemorySaver and checkpointer
Maintains only last 10 messages to avoid context bloat
"""

from typing import TypedDict, List, Annotated, Literal, Optional
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import MemorySaver
import os
from dotenv import load_dotenv
from a2a_client import KnowledgeAgentClient
from langchain_mcp_adapters.client import MultiServerMCPClient
import structlog
from uuid import uuid4
from datetime import datetime
from prompts import (
    ROUTER_CLASSIFICATION_PROMPT,
    OTHER_CLASSIFICATION_RESPONSE,
    PERSONAL_HEALTH_SYSTEM_PROMPT
)
from guardrails import InputGuardrail, OutputGuardrail

# Load environment variables
load_dotenv()

# Configure structlog logger
logger = structlog.get_logger(__name__)

# Initialize memory saver for checkpointing
memory = MemorySaver()

# Agent State Definition
class AgentState(TypedDict):
    """State of the wellness coach agent"""
    messages: List[HumanMessage | AIMessage | SystemMessage]
    question_type: str  # "personal_health", "general_wellness", or "other"
    user_email: str     # User email — used as identifier for all tools
    tool_calls: List[dict]  # Track all tool calls made during the conversation
    error: Optional[str]    # Error message if a node fails

    # Guardrail fields
    guardrail_input_blocked: bool          # True if input was blocked by guardrail
    guardrail_input_violations: List[str]  # Violations detected by input guardrail
    sanitized_input: str                   # PII-redacted version of the user input
    guardrail_output_violations: List[str] # Violations detected by output guardrail


# Initialize OpenAI LLM
def get_llm():
    """Initialize and return OpenAI LLM instance"""
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if not openai_api_key:
        raise ValueError("OPENAI_API_KEY environment variable is not set")
    
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    
    return ChatOpenAI(
        model=openai_model,
        temperature=0.7,
        api_key=openai_api_key,
    )


# Node: Router - Classify the question type
async def router_node(state: AgentState) -> AgentState:
    """
    Classify the user's question into one of three categories:
    1. personal_health - Questions about user's own health/telemetry data
    2. general_wellness - General health and wellness questions
    3. other - Questions that don't fit the above categories
    
    Strategy:
    - First, classify the latest message alone
    - If classified as "other", look at conversation context and try once more
    """
    try:
        llm = get_llm()
        
        # Get the last user message
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        if not user_messages:
            state["question_type"] = "other"
            return state
        
        last_user_message_content = user_messages[-1].content
        # Handle both string and list content types
        if isinstance(last_user_message_content, str):
            last_user_message = last_user_message_content
        else:
            last_user_message = str(last_user_message_content)
        
        # Use LLM to classify the question
        classification_prompt = SystemMessage(content=ROUTER_CLASSIFICATION_PROMPT)
        
        # FIRST ATTEMPT: Classify the latest message only
        messages_for_classification = [classification_prompt, HumanMessage(content=last_user_message)]
        response = llm.invoke(messages_for_classification)
        
        # Extract classification - handle both string and list content
        response_content = response.content
        if isinstance(response_content, str):
            classification = response_content.strip().lower()
        else:
            classification = str(response_content).strip().lower()
        
        # Validate and set the question type
        if "personal_health" in classification or "personal" in classification:
            state["question_type"] = "personal_health"
            logger.info("question_classified", result="personal_health", attempt="first")
        elif "general_wellness" in classification or "general" in classification:
            state["question_type"] = "general_wellness"
            logger.info("question_classified", result="general_wellness", attempt="first")
        else:
            # SECOND ATTEMPT: If classified as "other", try again with full context
            logger.info("first_classification_other", action="retrying_with_full_context")
            
            # Send all messages for context
            messages_for_classification = [classification_prompt] + state["messages"]
            response = llm.invoke(messages_for_classification)
            
            # Extract classification again
            response_content = response.content
            if isinstance(response_content, str):
                classification = response_content.strip().lower()
            else:
                classification = str(response_content).strip().lower()
            
            if "personal_health" in classification or "personal" in classification:
                state["question_type"] = "personal_health"
                logger.info("question_classified", result="personal_health", attempt="second")
            elif "general_wellness" in classification or "general" in classification:
                state["question_type"] = "general_wellness"
                logger.info("question_classified", result="general_wellness", attempt="second")
            else:
                state["question_type"] = "other"
                logger.info("question_classified", result="other", attempt="final")
    
    except Exception as e:
        logger.error("router_node_failed", error=str(e))
        state["error"] = str(e)
        state["question_type"] = "other"
    
    return state


# Node: Query General Wellness Knowledge via A2A
async def query_general_wellness_node(state: AgentState) -> AgentState:
    """Query the Knowledge Agent for general wellness information via A2A"""
    try:
        # Get the last user message
        user_messages = [msg for msg in state["messages"] if isinstance(msg, HumanMessage)]
        if not user_messages:
            return state
        
        last_user_message = user_messages[-1].content
        
        # Use A2A client to query Knowledge Agent
        async with KnowledgeAgentClient() as client:
            # Send the user's question to the Knowledge Agent
            send_message_payload = {
                'message': {
                    'role': 'user',
                    'parts': [
                        {'kind': 'text', 'text': last_user_message}
                    ],
                    'message_id': uuid4().hex,
                },
            }
            
            from a2a.types import SendMessageRequest, MessageSendParams
            request = SendMessageRequest(
                id=str(uuid4()),
                params=MessageSendParams(**send_message_payload)  # type: ignore
            )
            
            logger.info("a2a_query_sending", query_preview=last_user_message[:50])
            response = await client.a2a_client.send_message(request)  # type: ignore
            
            # Extract the response
            answer = "I couldn't find information on that topic."
            if response.root and hasattr(response.root, 'result'):  # type: ignore
                task = response.root.result  # type: ignore
                
                # Check for artifacts
                if hasattr(task, 'artifacts') and task.artifacts and len(task.artifacts) > 0:  # type: ignore
                    artifact = task.artifacts[0]  # type: ignore
                    if artifact.parts and len(artifact.parts) > 0:
                        part = artifact.parts[0]
                        if hasattr(part.root, 'text'):
                            answer = part.root.text  # type: ignore
                
                # Fallback: check messages
                elif hasattr(task, 'messages') and task.messages and len(task.messages) > 0:  # type: ignore
                    last_message = task.messages[-1]  # type: ignore
                    if last_message.parts and len(last_message.parts) > 0:
                        part = last_message.parts[0]
                        if hasattr(part.root, 'text'):
                            answer = part.root.text  # type: ignore
            
            logger.info("a2a_answer_received", answer_preview=answer[:50])
            timestamp = datetime.utcnow().isoformat() + "Z"
            state["messages"].append(AIMessage(content=answer, additional_kwargs={"timestamp": timestamp}))
            return state
            
    except Exception as e:
        logger.error("knowledge_agent_query_failed", error=str(e))
        # Fallback to wellness coach flow
        state["error"] = str(e)
        state["question_type"] = "other"
        return state


# Node: Personal Health Insight via MCP Tools
async def personal_health_insight_node(state: AgentState) -> AgentState:
    """
    Gather the user's personal health data from all 9 MCP tools via SSE and
    synthesise a personalised health insight using a ReAct tool-calling loop.
    """
    mcp_server_url         = os.getenv("MCP_SERVER_URL", "http://localhost:10002/sse")
    mcp_profile_server_url = os.getenv("MCP_PROFILE_SERVER_URL", "http://localhost:10003/sse")
    user_email = state.get("user_email", "")
    today      = datetime.utcnow().strftime("%Y-%m-%d")

    user_messages = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    if not user_messages:
        return state

    try:
        # Instantiate client directly — MultiServerMCPClient does not support async with
        # Metric tools (get_activity, get_blood_pressure, get_glucose, get_heart_rate,
        #               get_sleep, get_spo2) are served by health_metrics.
        # Profile tools (get_user_alerts, get_user_recommendations, get_user_subscriptions)
        # are served by health_profile.
        mcp_client = MultiServerMCPClient(
            {
                "health_metrics": {"url": mcp_server_url,         "transport": "sse"},
                "health_profile": {"url": mcp_profile_server_url, "transport": "sse"},
            }
        )
        # get_tools() is async: it connects to the SSE server and fetches tool schemas
        tools    = await mcp_client.get_tools()
        tool_map = {t.name: t for t in tools}

        llm            = get_llm()
        llm_with_tools = llm.bind_tools(tools)

        system_prompt = SystemMessage(
            content=PERSONAL_HEALTH_SYSTEM_PROMPT.format(
                user_email=user_email, today=today
            )
        )

        # ReAct loop: invoke LLM → execute tool calls → repeat until final answer
        loop_messages  = [system_prompt] + list(state["messages"])
        max_iterations = 10
        response       = None

        for _ in range(max_iterations):
            response = await llm_with_tools.ainvoke(loop_messages)
            loop_messages.append(response)

            # No tool calls → LLM has produced its final answer
            if not response.tool_calls:
                break

            # Execute every tool the LLM requested
            for tc in response.tool_calls:
                tool_name = tc["name"]
                tool_args = tc["args"]
                tool_call_id = tc["id"]
                
                # Track the tool call for evals
                state["tool_calls"].append({
                    "tool_name": tool_name,
                    "tool_args": tool_args,
                    "tool_call_id": tool_call_id,
                    "timestamp": datetime.utcnow().isoformat() + "Z"
                })
                
                if tool_name in tool_map:
                    try:
                        tool_result = await tool_map[tool_name].ainvoke(tool_args)
                        logger.info("tool_called", tool_name=tool_name, args=str(tool_args)[:50])
                        # Update the tool call with the result
                        state["tool_calls"][-1]["tool_result"] = str(tool_result)
                        state["tool_calls"][-1]["status"] = "success"
                    except Exception as tool_err:
                        tool_result = f"Error calling {tool_name}: {tool_err}"
                        logger.error("tool_call_failed", tool_name=tool_name, error=str(tool_err))
                        # Update the tool call with the error
                        state["tool_calls"][-1]["tool_result"] = str(tool_result)
                        state["tool_calls"][-1]["status"] = "error"
                else:
                    tool_result = f"Tool '{tool_name}' not available."
                    logger.warning("unknown_tool_requested", tool_name=tool_name)
                    # Update the tool call with the error
                    state["tool_calls"][-1]["tool_result"] = str(tool_result)
                    state["tool_calls"][-1]["status"] = "not_found"

                loop_messages.append(
                    ToolMessage(content=str(tool_result), tool_call_id=tc["id"])
                )

        # Append the final AI answer to the shared conversation state
        if response is not None:
            timestamp     = datetime.utcnow().isoformat() + "Z"
            final_content = response.content
            if not isinstance(final_content, str):
                final_content = str(final_content)
            state["messages"].append(
                AIMessage(content=final_content,
                          additional_kwargs={"timestamp": timestamp})
            )

    except Exception as e:
        logger.error("personal_health_insight_node_failed", error=str(e))
        # Graceful fallback — let add_quote handle the response
        state["error"] = str(e)
        state["question_type"] = "other"

    return state


# Node: Handle "Other" Classification
def handle_other_node(state: AgentState) -> AgentState:
    """Return apology message for queries classified as 'other'"""
    timestamp = datetime.utcnow().isoformat() + "Z"
    state["messages"].append(
        AIMessage(
            content=OTHER_CLASSIFICATION_RESPONSE,
            additional_kwargs={"timestamp": timestamp}
        )
    )
    logger.info("handle_other_node", action="returned_apology_message")
    return state


# Node: Input Guardrail — new entry point, runs before router
async def input_guardrail_node(state: AgentState) -> AgentState:
    """
    Run all input-side guardrail checks on the latest user message:
    1. PII Detection & Redaction
    2. Toxic Language Detection
    3. Prompt Injection Detection
    4. Safety Filtering
    """
    llm = get_llm()
    guardrail = InputGuardrail(llm)

    user_messages = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    if not user_messages:
        state["guardrail_input_blocked"] = False
        state["guardrail_input_violations"] = []
        state["sanitized_input"] = ""
        return state

    last_human = user_messages[-1]
    text = last_human.content if isinstance(last_human.content, str) else str(last_human.content)

    result = await guardrail.process(text)
    state["guardrail_input_violations"] = result.violations
    state["sanitized_input"] = result.sanitized_text

    if not result.is_safe:
        state["guardrail_input_blocked"] = True
        logger.warning(
            "Input guardrail BLOCKED message. Violations: %s", result.violations
        )
    else:
        state["guardrail_input_blocked"] = False
        # Replace last human message with PII-redacted version
        messages = list(state["messages"])
        for i in range(len(messages) - 1, -1, -1):
            if isinstance(messages[i], HumanMessage):
                messages[i] = HumanMessage(
                    content=result.sanitized_text,
                    additional_kwargs=messages[i].additional_kwargs,
                )
                break
        state["messages"] = messages
        if result.violations:
            logger.info("Input guardrail redacted PII from message: %s", result.violations)

    return state


# Node: Guardrail Blocked — returns safety notice when input is blocked
def guardrail_blocked_node(state: AgentState) -> AgentState:
    """Append a safety notice when the input guardrail blocked the user's message"""
    violations = state.get("guardrail_input_violations", [])
    violation_str = ", ".join(violations) if violations else "policy violation"
    timestamp = datetime.utcnow().isoformat() + "Z"
    state["messages"].append(
        AIMessage(
            content=(
                f"I'm unable to process this request as it contains content that violates "
                f"our safety guidelines ({violation_str}). Please rephrase your message."
            ),
            additional_kwargs={"timestamp": timestamp},
        )
    )
    logger.info("Guardrail blocked node: returned safety notice (violations=%s)", violations)
    return state


# Node: Output Guardrail — runs after every agent response node
async def output_guardrail_node(state: AgentState) -> AgentState:
    """
    Run all output-side guardrail checks on the last AI message:
    1. PII Sanitization
    2. Content Moderation
    3. Hallucination Detection (appends disclaimer, never blocks)
    """
    llm = get_llm()
    guardrail = OutputGuardrail(llm)

    ai_messages = [m for m in state["messages"] if isinstance(m, AIMessage)]
    if not ai_messages:
        state["guardrail_output_violations"] = []
        return state

    last_ai = ai_messages[-1]
    response_text = last_ai.content if isinstance(last_ai.content, str) else str(last_ai.content)

    # Build conversation context for hallucination check (last 6 messages = ~3 exchanges)
    context_msgs = state["messages"][-6:]
    context = "\n".join(
        f"{'User' if isinstance(m, HumanMessage) else 'Assistant'}: {m.content}"
        for m in context_msgs
        if isinstance(m, (HumanMessage, AIMessage))
    )

    result = await guardrail.process(response_text, context)
    state["guardrail_output_violations"] = result.violations

    # Replace last AI message with sanitized output
    messages = list(state["messages"])
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], AIMessage):
            messages[i] = AIMessage(
                content=result.sanitized_text,
                additional_kwargs=messages[i].additional_kwargs,
            )
            break
    state["messages"] = messages

    if result.violations:
        logger.info("Output guardrail found violations: %s", result.violations)

    return state


# Conditional edge: route after input guardrail
def route_after_input_guard(state: AgentState) -> Literal["router", "guardrail_blocked"]:
    """Route to guardrail_blocked if input was blocked, otherwise continue to router"""
    if state.get("guardrail_input_blocked", False):
        return "guardrail_blocked"
    return "router"


# Conditional edge function for routing
def route_question(state: AgentState) -> Literal["personal_health", "general_wellness", "other"]:
    """Route based on question type"""
    question_type = state.get("question_type", "other")
    logger.info("routing_to", question_type=question_type)
    # Type cast to satisfy type checker
    if question_type == "personal_health":
        return "personal_health"
    elif question_type == "general_wellness":
        return "general_wellness"
    else:
        return "other"


# Build the LangGraph workflow
def create_wellness_coach_graph():
    """Create and compile the wellness coach graph with routing, guardrails, and memory checkpointing"""

    workflow = StateGraph(AgentState)

    # ── Guardrail nodes ──────────────────────────────────────────────────────
    workflow.add_node("input_guardrail", input_guardrail_node)
    workflow.add_node("guardrail_blocked", guardrail_blocked_node)
    workflow.add_node("output_guardrail", output_guardrail_node)

    # ── Existing agent nodes ─────────────────────────────────────────────────
    workflow.add_node("router", router_node)
    workflow.add_node("personal_health_insight", personal_health_insight_node)
    workflow.add_node("query_general_wellness", query_general_wellness_node)
    workflow.add_node("handle_other", handle_other_node)

    # ── Entry point is now the input guardrail ───────────────────────────────
    workflow.set_entry_point("input_guardrail")

    # ── Input guardrail → router or blocked ──────────────────────────────────
    workflow.add_conditional_edges(
        "input_guardrail",
        route_after_input_guard,
        {
            "router": "router",
            "guardrail_blocked": "guardrail_blocked",
        },
    )

    # ── Router → agent nodes ─────────────────────────────────────────────────
    workflow.add_conditional_edges(
        "router",
        route_question,
        {
            "personal_health": "personal_health_insight",
            "general_wellness": "query_general_wellness",
            "other": "handle_other",
        },
    )

    # ── All paths → output guardrail → END ───────────────────────────────────
    workflow.add_edge("personal_health_insight", "output_guardrail")
    workflow.add_edge("query_general_wellness", "output_guardrail")
    workflow.add_edge("handle_other", "output_guardrail")
    workflow.add_edge("guardrail_blocked", "output_guardrail")
    workflow.add_edge("output_guardrail", END)

    # Compile the graph with memory checkpointer
    return workflow.compile(checkpointer=memory)


# Create the compiled graph instance
wellness_coach_graph = create_wellness_coach_graph()


# Helper function to trim messages to last N
def trim_messages(messages: List, max_messages: int = 10) -> List:
    """
    Keep only the last N messages to avoid context bloat
    Always keeps system messages
    """
    system_messages = [msg for msg in messages if isinstance(msg, SystemMessage)]
    non_system_messages = [msg for msg in messages if not isinstance(msg, SystemMessage)]
    
    # Keep only last max_messages non-system messages
    if len(non_system_messages) > max_messages:
        non_system_messages = non_system_messages[-max_messages:]
    
    return system_messages + non_system_messages


# Helper function to process a chat message
async def process_chat_message(
    message: str,
    thread_id: str = "default",
    user_email: str = ""
) -> dict:
    """
    Process a chat message and return the response with memory persistence and timestamp
    Memory is automatically managed by InMemorySaver checkpointer using thread_id
    
    Args:
        message: The user's message
        thread_id: Unique identifier for the conversation thread (enables memory persistence)
        user_email: User email for personal health tools
        
    Returns:
        Dict with response text, timestamp, and tool_calls
    """
    # Generate timestamp for this message
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Create config with thread_id for memory persistence
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}}  # type: ignore
    
    # Get existing state from checkpointer
    existing_state = await wellness_coach_graph.aget_state(config)
    
    # Get existing messages or start with empty list
    existing_messages = []
    if existing_state and existing_state.values and "messages" in existing_state.values:
        existing_messages = existing_state.values["messages"]
    
    # Append the new user message to existing conversation with timestamp in metadata
    messages = existing_messages + [HumanMessage(content=message, additional_kwargs={"timestamp": timestamp})]
    
    # Create state with full conversation history
    initial_state = {
        "messages": messages,
        "question_type": "",
        "user_email": user_email,

        "tool_calls": [],  # Initialize empty tool_calls list
        "error": None,    # Initialize error field

        # Guardrail fields — initialised to safe defaults
        "guardrail_input_blocked": False,
        "guardrail_input_violations": [],
        "sanitized_input": "",
        "guardrail_output_violations": [],

    }
    
    # Run the graph with checkpointer
    result = await wellness_coach_graph.ainvoke(initial_state, config)
    
    # Extract tool calls from the result
    tool_calls = result.get("tool_calls", [])

    
    # Check for errors surfaced by nodes
    if result.get("error"):
        return {
            "response": "An error occurred processing your request. Please try again.",
            "timestamp": timestamp,
            "status": "error",
            "tool_calls": tool_calls,
        }
    


    # Collect guardrail info for the response
    guardrail_info = {
        "input_blocked": result.get("guardrail_input_blocked", False),
        "input_violations": result.get("guardrail_input_violations", []),
        "sanitized_input": result.get("sanitized_input", ""),
        "output_violations": result.get("guardrail_output_violations", []),
    }


    # Extract the last AI message and add timestamp to it
    ai_messages = [msg for msg in result["messages"] if isinstance(msg, AIMessage)]
    if ai_messages:
        last_ai_message = ai_messages[-1]

        # Add timestamp to AI message metadata if not already present
        if "timestamp" not in last_ai_message.additional_kwargs:
            response_timestamp = datetime.utcnow().isoformat() + "Z"
            last_ai_message.additional_kwargs["timestamp"] = response_timestamp
        else:
            response_timestamp = last_ai_message.additional_kwargs["timestamp"]

        # Handle both string and list content types
        last_content = last_ai_message.content
        response_text = last_content if isinstance(last_content, str) else str(last_content)

        return {
            "response": response_text,
            "timestamp": response_timestamp,
            "tool_calls": tool_calls,
            "guardrail_info": guardrail_info,
        }

    return {
        "response": "I apologize, but I couldn't generate a response. Please try again.",
        "timestamp": timestamp,
        "tool_calls": tool_calls,
        "guardrail_info": guardrail_info,
    }


# Helper function to get conversation history
async def get_conversation_history(thread_id: str = "default") -> List[dict]:
    """
    Retrieve conversation history for a given thread_id
    
    Args:
        thread_id: Unique identifier for the conversation thread
        
    Returns:
        List of messages in the conversation
    """
    try:
        config: RunnableConfig = {"configurable": {"thread_id": thread_id}}  # type: ignore
        
        # Get the state from the checkpointer
        state = await wellness_coach_graph.aget_state(config)
        
        if state and state.values and "messages" in state.values:
            messages = state.values["messages"]
            
            # Convert to dict format with timestamps
            history = []
            for msg in messages:
                if isinstance(msg, HumanMessage):
                    timestamp = msg.additional_kwargs.get("timestamp", "")
                    history.append({
                        "role": "user",
                        "content": msg.content if isinstance(msg.content, str) else str(msg.content),
                        "timestamp": timestamp
                    })
                elif isinstance(msg, AIMessage):
                    timestamp = msg.additional_kwargs.get("timestamp", "")
                    history.append({
                        "role": "assistant",
                        "content": msg.content if isinstance(msg.content, str) else str(msg.content),
                        "timestamp": timestamp
                    })
            
            return history
        
        return []
        
    except Exception as e:
        logger.error("conversation_history_retrieval_failed", error=str(e))
        return []


if __name__ == "__main__":
    # Test the agent
    import asyncio
    
    async def test():
        response = await process_chat_message("Hello! How can you help me today?")
        print("Agent Response:")
        print(response)
    
    asyncio.run(test())

# Made with Bob
