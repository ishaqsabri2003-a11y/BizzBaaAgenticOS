from types import SimpleNamespace

import pytest

from ai.groq_client import FALLBACK_MODEL, GroqClient


class FakeNotFoundError(Exception):
    pass


class FakeAPIStatusError(Exception):
    status_code = 404


class FakeGroqClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.models = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.models.append(kwargs["model"])
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _success():
    message = SimpleNamespace(content="works", tool_calls=None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)


@pytest.fixture
def groq_errors(monkeypatch):
    import groq

    monkeypatch.setattr(groq, "NotFoundError", FakeNotFoundError)
    monkeypatch.setattr(groq, "APIStatusError", FakeAPIStatusError)
    monkeypatch.setattr(groq, "RateLimitError", type("RateLimitError", (Exception,), {}))
    monkeypatch.setattr(groq, "AuthenticationError", type("AuthenticationError", (Exception,), {}))
    monkeypatch.setattr(groq, "APIConnectionError", type("APIConnectionError", (Exception,), {}))
    monkeypatch.setattr(groq, "BadRequestError", type("BadRequestError", (Exception,), {}))


@pytest.fixture
def client_for(monkeypatch):
    def create(outcomes):
        fake_client = FakeGroqClient(outcomes)
        settings = SimpleNamespace(api_key="test-key", groq_model="retired-model", max_output_tokens=100)
        llm = GroqClient(settings)
        monkeypatch.setattr(llm, "_get_client", lambda: fake_client)
        return llm, fake_client

    return create


def test_404_retries_with_fallback_model(groq_errors, client_for):
    llm, client = client_for([FakeNotFoundError(), _success()])

    response = llm.chat([{"role": "user", "content": "hello"}])

    assert response.content == "works"
    assert client.models == ["retired-model", FALLBACK_MODEL]


def test_404_from_fallback_returns_actionable_error(groq_errors, client_for):
    from ai.response_handler import AIError

    llm, _client = client_for([FakeNotFoundError(), FakeNotFoundError()])

    with pytest.raises(AIError, match="Groq returned 404 for model 'openai/gpt-oss-20b'"):
        llm.chat([{"role": "user", "content": "hello"}])


def test_retired_free_tier_model_is_replaced_before_request(groq_errors):
    client = FakeGroqClient([_success()])
    settings = SimpleNamespace(api_key="test-key", groq_model="llama-3.1-8b-instant", max_output_tokens=100)
    llm = GroqClient(settings)
    llm._get_client = lambda: client

    response = llm.chat([{"role": "user", "content": "hello"}])

    assert response.content == "works"
    assert client.models == ["openai/gpt-oss-20b"]
