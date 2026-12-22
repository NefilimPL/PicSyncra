"""Personal panel settings, scoped by stable account ID."""
import base64
from io import BytesIO
from typing import Literal

from fastapi import HTTPException, Request
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from .. import data_store, storage_settings


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    theme: Literal["light", "dark"] = "light"
    background: Literal["default", "solid", "gradient", "aurora", "waves", "particles", "image"] = "default"
    color: str = Field("#29695e", pattern=r"^#[0-9a-fA-F]{6}$")
    secondary: str = Field("#91d6cc", pattern=r"^#[0-9a-fA-F]{6}$")
    intensity: int = Field(65, ge=0, le=100)
    motion: bool = True
    image: str = ""


def validate_preferences(body: bytes) -> Preferences:
    try:
        values = Preferences.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(422, "Niepoprawne ustawienia wyglądu.") from exc
    if values.background != "image":
        values.image = ""
        return values
    try:
        data = base64.b64decode(values.image, validate=True)
        if len(data) > 1536 * 1024:
            raise HTTPException(413, "Tło może mieć maksymalnie 1,5 MB.")
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
            if max(image.size) > 4096 or image.width * image.height > 10_000_000:
                raise HTTPException(422, "Maksymalnie 4096 px na bok i 10 megapikseli.")
            if getattr(image, "is_animated", False):
                raise HTTPException(422, "Wybierz nieruchomy obraz.")
            image.load()
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Wybierz poprawny obraz JPG, PNG lub WEBP.") from exc
    return values


async def read_preferences(request: Request) -> Preferences:
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2 * 1024 * 1024 + 4096:
            raise HTTPException(413, "Tło może mieć maksymalnie 1,5 MB.")
        body.extend(chunk)
    return await run_in_threadpool(validate_preferences, bytes(body))


def preferences_for(user_id: str, values: Preferences | None = None) -> dict:
    store = data_store.get_sqlite_store(storage_settings.resolve_sqlite_path())
    with store.connection() as conn:
        if values is not None:
            conn.execute(
                "INSERT INTO web_preferences(user_id, payload) VALUES (?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET payload=excluded.payload",
                (user_id, values.model_dump_json()),
            )
        else:
            row = conn.execute(
                "SELECT payload FROM web_preferences WHERE user_id=?", (user_id,)
            ).fetchone()
            if not row:
                return dict(Preferences().model_dump(), configured=False)
            values = Preferences.model_validate_json(row[0])
    return dict(values.model_dump(), configured=True)
