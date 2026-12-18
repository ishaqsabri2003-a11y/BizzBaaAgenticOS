"""Wires all services together. Used by main.py and the tests."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agent.agent import Agent
from agent.context_manager import ContextManager
from agent.prompt_manager import PromptManager
from agent.router import LocalRouter
from agent.tool_registry import ToolRegistry
from ai.groq_client import GroqClient
from ai.token_manager import TokenManager
from config.settings import DB_FILE, TRASH_DIR, Settings
from database.database import Database
from memory.conversation_store import ConversationStore
from memory.memory_manager import MemoryManager
from security.approval_manager import ApprovalManager
from security.path_validator import PathValidator
from security.permission_manager import PermissionManager
from tools.document_tools import register_document_tools
from tools.file_tools import register_file_tools
from tools.productivity_tools import register_productivity_tools
from tools.system_tools import register_system_tools
from tools.web_tools import register_web_tools


@dataclass
class Services:
    settings: Settings
    db: Database
    store: ConversationStore
    memory: MemoryManager
    validator: PathValidator
    approvals: ApprovalManager
    tokens: TokenManager
    llm: object
    registry: ToolRegistry
    agent: Agent


def build_services(settings: Settings | None = None, db_path: str | Path | None = None, llm=None,
                   trash_dir: str | Path | None = None) -> Services:
    settings = settings or Settings.load()
    db = Database(db_path or DB_FILE)
    store, memory = ConversationStore(db), MemoryManager(db)
    validator = PathValidator(lambda: settings.allowed_dirs)
    approvals, tokens = ApprovalManager(), TokenManager()
    llm = llm or GroqClient(settings, tokens)

    reg = ToolRegistry()
    register_file_tools(reg, validator, settings, Path(trash_dir or TRASH_DIR))
    register_system_tools(reg, validator, settings)
    register_productivity_tools(reg, db, memory)
    register_document_tools(reg, validator, settings, llm.complete)
    register_web_tools(reg, settings, llm.complete)

    agent = Agent(settings, reg, LocalRouter(), llm, approvals, PermissionManager(settings), store, memory,
                  ContextManager(settings), PromptManager())
    return Services(settings, db, store, memory, validator, approvals, tokens, llm, reg, agent)
