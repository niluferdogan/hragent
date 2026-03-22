"""Orchestrator Agent testleri."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.agents.orchestrator import OrchestratorAgent
from src.agents.base_agent import AgentResponse


@pytest.fixture
def orchestrator():
    with patch("src.agents.orchestrator.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            azure_openai_endpoint="https://test.openai.azure.com/",
            azure_openai_deployment="gpt-4.1",
            azure_openai_api_version="2024-12-01-preview",
        )
        yield OrchestratorAgent()


def _mock_llm_route(agent_name: str):
    """LLM routing cevabını mockla."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.tool_calls = [MagicMock()]
    mock_response.choices[0].message.tool_calls[0].function.arguments = (
        f'{{"agent_name": "{agent_name}"}}'
    )
    return mock_response


@pytest.mark.asyncio
async def test_routes_to_hr_knowledge(orchestrator):
    """Genel İK soruları hr_knowledge agent'a yönlendirilmeli."""
    mock_agent_response = AgentResponse(
        content="Çalışan el kitabına göre...",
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
            result = await orchestrator.process("Şirketin kıyafet kuralları nedir?")

    assert result.agent_name == "hr_knowledge"
    assert "Employee Handbook" in result.sources


@pytest.mark.asyncio
async def test_routes_to_leave_agent(orchestrator):
    """İzin soruları leave_agent'a yönlendirilmeli."""
    mock_agent_response = AgentResponse(
        content="İzin bakiyeniz: 10 gün yıllık izin",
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
            result = await orchestrator.process("Kaç gün iznim kaldı?")

    assert result.agent_name == "leave_agent"


@pytest.mark.asyncio
async def test_handles_unknown_agent(orchestrator):
    """Bilinmeyen agent adı gelirse hata mesajı dönmeli."""
    with patch.object(orchestrator, "_get_client", new_callable=AsyncMock) as mock_client:
        mock_client.return_value.chat.completions.create = AsyncMock(
            return_value=_mock_llm_route("unknown_agent")
        )
        with patch.object(
            orchestrator, "_get_sub_agents", new_callable=AsyncMock,
            return_value={"hr_knowledge": AsyncMock(), "leave_agent": AsyncMock()},
        ):
            result = await orchestrator.process("Bilinmeyen bir soru")

    assert "anlayamadım" in result.content.lower()
