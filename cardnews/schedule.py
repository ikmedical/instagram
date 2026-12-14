"""게시 일정: 검수 요청은 월·수, 의견이 없으면 화·목 오전 8시(KST)에 게시."""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
SLOT_WEEKDAYS = (1, 3)  # 화, 목
SLOT_HOUR = 8
WEEKDAY_KO = "월화수목금토일"


def next_slot(now: datetime) -> datetime:
    """now 이후 첫 화·목 오전 8시 (KST)."""
    now = now.astimezone(KST)
    d = now.replace(hour=SLOT_HOUR, minute=0, second=0, microsecond=0)
    for _ in range(8):
        if d.weekday() in SLOT_WEEKDAYS and d > now:
            return d
        d += timedelta(days=1)
    raise AssertionError("unreachable")


def slot_label(slot: datetime) -> str:
    return f"{slot.month}/{slot.day}({WEEKDAY_KO[slot.weekday()]}) 오전 {slot.hour}시"


def wait_seconds_until_slot(now: datetime, max_wait_s: int = 3 * 60 * 60) -> float:
    """오늘 게시 시각 전이면 남은 초, 이미 지났거나 너무 멀면 0 (바로 게시)."""
    now = now.astimezone(KST)
    left = (now.replace(hour=SLOT_HOUR, minute=0, second=0, microsecond=0) - now).total_seconds()
    return left if 0 < left <= max_wait_s else 0.0
