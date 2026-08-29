# Test script for short-term memory implementation
# Tests the InMemorySaver and checkpointer functionality

import asyncio
import os
from dotenv import load_dotenv
from agent import process_chat_message

# Load environment variables
load_dotenv()

async def test_memory():
    """Test the memory persistence across multiple messages"""
    
    print("=" * 60)
    print("Testing Short-Term Memory with InMemorySaver")
    print("=" * 60)
    
    # Check if OpenAI API key is set
    if not os.getenv("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") == "your_openai_api_key_here":
        print("\n⚠️  WARNING: OPENAI_API_KEY is not set in .env file")
        print("Please set your OpenAI API key before running this test.")
        return
    
    thread_id = "test_thread_123"
    
    # First message
    print("\n📝 Message 1: Introducing myself")
    print("-" * 60)
    response1 = await process_chat_message(
        message="Hi! My name is Alice and I love running.",
        thread_id=thread_id
    )
    print(f"Response: {response1}\n")
    
    # Second message - testing if agent remembers the name
    print("\n📝 Message 2: Testing memory recall")
    print("-" * 60)
    response2 = await process_chat_message(
        message="What's my name?",
        thread_id=thread_id
    )
    print(f"Response: {response2}\n")
    
    # Third message - testing if agent remembers the hobby
    print("\n📝 Message 3: Testing hobby recall")
    print("-" * 60)
    response3 = await process_chat_message(
        message="What activity did I mention I enjoy?",
        thread_id=thread_id
    )
    print(f"Response: {response3}\n")
    
    # Test with a different thread_id (should not remember)
    print("\n📝 Message 4: Different thread (should not remember)")
    print("-" * 60)
    response4 = await process_chat_message(
        message="What's my name?",
        thread_id="different_thread_456"
    )
    print(f"Response: {response4}\n")
    
    print("=" * 60)
    print("✅ Memory test completed!")
    print("=" * 60)
    print("\nExpected behavior:")
    print("- Messages 2 & 3 should recall 'Alice' and 'running'")
    print("- Message 4 should NOT know the name (different thread)")

if __name__ == "__main__":
    asyncio.run(test_memory())

# Made with Bob
