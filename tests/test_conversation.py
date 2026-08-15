import asyncio
from types import SimpleNamespace

from app.agent import ProjectAgent
from app.conversation import remember


class CaptureResponses:
    def __init__(self): self.last_input=None
    async def create(self, **kwargs):
        self.last_input=kwargs["input"]
        return SimpleNamespace(output=[], output_text="Контекст учтён")


def test_bounded_memory_is_injected_only_for_same_session():
    history=[]
    history=remember(history,"Найди Анну Смирнову","Найдена ООО Альфа, контакт Анна Смирнова.")
    responses=CaptureResponses()
    client=SimpleNamespace(responses=responses)
    answer=asyncio.run(ProjectAgent(client=client).reply("Дай её почту", "telegram:1", history))
    assert answer=="Контекст учтён"
    assert "Анна Смирнова" in responses.last_input[0]["content"]
    assert "Дай её почту" in responses.last_input[0]["content"]
    other=CaptureResponses()
    asyncio.run(ProjectAgent(client=SimpleNamespace(responses=other)).reply("Дай её почту", "telegram:2", []))
    assert "Анна Смирнова" not in other.last_input[0]["content"]


def test_memory_is_bounded():
    history=[]
    for number in range(10): history=remember(history,f"q{number}",f"a{number}")
    assert len(history)==12 and "q0" not in "\n".join(history)


def test_active_client_survives_trimmed_history():
    from app.conversation import context_prompt
    active={"id":3,"name":"ООО Орион","contact_name":"Мария Белова"}
    prompt=context_prompt([],"Дай её почту",active)
    assert "ООО Орион" in prompt and "Мария Белова" in prompt and "Дай её почту" in prompt
