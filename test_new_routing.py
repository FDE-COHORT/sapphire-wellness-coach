"""
Test script for the updated routing functionality in the Sapphire Wellness Coach
Tests the new classification system with specific examples from requirements
"""

import asyncio
from agent import process_chat_message

async def test_new_routing():
    """Test different types of questions to verify the updated routing logic"""
    
    print("=" * 80)
    print("Testing Updated Sapphire Wellness Coach Routing")
    print("=" * 80)
    
    # Test 1: General wellness questions (from requirements)
    print("\n1. Testing GENERAL WELLNESS questions (should NOT be personal_health):")
    print("-" * 80)
    
    general_questions = [
        "What percentage of health and wellness training sessions must a student officer participate in to avoid dismissal?",
        "What are two signs of under-recovering from excessive physical training?",
        "What is the minimum duration of running that can improve mental and physical health?",
        "Name two mental health benefits of running"
    ]
    
    for i, question in enumerate(general_questions, 1):
        print(f"\n  {i}. Question: {question}")
        response = await process_chat_message(question, thread_id=f"test_general_{i}")
        print(f"     Response: {response['response'][:100]}...")
        print(f"     Timestamp: {response['timestamp']}")
    
    # Test 2: Personal health questions (from requirements)
    print("\n\n2. Testing PERSONAL HEALTH questions (should be personal_health):")
    print("-" * 80)
    
    personal_questions = [
        "Do I have any health alerts I should know about?",
        "What are my blood glucose levels today?",
        "Can you analyze my sleep quality from last week?",
        "What health recommendations do you have for me?"
    ]
    
    for i, question in enumerate(personal_questions, 1):
        print(f"\n  {i}. Question: {question}")
        response = await process_chat_message(
            question, 
            thread_id=f"test_personal_{i}",
            user_email="test@example.com"
        )
        print(f"     Response: {response['response'][:100]}...")
        print(f"     Timestamp: {response['timestamp']}")
        if response.get('tool_calls'):
            print(f"     Tool calls made: {len(response['tool_calls'])}")
    
    # Test 3: "Other" classification (should return apology)
    print("\n\n3. Testing OTHER classification (should return apology message):")
    print("-" * 80)
    
    other_questions = [
        "Hello",
        "Tell me a joke",
        "What's the weather like?",
        "Who won the game yesterday?"
    ]
    
    for i, question in enumerate(other_questions, 1):
        print(f"\n  {i}. Question: {question}")
        response = await process_chat_message(question, thread_id=f"test_other_{i}")
        print(f"     Response: {response['response']}")
        print(f"     Expected: 'Apologies, I do not have enough information to assist you with the query'")
        print(f"     Match: {response['response'] == 'Apologies, I do not have enough information to assist you with the query'}")
    
    # Test 4: Context-based classification (second attempt)
    print("\n\n4. Testing CONTEXT-BASED classification (greeting followed by personal health):")
    print("-" * 80)
    
    thread_id = "test_context"
    
    # First message: greeting (should be "other")
    print(f"\n  First message: 'Hi there'")
    response1 = await process_chat_message("Hi there", thread_id=thread_id)
    print(f"  Response: {response1['response']}")
    
    # Second message: personal health question (should use context)
    print(f"\n  Second message: 'What are my health alerts?'")
    response2 = await process_chat_message(
        "What are my health alerts?", 
        thread_id=thread_id,
        user_email="test@example.com"
    )
    print(f"  Response: {response2['response'][:100]}...")
    
    print("\n" + "=" * 80)
    print("Testing Complete!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(test_new_routing())

# Made with Bob