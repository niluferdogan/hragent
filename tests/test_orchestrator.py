"""Tests for the Orchestrator Agent."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.agents.orchestrator import OrchestratorAgent
from src.agents.base_agent import AgentResponse


@pytest.fixture
def orchestrator():
    """Create an orchestrator instance for testing."""
    with patch("src.agents.orchestrator.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            azure_openai_endpoint="https://test.openai.azure.com/",
            azure_openai_deployment="gpt-4.1",
            azure_openai_api_version="2024-12-01-preview",
            azure_search_endpoint="https://test.search.windows.net",
            azure_search_index_name="hr-documents",
            azure_storage_account_url="https://test.blob.core.windows.net",
            azure_storage_container="hr-docs",
        )
        yield OrchestratorAgent()


@pytest.mark.asyncio
async def test_orchestrator_routes_policy_query(orchestrator):
    """Test that policy queries are routed to the policy agent."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.tool_calls = [MagicMock()]
    mock_response.choices[0].message.tool_calls[0].function.arguments = (
        '{"agent_name": "policy_agent", "refined_query": "What is the remote work policy?"}'
    )

    mock_agent_response = AgentResponse(
        content="Our remote work policy allows...",
        agent_name="policy_agent",
        sources=["Remote Work Policy v2.0"],
        confidence=0.85,
    )

    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        # Mock the sub-agents
        mock_policy_agent = AsyncMock()
        mock_policy_agent.process = AsyncMock(return_value=mock_agent_response)

        with patch.object(
            orchestrator,
            "_get_sub_agents",
            new_callable=AsyncMock,
            return_value={"policy_agent": mock_policy_agent},
        ):
            result = await orchestrator.process("What is the remote work policy?")

        assert result.agent_name == "policy_agent"
        assert result.content == "Our remote work policy allows..."
        assert "Remote Work Policy v2.0" in result.sources


@pytest.mark.asyncio
async def test_orchestrator_routes_benefits_query(orchestrator):
    """Test that benefits queries are routed to the benefits agent."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.tool_calls = [MagicMock()]
    mock_response.choices[0].message.tool_calls[0].function.arguments = (
        '{"agent_name": "benefits_agent"}'
    )

    mock_agent_response = AgentResponse(
        content="Our health insurance covers...",
        agent_name="benefits_agent",
        sources=["Benefits Guide 2026"],
        confidence=0.9,
    )

    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        mock_benefits_agent = AsyncMock()
        mock_benefits_agent.process = AsyncMock(return_value=mock_agent_response)

        with patch.object(
            orchestrator,
            "_get_sub_agents",
            new_callable=AsyncMock,
            return_value={"benefits_agent": mock_benefits_agent},
        ):
            result = await orchestrator.process("What health insurance plans do we have?")

        assert result.agent_name == "benefits_agent"


@pytest.mark.asyncio
async def test_orchestrator_handles_unknown_agent(orchestrator):
    """Test graceful handling when routing returns unknown agent."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.tool_calls = [MagicMock()]
    mock_response.choices[0].message.tool_calls[0].function.arguments = (
        '{"agent_name": "unknown_agent"}'
    )

    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=mock_response
        )

        with patch.object(
            orchestrator,
            "_get_sub_agents",
            new_callable=AsyncMock,
            return_value={},
        ):
            result = await orchestrator.process("Something random")

        assert result.confidence == 0.0
        assert "couldn't determine" in result.content.lower()
