"""
Test script for A2A integration between Sapphire Wellness Coach and Knowledge Agent
"""

import asyncio
import logging
import pytest
from a2a_client import KnowledgeAgentClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@pytest.mark.integration
async def test_knowledge_agent_connection():
    """Test connection to Knowledge Agent"""
    print("\n" + "="*70)
    print("Testing A2A Connection to Sapphire Wellness Knowledge Agent")
    print("="*70 + "\n")
    
    try:
        async with KnowledgeAgentClient() as client:
            print("✓ Successfully connected to Knowledge Agent")
            print(f"  Agent: {client.agent_card.name}")
            print(f"  Description: {client.agent_card.description}")
            print(f"  Version: {client.agent_card.version}")
            print(f"  URL: {client.agent_card.url}")
            
            if client.agent_card.skills:
                print(f"\n  Available Skills:")
                for skill in client.agent_card.skills:
                    print(f"    - {skill.name}: {skill.description}")
            
            print("\n" + "-"*70)
            print("Requesting Motivational Quote...")
            print("-"*70 + "\n")
            
            quote = await client.get_motivational_quote()
            
            print("✓ Successfully received quote:\n")
            print(f"  {quote}")
            print("\n" + "="*70)
            print("A2A Integration Test: PASSED ✓")
            print("="*70 + "\n")
            
            return True
            
    except Exception as e:
        print(f"\n✗ A2A Integration Test: FAILED")
        print(f"  Error: {e}")
        print("\n" + "="*70)
        print("Please ensure:")
        print("  1. Knowledge Agent is running on http://localhost:10001")
        print("  2. Ollama is running and accessible")
        print("  3. Required dependencies are installed (pip install -r requirements.txt)")
        print("="*70 + "\n")
        return False


@pytest.mark.integration
async def test_multiple_requests():
    """Test multiple quote requests"""
    print("\n" + "="*70)
    print("Testing Multiple Quote Requests")
    print("="*70 + "\n")
    
    try:
        async with KnowledgeAgentClient() as client:
            for i in range(3):
                print(f"Request {i+1}:")
                quote = await client.get_motivational_quote()
                print(f"  {quote}\n")
                await asyncio.sleep(1)  # Small delay between requests
            
            print("="*70)
            print("Multiple Requests Test: PASSED ✓")
            print("="*70 + "\n")
            return True
            
    except Exception as e:
        print(f"\n✗ Multiple Requests Test: FAILED")
        print(f"  Error: {e}\n")
        return False


async def main():
    """Run all tests"""
    print("\n" + "="*70)
    print("Sapphire Wellness Coach - A2A Integration Test Suite")
    print("="*70 + "\n")
    
    # Test 1: Basic connection and single quote
    test1_passed = await test_knowledge_agent_connection()
    
    if test1_passed:
        # Test 2: Multiple requests
        await asyncio.sleep(2)
        test2_passed = await test_multiple_requests()
        
        if test2_passed:
            print("\n" + "="*70)
            print("ALL TESTS PASSED ✓✓✓")
            print("="*70 + "\n")
            print("The Sapphire Wellness Coach can now communicate with the")
            print("Knowledge Agent via A2A protocol to fetch motivational quotes!")
            print("\n")
    else:
        print("\nPlease fix the connection issues before running further tests.\n")


if __name__ == "__main__":
    asyncio.run(main())

# Made with Bob
