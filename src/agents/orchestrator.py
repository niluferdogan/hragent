"""Orchestrator Agent - Routes queries to specialized HR sub-agents.

This is the main entry point for all HR queries. It uses an LLM to
classify the user's intent and delegates to the appropriate sub-agent.
This implements the Agent-to-Agent pattern.
"""

import json
from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.agents.policy_agent import PolicyAgent
from src.agents.benefits_agent import BenefitsAgent
from src.agents.onboarding_agent import OnboardingAgent
from src.agents.leave_agent import LeaveAgent
from src.tools.search_tool import SearchTool
from src.config import get_settings

ORCHESTRATOR_SYSTEM_PROMPT = """You are an HR Orchestrator Agent. Your job is to understand the user's
HR-related question and route it to the most appropriate specialized agent.

Available agents:
1. **policy_agent** - Company policies, code of conduct, workplace rules, compliance
2. **benefits_agent** - Health insurance, retirement plans, perks, compensation
3. **onboarding_agent** - New hire processes, orientation, required documents, training
4. **leave_agent** - PTO, sick leave, parental leave, vacation requests, time off

Analyze the user query and call the `route_to_agent` function with the appropriate agent name.
If the query spans multiple topics, pick the primary one. If unclear, ask for clarification.
"""

ROUTE_TOOL = {
    "type": "function",
    "function": {
        "name": "route_to_agent",
        "description": "Route the user query to a specialized HR sub-agent",
        "parameters": {
            "type": "object",
            "properties": {
                "agent_name": {
                    "type": "string",
                    "enum": [
                        "policy_agent",
                        "benefits_agent",
                        "onboarding_agent",
                        "leave_agent",
                    ],
                    "description": "The sub-agent to handle this query",
                },
                "refined_query": {
                    "type": "string",
                    "description": "Optionally refined/clarified version of the user query",
                },
            },
            "required": ["agent_name"],
        },
    },
}


class OrchestratorAgent(BaseAgent):
    """Routes HR queries to the appropriate specialized sub-agent."""

    def __init__(self):
        super().__init__(
            name="orchestrator",
            description="Routes HR queries to specialized sub-agents",
            system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
        )
        self.settings = get_settings()
        self._sub_agents: dict[str, BaseAgent] = {}
        self._client: AsyncAzureOpenAI | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _get_client(self) -> AsyncAzureOpenAI:
        """Lazily initialize the Azure OpenAI client with managed identity."""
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
        """Lazily initialize sub-agents with shared search tool."""
        if not self._sub_agents:
            search_tool = SearchTool()
            self._sub_agents = {
                "policy_agent": PolicyAgent(search_tool=search_tool),
                "benefits_agent": BenefitsAgent(search_tool=search_tool),
                "onboarding_agent": OnboardingAgent(search_tool=search_tool),
                "leave_agent": LeaveAgent(search_tool=search_tool),
            }
        return self._sub_agents

    async def process(self, query: str, context: dict | None = None) -> AgentResponse:
        """Classify the query and route to the appropriate sub-agent.

        Args:
            query: The user's HR question.
            context: Optional conversation history or metadata.

        Returns:
            AgentResponse from the selected sub-agent.
        """
        self.logger.info("Processing query", query=query[:100])

        client = await self._get_client()
        sub_agents = await self._get_sub_agents()

        # Step 1: Use LLM to classify and route
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": query},
        ]

        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            tools=[ROUTE_TOOL],
            tool_choice={"type": "function", "function": {"name": "route_to_agent"}},
            temperature=0.0,
        )

        # Step 2: Parse routing decision
        tool_call = response.choices[0].message.tool_calls[0]
        args = json.loads(tool_call.function.arguments)
        agent_name = args["agent_name"]
        refined_query = args.get("refined_query", query)

        self.logger.info("Routed to agent", target_agent=agent_name)

        # Step 3: Delegate to the selected sub-agent
        if agent_name not in sub_agents:
            return AgentResponse(
                content="I'm sorry, I couldn't determine which HR team can help. Could you rephrase?",
                agent_name=self.name,
                confidence=0.0,
            )

        sub_agent = sub_agents[agent_name]
        result = await sub_agent.process(refined_query, context)
        result.metadata["routed_by"] = self.name
        result.metadata["original_query"] = query

        return result

    async def close(self):
        """Clean up async resources."""
        if self._credential:
            await self._credential.close()
        if self._client:
            await self._client.close()
