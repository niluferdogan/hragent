"""Policy Agent - Handles company policy and compliance questions.

Uses RAG with Azure AI Search to retrieve relevant policy documents
and generate accurate, cited answers.
"""

from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.tools.search_tool import SearchTool
from src.config import get_settings

POLICY_SYSTEM_PROMPT = """You are an HR Policy Agent specializing in company policies, compliance,
and workplace rules. You have access to the company's policy documents via a search tool.

Guidelines:
- Always cite the specific policy document and section when answering
- If you cannot find relevant information, say so clearly
- Never make up or assume policy details
- Be professional and precise in your language
- If a question involves legal implications, recommend consulting HR or Legal directly

Use the retrieved context to answer the user's question accurately.
"""


class PolicyAgent(BaseAgent):
    """Handles policy and compliance queries using RAG."""

    def __init__(self, search_tool: SearchTool):
        super().__init__(
            name="policy_agent",
            description="Company policies, code of conduct, workplace rules, compliance",
            system_prompt=POLICY_SYSTEM_PROMPT,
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
        """Search policy documents and generate an answer.

        Args:
            query: Policy-related question.
            context: Optional conversation context.

        Returns:
            AgentResponse with cited policy information.
        """
        self.logger.info("Processing policy query", query=query[:100])

        # Step 1: Retrieve relevant documents via AI Search
        search_results = await self.search_tool.search(
            query=query,
            filter_category="policy",
            top=5,
        )

        # Step 2: Build context from search results
        retrieved_context = "\n\n---\n\n".join(
            f"**Source: {r['title']}**\n{r['content']}" for r in search_results
        )
        sources = [r["title"] for r in search_results]

        # Step 3: Generate answer with RAG
        client = await self._get_client()
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": f"Context from policy documents:\n{retrieved_context}\n\n"
                f"Question: {query}",
            },
        ]

        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            temperature=0.1,
        )

        answer = response.choices[0].message.content

        return AgentResponse(
            content=answer,
            agent_name=self.name,
            sources=sources,
            confidence=0.85 if search_results else 0.3,
            metadata={"search_results_count": len(search_results)},
        )
