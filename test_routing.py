"""
Test script for the routing functionality in the Sapphire Wellness Coach
"""

import asyncio
from agent import process_chat_message

async def test_routing():
    """Test different types of questions to verify routing"""
    
    print("=" * 80)
    print("Testing Sapphire Wellness Coach Routing")
    print("=" * 80)
    
    # Test 1: Personal health question
    print("\n1. Testing PERSONAL HEALTH question:")
    print("-" * 80)
    question1 = "What is my current heart rate based on my telemetry data?"
    print(f"Question: {question1}")
    response1 = await process_chat_message(question1)
    print(f"Response: {response1}")
    
    # Test 2: General wellness question
    print("\n2. Testing GENERAL WELLNESS question:")
    print("-" * 80)
    question2 = "What are the benefits of drinking water?"
    print(f"Question: {question2}")
    response2 = await process_chat_message(question2)
    print(f"Response: {response2}")
    
    # Test 3: Other/default question
    print("\n3. Testing OTHER/DEFAULT question:")
    print("-" * 80)
    question3 = "Tell me a joke"
    print(f"Question: {question3}")
    response3 = await process_chat_message(question3)
    print(f"Response: {response3}")
    
    # Test 4: Another personal health question
    print("\n4. Testing another PERSONAL HEALTH question:")
    print("-" * 80)
    question4 = "How many steps did I walk today according to my fitness tracker?"
    print(f"Question: {question4}")
    response4 = await process_chat_message(question4)
    print(f"Response: {response4}")
    
    # Test 5: Another general wellness question
    print("\n5. Testing another GENERAL WELLNESS question:")
    print("-" * 80)
    question5 = "What is the recommended daily protein intake?"
    print(f"Question: {question5}")
    response5 = await process_chat_message(question5)
    print(f"Response: {response5}")
    
    print("\n" + "=" * 80)
    print("Testing Complete!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(test_routing())

# Made with Bob
