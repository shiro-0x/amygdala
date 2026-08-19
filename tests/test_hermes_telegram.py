"""Hermes Telegram 橋のゲート・ハッシュ・記録契約。"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from amygdala.hermes_telegram import (
    hash_partner_id,
    keyword_classifier,
    profile_name,
    record_and_state_block,
    should_activate,
)


def test_hash_is_stable_and_hides_raw_ids():
    a = hash_partner_id("111", "222")
    b = hash_partner_id("111", "222")
    assert a == b
    assert a.startswith("telegram_")
    assert "111" not in a and "222" not in a


def test_hash_differs_by_chat():
    assert hash_partner_id("111", "222") != hash_partner_id("111", "333")


def test_keyword_classifier_joy():
    emo = keyword_classifier("今日は嬉しい、やった")
    assert emo.joy >= 0.8


def test_keyword_classifier_neutral_without_hits():
    emo = keyword_classifier("おはよう")
    assert emo.is_neutral() or emo.neutral >= 0.9 or emo.joy == 0


def test_should_activate_sona_telegram_only(tmp_path: Path):
    sona = tmp_path / "sona"
    other = tmp_path / "arisa"
    sona.mkdir()
    other.mkdir()
    assert should_activate("telegram", hermes_home=str(sona))
    assert not should_activate("cli", hermes_home=str(sona))
    assert not should_activate("telegram", hermes_home=str(other))
    assert profile_name(str(sona)) == "sona"


def test_record_skips_other_platform(tmp_path: Path):
    home = tmp_path / "sona"
    home.mkdir()
    block = record_and_state_block(
        "嬉しい",
        "u1",
        "c1",
        hermes_home=str(home),
        platform="cli",
    )
    assert block == ""
    assert not (home / "amygdala.db").exists()


def test_record_writes_and_returns_block(tmp_path: Path):
    home = tmp_path / "sona"
    home.mkdir()
    block = record_and_state_block(
        "今日は嬉しい",
        "u1",
        "c1",
        hermes_home=str(home),
        platform="telegram",
    )
    assert "## 感情状態" in block
    assert "telegram_" in block
    assert "u1" not in block
    assert (home / "amygdala.db").exists()

    again = record_and_state_block(
        "また来たよ",
        "u1",
        "c1",
        hermes_home=str(home),
        platform="telegram",
    )
    assert "## 感情状態" in again


def test_record_fail_open_on_bad_db_parent(tmp_path: Path, monkeypatch):
    from amygdala import hermes_telegram as ht

    def boom(*_a, **_k):
        raise RuntimeError("nope")

    monkeypatch.setattr(ht, "_router", boom)
    assert record_and_state_block("x", hermes_home=str(tmp_path / "sona")) == ""


def test_plugin_hooks_gate_and_inject(tmp_path: Path, monkeypatch):
    import sys

    plugin_dir = Path(__file__).resolve().parent.parent / "hermes-plugin"
    sys.path.insert(0, str(plugin_dir.parent))
    from importlib.machinery import SourceFileLoader

    plugin = SourceFileLoader(
        "amygdala_hermes_plugin",
        str(plugin_dir / "__init__.py"),
    ).load_module()

    home = tmp_path / "sona"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))

    event = SimpleNamespace(
        source=SimpleNamespace(platform="telegram", user_id="uid-9", chat_id="cid-9")
    )
    assert plugin.on_pre_gateway_dispatch(event) is None

    injected = plugin.on_pre_llm_call(
        user_message="嬉しいね",
        platform="telegram",
        sender_id="uid-9",
        session_id="agent:main:telegram:dm:cid-9",
    )
    assert injected is not None
    assert "context" in injected
    assert "## 感情状態" in injected["context"]
    assert "uid-9" not in injected["context"]

    skipped = plugin.on_pre_llm_call(user_message="hi", platform="cli")
    assert skipped is None


def test_plugin_keeps_sender_context_isolated(tmp_path: Path, monkeypatch):
    import sys

    plugin_dir = Path(__file__).resolve().parent.parent / "hermes-plugin"
    sys.path.insert(0, str(plugin_dir.parent))
    from importlib.machinery import SourceFileLoader

    plugin = SourceFileLoader(
        "amygdala_hermes_plugin_isolation",
        str(plugin_dir / "__init__.py"),
    ).load_module()

    home = tmp_path / "sona"
    home.mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))

    for uid, cid in (("uid-a", "cid-a"), ("uid-b", "cid-b")):
        event = SimpleNamespace(
            source=SimpleNamespace(platform="telegram", user_id=uid, chat_id=cid)
        )
        plugin.on_pre_gateway_dispatch(event)

    first = plugin.on_pre_llm_call(
        user_message="嬉しい",
        platform="telegram",
        sender_id="uid-a",
    )
    second = plugin.on_pre_llm_call(
        user_message="悲しい",
        platform="telegram",
        sender_id="uid-b",
    )
    assert first and second
    assert first["context"] != second["context"]
