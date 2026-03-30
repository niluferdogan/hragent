"""Orchestrator Agent tests."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.agents.orchestrator import OrchestratorAgent
from src.agents.base_agent import AgentResponse


@pytest.fixture
def orchestrator():
    with patch("src.agents.orchestrator.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            azure_openai_endpoint="https://test.openai.azure.com/",
            azure_openai_deployment="gpt-41",
            azure_openai_api_version="2024-12-01-preview",
            azure_openai_api_key="test-key",
        )
        yield OrchestratorAgent()


def _mock_llm_route(agent_name: str):
    """Mock the LLM routing response."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.tool_calls = [MagicMock()]
    mock_response.choices[0].message.tool_calls[0].function.arguments = (
        f'{{"agent_name": "{agent_name}"}}'
    )
    return mock_response


@pytest.mark.asyncio
async def test_routes_to_hr_knowledge(orchestrator):
    """General HR questions should be routed to hr_knowledge agent."""
    mock_agent_response = AgentResponse(
        content="According to the employee handbook...",
        agent_name="hr_knowledge",
        sources=["Employee Handbook"],
    )

    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=_mock_llm_route("hr_knowledge")
        )
        mock_agent = AsyncMock()
        mock_agent.process = AsyncMock(return_value=mock_agent_response)

        with patch.object(
            orchestrator, "_get_sub_agents", new_callable=AsyncMock,
            return_value={"hr_knowledge": mock_agent, "leave_agent": AsyncMock()},
        ):
            result = await orchestrator.process("What is the company dress code?")

    assert result.agent_name == "hr_knowledge"
    assert "Employee Handbook" in result.sources


@pytest.mark.asyncio
async def test_routes_to_leave_agent(orchestrator):
    """Leave questions should be routed to leave_agent."""
    mock_agent_response = AgentResponse(
        content="Your leave balance: 10 days annual leave",
        agent_name="leave_agent",
    )

    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=_mock_llm_route("leave_agent")
        )
        mock_agent = AsyncMock()
        mock_agent.process = AsyncMock(return_value=mock_agent_response)

        with patch.object(
            orchestrator, "_get_sub_agents", new_callable=AsyncMock,
            return_value={"hr_knowledge": AsyncMock(), "leave_agent": mock_agent},
        ):
            result = await orchestrator.process("How many leave days do I have left?")

    assert result.agent_name == "leave_agent"


@pytest.mark.asyncio
async def test_handles_unknown_agent(orchestrator):
    """Unknown agent names should return an error message."""
    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=_mock_llm_route("unknown_agent")
        )
        with patch.object(
            orchestrator, "_get_sub_agents", new_callable=AsyncMock,
            return_value={"hr_knowledge": AsyncMock(), "leave_agent": AsyncMock()},
        ):
            result = await orchestrator.process("An unknown question")

    assert "couldn't understand" in result.content.lower()
