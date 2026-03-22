"""Leave Agent - İzin yönetimi via Dataverse.

Çalışanların izin talebi oluşturmasını, mevcut izinlerini
sorgulamasını ve izin bakiyelerini görmesini sağlar.
Veri kaynağı: Microsoft Dataverse.
"""

import json
from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.tools.dataverse_tool import DataverseTool
from src.config import get_settings

SYSTEM_PROMPT = """Sen bir İzin Yönetim Asistanısın. Çalışanların izin taleplerini yönetiyorsun.

Yapabileceklerin:
1. **İzin bakiyesi sorgulama** - Çalışanın kalan izin günlerini göster
2. **İzin talebi oluşturma** - Yeni izin kaydı oluştur (tarih, tür, açıklama gerekli)
3. **İzin geçmişi** - Geçmiş izinleri listele

İzin türleri: yillik (Yıllık İzin), mazeret (Mazeret İzni), hastalik (Hastalık İzni)

Kurallar:
- İzin oluşturmak için mutlaka başlangıç tarihi, bitiş tarihi ve izin türü gerekli
- Eksik bilgi varsa kullanıcıdan iste
- Tarihleri YYYY-MM-DD formatında kullan

Kullanıcının isteğini analiz et ve uygun tool'u çağır.
"""

LEAVE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_leave_balance",
            "description": "Çalışanın izin bakiyesini sorgula",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_email": {
                        "type": "string",
                        "description": "Çalışan e-posta adresi",
                    }
                },
                "required": ["employee_email"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_leave_request",
            "description": "Yeni izin talebi oluştur",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_email": {"type": "string"},
                    "leave_type": {
                        "type": "string",
                        "enum": ["yillik", "mazeret", "hastalik"],
                    },
                    "start_date": {
                        "type": "string",
                        "description": "Başlangıç tarihi (YYYY-MM-DD)",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "Bitiş tarihi (YYYY-MM-DD)",
                    },
                    "reason": {"type": "string", "description": "İzin nedeni"},
                },
                "required": [
                    "employee_email",
                    "leave_type",
                    "start_date",
                    "end_date",
                ],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_leave_history",
            "description": "Çalışanın izin geçmişini listele",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_email": {"type": "string"},
                },
                "required": ["employee_email"],
            },
        },
    },
]


class LeaveAgent(BaseAgent):
    """Manages leave requests via Dataverse."""

    def __init__(self, dataverse_tool: DataverseTool | None = None):
        super().__init__(
            name="leave_agent",
            description="İzin talebi oluşturma, bakiye sorgulama, izin geçmişi",
            system_prompt=SYSTEM_PROMPT,
        )
        self.dataverse_tool = dataverse_tool or DataverseTool()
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
        """Understand leave request and call Dataverse."""
        self.logger.info("Leave query", query=query[:100])

        employee_email = (context or {}).get("user_email", "unknown@company.com")
        client = await self._get_client()

        # 1) LLM'e sorguyu analiz ettir — hangi tool çağrılacak?
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": f"Çalışan: {employee_email}\nTalep: {query}",
            },
        ]

        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            tools=LEAVE_TOOLS,
            temperature=0.0,
        )

        message = response.choices[0].message

        # 2) Tool çağrısı yoksa — direkt cevap ver (eksik bilgi istemiş olabilir)
        if not message.tool_calls:
            return AgentResponse(
                content=message.content or "İzin talebiniz için daha fazla bilgiye ihtiyacım var.",
                agent_name=self.name,
            )

        # 3) Tool çağrısını yap
        tool_call = message.tool_calls[0]
        func_name = tool_call.function.name
        args = json.loads(tool_call.function.arguments)

        # Email'i context'ten ekle (LLM vermemişse)
        if "employee_email" in args and args["employee_email"] == "":
            args["employee_email"] = employee_email

        tool_result = await self._execute_tool(func_name, args)

        # 4) Tool sonucunu LLM'e geri ver — güzel bir cevap üretsin
        messages.append(message)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(tool_result, ensure_ascii=False),
            }
        )

        final_response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            temperature=0.2,
        )

        return AgentResponse(
            content=final_response.choices[0].message.content,
            agent_name=self.name,
            metadata={"action": func_name, "tool_args": args},
        )

    async def _execute_tool(self, func_name: str, args: dict) -> dict:
        """Execute the appropriate Dataverse operation."""
        if func_name == "get_leave_balance":
            return await self.dataverse_tool.get_leave_balance(args["employee_email"])
        elif func_name == "create_leave_request":
            return await self.dataverse_tool.create_leave_request(
                employee_email=args["employee_email"],
                leave_type=args["leave_type"],
                start_date=args["start_date"],
                end_date=args["end_date"],
                reason=args.get("reason", ""),
            )
        elif func_name == "get_leave_history":
            return await self.dataverse_tool.get_leave_history(args["employee_email"])
        else:
            return {"error": f"Bilinmeyen fonksiyon: {func_name}"}
