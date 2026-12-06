"""Provider selection and the OpenAI client, without network or database."""

from types import SimpleNamespace

import pytest
from openai.lib._pydantic import to_strict_json_schema

from app.ai import llm_client
from app.ai.llm_client import AnthropicLLM, LLMError, OpenAILLM, get_llm
from app.config import get_settings
from app.schemas.ai import GeneratedDeck, GeneratedQuiz, SyllabusExtraction


@pytest.fixture
def settings(monkeypatch):
    s = get_settings()
    for name, value in {"anthropic_api_key": None, "openai_api_key": None, "llm_provider": ""}.items():
        monkeypatch.setattr(s, name, value)
    monkeypatch.setattr(llm_client, "_override", None)
    return s


def test_picks_openai_when_only_its_key_is_set(settings, monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "test-key")
    assert isinstance(get_llm(), OpenAILLM)


def test_prefers_anthropic_when_both_keys_are_set(settings, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")
    assert isinstance(get_llm(), AnthropicLLM)


def test_llm_provider_overrides_the_default(settings, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_provider", "openai")
    assert isinstance(get_llm(), OpenAILLM)


def test_no_key_is_a_clear_error(settings):
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY or OPENAI_API_KEY"):
        get_llm()


@pytest.mark.parametrize("schema", [SyllabusExtraction, GeneratedQuiz, GeneratedDeck])
def test_structured_schemas_are_valid_strict_openai_schemas(schema):
    to_strict_json_schema(schema)


def _completion(content=None, parsed=None, finish_reason="stop"):
    message = SimpleNamespace(content=content, parsed=parsed, refusal=None)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason=finish_reason)],
        usage=SimpleNamespace(prompt_tokens=11, completion_tokens=7),
        model="gpt-5-mini",
    )


class FakeCompletions:
    def __init__(self, result):
        self.result, self.calls = result, []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.result

    parse = create


def _client(result):
    llm = OpenAILLM("test-key", "gpt-5-mini")
    fake = FakeCompletions(result)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=fake))
    return llm, fake


def test_complete_sends_system_prompt_first_and_reports_usage():
    llm, fake = _client(_completion(content="Answer [1]"))
    result = llm.complete("be brief", [{"role": "user", "content": "hi"}], max_tokens=800)
    assert result.text == "Answer [1]"
    assert result.usage["input_tokens"] == 11 and result.usage["output_tokens"] == 7
    sent = fake.calls[0]
    assert sent["messages"][0] == {"role": "system", "content": "be brief"}
    assert sent["max_completion_tokens"] > 800  # headroom for hidden reasoning tokens


def test_structured_returns_parsed_output():
    deck = GeneratedDeck.model_construct(cards=[])
    llm, fake = _client(_completion(parsed=deck))
    parsed, _ = llm.structured("sys", "prompt", GeneratedDeck)
    assert parsed is deck
    assert fake.calls[0]["response_format"] is GeneratedDeck


def test_truncated_output_is_an_error():
    llm, _ = _client(_completion(content="partial", finish_reason="length"))
    with pytest.raises(LLMError, match="ran out of output tokens"):
        llm.complete("sys", [{"role": "user", "content": "hi"}])
