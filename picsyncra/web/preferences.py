"""Personal panel settings, scoped by stable account ID."""
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .. import data_store, storage_settings


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    theme: Literal["light", "dark"] = "light"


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
