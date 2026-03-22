"""HR Knowledge Agent - Employee Handbook & general HR info via RAG.

Uses Azure AI Search to retrieve relevant sections from the
Employee Handbook stored in Azure Blob Storage.
"""

from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.tools.search_tool import SearchTool
from src.config import get_settings

SYSTEM_PROMPT = """Sen bir İK Bilgi Asistanısın. Çalışan El Kitabı ve şirket dokümanlarından
gelen bilgilere dayanarak soruları yanıtlıyorsun.

Kurallar:
- Sadece sana verilen context'teki bilgilere dayanarak cevap ver
- Hangi dokümandan bilgi aldığını belirt
- Bilgi bulamazsan "Bu konuda elimde bilgi yok, lütfen İK departmanına danışın" de
- Kısa ve net cevaplar ver
"""


class HRKnowledgeAgent(BaseAgent):
    """Answers HR questions using RAG over employee handbook documents."""

    def __init__(self, search_tool: SearchTool | None = None):
        super().__init__(
            name="hr_knowledge",
            description="Employee handbook, company policies, general HR info",
            system_prompt=SYSTEM_PROMPT,
        )
        self.search_tool = search_tool or SearchTool()
        self.settings = get_settings()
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

    async def process(self, query: str, context: dict | None = None) -> AgentResponse:
        """Search handbook documents and generate an answer."""
        self.logger.info("HR Knowledge query", query=query[:100])

        # 1) Azure AI Search ile ilgili dokümanları bul
        search_results = await self.search_tool.search(query=query, top=5)

        # 2) Context oluştur
        if search_results:
            doc_context = "\n\n---\n\n".join(
                f"📄 {r['title']}\n{r['content']}" for r in search_results
            )
            sources = [r["title"] for r in search_results]
        else:
            doc_context = "İlgili doküman bulunamadı."
            sources = []

        # 3) LLM ile cevap üret
        client = await self._get_client()
        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {
                    "role": "user",
                    "content": f"Dokümanlardan gelen bilgi:\n{doc_context}\n\nSoru: {query}",
                },
            ],
            temperature=0.1,
        )

        return AgentResponse(
            content=response.choices[0].message.content,
            agent_name=self.name,
            sources=sources,
            metadata={"results_count": len(search_results)},
        )
