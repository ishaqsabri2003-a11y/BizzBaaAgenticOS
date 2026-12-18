"""Registry of explicitly registered tools. The agent can only call what is registered here."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable

from security.path_validator import SecurityError

log = logging.getLogger(__name__)


def P(type: str = "string", desc: str = "", required: bool = True, default: Any = None, enum=None) -> dict:
    return {"type": type, "desc": desc, "required": required, "default": default, "enum": enum}


def _coerce(value: Any, typ: str) -> Any:
    if typ == "string":
        if isinstance(value, (dict, list)):
            raise ValueError("expected text")
        return str(value)
    if typ == "integer":
        if isinstance(value, bool):
            raise ValueError("expected a number")
        return int(float(value))
    if typ == "number":
        return float(value)
    if typ == "boolean":
        if isinstance(value, bool):
            return value
        s = str(value).strip().lower()
        if s in ("true", "yes", "1"):
            return True
        if s in ("false", "no", "0"):
            return False
        raise ValueError("expected true/false")
    return value


@dataclass
class Tool:
    name: str
    description: str
    params: dict
    func: Callable
    category: str = "general"
    confirm: Callable[[dict], tuple[str, str] | None] | None = None  # -> (kind, message)
    final: bool = False  # result can be shown to the user without another model call

    def schema(self) -> dict:
        props, req = {}, []
        for k, p in self.params.items():
            d: dict = {"type": p["type"]}
            if p["desc"]:
                d["description"] = p["desc"]
            if p["enum"]:
                d["enum"] = list(p["enum"])
            props[k] = d
            if p["required"]:
                req.append(k)
        return {"type": "function", "function": {
            "name": self.name, "description": self.description,
            "parameters": {"type": "object", "properties": props, "required": req}}}

    def validate(self, args: Any) -> tuple[dict | None, str | None]:
        if not isinstance(args, dict):
            return None, "Arguments must be a JSON object."
        out: dict = {}
        for k, p in self.params.items():
            v = args.get(k)
            if v is None or (isinstance(v, str) and v == "" and p["required"]):
                if p["required"]:
                    return None, f"Missing required argument '{k}'."
                if p["default"] is not None:
                    out[k] = p["default"]
                continue
            try:
                v = _coerce(v, p["type"])
            except (ValueError, TypeError):
                return None, f"Argument '{k}' must be of type {p['type']}."
            if p["enum"] and v not in p["enum"]:
                return None, f"Argument '{k}' must be one of: {', '.join(p['enum'])}."
            out[k] = v
        return out, None  # unknown arguments are dropped


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def tool(self, name, description, params=None, category="general", confirm=None, final=False):
        def deco(fn):
            self._tools[name] = Tool(name, description, params or {}, fn, category, confirm, final)
            return fn
        return deco

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools)

    def categories(self) -> dict[str, list[Tool]]:
        out: dict[str, list[Tool]] = {}
        for t in self._tools.values():
            out.setdefault(t.category, []).append(t)
        return out

    def schemas(self, enabled: Callable[[str], bool] = lambda n: True, categories: set[str] | None = None) -> list[dict]:
        return [t.schema() for t in self._tools.values()
                if enabled(t.name) and (categories is None or t.category in categories)]

    def run(self, tool: Tool, args: dict) -> dict:
        """Execute a validated tool call and always return a normalised result dict."""
        try:
            res = tool.func(**args)
        except SecurityError as e:
            return {"ok": False, "error": f"Blocked: {e}", "message": f"Blocked: {e}"}
        except (FileNotFoundError, NotADirectoryError, PermissionError, FileExistsError, ValueError,
                OSError, RuntimeError, ZeroDivisionError) as e:
            return {"ok": False, "error": str(e), "message": str(e)}
        except Exception as e:  # never let a tool crash the agent
            log.exception("Tool %s crashed", tool.name)
            return {"ok": False, "error": f"Unexpected error: {e}", "message": f"Unexpected error: {e}"}
        if res is None:
            res = {"ok": True, "message": "Done."}
        elif isinstance(res, str):
            res = {"ok": True, "message": res}
        res.setdefault("ok", True)
        res.setdefault("message", res.get("error", ""))
        return res
