"""Bounded, transport-neutral short-term memory for a single user session."""
MAX_TURNS = 6
MAX_ITEM_CHARS = 900


def remember(history: list[str], user_text: str, assistant_text: str) -> list[str]:
    history.extend((f"Пользователь: {user_text[:MAX_ITEM_CHARS]}", f"Агент: {assistant_text[:MAX_ITEM_CHARS]}"))
    return history[-MAX_TURNS * 2:]


def context_prompt(history: list[str], current_text: str, active_client: dict | None = None) -> str:
    parts=[]
    if active_client:
        parts.append(
            "Активный клиент этого пользователя: "
            f"{active_client['name']} (ID {active_client['id']}), контакт "
            f"{active_client.get('contact_name','не указан')}. Используй его для местоимений и коротких продолжений, пока пользователь явно не выберет другого клиента."
        )
    if history:
        parts.append("Недавний контекст этого же пользователя:\n" + "\n".join(history[-MAX_TURNS * 2:]))
    parts.append(f"Текущий запрос: {current_text}" if len(parts)>0 else current_text)
    return "\n\n".join(parts)
