"""
A2A Client for Sapphire Wellness Coach
Communicates with the Knowledge Agent to fetch motivational quotes
"""

import structlog
from typing import Any
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, A2AClient
from a2a.types import (
    AgentCard,
    MessageSendParams,
    SendMessageRequest,
)

logger = structlog.get_logger(__name__)


class KnowledgeAgentClient:
    """Client to communicate with the Sapphire Wellness Knowledge Agent via A2A protocol"""

    def __init__(self, base_url: str = None):
        """
        Initialize the A2A client for the Knowledge Agent
        
        Args:
            base_url: Base URL of the Knowledge Agent server (defaults to env var or localhost:10001)
        """
        import os
        self.base_url = base_url or os.getenv("KNOWLEDGE_AGENT_URL", "http://localhost:10001")
        self.httpx_client = None
        self.a2a_client = None
        self.agent_card = None

    async def __aenter__(self):
        """Async context manager entry"""
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()

    async def initialize(self):
        """Initialize the A2A client and fetch agent card"""
        try:
            # Initialize with increased timeout (120 seconds)
            self.httpx_client = httpx.AsyncClient(timeout=120.0)
            
            # Initialize A2A Card Resolver
            resolver = A2ACardResolver(
                httpx_client=self.httpx_client,
                base_url=self.base_url,
            )
            
            # Fetch the agent card
            logger.info("fetching_agent_card", base_url=self.base_url)
            self.agent_card = await resolver.get_agent_card()
            logger.info("agent_card_fetched", agent_name=self.agent_card.name)
            
            # Override the URL in the agent card with our configured base_url
            # This fixes issues when the agent card contains 0.0.0.0 or localhost
            # which don't work in containerized environments
            original_url = self.agent_card.url
            self.agent_card.url = self.base_url
            logger.info("agent_card_url_overridden", original_url=original_url, new_url=self.base_url)
            
            # Initialize A2A Client with the modified agent card
            self.a2a_client = A2AClient(
                httpx_client=self.httpx_client,
                agent_card=self.agent_card
            )
            logger.info("a2a_client_initialized")
            
        except Exception as e:
            logger.error("a2a_client_init_failed", error=str(e))
            raise

    async def close(self):
        """Close the HTTP client"""
        if self.httpx_client:
            await self.httpx_client.aclose()

    async def get_motivational_quote(self) -> str:
        """
        Request a motivational health quote from the Knowledge Agent
        
        Returns:
            str: The motivational quote
        """
        if not self.a2a_client:
            raise RuntimeError("A2A client not initialized. Call initialize() first.")

        try:
            # Prepare the message payload
            send_message_payload: dict[str, Any] = {
                'message': {
                    'role': 'user',
                    'parts': [
                        {'kind': 'text', 'text': 'Give me a motivational health quote'}
                    ],
                    'message_id': uuid4().hex,
                },
            }
            
            # Create the request
            request = SendMessageRequest(
                id=str(uuid4()),
                params=MessageSendParams(**send_message_payload)
            )
            
            logger.info("motivational_quote_request_sending")
            
            # Send the message
            response = await self.a2a_client.send_message(request)
            
            # Extract the quote from the response
            if response.root and response.root.result:
                task = response.root.result
                
                # Check for artifacts (the quote should be in artifacts)
                if task.artifacts and len(task.artifacts) > 0:
                    artifact = task.artifacts[0]
                    if artifact.parts and len(artifact.parts) > 0:
                        part = artifact.parts[0]
                        if hasattr(part.root, 'text'):
                            quote = part.root.text
                            logger.info("motivational_quote_received", quote_preview=quote[:50])
                            return quote
                
                # Fallback: check messages
                if task.messages and len(task.messages) > 0:
                    last_message = task.messages[-1]
                    if last_message.parts and len(last_message.parts) > 0:
                        part = last_message.parts[0]
                        if hasattr(part.root, 'text'):
                            quote = part.root.text
                            logger.info("motivational_quote_received_from_message", quote_preview=quote[:50])
                            return quote
            
            logger.warning("no_quote_found_in_response")
            return "Stay healthy, stay happy! 💪"
            
        except Exception as e:
            logger.error("motivational_quote_fetch_failed", error=str(e))
            # Return a fallback quote instead of raising
            return "Every step towards wellness is a step towards a better you! 🌟"


async def test_client():
    """Test the A2A client"""
    async with KnowledgeAgentClient() as client:
        quote = await client.get_motivational_quote()
        print(f"\n{'='*60}")
        print(f"Motivational Quote from Knowledge Agent:")
        print(f"{'='*60}")
        print(f"{quote}")
        print(f"{'='*60}\n")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_client())

# Made with Bob
