"""Takes contact details out of text before it goes to an outside API: names, emails, phone numbers and links."""

import re

from app.studio.rules import find_phone

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github|gitlab)\.com/\S+", re.I)
_MAX_PHONES = 5
_MIN_NAME_CHARS = 3


def mask_contacts(text: str, name: str = "") -> str:
    text = _LINK.sub("[link]", _EMAIL.sub("[email]", text))
    for _ in range(_MAX_PHONES):
        phone = find_phone(text)
        if not phone:
            break
        text = text.replace(phone, "[phone]")
    name = " ".join(name.split())
    if len(name) >= _MIN_NAME_CHARS:
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)".replace(r"\ ", r"\s+"), "[name]", text, flags=re.I)
    return text
