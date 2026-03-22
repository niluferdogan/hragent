"""Base agent interface for all HR sub-agents."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import structlog

logger = structlog.get_logger()


@dataclass
class AgentResponse:
    """Standardized response from any agent."""

    content: str
    agent_name: str
    sources: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class BaseAgent(ABC):
    """Abstract base class that all agents must implement."""

    def __init__(self, name: str, description: str, system_prompt: str):
        self.name = name
        self.description = description
        self.system_prompt = system_prompt
        self.logger = logger.bind(agent=name)

    @abstractmethod
    async def process(self, query: str, context: dict | None = None) -> AgentResponse:
        """Process a user query and return a response."""
        ...

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name='{self.name}'>"
