"""Request values the database can't store, handled once for every route: Postgres text holds no NUL character and no
lone UTF-16 surrogate, and its Integer ids end at MAX_DB_ID.

JSON bodies and query strings are cleaned before any route reads them. A multipart upload is binary, so upload routes
call clean_text on the text they take out of one."""

import re

from fastapi import HTTPException, Request, status
from pydantic import TypeAdapter, ValidationError

from app.models import MAX_DB_ID

_INT = TypeAdapter(int)  # reads a path id exactly as the routes do
_BAD_TEXT = re.compile("[\x00\ud800-\udfff]")
# One JSON string escape at a time, so the backslash of "\\u0000" (an escaped backslash, then plain text) is never
# taken for the start of a NUL. A surrogate pair is one character (an emoji); half of one is bad.
_BAD_ESCAPE = rb"\\u(?:0000|[dD][89a-fA-F][0-9a-fA-F]{2})"
_ESCAPE = re.compile(
    rb"(?P<pair>\\u[dD][89abAB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2})|(?P<bad>" + _BAD_ESCAPE + rb")|\\.",
    re.S,
)


def clean_text(text: str) -> str:
    return _BAD_TEXT.sub("", text)


def _clean_json(body: bytes) -> bytes:
    if not re.search(_BAD_ESCAPE, body):
        return body
    return _ESCAPE.sub(lambda m: b"" if m["bad"] else m[0], body)


class CleanRequestText:
    """ASGI middleware: drops those characters from the query string and from every body that isn't multipart."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        scope = {**scope, "query_string": scope["query_string"].replace(b"%00", b"")}
        if dict(scope["headers"]).get(b"content-type", b"").lower().startswith(b"multipart/"):
            return await self.app(scope, receive, send)

        async def cleaned():
            """The whole body as one message, read only when the route asks for it."""
            message = await receive()
            if message["type"] != "http.request":
                return message
            chunks = [message.get("body", b"")]
            while message.get("more_body"):
                message = await receive()
                if message["type"] != "http.request":
                    return message
                chunks.append(message.get("body", b""))
            return {"type": "http.request", "body": _clean_json(b"".join(chunks)), "more_body": False}

        await self.app(scope, cleaned, send)


def known_ids(request: Request) -> None:
    """App-wide dependency: an id in the path that no row can have is a 404, as any other unknown id is."""
    for name, value in request.path_params.items():
        if not name.endswith("_id"):
            continue
        try:
            found = _INT.validate_python(value)
        except ValidationError:  # not a number: the route answers with its usual 422
            continue
        if not 0 < found <= MAX_DB_ID:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
