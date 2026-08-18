"""Hermes plugin: record amygdala state on Sona Telegram turns only."""
from __future__ import annotations

from typing import Any

_last_ids: dict[str, str] = {}


def _event_ids(event: Any) -> tuple[str | None, str | None]:
    source = getattr(event, "source", None)
    if source is None:
        return None, None
    user_id = getattr(source, "user_id", None) or getattr(source, "sender_id", None)
    chat_id = getattr(source, "chat_id", None)
    return (
        None if user_id is None else str(user_id),
        None if chat_id is None else str(chat_id),
    )


def on_pre_gateway_dispatch(event: Any = None, **_kwargs: Any) -> None:
    try:
        source = getattr(event, "source", None)
        platform = getattr(source, "platform", None) if source is not None else None
        if platform != "telegram":
            return None
        user_id, chat_id = _event_ids(event)
        if user_id:
            _last_ids["user_id"] = user_id
        if chat_id:
            _last_ids["chat_id"] = chat_id
    except Exception:
        return None
    return None


def on_pre_llm_call(
    user_message: str = "",
    platform: str = "",
    sender_id: str | None = None,
    **_kwargs: Any,
) -> dict[str, str] | None:
    try:
        from amygdala.hermes_telegram import record_and_state_block

        user_id = _last_ids.get("user_id") or sender_id
        chat_id = _last_ids.get("chat_id")
        block = record_and_state_block(
            user_message,
            user_id,
            chat_id,
            platform=platform,
        )
        if not block:
            return None
        return {"context": block}
    except Exception:
        return None


def register(ctx: Any) -> None:
    ctx.register_hook("pre_gateway_dispatch", on_pre_gateway_dispatch)
    ctx.register_hook("pre_llm_call", on_pre_llm_call)
