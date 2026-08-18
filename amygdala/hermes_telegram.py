"""Hermes Telegram 向けの記録・注入ヘルパー。

公開 API ではない。Gateway のコアを汚さず、plugin hook から呼ぶ。
失敗時は空文字を返し、本体応答を止めない。
"""
from __future__ import annotations

import hashlib
import os
import threading
from pathlib import Path

from amygdala import Emotion, MemoryRouter, RealCore

DEFAULT_PROFILE = "sona"
DEFAULT_PLATFORM = "telegram"

_KEYWORDS: dict[str, tuple[str, ...]] = {
    "joy": ("嬉し", "うれし", "喜", "やった", "最高", "合格", "優勝", "昇進", "happy", "glad"),
    "anger": ("怒", "腹立", "むかつ", "ムカ", "許せ", "イライラ", "苛立", "angry", "furious"),
    "sorrow": ("悲し", "かなし", "泣", "辛", "つら", "寂し", "さみし", "落ち込", "sad", "grief"),
    "pleasure": ("楽し", "たのし", "面白", "おもしろ", "心地", "気持ちい", "遊", "ワクワク", "fun", "enjoy"),
}

_LOCK = threading.Lock()
_ROUTERS: dict[str, MemoryRouter] = {}


def keyword_classifier(text: str) -> Emotion:
    scores: dict[str, float] = {}
    for axis, words in _KEYWORDS.items():
        hits = sum(1 for word in words if word in text)
        if hits:
            scores[axis] = 0.8 if hits > 1 else 0.4
    return Emotion.from_dict(scores)


def hash_partner_id(user_id: str | None, chat_id: str | None) -> str:
    raw = f"telegram:{user_id or 'unknown'}:{chat_id or 'unknown'}"
    return "telegram_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def profile_name(hermes_home: str | None = None) -> str:
    home = hermes_home if hermes_home is not None else os.environ.get("HERMES_HOME", "")
    if not home:
        return ""
    return Path(home).name


def should_activate(
    platform: str | None,
    *,
    hermes_home: str | None = None,
    allowed_profile: str = DEFAULT_PROFILE,
    allowed_platform: str = DEFAULT_PLATFORM,
) -> bool:
    return (
        (platform or "") == allowed_platform
        and profile_name(hermes_home) == allowed_profile
    )


def db_path(hermes_home: str | None = None) -> Path:
    home = hermes_home if hermes_home is not None else os.environ.get("HERMES_HOME", "")
    if home:
        return Path(home) / "amygdala.db"
    return Path.home() / ".hermes" / "profiles" / DEFAULT_PROFILE / "amygdala.db"


def _router(path: Path) -> MemoryRouter:
    key = str(path)
    router = _ROUTERS.get(key)
    if router is None:
        router = MemoryRouter(
            RealCore(),
            db_path=key,
            classifier=keyword_classifier,
        )
        _ROUTERS[key] = router
    return router


def record_and_state_block(
    message: str,
    user_id: str | None = None,
    chat_id: str | None = None,
    *,
    hermes_home: str | None = None,
    platform: str | None = DEFAULT_PLATFORM,
) -> str:
    """Record one Telegram turn and return a Japanese state block, or ''."""
    try:
        if not should_activate(platform, hermes_home=hermes_home):
            return ""
        partner = hash_partner_id(user_id, chat_id)
        path = db_path(hermes_home)
        with _LOCK:
            router = _router(path)
            router.remember((message or "")[:2000], partner_id=partner)
            router.worker.drain_sync()
            router.tick_mood()
            return router.state_block(partner_id=partner, lang="ja")
    except Exception:
        return ""
