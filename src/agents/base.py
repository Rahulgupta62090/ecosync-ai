"""
Base agent class for EcoSync platform.
All specialized agents inherit from this base class.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, TypedDict
from datetime import datetime
import logging
import os
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from opik import track
from opik.integrations.langchain import OpikTracer

from src.data.models import AgentResult
from src.storage.sql.database import DatabaseClient
from src.storage.vector.chromadb_client import EcoSyncVectorStore

logger = logging.getLogger(__name__)

# Get Opik project name from environment
OPIK_PROJECT_NAME = os.getenv("OPIK_PROJECT_NAME", "ecosync")

# Global log buffer for UI activity feed
agent_execution_logs = []

def record_agent_log(agent_name: str, level: str, message: str):
    from datetime import datetime
    agent_execution_logs.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "agent": agent_name,
        "level": level,
        "message": message
    })

# Prepopulate with system startup logs
record_agent_log("System", "INFO", "EcoSync AI Multi-Agent Platform Initialized.")
record_agent_log("System", "INFO", "Fallback database ready and connected.")


class BaseAgentState(TypedDict):
    """Base state for all agents"""
    session_id: str
    user_query: str
    context: Dict[str, Any]
    result: Optional[AgentResult]
    error: Optional[str]


def get_default_llm(model: Optional[str] = None, temperature: float = 0.2) -> Any:
    """Central factory for LLM instances with IBM Cloud, Gemini, and OpenAI provider support"""
    callbacks = [OpikTracer(project_name=OPIK_PROJECT_NAME)] if os.getenv("OPIK_API_KEY") else None

    # 1. Check for IBM Cloud / WatsonX API Key
    ibm_key = os.getenv("IBM_CLOUD_API_KEY") or os.getenv("WATSONX_APIKEY")
    if ibm_key:
        ibm_url = os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
        ibm_model = model or os.getenv("IBM_MODEL", "watsonx/ibm/granite-3-8b-instruct")
        try:
            from langchain_community.chat_models import ChatLiteLLM
            return ChatLiteLLM(
                model=ibm_model,
                temperature=temperature,
                api_key=ibm_key,
                api_base=ibm_url,
                callbacks=callbacks
            )
        except Exception as e:
            logger.warning(f"Fallback to ChatOpenAI for IBM endpoint: {e}")

    # 2. Check for Gemini API key configuration
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if gemini_key:
        gem_model = model if (model and "gemini" in model.lower()) else os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        return ChatOpenAI(
            model=gem_model,
            temperature=temperature,
            api_key=gemini_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            callbacks=callbacks
        )

    # 3. Default OpenAI configuration
    model_name = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    api_key = os.getenv("OPENAI_API_KEY")
    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        api_key=api_key or "no-key-provided",
        callbacks=callbacks
    )




class BaseAgent(ABC):
    """
    Abstract base class for all EcoSync agents.

    All agents must implement:
    - _build_graph(): Define the LangGraph workflow
    - get_capabilities(): Return list of what the agent can do
    - _format_result(): Convert state to AgentResult
    """

    def __init__(
        self,
        name: str,
        llm: Optional[ChatOpenAI] = None,
        db_client: Optional[DatabaseClient] = None,
        vector_store: Optional[EcoSyncVectorStore] = None,
        **kwargs
    ):
        self.name = name
        self.llm = llm or get_default_llm()
        self.db = db_client
        self.vector_store = vector_store
        self.config = kwargs


        # Build LangGraph workflow
        self.graph = self._build_graph()

        logger.info(f"✅ {self.name} agent initialized")

    @abstractmethod
    def _build_graph(self) -> StateGraph:
        """
        Build the LangGraph workflow for this agent.

        Returns:
            Compiled StateGraph
        """
        pass

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """
        Return list of agent capabilities.

        Returns:
            List of capability descriptions
        """
        pass

    @abstractmethod
    def _format_result(self, state: Dict[str, Any]) -> AgentResult:
        """
        Convert agent state to AgentResult.

        Args:
            state: Final agent state

        Returns:
            AgentResult with insights, metrics, recommendations
        """
        pass

    @track(project_name=OPIK_PROJECT_NAME)
    def execute(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> AgentResult:
        """
        Execute agent workflow.

        Args:
            query: User query or command
            context: Additional context (e.g., from other agents)
            session_id: Session ID for tracking

        Returns:
            AgentResult with insights and recommendations
        """
        start_time = datetime.now()

        logger.info(f"🤖 {self.name} executing: {query[:100]}")

        # Prepare initial state
        initial_state = self._prepare_state(query, context, session_id)

        try:
            # Execute graph
            final_state = self.graph.invoke(
                initial_state,
                config={"callbacks": [OpikTracer(project_name=OPIK_PROJECT_NAME)]}
            )

            # Format result
            result = self._format_result(final_state)

            # Calculate execution time
            execution_time = (datetime.now() - start_time).total_seconds() * 1000
            result.execution_time_ms = execution_time

            logger.info(f"✅ {self.name} completed in {execution_time:.0f}ms")

            return result

        except Exception as e:
            logger.error(f"❌ {self.name} failed: {e}")

            # Return error result
            execution_time = (datetime.now() - start_time).total_seconds() * 1000

            return AgentResult(
                agent_name=self.name,
                query=query,
                timestamp=datetime.now(),
                success=False,
                error=str(e),
                execution_time_ms=execution_time
            )

    def _prepare_state(
        self,
        query: str,
        context: Optional[Dict[str, Any]],
        session_id: Optional[str]
    ) -> Dict[str, Any]:
        """Prepare initial agent state"""
        return {
            "session_id": session_id or f"{self.name}_{datetime.now().timestamp()}",
            "user_query": query,
            "context": context or {},
            "result": None,
            "error": None
        }

    def can_handle(self, query: str) -> float:
        """
        Determine if this agent can handle the query.

        Args:
            query: User query

        Returns:
            Confidence score 0.0-1.0
        """
        # Default implementation - check for keywords
        query_lower = query.lower()
        capabilities = [c.lower() for c in self.get_capabilities()]

        # Simple keyword matching
        matches = sum(1 for cap in capabilities if any(word in query_lower for word in cap.split()))

        return min(matches / len(capabilities), 1.0) if capabilities else 0.0

    def get_info(self) -> Dict[str, Any]:
        """Get agent information"""
        return {
            "name": self.name,
            "capabilities": self.get_capabilities(),
            "llm_model": self.llm.model_name if hasattr(self.llm, 'model_name') else "unknown",
            "has_db": self.db is not None,
            "has_vector_store": self.vector_store is not None
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name='{self.name}'>"


class AgentRegistry:
    """Registry for all available agents"""

    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        logger.info("Agent registry initialized")

    def register(self, agent: BaseAgent):
        """Register an agent"""
        self.agents[agent.name] = agent
        logger.info(f"Registered agent: {agent.name}")

    def get_agent(self, name: str) -> Optional[BaseAgent]:
        """Get agent by name"""
        return self.agents.get(name)

    def list_agents(self) -> List[str]:
        """List all registered agents"""
        return list(self.agents.keys())

    def get_all_capabilities(self) -> Dict[str, List[str]]:
        """Get capabilities of all agents"""
        return {
            name: agent.get_capabilities()
            for name, agent in self.agents.items()
        }

    def find_best_agent(self, query: str) -> Optional[BaseAgent]:
        """Find best agent for a query"""
        if not self.agents:
            return None

        scores = {
            name: agent.can_handle(query)
            for name, agent in self.agents.items()
        }

        best_agent_name = max(scores, key=scores.get)
        best_score = scores[best_agent_name]

        if best_score > 0.3:  # Confidence threshold
            logger.info(f"Best agent for query: {best_agent_name} (score: {best_score:.2f})")
            return self.agents[best_agent_name]

        logger.warning(f"No confident agent found (best score: {best_score:.2f})")
        return None

    def __len__(self) -> int:
        return len(self.agents)

    def __repr__(self) -> str:
        return f"<AgentRegistry agents={list(self.agents.keys())}>"
