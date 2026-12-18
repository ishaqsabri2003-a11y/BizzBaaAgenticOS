import pytest

from bootstrap import build_services
from config.settings import Settings


class FakeLLM:
    """Scripted stand-in for Groq. `script` is a list of LLMResponse objects returned in order."""
    def __init__(self, script=None, available=True):
        self.script, self.calls, self.available = list(script or []), 0, available

    def chat(self, messages, tools=None, max_tokens=None, temperature=0.2):
        self.calls += 1
        return self.script.pop(0)

    def complete(self, system, user, max_tokens=None):
        self.calls += 1
        return "LLM SUMMARY"


@pytest.fixture
def env(tmp_path):
    allowed = tmp_path / "Desktop"
    allowed.mkdir()
    (tmp_path / "outside").mkdir()
    settings = Settings(allowed_dirs=[str(allowed)])
    llm = FakeLLM()
    sv = build_services(settings, db_path=tmp_path / "t.db", llm=llm, trash_dir=tmp_path / "trash")
    sv.approvals.set_handler(lambda msg: True)
    sv.root, sv.outside, sv.llm_fake = allowed, tmp_path / "outside", llm
    sv.events = []
    sv.agent.set_emitter(lambda kind, **kw: sv.events.append((kind, kw)))
    return sv


def run(sv, name, **args):
    return sv.agent.execute_tool(name, args)
