import asyncio
from types import SimpleNamespace
import httpx
from openai import AuthenticationError

from app.agent import ProjectAgent
from app.presentation import plain_text


def test_too_long_message_is_rejected_without_api_key():
    assert "слишком длинное" in asyncio.run(ProjectAgent(client=None).reply("x" * 3001))


def test_plain_text_removes_markdown_and_keeps_structure():
    raw = "**Итоги**\n\n- **Риск:** `срок`\n> [Источник](https://example.com)"
    assert plain_text(raw) == "Итоги\n\n• Риск: срок\nИсточник"

def test_tool_call_limit_stops_a_loop(monkeypatch):
    monkeypatch.setenv("MAX_TOOL_CALLS_PER_REQUEST", "1")
    from app.config import get_settings
    get_settings.cache_clear()
    class Responses:
        async def create(self, **_):
            return SimpleNamespace(output=[SimpleNamespace(type="function_call",name="search_client",arguments='{"query":"Альфа"}',call_id="x"),SimpleNamespace(type="function_call",name="search_client",arguments='{"query":"Альфа"}',call_id="y")],output_text="")
    class FakeClient: responses=Responses()
    result=asyncio.run(ProjectAgent(client=FakeClient()).reply("найди"))
    assert "безопасный лимит" in result
    get_settings.cache_clear()

def test_openai_authentication_error_is_sanitized():
    class Responses:
        async def create(self, **_):
            raise AuthenticationError("invalid key should not reach user", response=httpx.Response(401, request=httpx.Request("POST", "https://api.openai.com/v1/responses")), body=None)
    answer=asyncio.run(ProjectAgent(client=SimpleNamespace(responses=Responses())).reply("Привет"))
    assert answer == "Не удалось обратиться к OpenAI. Проверьте API key и повторите запрос."
