"""Small, transport-neutral rendering helpers for CLI and Telegram."""
import re


def plain_text(value: str) -> str:
    """Keep the answer readable when a chat client does not render Markdown."""
    text = value.replace("\r\n", "\n")
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    text = re.sub(r"(?m)^[ \t]*[-*][ \t]+", "• ", text)
    text = re.sub(r"(?m)^#{1,6}[ \t]*", "", text)
    text = re.sub(r"(?m)^>[ \t]?", "", text)
    text = text.replace("**", "").replace("__", "").replace("`", "").replace("*", "")
    return re.sub(r"\n{3,}", "\n\n", text).strip()
