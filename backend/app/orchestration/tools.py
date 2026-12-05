from dataclasses import dataclass
from time import perf_counter
from typing import Any, Callable, Dict, Set, Type
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.models.governance import AgentToolInvocation


@dataclass
class RegisteredTool:
    name: str
    description: str
    allowed_agents: Set[str]
    input_schema: Type[BaseModel]
    output_schema: Type[BaseModel]
    handler: Callable[[Session, BaseModel], BaseModel]


class ToolPermissionError(PermissionError):
    pass


class ToolRegistry:
    """Controlled backend tool registry with strict per-agent allowlists and Pydantic I/O validation."""

    def __init__(self) -> None:
        self._tools: Dict[str, RegisteredTool] = {}

    def register(self, tool: RegisteredTool) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> Dict[str, Dict[str, Any]]:
        return {
            name: {
                "description": t.description,
                "allowed_agents": sorted(t.allowed_agents),
            }
            for name, t in self._tools.items()
        }

    def invoke(
        self,
        db: Session,
        *,
        execution_id: str,
        agent_name: str,
        tool_name: str,
        raw_input: Dict[str, Any],
    ) -> BaseModel:
        start = perf_counter()
        tool = self._tools.get(tool_name)
        if tool is None:
            db.add(
                AgentToolInvocation(
                    execution_id=execution_id,
                    agent_name=agent_name,
                    tool_name=tool_name,
                    status="denied_unauthorized",
                    duration_ms=0,
                    input_json=raw_input,
                    output_json={},
                    error_message=f"Unknown tool '{tool_name}'",
                )
            )
            db.flush()
            raise ToolPermissionError(f"Tool '{tool_name}' is not registered")

        if agent_name not in tool.allowed_agents:
            db.add(
                AgentToolInvocation(
                    execution_id=execution_id,
                    agent_name=agent_name,
                    tool_name=tool_name,
                    status="denied_unauthorized",
                    duration_ms=0,
                    input_json=raw_input,
                    output_json={},
                    error_message=f"Agent '{agent_name}' is not authorized to invoke '{tool_name}'",
                )
            )
            db.flush()
            raise ToolPermissionError(f"Agent '{agent_name}' cannot invoke tool '{tool_name}'")

        try:
            validated_in = tool.input_schema.model_validate(raw_input)
        except ValidationError as exc:
            duration_ms = int((perf_counter() - start) * 1000)
            db.add(
                AgentToolInvocation(
                    execution_id=execution_id,
                    agent_name=agent_name,
                    tool_name=tool_name,
                    status="validation_error",
                    duration_ms=duration_ms,
                    input_json=raw_input,
                    output_json={},
                    error_message=str(exc),
                )
            )
            db.flush()
            raise

        try:
            result = tool.handler(db, validated_in)
            validated_out = tool.output_schema.model_validate(result)
            duration_ms = int((perf_counter() - start) * 1000)
            db.add(
                AgentToolInvocation(
                    execution_id=execution_id,
                    agent_name=agent_name,
                    tool_name=tool_name,
                    status="allowed_success",
                    duration_ms=duration_ms,
                    input_json=validated_in.model_dump(mode="json"),
                    output_json=validated_out.model_dump(mode="json"),
                )
            )
            db.flush()
            return validated_out
        except Exception as exc:
            duration_ms = int((perf_counter() - start) * 1000)
            db.add(
                AgentToolInvocation(
                    execution_id=execution_id,
                    agent_name=agent_name,
                    tool_name=tool_name,
                    status="allowed_failed",
                    duration_ms=duration_ms,
                    input_json=validated_in.model_dump(mode="json"),
                    output_json={},
                    error_message=str(exc),
                )
            )
            db.flush()
            raise
