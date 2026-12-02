"""时间：统一用 UTC 的 ISO-8601 字符串存库，避免 SQLite 与 PostgreSQL 的时区差异。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def now() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def now_iso() -> str:
    return to_iso(now())


def after_hours(hours: float) -> str:
    return to_iso(now() + timedelta(hours=hours))


def after_minutes(minutes: float) -> str:
    return to_iso(now() + timedelta(minutes=minutes))


def parse_iso(text: str) -> datetime:
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value


def is_past(text: str) -> bool:
    return parse_iso(text) <= now()


__all__ = ["after_hours", "after_minutes", "is_past", "now", "now_iso", "parse_iso", "to_iso"]
