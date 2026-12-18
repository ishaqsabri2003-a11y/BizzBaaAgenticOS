"""The BizBaa OS agent: local router first, Groq only when needed, every tool call validated."""
from __future__ import annotations

import logging
import threading

from agent import planner
from agent.prompt_manager import select_categories
from ai.response_handler import AIError, compact_result, first_line
from tools import fail

log = logging.getLogger(__name__)

NO_KEY_MSG = ("That request needs the Groq AI model, but no API key is set. Add your key in Settings (or GROQ_API_KEY in .env). "
              "Simple commands - files, system info, reminders, to-dos, calculator - work without it.")


class Agent:
    def __init__(self, settings, registry, router, llm, approvals, permissions, store, memory, context, prompts):
        self.settings, self.registry, self.router, self.llm = settings, registry, router, llm
        self.approvals, self.permissions, self.store, self.memory = approvals, permissions, store, memory
        self.context, self.prompts = context, prompts
        self._emit_fn = None

    def set_emitter(self, fn) -> None:
        self._emit_fn = fn

    def _emit(self, kind: str, **kw) -> None:
        if self._emit_fn:
            self._emit_fn(kind, **kw)

    # ------------------------------------------------------------------
    def handle(self, text: str, conversation_id: int, stop: threading.Event | None = None) -> str:
        stop = stop or threading.Event()
        text = text.strip()
        history = self.store.recent_messages(conversation_id, self.settings.max_history)
        self.store.add_message(conversation_id, "user", text)
        self.store.auto_title(conversation_id, text)
        task_id = self.store.start_task(conversation_id, text)
        self._emit("step", text="Understanding request", state="done")
        mode, status = "local", "completed"
        try:
            route = self.router.route(text)
            if route:
                reply, status = self._run_local(route, task_id, stop)
            else:
                mode = "ai"
                reply, status = self._run_ai(text, history, task_id, stop)
        except AIError as e:
            reply, status = f"I couldn't get an answer from the AI model: {e}", "error"
        except Exception as e:
            log.exception("Agent failure")
            reply, status = f"Something went wrong: {e}", "error"
        if stop.is_set():
            reply, status = (reply or "Stopped.") if status == "completed" else "Stopped.", "stopped"
        self.store.add_message(conversation_id, "assistant", reply)
        self.store.finish_task(task_id, status, mode, reply)
        self._emit("step", text={"completed": "Completed", "stopped": "Stopped"}.get(status, "Finished with a problem"),
                   state="done" if status == "completed" else "error")
        self._emit("assistant", text=reply)
        return reply

    # ------------------------------------------------------------------
    def _run_local(self, route, task_id, stop) -> tuple[str, str]:
        plan = planner.Plan.from_calls(route.calls)
        self._emit("step", text=f"Handled locally (no AI needed): {plan.describe()}", state="running")
        messages, status = [], "completed"
        for i, (name, args) in enumerate(route.calls):
            if stop.is_set():
                break
            res = self.execute_tool(name, args, task_id)
            plan.mark(i, "done" if res.get("ok") else "failed")
            if res.get("declined"):
                return "Okay, I've cancelled that. Nothing was changed.", "cancelled"
            if not res.get("ok"):
                return f"Sorry, that didn't work: {res.get('message')}", "failed"
            messages.append(res.get("message", ""))
        return "\n".join(m for m in messages if m) or "Done.", status

    def _run_ai(self, text, history, task_id, stop) -> tuple[str, str]:
        if not self.llm.available:
            return NO_KEY_MSG, "failed"
        enabled = {t.category for t in self.registry.all() if self.settings.is_tool_enabled(t.name)}
        tools = self.registry.schemas(self.settings.is_tool_enabled, select_categories(text, enabled))
        system = self.prompts.system(self.settings, self.memory.relevant(text))
        messages = self.context.build(system, history, text, tools)
        for i in range(self.settings.max_iterations):
            if stop.is_set():
                return "Stopped.", "stopped"
            self._emit("step", text="Planning actions" if i == 0 else "Working on the next step", state="running")
            resp = self.llm.chat(messages, tools, self.settings.max_output_tokens)
            if not resp.tool_calls:
                return resp.content or "Done.", "completed"
            messages.append(resp.assistant_message())
            plan = planner.Plan.from_calls([(c.name, c.arguments) for c in resp.tool_calls])
            self._emit("step", text=f"Selecting tools: {plan.describe()}", state="running")
            results = []
            for j, call in enumerate(resp.tool_calls):
                if stop.is_set():
                    return "Stopped.", "stopped"
                res = self.execute_tool(call.name, call.arguments, task_id)
                results.append((call, res))
                plan.mark(j, "done" if res.get("ok") else "failed")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": compact_result(res)})
                if res.get("declined"):
                    return "Okay, I've cancelled that. Nothing was changed.", "cancelled"
            if self.settings.skip_followup_call and all(
                    (t := self.registry.get(c.name)) and t.final and r.get("ok") for c, r in results):
                return "\n".join(r["message"] for _, r in results if r.get("message")), "completed"
        return (f"I stopped after {self.settings.max_iterations} steps to keep things efficient. "
                "Tell me to continue if there's more to do."), "completed"

    # ------------------------------------------------------------------
    def execute_tool(self, name: str, args: dict, task_id: int | None = None) -> dict:
        """Validate, permission-check, confirm, run and verify a single tool call."""
        tool = self.registry.get(name)
        if tool is None:
            return fail(f"Unknown tool '{name}'.")
        if not self.permissions.is_enabled(name):
            return fail(f"The tool '{name}' is turned off in Settings.")
        clean, err = tool.validate(args)
        if err:
            return fail(err)
        if tool.confirm:
            try:
                req = tool.confirm(clean)
            except Exception:
                req = None  # path problems surface (and are blocked) when the tool itself runs
            if req and self.permissions.needs_confirmation(req[0]):
                self._emit("step", text="Waiting for your approval", state="waiting")
                if not self.approvals.request(req[1]):
                    self.store.log_tool(task_id, name, clean, fail("Declined by user."))
                    return {**fail("Action cancelled by you."), "declined": True}
        self._emit("tool_start", name=name, text=planner.describe_call(name, clean))
        result = self.registry.run(tool, clean)
        self._emit("tool_end", name=name, ok=bool(result.get("ok")), text=first_line(result.get("message", "")))
        self.store.log_tool(task_id, name, clean, result)
        return result
