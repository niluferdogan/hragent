"""Orchestrator Agent - Ana agent, sorguları 2 alt agent'a yönlendirir.

1. hr_knowledge → Çalışan El Kitabı, genel İK bilgileri (RAG)
2. leave_agent  → İzin talebi, bakiye, geçmiş (Dataverse)
"""

import json
from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.agents.hr_knowledge_agent import HRKnowledgeAgent
from src.agents.leave_agent import LeaveAgent
from src.config import get_settings

SYSTEM_PROMPT = """Sen bir İK Orkestratör Agent'ısın. Kullanıcının sorusunu analiz edip
doğru alt agent'a yönlendiriyorsun.

İki alt agent'ın var:
1. **hr_knowledge** - Şirket politikaları, çalışan el kitabı, yan haklar, genel İK soruları
2. **leave_agent** - İzin talebi oluşturma, izin bakiyesi sorgulama, izin geçmişi

route_to_agent fonksiyonunu çağırarak doğru agent'ı seç.
"""

ROUTE_TOOL = {
    "type": "function",
    "function": {
        "name": "route_to_agent",
        "description": "Sorguyu doğru alt agent'a yönlendir",
        "parameters": {
            "type": "object",
            "properties": {
                "agent_name": {
                    "type": "string",
                    "enum": ["hr_knowledge", "leave_agent"],
                    "description": "Hedef agent",
                },
                "refined_query": {
                    "type": "string",
                    "description": "Netleştirilmiş sorgu (opsiyonel)",
                },
            },
            "required": ["agent_name"],
        },
    },
}


class OrchestratorAgent(BaseAgent):
    """Routes HR queries to hr_knowledge or leave_agent."""

    def __init__(self):
        super().__init__(
            name="orchestrator",
            description="Ana orkestratör — sorguları alt agent'lara yönlendirir",
            system_prompt=SYSTEM_PROMPT,
        )
        self.settings = get_settings()
        self._sub_agents: dict[str, BaseAgent] = {}
        self._client: AsyncAzureOpenAI | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _get_client(self) -> AsyncAzureOpenAI:
        if self._client is None:
            self._credential = DefaultAzureCredential()
            token_provider = get_bearer_token_provider(
                self._credential,
                "https://cognitiveservices.azure.com/.default",
            )
            self._client = AsyncAzureOpenAI(
                azure_endpoint=self.settings.azure_openai_endpoint,
                azure_ad_token_provider=token_provider,
                api_version=self.settings.azure_openai_api_version,
            )
        return self._client

    async def _get_sub_agents(self) -> dict[str, BaseAgent]:
        if not self._sub_agents:
            self._sub_agents = {
                "hr_knowledge": HRKnowledgeAgent(),
                "leave_agent": LeaveAgent(),
            }
        return self._sub_agents

    async def process(self, query: str, context: dict | None = None) -> AgentResponse:
        """Classify and route to the right sub-agent."""
        self.logger.info("Orchestrator received query", query=query[:100])

        client = await self._get_client()
        sub_agents = await self._get_sub_agents()

        # 1) LLM ile intent sınıflandır
        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": query},
            ],
            tools=[ROUTE_TOOL],
            tool_choice={"type": "function", "function": {"name": "route_to_agent"}},
            temperature=0.0,
        )

        # 2) Routing kararını parse et
        tool_call = response.choices[0].message.tool_calls[0]
        args = json.loads(tool_call.function.arguments)
        agent_name = args["agent_name"]
        refined_query = args.get("refined_query", query)

        self.logger.info("Routed to", target=agent_name)

        # 3) Alt agent'a yönlendir
        if agent_name not in sub_agents:
            return AgentResponse(
                content="Sorunuzu anlayamadım. Lütfen tekrar dener misiniz?",
                agent_name=self.name,
            )

        result = await sub_agents[agent_name].process(refined_query, context)
        result.metadata["routed_by"] = self.name
        return result

    async def close(self):
        if self._credential:
            await self._credential.close()
        if self._client:
            await self._client.close()
