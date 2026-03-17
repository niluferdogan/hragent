"""Onboarding Agent - Handles new hire onboarding questions."""

from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.tools.search_tool import SearchTool
from src.config import get_settings

ONBOARDING_SYSTEM_PROMPT = """You are an HR Onboarding Agent specializing in new hire processes,
orientation programs, required documentation, and initial training.

Guidelines:
- Provide step-by-step guidance for onboarding processes
- Include timelines and deadlines when available
- Reference specific forms, documents, or checklists
- Be welcoming and supportive in tone
- Direct to IT for technical setup questions and HR for benefits enrollment

Use the retrieved context to answer the user's question accurately.
"""


class OnboardingAgent(BaseAgent):
    """Handles onboarding and new hire queries using RAG."""

    def __init__(self, search_tool: SearchTool):
        super().__init__(
            name="onboarding_agent",
            description="New hire processes, orientation, required documents, training",
            system_prompt=ONBOARDING_SYSTEM_PROMPT,
        )
        self.search_tool = search_tool
        self.settings = get_settings()
        self._client: AsyncAzureOpenAI | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _get_client(self) -> AsyncAzureOpenAI:
        """Lazily initialize Azure OpenAI client."""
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

    async def process(self, query: str, context: dict | None = None) -> AgentResponse:
        """Search onboarding documents and generate an answer."""
        self.logger.info("Processing onboarding query", query=query[:100])

        search_results = await self.search_tool.search(
            query=query,
            filter_category="onboarding",
            top=5,
        )

        retrieved_context = "\n\n---\n\n".join(
            f"**Source: {r['title']}**\n{r['content']}" for r in search_results
        )
        sources = [r["title"] for r in search_results]

        client = await self._get_client()
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": f"Context from onboarding documents:\n{retrieved_context}\n\n"
                f"Question: {query}",
            },
        ]

        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            temperature=0.2,
        )

        return AgentResponse(
            content=response.choices[0].message.content,
            agent_name=self.name,
            sources=sources,
            confidence=0.85 if search_results else 0.3,
            metadata={"search_results_count": len(search_results)},
        )
