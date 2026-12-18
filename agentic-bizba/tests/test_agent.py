from ai.groq_client import LLMResponse, ToolCall
from tests.conftest import FakeLLM


def test_local_route_makes_no_model_calls(env):
    reply = env.agent.handle("Create a folder called Projects on my Desktop.", env.store.new_conversation())
    assert (env.root / "Projects").is_dir() and "Projects" in reply
    assert env.llm_fake.calls == 0


def test_ai_route_tool_call_then_local_answer(env):
    env.llm_fake.script = [LLMResponse("", [ToolCall("1", "create_file", {"path": "Desktop/notes.txt", "content": "hi"})])]
    reply = env.agent.handle("Make me a quick notes file with greeting text", env.store.new_conversation())
    assert (env.root / "notes.txt").read_text() == "hi"
    assert env.llm_fake.calls == 1  # final action tool: no second model call
    assert "Created file" in reply


def test_ai_multistep_feeds_results_back(env):
    (env.root / "README.md").write_text("# Demo\nA demo project.")
    env.llm_fake.script = [
        LLMResponse("", [ToolCall("1", "search_files", {"name": "readme", "path": "Desktop"})]),
        LLMResponse("", [ToolCall("2", "summarize_document", {"path": "Desktop/README.md"})]),
    ]
    reply = env.agent.handle("Find my project readme and summarize it", env.store.new_conversation())
    assert "LLM SUMMARY" in reply and env.llm_fake.calls == 3  # 2 chat rounds + 1 summarize call


def test_iterations_are_bounded(env):
    env.settings.max_iterations = 3
    env.llm_fake.script = [LLMResponse("", [ToolCall(str(i), "list_files", {"path": "Desktop"})]) for i in range(10)]
    reply = env.agent.handle("tell me about everything in my folder structure", env.store.new_conversation())
    assert env.llm_fake.calls == 3 and "stopped after 3 steps" in reply


def test_decline_cancels_without_changes(env):
    (env.root / "keep.txt").write_text("x")
    env.approvals.set_handler(lambda m: False)
    env.llm_fake.script = [LLMResponse("", [ToolCall("1", "delete_file", {"path": "Desktop/keep.txt"})])]
    reply = env.agent.handle("please get rid of keep.txt for me", env.store.new_conversation())
    assert (env.root / "keep.txt").exists() and "cancelled" in reply.lower()


def test_invalid_args_reported_to_model(env):
    env.llm_fake.script = [LLMResponse("", [ToolCall("1", "create_folder", {})]), LLMResponse("I need a folder name.")]
    reply = env.agent.handle("make something nice for me", env.store.new_conversation())
    assert reply == "I need a folder name."


def test_no_api_key_message(env):
    env.llm_fake.available = False
    reply = env.agent.handle("Write me a poem about files", env.store.new_conversation())
    assert "API key" in reply


def test_history_and_task_logging(env):
    cid = env.store.new_conversation()
    env.agent.handle("what time is it", cid)
    assert [m["role"] for m in env.store.messages(cid)] == ["user", "assistant"]
    assert env.store.recent_tasks()[0]["route"] == "local"
    assert env.db.query("SELECT * FROM tool_executions")[0]["success"] == 1
