"""Leave Agent — leave management via Dataverse.

Enables employees to create leave requests, check their
leave balance, and view leave history.
Data source: Microsoft Dataverse.
"""

import json
from openai import AsyncAzureOpenAI
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

from src.agents.base_agent import BaseAgent, AgentResponse
from src.tools.dataverse_tool import DataverseTool
from src.config import get_settings

SYSTEM_PROMPT = """You are a Leave Management Assistant. You manage employee leave requests.

Capabilities:
1. **Check leave balance** - Show the employee's remaining leave days
2. **Create leave request** - Create a new leave record (date, type, and reason required)
3. **Leave history** - List past leave records

Leave types: annual (Annual Leave), personal (Personal Leave), sick (Sick Leave)

Rules:
- To create a leave request, start date, end date, and leave type are required
- If information is missing, ask the user
- Use dates in YYYY-MM-DD format

Analyze the user's request and call the appropriate tool.
"""

LEAVE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_leave_balance",
            "description": "Check an employee's leave balance",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_email": {
                        "type": "string",
                        "description": "Employee email address",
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
            "description": "Create a new leave request",
            "parameters": {
                "type": "object",
                "properties": {
                    "employee_email": {"type": "string"},
                    "leave_type": {
                        "type": "string",
                        "enum": ["annual", "personal", "sick"],
                    },
                    "start_date": {
                        "type": "string",
                        "description": "Start date (YYYY-MM-DD)",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "End date (YYYY-MM-DD)",
                    },
                    "reason": {"type": "string", "description": "Reason for leave"},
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
            "description": "List an employee's leave history",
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
            description="Leave request creation, balance check, leave history",
            system_prompt=SYSTEM_PROMPT,
        )
        self.dataverse_tool = dataverse_tool or DataverseTool()
        self.settings = get_settings()
        self._client: AsyncAzureOpenAI | None = None
        self._credential: DefaultAzureCredential | None = None

    async def _get_client(self) -> AsyncAzureOpenAI:
        if self._client is None:
            if self.settings.azure_openai_api_key:
                self._client = AsyncAzureOpenAI(
                    azure_endpoint=self.settings.azure_openai_endpoint,
                    api_key=self.settings.azure_openai_api_key,
                    api_version=self.settings.azure_openai_api_version,
                )
            else:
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

        # 1) Have LLM analyze the query — which tool to call?
        messages = [
            {"role": "system", "content": self.system_prompt},
            {
                "role": "user",
                "content": f"Employee: {employee_email}\nRequest: {query}",
            },
        ]

        response = await client.chat.completions.create(
            model=self.settings.azure_openai_deployment,
            messages=messages,
            tools=LEAVE_TOOLS,
            temperature=0.0,
        )

        message = response.choices[0].message

        # 2) If no tool call — respond directly (may be asking for missing info)
        if not message.tool_calls:
            return AgentResponse(
                content=message.content or "I need more information for your leave request.",
                agent_name=self.name,
            )

        # 3) Execute the tool call
        tool_call = message.tool_calls[0]
        func_name = tool_call.function.name
        args = json.loads(tool_call.function.arguments)

        # Add email from context if LLM left it empty
        if "employee_email" in args and args["employee_email"] == "":
            args["employee_email"] = employee_email

        tool_result = await self._execute_tool(func_name, args)

        # 4) Pass tool result back to LLM — generate a nice response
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
            return {"error": f"Unknown function: {func_name}"}
